"""Benchmark de VELOCIDADE: 1 prompt deterministico por modelo, metricas do info.

Uso:
  python3 speed.py [modelo ...]          # sem args = lista padrao (references/models-nvidia.txt)
  BENCH_TMO=150 BENCH_OUT=... python3 speed.py nvidia/vendor/model

Metricas por modelo: TTFT, tempo de geracao, tok/s (saida visivel e total com
raciocinio), wall time, acerto nos 20 primeiros primos (prova de qualidade
minima). Prompt curto de proposito: saida limitada = menos tempo preso em
geracao longa; use quality.py para medir qualidade de verdade.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ocbench

PRIMES20 = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71]
PROMPT = ("Liste os 20 primeiros números primos em ordem crescente, separados por vírgula. "
          "Responda apenas com a lista, sem texto adicional.")
OUT = os.environ.get("BENCH_OUT", os.path.join(ocbench.WORKDIR, "speed.jsonl"))
TMO = int(os.environ.get("BENCH_TMO", "150"))


def primes_score(text):
    nums = [int(x) for x in re.findall(r"\d+", text)][:25]
    return sum(1 for p in PRIMES20 if p in nums)


def run(model):
    rec = ocbench.one_request(model, PROMPT, timeout=TMO)
    rec["mode"] = "speed"
    if rec.get("ok"):
        rec["primos"] = primes_score(rec.get("text", ""))
    return rec


if __name__ == "__main__":
    models = sys.argv[1:] or ocbench.default_models()
    if not models:
        sys.exit("nenhum modelo informado e references/models-nvidia.txt nao encontrado")
    ocbench.run_suite(models, run, OUT)