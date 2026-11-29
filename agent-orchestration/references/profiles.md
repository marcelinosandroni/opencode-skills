# Perfis dos modelos — provider NVIDIA (NIM)

Atualizado em 29/11/2026 com dados MEDIDOS (skill `nvidia-benchmark`).
Tiers = estimativa por família/arquitetura (não medida). Concorrência: apenas
`step-5-preview` tem medição própria; os demais usam default conservador até
rodar `concurrency.py`.

| Modelo | Tier | Qualidade geral (medido) | Código (medido) | TTFT ref | tok/s ref (total) | Conc. safe/extreme (medido) | Papel recomendado |
|---|---|---|---|---|---|---|---|
| stepfun-ai/step-5-preview | S | 5/5 (1.71s avg) | **4/5 (8.1s)** | 0.22-0.57s | 57-87 | **12+ / 12+** ( Prompt curto); 8 / 16 (prompt longo) | **Orquestrador dev-geral**; melhor custo-benefício do roster |
| nvidia/nemotron-3.5-lightning-30b-a3b | B | 4/5 (falha: idioma) | **4/5 (2.68s)** | 0.18-0.24s | 175-193 | **12+ / 12+** | **Worker rápido de código**; volume; 619-700 tok/s agregado a 12 |
| nvidia/nemotron-3.5-super-vl-120b-a12b | A | 5/5 (1.95s avg) | **4/5 (2.03s)** | 0.37-1.41s | 159-203 | **12+ / 12+** | Worker geral + **visão** (VL multimodal) |
| nvidia/nemotron-3-ultra-550b-a55b | S | 5/5 (2.19s avg) | **1/5 (timeout até solo!)** | 1.12-1.69s | 103-125 | **12+ / 12+** | Raciocínio pesado, verificação, decisões |
| poolside/laguna-xs-2.1 | A | 2/5 (erra raciocínio) | **4/5 (1.95s)** | 0.22-0.29s | 90-155 | **12+ / 12+** | Boilerplate, latência mínima; **NÃO** raciocínio |
| mistralai/mistral-large-4-1t-a52b | S | 5/5 (2.64s avg) | **4/5 (11.35s)** | 0.67-19s (cold start) | 7-64 | **12+ / 12+** (cold start no 1º nível) | Raciocínio; geração lenta (2.8 tok/s em tarefa longa) |
| minimaxai/minimax-m3.1-flash | B | 3/5 (avg 10.9s) | **4/5 (5.41s solo)** | 1.8-15.4s | 152 (só) | **8 / 8** — degrada a 12 (8/12, timeouts; 65s de wall a 8) | Geração longa verbosa; **concorrência baixa** |
| z-ai/glm-5.3-flash | B | reprovado (TTFT 140s) | 0/5 | 140s | 31-90 | — | Só batch sem ninguém esperando |
| moonshotai/kimi-k3.1-pro | S | reprovado (TTFT 64s) | 3/5 (mas desqualificado: timeout, avg 65s) | 64s | 7-16 | — | Só batch sem ninguém esperando |
| nvidia/nemotron-3-nano-omni-30b-a3b-reasoning | C | 3/5 (avg 6.7s) | 2/5 | 0.15s | 100-140 | não medido (default 4/8) | Worker leve; raciocínio raso |
| nvidia/nemotron-3.5-content-safety | C | reprovado (nicho) | 0/5 | — | — | — | Moderação de conteúdo (fora de domínio texto) |
| google/google-paligemma | C | reprovado (nicho) | 0/5 | — | — | — | Visão/legenda (fora de domínio texto) |
| nvidia/llama-3.1-nemotron-safety-guard-8b-v3 | C | não testado | 0/5 | — | — | — | Safety guard; testar antes de usar |

**Nota sobre os números:** "12+" = passou no maior nível testado (12); o teto real pode ser maior. Concorrência depende do **tamanho da tarefa**: prompt curto aguenta mais que prompt longo (step-5: 12+ curto vs 8 longo). Re-meça com `concurrency.py` antes de escalar além do medido.

**Limite por modelo (medido 29/11/2026):** o provider NIM aplica o teto **por modelo**, não global — 36 requests simultâneos em 3 modelos passaram 36/36. Por isso a frota pode somar os tetos: 12 step-5 (difícil) + 12 lightning (médio) + 12 laguna (fácil) = 36 workers saudáveis ao mesmo tempo.


## Leitura rápida por função

- **Código (MEDIDO, execução real):** lightning 4/5 (2.7s) > super-vl 4/5 (2.0s) > laguna 4/5 (1.9s) > step-5 4/5 (8.1s) ≈ minimax 4/5 (5.4s solo) > mistral 4/5 (11.4s). **ultra-550b: 1/5 — NÃO serve para código** apesar do 5/5 geral.
- **Raciocínio:** ultra-550b ≈ step-5 > mistral-1t > nano-omni (só raciocínio geral — ultra não codifica bem!).
- **Latência brutal:** laguna (0.5s), lightning (0.18s TTFT).
- **Batch paciente:** kimi, glm (TTFT 64-140s).
- **Nicho:** content-safety, paligemma, safety-guard.
- **Evitar interativo:** kimi, glm, minimax-sob-carga.

## Como manter esta tabela viva

1. `health.py` (diário) — provider rotaciona; modelo pode aparecer/sumir.
2. `code.py` + `quality.py` (semanal) — notas desta tabela.
3. `concurrency.py <modelo>` — antes de escalar a concorrência de um modelo.
4. Atualizar os números medidos aqui; manter a distinção medido vs default.