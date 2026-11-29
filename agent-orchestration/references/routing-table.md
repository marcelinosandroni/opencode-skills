# Tabela de roteamento — classe de tarefa → modelo/papel

Roteamento em dois estágios: (1) capability gates, (2) rank por qualidade
medida + TTFT + concorrência. Regra base é **estática/rule-based** — o
classificador semântico só entra quando o volume justificar.

| Classe de tarefa | Exemplos | Primário | Fallback / escalação | Regra de ouro |
|---|---|---|---|---|
| Código novo (função/módulo) | implementar, testes, script| lightning-30b | super-vl → step-5/mistral na escalada (**ultra-550b é 1/5 em código — não escalar pra ele**) | cascata: rápido primeiro, escalar por validação |
| Bugfix / depuração |corrigir, investigar erro| step-5 ou ultra-550b | — | raciocínio depende de contexto; **um** loop, sem fan-out |
| Revisão/auditoria paralela |módulos independentes| fan-out: lightning + laguna em shards disjuntos | verificação consolidada por step-5 | partição por arquivo; um sintetizador |
| Pesquisa/leitura (read-heavy) |varrer repo, docs, logs| explore (subagente) + laguna para resumes| — | isola o contexto pesado do orquestrador |
| Varredura de benchmark |testar modelos| 3 shards paralelos no máximo| re-teste sequencial p/ veredito | medição ≠ produção: contenção distorce |
| Health/trivial |"ainda de pé?", classificar| laguna / lightning | qualquer modelo vivo | TTFT < 1s; não gaste forte nesta classe |
| Geração longa verbosa |docs, explicações longas| minimax-flash | step-5 (se TTFT do minimax estourar)| minimax: 152 tok/s mas TTFT 15s sob carga |
| Raciocínio multi-etapa (sem código) |análise, trade-offs| ultra-550b ≈ step-5 | mistral-1t | qualidade primeiro; latência secundária |
| Batch sem pressa |jobs noturnos, sweep total| kimi, glm | — | TTFT 64-140s; aceitável só sem ninguém esperando |
| Moderação de conteúdo |classificar segurança| content-safety, safety-guard | — | nicho; fora do domínio texto/código |
| Visão / multimodal |imagem + texto| super-vl (VL) | — | capability gate: imagem NUNCA em modelo text-only |

## Cascata vs fallback (não confundir)

- **Cascata** (qualidade): modelo rápido tenta → verificador determinístico
  (execução do código, schema JSON, regra de negócio) → reprovou, escalar para
  o forte. Taxa de escalação é métrica de custo, não é setting escondido.
- **Fallback** (disponibilidade): timeout/rate-limit/indisponível → troca de
  modelo. Fallback não conserta qualidade — depois de cada branch, **valide a
  resposta de novo**.

## Orçamento por rodada (exemplo)

Frota alvo: 2 shards de código em lightning (safe 4 cada) + 1 verificador em
step-5 (safe 8) → total simultâneo ≤ 12 requests, dentro do teto somado.
Extreme (lightning 8 + step-5 16) só com retry e tolerância a ~10% de falha.