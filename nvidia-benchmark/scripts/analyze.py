"""Analisador: le os JSONL dos modos (health/speed/quality/code) e imprime tabelas.

Uso:
  python3 analyze.py [arquivo.jsonl ...]   # sem args = todos *.jsonl de BENCH_DIR

Merge por MERITO (independente da ordem dos arquivos): para o mesmo modelo,
fica o registro mais completo — code/quality: não-reprovado > mais turnos ok >
maior nota; health/speed: com texto > sem texto.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ocbench

TIERS = {
    "nvidia/moonshotai/kimi-k3.1-pro":                      ("S", "flagship Moonshot K3, raciocinio pesado"),
    "nvidia/mistralai/mistral-large-4-1t-a52b":             ("S", "Mistral Large 4, MoE ~1T params"),
    "nvidia/nvidia/nemotron-3-ultra-550b-a55b":             ("S", "Nemotron Ultra 550B, topo da NVIDIA"),
    "nvidia/stepfun-ai/step-5-preview":                     ("S", "StepFun flagship"),
    "nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b":        ("A", "120B multimodal (VL)"),
    "nvidia/poolside/laguna-xs-2.1":                        ("A", "Poolside Laguna, foco em codigo"),
    "nvidia/z-ai/glm-5.3-flash":                            ("B", "GLM flash"),
    "nvidia/minimaxai/minimax-m3.1-flash":                  ("B", "MiniMax flash"),
    "nvidia/nvidia/nemotron-3.5-lightning-30b-a3b":         ("B", "30B MoE lightning"),
    "nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning": ("C", "30B nano omni reasoning"),
    "nvidia/nvidia/nemotron-3.5-content-safety":            ("C", "moderador de conteudo (nicho)"),
    "nvidia/nvidia/llama-3.1-nemotron-safety-guard-8b-v3":  ("C", "safety guard 8B (nicho)"),
    "nvidia/google/google-paligemma":                       ("C", "Paligemma, visao (nicho)"),
}
TASK_ORDER = ["capital", "matematica", "formato", "ovelhas", "fronteiras"]
CODE_ORDER = ["impl_intercalar", "fix_media", "segundo_maior", "json_contrato", "script_fizzbuzz"]


def load(paths):
    if not paths:
        d = ocbench.WORKDIR
        paths = []
        if os.path.isdir(d):
            paths += [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith(".jsonl")]
            runs = os.path.join(d, "runs")
            if os.path.isdir(runs):
                paths += [os.path.join(runs, f) for f in sorted(os.listdir(runs)) if f.endswith(".jsonl")]
    recs = []
    for p in paths:
        if not os.path.exists(p):
            continue
        for line in open(p):
            line = line.strip()
            if not line:
                continue
            try:
                recs.append(normalize(json.loads(line)))
            except Exception:
                pass
    return recs


def normalize(d):
    """Achata registros legados: métricas em d['info'], wall em d['wall_s']."""
    if not isinstance(d, dict):
        return d
    info = d.get("info")
    if isinstance(info, dict) and "tokens" in info and "ttft" not in d:
        t, tm = info.get("tokens") or {}, info.get("time") or {}
        out, rac = t.get("output") or 0, t.get("reasoning") or 0
        gen = (tm["completed"] - tm["firstToken"]) / 1000 if tm.get("firstToken") and tm.get("completed") else None
        d.update({
            "wall": d.get("wall_s"), "gen": round(gen, 2) if gen else None,
            "ttft": round((tm["firstToken"] - tm["created"]) / 1000, 2) if tm.get("firstToken") else None,
            "out": out, "rac": rac,
            "tps_tot": round((out + rac) / gen, 1) if gen and (out + rac) else None,
            "tps_out": round(out / gen, 1) if gen and out else None,
            "finish": info.get("finish"),
        })
    return d


def mode_of(d):
    if "turns" in d:
        return "code" if any("falha" in t or t.get("mode") == "code" for t in d["turns"]) else "quality"
    return d.get("mode", "speed" if "info" in d else "speed")


def merit(d, kind):
    """Quanto maior, melhor o registro."""
    if kind == "quality":
        return (0 if d.get("disqualified") else 1,
                len([t for t in d.get("turns", []) if t.get("ok")]),
                d.get("score", 0))
    if kind == "code":
        return (0 if d.get("disqualified") else 1,
                len([t for t in d.get("turns", []) if t.get("ok")]),
                d.get("score", 0))
    return (1 if d.get("ok") else 0, len(d.get("text", "")), d.get("tps_tot") or 0)


def merge(recs, kind):
    best = {}
    for d in recs:
        if mode_of(d) != kind:
            continue
        m = d["model"]
        if m not in best or merit(d, kind) > merit(best[m], kind):
            best[m] = d
    return best


def tps_of(turns):
    vals = [t.get("tps_tot") for t in turns if t.get("ok") and t.get("tps_tot")]
    return round(sum(vals) / len(vals), 1) if vals else None


def cell(t):
    if not t:
        return "-"
    if not t.get("ok"):
        return "T/O"
    return "OK" if t.get("score") == 1 else "X"


def row(r):
    return TIERS.get(r["model"], ("?", ""))[0], r["model"].split("/", 1)[-1]


def print_quality(best):
    rows = sorted(best.values(), key=lambda d: (d.get("disqualified") is not None,
                                                -d.get("score", 0),
                                                d.get("avg_wall") if d.get("avg_wall") is not None else 999))
    hdr = f"{'T':2} | {'modelo':40} | nota  | avg   | pior  | tok/s | " + " ".join(f"{t[:9]:9}" for t in TASK_ORDER) + " | veredito"
    print(hdr); print("-" * len(hdr))
    for r in rows:
        tier, name = row(r)
        tasks = {t["task"]: t for t in r.get("turns", [])}
        ver = f"NAO PRESTA ({r['disqualified']})" if r.get("disqualified") else "aprovado"
        print(f"{tier:2} | {name[:40]:40} | {r.get('score', 0)}/{r.get('max', 5)}   | "
              f"{str(r.get('avg_wall')):>5} | {str(r.get('worst_wall')):>5} | {str(tps_of(r.get('turns', []))):>5} | "
              + " ".join(f"{cell(tasks.get(t)):9}" for t in TASK_ORDER) + f" | {ver}")


def print_code(best):
    rows = sorted(best.values(), key=lambda d: (d.get("disqualified") is not None,
                                                -d.get("score", 0),
                                                d.get("avg_wall") if d.get("avg_wall") is not None else 999))
    hdr = f"{'T':2} | {'modelo':40} | nota  | avg   | pior  | tok/s | " + " ".join(f"{t[:12]:12}" for t in CODE_ORDER) + " | veredito"
    print(hdr); print("-" * len(hdr))
    for r in rows:
        tier, name = row(r)
        tasks = {t["task"]: t for t in r.get("turns", [])}
        ver = f"NAO PRESTA ({r['disqualified']})" if r.get("disqualified") else "aprovado"
        print(f"{tier:2} | {name[:40]:40} | {r.get('score', 0)}/{r.get('max', 5)}   | "
              f"{str(r.get('avg_wall')):>5} | {str(r.get('worst_wall')):>5} | {str(tps_of(r.get('turns', []))):>5} | "
              + " ".join(f"{cell(tasks.get(t)):12}" for t in CODE_ORDER) + f" | {ver}")
    print()
    print("Modos de falha (turnos com nota 0):")
    fails = {}
    for r in rows:
        for t in r.get("turns", []):
            if t.get("ok") and t.get("score") == 0:
                fails.setdefault(t.get("falha", "?"), []).append(f"{row(r)[1]}:{t['task']}")
    for k, v in sorted(fails.items(), key=lambda kv: -len(kv[1])):
        print(f"  {k:18} {len(v):2}x  {', '.join(v[:6])}{' ...' if len(v) > 6 else ''}")


def print_speed(best, title, show_primos=True):
    rows = sorted(best.values(), key=lambda d: (not d.get("ok"), -(d.get("tps_tot") or 0)))
    cols = f"{'T':2} | {'modelo':40} | TTFT  | gen   | out/rac | tok/s | total | " + \
           ("primos | wall" if show_primos else "resp.  | wall")
    print(cols); print("-" * len(cols))
    for r in rows:
        tier, name = row(r)
        if not r.get("ok"):
            print(f"{tier:2} | {name[:40]:40} | FALHOU: {str(r.get('error'))[:50]}")
            continue
        last = (f"{str(r.get('primos', '?')):>3}/20 | {r.get('wall')}s" if show_primos
                else f"{'sim' if r.get('finish') == 'stop' else '?':>6} | {r.get('wall')}s")
        print(f"{tier:2} | {name[:40]:40} | {str(r.get('ttft')):>5} | {str(r.get('gen')):>5} | "
              f"{str(r.get('out')):>3}/{str(r.get('rac')):>4} | {str(r.get('tps_out')):>5} | "
              f"{str(r.get('tps_tot')):>5} | {last}")


if __name__ == "__main__":
    recs = load(sys.argv[1:])
    print("=" * 104)
    print("SAUDE (prompto trivial: quem responde, TTFT, tok/s)")
    print("=" * 104)
    h = merge(recs, "health")
    if h:
        print_speed(h, "health", show_primos=False)
    else:
        print("(sem registros de health)")
    print()
    print("=" * 104)
    print("VELOCIDADE (prompto deterministico: 20 primeiros primos)")
    print("=" * 104)
    sp = merge(recs, "speed")
    if sp:
        print_speed(sp, "speed")
    else:
        print("(sem registros de speed)")
    print()
    print("=" * 104)
    print("QUALIDADE GERAL x TEMPO (5 tarefas verificaveis)")
    print("=" * 104)
    ql = merge(recs, "quality")
    if ql:
        print_quality(ql)
    else:
        print("(sem registros de quality)")
    print()
    print("=" * 104)
    print("QUALIDADE EM CODIGO (5 tarefas com verificacao por execucao)")
    print("=" * 104)
    cd = merge(recs, "code")
    if cd:
        print_code(cd)
    else:
        print("(sem registros de code)")