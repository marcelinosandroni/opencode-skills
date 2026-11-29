"""Teste de CONCORRENCIA: quantos agentes simultaneos um modelo aguenta?

Roda niveis crescentes de requests paralelos (1, 2, 4, 8, ...) contra o mesmo
modelo e mede, por nivel: taxa de sucesso, TTFT (media/p95), wall, tok/s
agregado e falhas. O "teto pratico" é o maior nivel com 100% de sucesso e
sem degradacao absurda de TTFT; acima disso o provider enfileira (latencia
sobe) ou comeca a falhar.

Uso:
  python3 concurrency.py                                   # step-5-preview, niveis padrao
  python3 concurrency.py nvidia/vendor/model
  LEVELS=1,2,4,8,12,16,20 SAMPLES=2 BENCH_TMO=60 python3 concurrency.py nvidia/...
"""
import os
import statistics
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ocbench

OUT = os.environ.get("BENCH_OUT", os.path.join(ocbench.WORKDIR, "concurrency.jsonl"))
TMO = float(os.environ.get("BENCH_TMO", "60"))
SAMPLES = int(os.environ.get("SAMPLES", "2"))
DEFAULT_MODEL = "nvidia/stepfun-ai/step-5-preview"

PROMPT_LONG = ("Explique, em exatamente 3 parágrafos, como funciona o garbage collector "
               "do Python. Seja técnico mas direto.")
PROMPT_SHORT = ("Liste os 20 primeiros números primos em ordem crescente, separados por vírgula. "
                "Responda apenas com a lista, sem texto adicional.")
PROMPT = PROMPT_SHORT if os.environ.get("CONC_PROMPT", "short") == "short" else PROMPT_LONG

_LEVELS = os.environ.get("LEVELS", "1,2,4,8,12,16")


def one_worker(model, prompt, tmo, results, lock):
    rec = ocbench.one_request(model, prompt, timeout=tmo)
    with lock:
        results.append(rec)


def run_level(model, level, samples, tmo):
    results, lock = [], threading.Lock()
    threads = []
    for i in range(level * samples):
        t = threading.Thread(target=one_worker, args=(model, PROMPT, tmo, results, lock))
        threads.append(t)
    t0 = time.time()
    for i, t in enumerate(threads):
        t.start()
        if i % level == level - 1:      # small stagger between batches of `level`
            time.sleep(0.05)
            for b in threads[max(0, i - level + 1):i + 1]:
                b.join()
    for t in threads:
        t.join()
    level_wall = time.time() - t0
    oks = [r for r in results if r.get("ok")]
    ttfts = [r["ttft"] for r in oks if r.get("ttft") is not None]
    walls = [r["wall"] for r in oks]
    total_out = sum(r.get("out", 0) + r.get("rac", 0) for r in oks)
    return {
        "model": model, "mode": "concurrency", "level": level, "samples": samples,
        "n": len(results), "ok": len(oks),
        "level_wall": round(level_wall, 2),
        "ttft_avg": round(statistics.mean(ttfts), 2) if ttfts else None,
        "ttft_max": round(max(ttfts), 2) if ttfts else None,
        "wall_avg": round(statistics.mean(walls), 2) if walls else None,
        "wall_max": round(max(walls), 2) if walls else None,
        "agg_tps": round(total_out / level_wall, 1) if level_wall else None,
        "errors": sorted({str(r.get("error"))[:40] for r in results if not r.get("ok")}),
    }


def verdict(rows):
    """(safe, extreme): safe = maior nivel com 100% de sucesso; extreme = maior
    nivel com >= 90% de sucesso (aceita ~1 falha por rodada, com retry)."""
    safe = [r["level"] for r in rows if r["ok"] == r["n"]]
    extreme = [r["level"] for r in rows if r["ok"] >= 0.9 * r["n"]]
    return (max(safe) if safe else 0, max(extreme) if extreme else 0)


