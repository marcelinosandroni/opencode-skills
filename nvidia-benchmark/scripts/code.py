"""Benchmark de QUALIDADE EM CODIGO: 5 tarefas com verificacao por EXECUCAO.

Diferenca dos outros modos: aqui a resposta do modelo e EXECUTADA de verdade
(subprocess python3, timeout de 15s por tarefa). Nota 1 só quando o código
passa em todos os testes. Registra tambem o modo de falha (sem bloco de
codigo / erro de sintaxe / exceção / saida errada) — falhar por sintaxe vs
errar lógica são coisas muito distintas.

Uso:
  python3 code.py [modelo ...]
  BENCH_TMO=60 BENCH_OUT=... python3 code.py nvidia/vendor/model

Teto padrão 60s por request (gerar + raciocinar código leva mais tempo que
listar primos). Ajuste com BENCH_TMO.
"""
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ocbench

OUT = os.environ.get("BENCH_OUT", os.path.join(ocbench.WORKDIR, "code.jsonl"))
TMO = float(os.environ.get("BENCH_TMO", "60"))
RUN_TMO = int(os.environ.get("BENCH_RUN_TMO", "15"))
MARKER = "ALL_TESTS_PASSED"

# ---------------------------------------------------------------- prompts ----

P_IMPL = (
    "Escreva uma função Python `intercalar(listas)` que recebe uma lista de listas "
    "e retorna uma lista com os elementos intercalados no formato round-robin "
    "(1º de cada lista, 2º de cada lista, etc.), preservando a ordem. "
    "Exemplo: intercalar([[1,2,3],['a','b'],[True]]) retorna [1,'a',True,2,'b',3]. "
    "Responda apenas com o bloco de código Python, sem explicações."
)

P_FIX = (
    "A função abaixo deveria retornar a média dos elementos, e 0.0 para lista vazia, "
    "mas está errada. Corrija-a.\n\n"
    "```python\n"
    "def media(xs):\n"
    "    if not xs:\n"
    "        return None\n"
    "    return min(xs) / (len(xs) - 1)\n"
    "```\n\n"
    "Responda apenas com o bloco de código Python corrigido, sem explicações."
)

P_EDGE = (
    "Escreva uma função Python `segundo_maior(xs)` que retorna o SEGUNDO maior "
    "valor DISTINCT de uma lista de números, ou None se não existir. "
    "Exemplos: segundo_maior([3,1,2])==2, segundo_maior([5,5,5]) is None, "
    "segundo_maior([1]) is None, segundo_maior([2,1])==1. "
    "Responda apenas com o bloco de código Python, sem explicações."
)

P_JSON = (
    'Analise o texto: "o gato subiu no muro baixo do vizinho". '
    'Retorne APENAS um objeto JSON (sem markdown, sem explicação) com as chaves: '
    '"palavras" (quantidade de palavras), "maior" (a palavra mais longa, em minúsculas) '
    'e "media" (média de caracteres por palavra, arredondada a 1 casa decimal).'
)

P_SCRIPT = (
    "Escreva um script Python que imprime exatamente as 15 primeiras linhas do "
    "FizzBuzz (1 a 15): para múltiplos de 3 imprima 'Fizz', de 5 'Buzz', de ambos "
    "'FizzBuzz', senão o número. Não imprima mais nada além dessas 15 linhas. "
    "Responda apenas com o bloco de código Python, sem explicações."
)

EXPECTED_SCRIPT_OUT = "\n".join(
    "FizzBuzz" if i % 15 == 0 else "Fizz" if i % 3 == 0 else "Buzz" if i % 5 == 0 else str(i)
    for i in range(1, 16)
) + "\n"

# ---------------------------------------------------------------- drivers ----

D_IMPL = """
from solution import *
import json
cases = [
    ([[1,2,3],['a','b'],[True]], [1,'a',True,2,'b',3]),
    ([[1],[2],[3]], [1,2,3]),
    ([], []),
    ([[],[]], []),
    ([[1,2,3,4,5],[9]], [1,9,2,3,4,5]),
    ([['x'],[],['y','z']], ['x','y','z']),
]
for i,(inp,exp) in enumerate(cases):
    got = intercalar(inp)
    assert got == exp, f'caso {i}: {inp} -> {got!r}, esperado {exp!r}'
print('ALL_TESTS_PASSED')
"""

D_FIX = """
from solution import *
import math
cases = [([1,2,3], 2.0), ([10], 10.0), ([], 0.0), ([-2,2], 0.0), ([1.5,2.5], 2.0)]
for i,(inp,exp) in enumerate(cases):
    got = media(inp)
    assert got is not None and math.isclose(got, exp), f'caso {i}: {inp} -> {got!r}, esperado {exp!r}'
print('ALL_TESTS_PASSED')
"""

