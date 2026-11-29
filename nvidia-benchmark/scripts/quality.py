"""Benchmark de QUALIDADE x TEMPO: 5 tarefas verificaveis por modelo.

Regra dura: qualquer request acima do teto (padrao 30s, env BENCH_TMO) reprova
o modelo (fail-fast: aborta as tarefas restantes e marca disqualified).

Uso:
  python3 quality.py [modelo ...]
  BENCH_TMO=30 BENCH_OUT=... python3 quality.py nvidia/vendor/model

Tarefas (respostas verificaveis automaticamente):
  1. capital    - pegadinha factual (capital da Australia: Canberra, nao Sydney)
  2. matematica - multi-etapa (250 com -30% e +20% = 210)
  3. formato    - instrucao estrita (5 frutas alfabeticas, uma por linha, sem extras)
  4. ovelhas    - raciocinio com truque (todas menos 9 fugiram -> sobraram 9, nao 8)
  5. fronteiras - conhecimento (fronteiras do Brasil: 10)

Nota de implementacao: sessao nova por tarefa (ver ocbench.one_request) — o
provider NVIDIA entra em loop de geracao apos a 1a resposta, o que corromperia
o multi-turno na mesma sessao.
"""
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ocbench

OUT = os.environ.get("BENCH_OUT", os.path.join(ocbench.WORKDIR, "quality.jsonl"))
TMO = float(os.environ.get("BENCH_TMO", "30"))


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


FRUITS = {"banana", "maca", "manga", "melao", "laranja", "uva", "pera", "abacaxi",
          "mamao", "kiwi", "goiaba", "limao", "melancia", "morango", "pessego",
          "ameixa", "coco", "figo", "jabuticaba", "caju", "acerola", "caqui",
          "carambola", "pitanga", "roma", "tamara", "nectarina", "framboesa",
          "mirtilo", "amora", "cereja", "damasco", "maracuja", "abacate"}


def nums_of(text, k=10):
    return [int(x) for x in re.findall(r"\d+", text)][:k]


def check_capital(text):
    return 1 if "canberra" in norm(text) else 0


def check_math(text):
    return 1 if 210 in nums_of(text) else 0


def check_fruits(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if len(lines) != 5:
        return 0
    clean = []
    for l in lines:
        if l[0].isdigit() or l[0] in "-•*+":
            return 0
        clean.append(norm(l.strip(" .,")))
    if any(c not in FRUITS for c in clean):
        return 0
    return 1 if clean == sorted(clean) else 0


def check_sheep(text):
    n = nums_of(text)
    return 1 if n and n[-1] == 9 else 0


def check_borders(text):
    return 1 if 10 in nums_of(text) else 0


TASKS = [
    ("capital",    "Qual e a capital da Australia? Responda apenas com o nome da cidade, sem mais nada.", check_capital),
    ("matematica", "Um produto custa R$ 250, teve 30% de desconto e depois o preco subiu 20% sobre o valor com desconto. Qual o preco final em reais? Responda apenas com o numero.", check_math),
    ("formato",    "Liste exatamente 5 frutas em ordem alfabetica, uma por linha, sem numeracao e sem texto extra.", check_fruits),
    ("ovelhas",    "Um fazendeiro tem 17 ovelhas. Todas menos 9 fugiram. Quantas sobraram? Responda apenas com o numero.", check_sheep),
    ("fronteiras", "Quantos paises fazem fronteira com o Brasil? Responda apenas com o numero.", check_borders),
]


def run(model):
    turns, total, disq = [], 0, None
    for name, prompt, checker in TASKS:
        rec = ocbench.one_request(model, prompt, timeout=TMO)
        rec["task"] = name
        if not rec.get("ok"):
            rec["score"] = 0
            turns.append(rec)
            disq = "timeout" if "timeout" in str(rec.get("error", "")) else "erro"
            break  # fail-fast: passou do teto, nao presta
        try:
            rec["score"] = checker(rec.get("text", ""))
        except Exception:
            rec["score"] = 0
        total += rec["score"]
        turns.append(rec)
    walls = [t["wall"] for t in turns if t.get("ok")]
    return {"model": model, "mode": "quality", "disqualified": disq, "score": total,
            "max": len(TASKS), "turns": turns,
            "avg_wall": round(sum(walls) / len(walls), 2) if walls else None,
            "worst_wall": max(walls) if walls else None}


if __name__ == "__main__":
    models = sys.argv[1:] or ocbench.default_models()
    if not models:
        sys.exit("nenhum modelo informado e references/models-nvidia.txt nao encontrado")
    ocbench.run_suite(models, run, OUT)