"""Biblioteca compartilhada para benchmark de modelos via API do server OpenCode.

Descoberta automatica de base URL e credencial:
  - senha: ~/.config/opencode/service.json (campo "password")
  - porta: processo "opencode" escutando em 127.0.0.1 (via ss)
Uso: import ocbench; rec = ocbench.one_request("nvidia/vendor/model", prompt, timeout)
"""
import base64
import glob
import json
import os
import re
import subprocess
import time
import urllib.request

WORKDIR = os.environ.get("BENCH_DIR", "/tmp/opencode")
PASSWORD_FILE = os.path.expanduser("~/.config/opencode/service.json")


def _password():
    with open(PASSWORD_FILE) as fh:
        return json.load(fh)["password"]


def _port():
    try:
        out = subprocess.run(["ss", "-ltnp"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        out = ""
    for line in out.splitlines():
        if "opencode" in line:
            m = re.search(r"127\.0\.0\.1:(\d+)", line)
            if m:
                return m.group(1)
    # fallback: portas conhecidas
    for p in ("49374", "4096", "8080"):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{p}/api/session", timeout=2)
            return p
        except Exception:
            continue
    raise RuntimeError("server OpenCode nao encontrado (ss nao achou processo opencode)")


def auth_header():
    return "Basic " + base64.b64encode(f"opencode:{_password()}".encode()).decode()


_PORT_CACHE = []


def base_url():
    if not _PORT_CACHE:
        _PORT_CACHE.append(_port())
    return f"http://127.0.0.1:{_PORT_CACHE[0]}"


def discover_models(provider="nvidia", type_="chat"):
    """Lista modelos do provider via GET /api/model (a lista do provider rotaciona!).

    Retorna [{"model": "nvidia/vendor/id", "name": ..., "family": ...}, ...].
    """
    data = call("/api/model", timeout=30)
    items = data.get("data", data) if isinstance(data, dict) else data
    out = []
    for m in items or []:
        if m.get("providerID") != provider:
            continue
        if type_ and m.get("type") and m.get("type") != type_:
            continue
        out.append({"model": f"{provider}/{m['id']}",
                    "name": m.get("name") or m["id"],
                    "family": m.get("family") or ""})
    return out


def call(path, body=None, method=None, timeout=60, base=None, auth=None):
    base = base or base_url()
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        base + path, data=data, method=method or ("POST" if data else "GET"),
        headers={"Content-Type": "application/json", "Authorization": auth or auth_header()},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode()
        return json.loads(raw) if raw.strip() else None


def cleanup(sid, base=None, auth=None):
    for meth in ("interrupt",):
        try:
            call(f"/api/session/{sid}/{meth}", {}, method="POST", timeout=10, base=base, auth=auth)
        except Exception:
            pass
    try:
        call(f"/api/session/{sid}", method="DELETE", timeout=10, base=base, auth=auth)
    except Exception:
        pass


def one_request(model, prompt, timeout=30, base=None, auth=None):
    """Um request limpo: sessao nova, deletada imediatamente apos a resposta.

    Retorna dict com ok/wall/ttft/gen/out/rac/tps_tot/text/finish/error.
    Motivo da sessao nova por request: o provider NVIDIA entra em loop de
    geracao apos a 1a resposta (mensagens novas a cada ~200ms repetindo a
    ultima resposta), o que corromperia multi-turno na mesma sessao.
    """
    sid = call("/api/session", {"title": "bench"}, base=base, auth=auth)["data"]["id"]
    provider, _, model_id = model.partition("/")
    try:
        call(f"/api/session/{sid}/model",
             {"model": {"id": model_id, "providerID": provider}}, base=base, auth=auth)
    except Exception as e:
        cleanup(sid, base=base, auth=auth)
        return {"model": model, "ok": False, "error": f"model-set: {str(e)[:120]}"}
    t0 = time.time()
    try:
        call(f"/api/session/{sid}/prompt", {"text": prompt}, timeout=min(25, timeout), base=base, auth=auth)
    except Exception:
        pass  # erro transiente no POST: seguir polleando
    deadline = t0 + timeout
    found, text = None, ""
    while time.time() < deadline:
        time.sleep(0.4)
        try:
            msgs = call(f"/api/session/{sid}/message", timeout=12, base=base, auth=auth)["data"]
        except Exception:
            continue
        for m in reversed(msgs):
            if m.get("type") == "assistant" and (m.get("time") or {}).get("completed"):
                found = m
                break
        if found:
            try:
                detail = call(f"/api/session/{sid}/message/{found['id']}", timeout=12, base=base, auth=auth)
                d = detail.get("data", detail)
                text = "".join(p.get("text", "") for p in (d.get("content") or [])
                               if p.get("type") == "text")
            except Exception:
                text = ""
            if text.strip():
                break
            found = None  # msg vazia (erro do provider): continuar polleando
    wall = time.time() - t0
    if not found:
        cleanup(sid, base=base, auth=auth)
        return {"model": model, "ok": False, "wall": round(wall, 2), "error": f"timeout>{timeout}s"}
    info = {k: found.get(k) for k in ("model", "tokens", "time", "finish", "cost")}
    cleanup(sid, base=base, auth=auth)
    t = info.get("tokens") or {}
    tm = info.get("time") or {}
    out, rac = t.get("output") or 0, t.get("reasoning") or 0
    gen = (tm["completed"] - tm["firstToken"]) / 1000 if tm.get("firstToken") and tm.get("completed") else None
    ttft = (tm["firstToken"] - tm["created"]) / 1000 if tm.get("firstToken") else None
    return {"model": model, "ok": True, "wall": round(wall, 2), "ttft": round(ttft, 2) if ttft else None,
            "gen": round(gen, 2) if gen else None, "out": out, "rac": rac,
            "tps_tot": round((out + rac) / gen, 1) if gen and (out + rac) else None,
            "tps_out": round(out / gen, 1) if gen and out else None,
            "finish": info.get("finish"), "text": text[:2000]}


def run_suite(models, runner, out_path):
    """Roda runner(model) para cada modelo, gravando 1 JSON por linha (append)."""
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    out = open(out_path, "a")
    for m in models:
        rec = runner(m)
        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        out.flush()
        print(m, "->", json.dumps({k: v for k, v in rec.items() if k != "text"},
                                  ensure_ascii=False)[:220], flush=True)
    out.close()
    print("DONE", flush=True)


def default_models():
    """Lista padrao: descoberta dinamica via /api/model; fallback references/models-nvidia.txt."""
    try:
        found = discover_models()
        if found:
            return [m["model"] for m in found]
    except Exception:
        pass
    path = os.path.join(os.path.dirname(__file__), "..", "references", "models-nvidia.txt")
    path = os.path.abspath(path)
    if os.path.exists(path):
        return [l.strip() for l in open(path) if l.strip() and not l.startswith("#")]
    return []