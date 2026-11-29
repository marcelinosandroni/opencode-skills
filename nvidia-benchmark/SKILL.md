---
name: NVIDIA Benchmark
description: "Benchmark de modelos de chat via API local do server OpenCode (provider NVIDIA ou qualquer outro): saúde, velocidade (TTFT, tokens/s), qualidade verificável e qualidade em CÓDIGO com execução real, com teto duro por request e orquestração paralela por subagentes. Use quando o usuário pedir para testar/comparar modelos, medir performance, descobrir quais modelos prestam, reprovar modelos lentos, ou manter ranking atualizado do provider."
---

# NVIDIA Benchmark

Benchmark dos modelos chat do provider NVIDIA (ou qualquer provider) pela API
do server OpenCode local. **4 modos**, medição objetiva, veredito honesto.

## Quando usar

- "testa os modelos", "benchmark", "comparar performance", "quais modelos prestam"
- medir tokens/s, TTFT, latência
- ranking de modelos para código (uso principal do usuário deste skill)
- detectar modelos sumidos/degradados num provider que rotaciona (NIM é ambiente de dev)

## Estrutura

```text
skills/nvidia-benchmark/
├── SKILL.md                      # este arquivo
├── scripts/
│   ├── ocbench.py                # biblioteca: descobre server+modelos, 1 request limpo
│   ├── health.py                 # SAUDE: quem responde, TTFT, tok/s (varredura rápida)
│   ├── speed.py                  # VELOCIDADE: 20 primeiros primos, TTFT/tok/s
│   ├── quality.py                # QUALIDADE GERAL: 5 tarefas verificáveis
│   ├── code.py                   # QUALIDADE EM CODIGO: 5 tarefas com EXECUÇÃO real
│   ├── concurrency.py            # CONCORRENCIA: quantos agentes simultaneos aguenta
│   ├── analyze.py                # tabelas finais (merge por mérito, histórico)
│   └── subagent-prompt.txt       # template de prompt para orquestrar com subagentes
└── references/
    ├── models-nvidia.txt         # snapshot da lista (fallback; a descoberta é dinâmica)
    └── api-notes.md              # fluxo da API, métricas, armadilhas, baseline
```

## Workflow

1. **Saúde primeiro** (`health.py`): o provider rotaciona modelos — a lista vem
   de `GET /api/model` (descobre sozinho), não do arquivo estático. Um prompt
   trivial por modelo mostra quem está de pé e o TTFT de cada um. Rápido.
2. **Velocidade** (`speed.py`): prompt determinístico (20 primos). Ranking de
   tok/s e wall. Modelos com TTFT absurdo aparecem aqui.
3. **Qualidade em código** (`code.py`) — uso principal: 5 tarefas (implementar
   round-robin, corrigir bug, segundo-maior com edge cases, contrato JSON,
   script FizzBuzz) **verificadas por execução real** (subprocess com timeout).
   A nota só sai 1 quando o código passa em todos os testes; o modo de falha
   fica registrado (sem bloco / erro de sintaxe / exceção / teste falhou /
   stdout divergente / json inválido).
4. **Qualidade geral** (`quality.py`): 5 tarefas de conhecimento/instrução
   (capital da Austrália, matemática multi-etapa, formato estrito, ovelhas,
   fronteiras). Para detectar alucinação e aderência a instrução.
5. **Concorrência** (`concurrency.py`): níveis crescentes de requests paralelos
   (1→16) contra um modelo; mede sucesso, TTFT, tok/s agregado e falhas por
   nível. Responde "quantos subagentes simultâneos dá pra usar" — o teto
   prático é o maior nível com 100% de sucesso e sem degradação de TTFT.

```bash
python3 scripts/health.py                                   # todos, teto 30s
python3 scripts/code.py                                     # todos, teto 60s
BENCH_TMO=60 BENCH_OUT=/tmp/opencode/runs/code-A.jsonl python3 scripts/code.py nvidia/vendor/model ...
python3 scripts/analyze.py                                  # tabelas de todos os JSONL
```

5. **Veredito**: reprovados por tempo (qualquer request acima do teto) e
   modelos com `pior wall` entre 0.7× teto e o teto passam por **re-teste
   sequencial isolado** antes do veredito final — paralelismo infla TTFT
   (contenção do provider), e reprovar modelo por contention é injusto.

## Orquestração com subagentes (paralelo)

Protocolo para varrer muitos modelos sem inflar o contexto da sessão principal:

1. `health.py` em um subagente (ou direto) para saber quem responde.
2. `concurrency.py` no modelo-alvo para dimensionar o fan-out: o teto prático
   mede quantos requests simultâneos o provider aguenta naquele modelo.
3. **Fan-out**: um subagente `general` por shard de 3-4 modelos, respeitando o
   teto de concorrência medido (por padrão: máx. 3 shards paralelos — mais que
   isso distorce as medições por contenção). Template pronto em
   `scripts/subagent-prompt.txt` — cada subagente roda seu shard em sequência,
   grava `<modo>-<shard>.jsonl` e devolve tabela + anomalias.
   Para **uso produtivo** (não medição): `concurrency.py` dá dois tetos —
   **safe** (100% de sucesso) e **extreme** (≥90%, requer retry). Referência
   medida para `step-5-preview`: safe 8, extreme 16. Os tetos variam com a
   carga do provider; re-meça com `concurrency.py` antes de escalar.
3. **Merge**: `analyze.py` lê todos os JSONL (inclusive `runs/`); o merge é por
   mérito (não-reprovado > mais turnos > maior nota), então a ordem dos
   arquivos não importa.
4. **Veredito**: re-teste sequencial dos suspeitos (passo 5 do workflow).

Subagentes organizam o trabalho; **não** eliminam a contenção do provider.
Para número oficial, o re-teste sequencial é a régua.

## Regras do jogo (combinar com o usuário antes de mudar)

- **Teto por request**: health/speed 30-150s, code 60s, quality 30s. Estourou =
  reprova (fail-fast). O usuário manda no teto (`BENCH_TMO`).
- **Sessão nova por request, sempre**: o provider entra em loop de geração após
  a 1ª resposta (mensagens novas a cada ~200ms repetindo a resposta) —
  multi-turno na mesma sessão corrompe a medição. `ocbench.one_request` já
  faz a limpeza; não invente sessão compartilhada.
- **Código é executado de verdade**: `code.py` roda o código do modelo em
  subprocess isolado (timeout de 15s por tarefa, diretório temporário).
  Confie no veredito: 0 por sintaxe ≠ 0 por lógica errada.
- **Qualidade é verificável**: cada tarefa tem resposta objetiva. Nada de tier
  medido por "parecia bom" — tiers em `analyze.py` são estimativa declarada.
- **Ressalvas na entrega**: congestão do provider na janela de teste; tok/s
  medido após o 1º token (imune a retries); modelos de nicho (content-safety,
  paligemma, safety-guard) reprovar em prompt de texto/código é esperado —
  não é defeito, é fora de domínio.

## Histórico e tendência

- Cada roda grava JSONL (append em `BENCH_DIR/<modo>.jsonl`, ou arquivo datado
  em `BENCH_DIR/runs/`). `analyze.py` sem argumentos lê tudo e faz o merge.
- Para "quem está melhor ultimamente": compare rodadas diferentes — o merge por mérito
  já favorece o registro mais completo; para ver regressão, rode `analyze.py`
  com arquivos de datas diferentes separadamente e compare as tabelas.
- Baseline da rodada de referencia: `references/api-notes.md`.