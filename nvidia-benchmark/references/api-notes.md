# Notas da API do server OpenCode (benchmark)

## Descoberta do server
- Senha: `~/.config/opencode/service.json`, campo `password`.
- Porta: processo `opencode` escutando em `127.0.0.1` — `ss -ltnp | grep opencode`.
  A porta pode mudar entre restarts do server; nunca fixe no código.
- Auth: HTTP Basic `opencode:<senha>`. Bearer NÃO funciona.

## Descoberta dos modelos
- `GET /api/model` devolve TODOS os modelos; filtrar `providerID == "nvidia"`
  e `type == "chat"`. A lista **rotaciona** (era 12 modelos, em 29/11 já eram 13
  — apareceu `nvidia/llama-3.1-nemotron-safety-guard-8b-v3`). Sempre descobrir
  por API; o arquivo `references/models-nvidia.txt` é só fallback.

## Fluxo de um request
1. `POST /api/session` `{"title": "bench"}` → `data[0].id` (sessionID).
2. `POST /api/session/{id}/model` body `{"model": {"id": "<id com barras internas>", "providerID": "nvidia"}}` → 204 sem corpo.
   - O `id` mantém as barras internas: para `nvidia/stepfun-ai/step-5-preview`, usar `id="stepfun-ai/step-5-preview"`, `providerID="nvidia"`.
   - **Não** aceita string `"provider/id"` (dá 400).
3. `POST /api/session/{id}/prompt` body `{"text": "..."}` — só `text` (sem override de modelo). É assíncrono.
4. Poll `GET /api/session/{id}/message` até uma mensagem `type=assistant` com `time.completed`.
5. Texto: `GET /api/session/{id}/message/{messageID}` → `data.content[]` onde `part.type=="text"` (campo é **`content`**, não `parts`).
6. `POST /api/session/{id}/interrupt` + `DELETE /api/session/{id}` (limpeza).

## Métricas (do `info` da mensagem do assistente)
- `tokens.output` / `tokens.reasoning` / `tokens.input` / `tokens.cache.read`.
- `time.created` → `time.firstToken` = **TTFT**; `firstToken → completed` = tempo de geração.
- tok/s: `output/gen` (visível) e `(output+reasoning)/gen` (total).
- `finish` ("stop" = normal).

## Armadilhas conhecidas (provider NVIDIA)
1. **Loop de geração:** após a 1ª resposta completar, o servidor fica gerando mensagens novas a cada ~200ms repetindo a última resposta (sessões "zumbis" queimando cota). Mitulação: **sessão nova por request e delete imediato** após ler a resposta. Multi-turno na mesma sessão NÃO é confiável para benchmark.
2. **Logo no início o texto pode vir vazio** (erro do provider): só aceitar mensagem com texto não-vazio.
3. **POST /prompt pode falhar com erro transiente** (provider congesto): não reenviar (duplicaria a geração) — apenas continue polleando; se nada vier até o teto, marca timeout.
4. **Congestão infla TTFT** (ex.: minimax 1.8s → 15.4s entre rodadas). tok/s é imune (medido após o 1º token). TTFT de modelos lentos (kimi ~64s, glm ~140s) reproduz em rodadas distintas — é do modelo, não da rede.
5. **Dois workers em paralelo** causam falsas reprovações por tempo. Model reprovado por pouco (ou qualquer reprovação suspeita) → re-testar isolado antes do veredito final.

## Resultado de referência (rodada de 29/11/2026, teto 30s)
- 5/5: step-5-preview (1.71s avg), nemotron-3.5-super-vl-120b (1.95s), nemotron-3-ultra-550b (2.19s), mistral-large-4-1t (2.64s).
- 4/5: nemotron-3.5-lightning-30b (1.46s; falhou só instrução de idioma).
- 3/5: nemotron-3-nano-omni-30b-reasoning (6.72s, pior 18.58s), minimax-m3.1-flash (10.9s, pior 26.61s — aprovado no limite).
- 2/5: laguna-xs-2.1 (0.5s — rápido, erra raciocínio: math 286, ovelhas 8).
- Reprovaram (>30s): kimi-k3.1-pro, glm-5.3-flash, nemotron-3.5-content-safety, google-paligemma.
- Todos os modelos que responderam acertaram 20/20 na lista de primos (tarefa fácil satura; use quality.py/code.py para diferenciar).

## Modo CODIGO (verificado por execucao) — referencia
Tarefas: intercalar (round-robin), corrigir media, segundo_maior (edge cases),
contrato JSON, script FizzBuzz. Score 1 só se o codigo executar e passar.
- laguna-xs-2.1: 4/5 (avg 3.34s) — falhou so o contrato JSON.
- nemotron-3.5-lightning-30b: 4/5 (avg 3.0s) — falhou so o contrato JSON.
- Modos de falha possiveis: sem-bloco-codigo, erro-sintaxe, excecao,
  teste-falhou, stdout-divergente, json-invalido, json-divergente.