def run_mixed(specs, tmo):
    """specs: [(modelo, nivel), ...] — todos os requests de todos os modelos
    em voo ao mesmo tempo. Estatistica por modelo + totais. Responde se o
    limite do provider é por modelo ou global."""
    import json as _json
    results, lock = [], threading.Lock()
    threads = []
    for model, level in specs:
        for _ in range(level):
            threads.append(threading.Thread(target=one_worker, args=(model, PROMPT, tmo, results, lock)))
    t0 = time.time()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wall = time.time() - t0
    rec = {"mode": "mixed", "specs": [{"model": m, "level": lv} for m, lv in specs],
           "n": len(results), "level_wall": round(wall, 2), "models": {}}
    total_out = 0
    for model, level in specs:
        rs = [r for r in results if r["model"] == model]
        oks = [r for r in rs if r.get("ok")]
        ttfts = [r["ttft"] for r in oks if r.get("ttft") is not None]
        walls = [r["wall"] for r in oks]
        tout = sum(r.get("out", 0) + r.get("rac", 0) for r in oks)
        total_out += tout
        rec["models"][model] = {
            "n": len(rs), "ok": len(oks),
            "ttft_avg": round(statistics.mean(ttfts), 2) if ttfts else None,
            "ttft_max": round(max(ttfts), 2) if ttfts else None,
            "wall_avg": round(statistics.mean(walls), 2) if walls else None,
            "wall_max": round(max(walls), 2) if walls else None,
            "tokens": tout,
            "errors": sorted({str(r.get("error"))[:40] for r in rs if not r.get("ok")}),
        }
    rec["ok_total"] = sum(1 for r in results if r.get("ok"))
    rec["agg_tps"] = round(total_out / wall, 1) if wall else None
    return rec


if __name__ == "__main__":
    args = sys.argv[1:]
    out = open(OUT, "a")
    mixed = [a for a in args if ":" in a]
    if mixed:
        specs = []
        for tok in mixed:
            m, _, lv = tok.rpartition(":")
            specs.append((m, int(lv)))
        r = run_mixed(specs, TMO)
        out.write(__import__("json").dumps(r, ensure_ascii=False) + "\n")
        out.flush()
        for m, st in r["models"].items():
            print(f"{m:45} -> ok {st['ok']}/{st['n']} | TTFT {st['ttft_avg']}s (max {st['ttft_max']}s) | "
                  f"wall {st['wall_avg']}s (max {st['wall_max']}s) | {st['tokens']} tok | "
                  f"erros: {', '.join(st['errors']) or '-'}", flush=True)
        print(f"TOTAL: {r['ok_total']}/{r['n']} ok | wall total {r['level_wall']}s | "
              f"agregado {r['agg_tps']} tok/s", flush=True)
        out.close()
        print("DONE", flush=True)
        sys.exit(0)
    model = args[0] if args else DEFAULT_MODEL
    levels = [int(x) for x in _LEVELS.split(",") if x.strip()]
    rows = []
    for lv in levels:
        r = run_level(model, lv, SAMPLES, TMO)
        rows.append(r)
        out.write(__import__("json").dumps(r, ensure_ascii=False) + "\n")
        out.flush()
        print(f"nivel {lv:>3} ({r['n']} reqs) -> ok {r['ok']}/{r['n']} | "
              f"TTFT {r['ttft_avg']}s (max {r['ttft_max']}s) | wall {r['wall_avg']}s (max {r['wall_max']}s) | "
              f"agregado {r['agg_tps']} tok/s | erros: {', '.join(r['errors']) or '-'}", flush=True)
    out.close()
    safe, extreme = verdict(rows)
    print(f"\nTETO SEGURO (100% de sucesso): {safe} agentes simultaneos", flush=True)
    print(f"TETO EXTREME (>=90% de sucesso, requer retry): {extreme} agentes simultaneos", flush=True)
    print("DONE", flush=True)