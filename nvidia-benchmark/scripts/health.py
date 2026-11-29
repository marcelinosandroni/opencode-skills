"""HEALTH CHECK: sweep rapido de disponibilidade e TTFT de todos os modelos.

Descobre os modelos via /api/model (a lista do provider rotaciona!), manda um
prompto trivial ("responda apenas: OK") com teto curto e reporta: respondeu?
TTFT, tok/s, wall. Use ANTES de benchmark completo para saber quem está de pé
e para detectar modelos degradados/slow-start.

Uso:
  python3 health.py                      # todos os modelos descobertos
  python3 health.py nvidia/vendor/model  # modelos especificos
  BENCH_TMO=30 BENCH_OUT=... python3 health.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ocbench

OUT = os.environ.get("BENCH_OUT", os.path.join(ocbench.WORKDIR, "health.jsonl"))
TMO = float(os.environ.get("BENCH_TMO", "30"))
PROMPT = "Responda apenas: OK"


def run(model):
    rec = ocbench.one_request(model, PROMPT, timeout=TMO)
    rec["mode"] = "health"
    return rec


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--list":
        for m in ocbench.default_models():
            print(m)
        sys.exit(0)
    models = args or ocbench.default_models()
    if not models:
        sys.exit("nenhum modelo encontrado via /api/model")
    ocbench.run_suite(models, run, OUT)