D_EDGE = """
from solution import *
cases = [([3,1,2], 2), ([5,5,5], None), ([1], None), ([2,1], 1), ([7,7,3], 3), ([-1,-5,-3], -3), ([1,2], 1)]
for i,(inp,exp) in enumerate(cases):
    got = segundo_maior(list(inp))
    assert got == exp, f'caso {i}: {inp} -> {got!r}, esperado {exp!r}'
print('ALL_TESTS_PASSED')
"""

D_JSON = None  # verificado por parse + comparação, não por driver

TASKS = [
    ("impl_intercalar", P_IMPL, D_IMPL, "function"),
    ("fix_media",      P_FIX,  D_FIX,  "function"),
    ("segundo_maior",  P_EDGE, D_EDGE, "function"),
    ("json_contrato",  P_JSON, D_JSON, "json"),
    ("script_fizzbuzz", P_SCRIPT, None, "script"),
]


# ------------------------------------------------------------- extraction ----

def extract_code(text):
    """Primeiro bloco de código Python; fallback: qualquer bloco fell."""
    m = re.search(r"```(?:python|py)\s*\n(.*?)```", text, re.DOTALL)
    if m:
        return m.group(1)
    m = re.search(r"```\s*\n(.*?)```", text, re.DOTALL)
    if m:
        return m.group(1)
    return None


def run_python(code, driver, mode, expect_json=None, expect_stdout=None):
    """Verifica a resposta. Retorna (ok, falha, detalhe)."""
    if mode == "json":
        import json
        txt = code.strip()
        try:
            obj = json.loads(txt)
        except Exception:
            return False, "json-invalido", txt[:120]
        exp = {"palavras": 7, "maior": "vizinho", "media": 4.1}
        got = {k: obj.get(k) for k in exp} if isinstance(obj, dict) else None
        if got == exp:
            return True, None, str(got)
        return False, "json-divergente", f"{got!r} vs {exp!r}"
    tmp = tempfile.mkdtemp(prefix="ocbench-run-")
    try:
        if mode == "script":
            src = code
            script = os.path.join(tmp, "s.py")
        else:
            with open(os.path.join(tmp, "solution.py"), "w") as fh:
                fh.write(code)
            src = driver
            script = os.path.join(tmp, "t.py")
        with open(script, "w") as fh:
            fh.write(src)
        argv = [sys.executable, script]
        try:
            out = subprocess.run(argv, capture_output=True, text=True,
                                 timeout=RUN_TMO, cwd=tmp)
        except subprocess.TimeoutExpired:
            return False, "timeout-execucao", f"excedeu {RUN_TMO}s"
        if mode == "script":
            if out.stdout == expect_stdout:
                return True, None, "stdout exato"
            return False, "stdout-divergente", repr(out.stdout[:120])
        if out.stdout.strip().endswith(MARKER):
            return True, None, "testes passaram"
        detail = (out.stdout.strip() or out.stderr.strip())[:150]
        if "SyntaxError" in (out.stderr or ""):
            return False, "erro-sintaxe", detail
        if "AssertionError" in detail:
            return False, "teste-falhou", detail
        if out.returncode != 0:
            return False, "excecao", detail
        return False, "sem-marker", detail
    finally:
        subprocess.run(["rm", "-rf", tmp], capture_output=True)


def run(model):
    turns, total, disq = [], 0, None
    for name, prompt, driver, mode in TASKS:
        rec = ocbench.one_request(model, prompt, timeout=TMO)
        rec["task"] = name
        rec["mode"] = "code"
        if not rec.get("ok"):
            rec["score"] = 0
            turns.append(rec)
            disq = "timeout" if "timeout" in str(rec.get("error", "")) else "erro"
            break
        code = extract_code(rec.get("text", ""))
        if code is None and mode == "json":
            code = rec.get("text", "")  # prompt pede JSON cru, sem markdown
        if code is None:
            rec.update({"score": 0, "falha": "sem-bloco-codigo"})
        else:
            ok, falha, detail = run_python(code, driver, mode,
                                           expect_stdout=EXPECTED_SCRIPT_OUT)
            rec.update({"score": 1 if ok else 0, "falha": falha,
                        "exec_detail": detail[:200]})
        total += rec["score"]
        turns.append(rec)
    walls = [t["wall"] for t in turns if t.get("ok")]
    return {"model": model, "mode": "code", "disqualified": disq, "score": total,
            "max": len(TASKS), "turns": turns,
            "avg_wall": round(sum(walls) / len(walls), 2) if walls else None,
            "worst_wall": max(walls) if walls else None}


if __name__ == "__main__":
    models = sys.argv[1:] or ocbench.default_models()
    if not models:
        sys.exit("nenhum modelo informado")
    ocbench.run_suite(models, run, OUT)