- Nota: o modo código mede o que importa para quem USA o modelo para programar
  — e a execucao real elimina discussão sobre "parecia certo".

## Concorrência — referencia (step-5-preview, 29/11/2026 10:05 UTC)
Prompt: 3 parágrafos técnicos (~880 tokens de saída). Teto 60s por request.

| nível | ok/n  | TTFT méd (max) | wall méd (max) | tok/s agregado |
|-------|-------|----------------|----------------|----------------|
| 1     | 2/2   | 0.43s (0.63)   | 17.6s (21.8)   | 50             |
| 2     | 4/4   | 0.27s (0.34)   | 17.7s (23.8)   | 88             |
| 4     | 8/8   | 0.22s (0.24)   | 17.3s (35.1)   | 132            |
| 8     | 16/16 | 0.48s (0.76)   | 21.2s (54.9)   | 181            |
| 12    | 23/24 | 0.27s (0.39)   | 19.3s (27.5)   | 276            |
| 16    | 31/32 | 0.26s (0.37)   | 20.6s (39.9)   | 319            |

- **Teto prático: 8 agentes simultâneos** (100% de sucesso; acima disso ~4% de
  timeouts>60s esporádicos). TTFT NÃO degrada com concorrência — a limitação
  é estabilidade (falhas esporádicas do provider), não fila na entrada.
- Throughput agregado escala bem (6.4× a 16× concorrência).
- Re-medir antes de confiar: provider gratuito/compartilhado, o teto varia com
  a carga do dia.

## Varredura de concorrência multi-modelo (29/11/2026 ~10:30 UTC, prompt curto)
Níveis 4/8/12, 1 amostra, teto 90s. Task curta (20 primos).

| modelo | nível 4 | nível 8 | nível 12 | safe | extreme |
|---|---|---|---|---|---|
| step-5-preview | 4/4 | 8/8 | 12/12 | 12+ | 12+ |
| nemotron-3.5-lightning-30b | 4/4 | 8/8 | 12/12 | 12+ | 12+ |
| nemotron-3.5-super-vl-120b | 4/4 | 8/8 | 12/12 | 12+ | 12+ |
| nemotron-3-ultra-550b | 4/4 | 8/8 | 12/12 | 12+ | 12+ |
| laguna-xs-2.1 | 4/4 | 8/8 | 12/12 | 12+ | 12+ |
| mistral-large-4-1t | 4/4 (cold start, max 62s) | 8/8 | 12/12 | 12+ | 12+ |
| minimax-m3.1-flash | 4/4 | 8/8 (max 65s!) | **8/12** | 8 | 8 |

- Com tarefa curta, o provider aguenta 12+ simultâneos na maioria dos modelos
  com TTFT plano. Tarefa longa reduz o teto (step-5: 8).
- **minimax é o ponto fraco de concorrência**: 4 timeouts a 12 requests e
  agregação colapsando (7.4 tok/s a 8). Não usar minimax em fan-out grande.
- TTFT não degrada com concorrência em nenhum modelo — a falha é estabilidade
  (timeouts esporádicos), não fila.

## Limite é POR MODELO ou GLOBAL? (29/11/2026 ~11:00 UTC, prompt curto)
Teste misto: vários modelos simultâneos, 12 agentes cada.

| teste | composição | resultado |TTFT (média/máx) | wall médio | agregado |
|---|---|---|---|---|---|
| 2 modelos | step-5 (12) + laguna (12) = 24 em voo | **24/24 ok** | step 0.55/0.75s, laguna 0.61/0.88s | step 4.9s, laguna 2.4s | 160 tok/s |
| 3 modelos | step-5 (12) + lightning (12) + laguna (12) = 36 em voo | **36/36 ok** | step 0.85/1.18s, lightning 0.49/0.77s, laguna 0.55/1.08s | step 8.6s, lightning 4.1s, laguna 3.3s | 480 tok/s |

**Conclusão: o teto é por modelo, não global.** 36 requests em 3 modelos
passaram 100% com TTFT sub-segundo; já o minimax sozinho falhava a 12 (limite
deQUEUE do próprio modelo). Cross-contenção existe mas é pequena (wall do
step-5 subiu de 3.9s solo para 8.6s a 36 misto — sem falhas).
Uso: `concurrency.py "nvidia/modelo-a:12" "nvidia/modelo-b:12"` (modo misto).
Implicância para orquestração: separar agentes por modelo multiplica a
capacidade da frota — a skill `agent-orchestration` usa isso no orçamento.
Ressalva: provider gratuito/compartilhado; re-medir em outro horário antes de
tratar como lei.