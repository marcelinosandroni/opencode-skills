---
name: Orquestração de Subagentes
description: "Orquestra subagentes por perfil e função: roteamento em dois estágios (capability gates + sinais de qualidade/latência), orçamento de concorrência por modelo (safe/extreme medidos), contratos de tarefa, protocolos de verificação e anti-padrões. Use quando for delegar trabalho a subagentes, paralelizar tarefas, escolher qual modelo faz o quê, ou dimensionar quantos agentes simultâneos usar."
---

# Orquestração de Subagentes

Doutrina para delegar trabalho a subagentes **por perfil e função**, com dados
medidos do provider em uso (skill `nvidia-benchmark`). O objetivo: paralelizar
o que é independente, isolar o que é pesado, e nunca deixar a frota degradar a
medição — nem o contexto do orquestrador.

## Princípios (não negociáveis)

1. **Um só responder.** O orquestrador é o único que fala com o usuário.
   Subagente devolve resultado; nunca responde ao usuário diretamente.
2. **Declare o papel.** Todo prompt de subagente começa com: "Você é um
   subagente. NÃO responda ao usuário. Devolva os achados ao orquestrador."
   Subagente não advinha que é subagente.
3. **Linguagem diretiva.** MUST / NEVER / ONLY nas restrições. Instrução soft
   ("tente evitar") perde prioridade quando conflita.
4. **Partição disjunta.** Cada worker recebe um escopo exclusivo — arquivos,
   modelos, fontes. Sobreposição = trabalho duplicado ou resultado duplicado.
5. **O prompt do worker é um contrato de API.** Worker começa frio, sem contexto
   do orquestrador. Prompt incompleto volta incompleto, errado ou duplicado.
   Entrada, saída, formato, critério de aceite e o que fazer na falha — tudo
   explícito.
6. **Fan-out só para galhos independentes e read-heavy** (pesquisa, auditoria
   paralela, varredura). Passos dependentes (depuração, codificação iterativa)
   ficam em **um** loop: dividir só força cada insight por um canal estreito.
7. **Worker devolve resumo estruturado, nunca output cru.** Definir o schema de
   retorno e verificar; output cru incha o contexto do orquestrador.
8. **Orquestrador ativo, não mergeador.** Planeja antes de delegar, revisa
   resultados parciais, re-encaminha o que falta. Mergers passivos degradam
   quando a pergunta exige raciocínio sobre as partes.
9. **Âncora no spec original.** Passe a tarefa original como input imutável em
   cada rodada — evita context drift (erro inicial elaborado em vez de corrigido).
10. **Timeout por worker e falha parcial degradada.** Worker estourou o budget
    devolve falha estruturada ou resultado parcial — nunca timeout mudo. Um
    resultado ausente degrada a saída; não invalida a rodada.
11. **Ferramenta vs subagente.** Determinístico, stateless, <2-3s = ferramenta
    (script/API). Precisa de raciocínio, isolamento de contexto ou isolamento de
    falha = subagente.
12. **Fan-out compra latência e capacidade de contexto — não eficiência.**
    Multi-agente queima ~10× os tokens de um agente único; a tarefa precisa
    valer o multiplicador.
13. **Orquestrador também tem limite de atenção.** Muitos agentes = mais
    decisões de roteamento e mais resultados parciais; a qualidade do roteamento
    cai antes da janela de contexto encher. Em caso de dúvida: menos agentos,
    melhor especificados.

## O modelo do orquestrador (regra de ouro)

**O orquestrador deve estar entre os mais fortes disponíveis — mas "forte" =
qualidade medida × latência aceitável, não tier por fama.** Justificativa:

- **Erro do orquestrador é amplificado N×.** Ele é a âncora do spec original
  (princípio 9). Se decompor mal ou rotear mal, todos os workers executam o
  plano errado com eficiência — context drift em escala industrial.
- **Roteamento é julgamento, não tabela.** Erro "fácil→forte" gasta recursos;
  erro "difícil→fraco" degrada qualidade em silêncio. Os dois nascem na camada
  de decisão.
- **Síntese e veredito são raciocínio sobre as partes** — detectar contradição
  entre shards e julgar confiança é tarefa de modelo forte (ver
  `templates/verifier-prompt.md`).

**Mas cuidado com o "S tier por fama":** no roster NVIDIA medido, kimi e glm
são tier S e têm TTFT de 64-140s — **péssimos orquestradores** interativos,
porque orquestração é muitos turnos pequenos. Orquestrador aqui =
`step-5-preview` (5/5 medido, TTFT 0.2-0.9s, safe 12+) ou
`nemotron-3-ultra-550b` (5/5, TTFT ~1s) — os dois mais inteligentes *dentro do
aceitável para loop interativo*. Modelos lentos de raciocínio vão para batch,
não para a cadeira de orquestrador.

**Exceção — cascata:** quando a saída do worker é verificável deterministicamente
(código executado, schema JSON, regra fixa), o barato pode tentar primeiro e
escalar ao reprovar. Aí a inteligência do orquestrador se canaliza para a
validação, não para a geração.

## Roteamento em dois estágios

**Estágio 1 — capability gates (determinístico).** Remova do candidato a modelo
que não satisfaz requisitos duros: modalidade (texto/imagem), function calling,
tamanho de contexto, teto de latência da tarefa, schema de saída. Visão nunca
vai para modelo text-only, por mais barato que seja.

**Estágio 2 — rank por sinais soft.** Entre os elegíveis, ordene por: qualidade
**medida** na classe da tarefa (ver `references/profiles.md`), TTFT recente
(`health.py`), e concorrência disponível no modelo (teto safe). Base
estática/rule-based primeiro — semântico/classificador só quando o volume de
tráfego justificar.

**Cascata ≠ fallback.** Cascata: começa barato e escala quando a validação
falha (schema inválido, resposta recusada, verificador reprova). Fallback:
troca de modelo por indisponibilidade/rate-limit/timeout. São falhas diferentes,
devem ser observáveis separadamente. Mantenha validação de resposta depois de
cada branch.

## Orçamento de concorrência

- Cada modelo tem **teto safe** (100% de sucesso) e **teto extreme** (≥90%,
  requer retry) — medidos por `concurrency.py` da skill `nvidia-benchmark`.
- O orçamento da frota = soma dos tetos **safe** dos modelos em uso. Medições
  de 29/11/2026 (prompt curto): step-5, lightning, super-vl, ultra, laguna,
  mistral = **safe 12+**; minimax = **safe 8** (degrada a 12). Prompt longo
  aguenta menos (step-5: 8).
- **O teto do provider é POR MODELO, não global** (medido 29/11): 36 requests
  simultâneos em 3 modelos (step-5 12 + lightning 12 + laguna 12) passaram
  36/36 com TTFT sub-segundo; minimax sozinho falhava a 12. **Separar agentes
  por modelo multiplica a capacidade da frota** — use modelos diferentes para
  papéis diferentes e some os tetos.
- **Extreme só com retry** e tolerância a ~10% de falha por rodada.
- **Produção vs medição:** em produção, estressar até extreme é aceitável. Em
  **medição de benchmark**, contenção distorce TTFT e reprova modelo
  injustamente — aí vale o re-teste sequencial isolado antes do veredito, e o
  fan-out de medição fica em ≤3 shards.

## Protocolo de verificação (sweep → contrato → veredito)

1. **Sweep paralelo** pelos workers, cada um no seu shard (partição disjunta).
2. **Checagem de contrato**: cada retorno bate com o schema combinado?
   Reprovação explícita do que não bate.
3. **Veredito**: o orquestrador sintetiza; suspeitos (bordas, falhas, métricas
   extremas) vão para re-teste sequencial isolado antes de virar conclusão.

## Anti-padrões

- Worker escrevendo em estado compartilhado em paralelo (conflito de edição).
- Dois workers com a mesma fonte de conhecimento (resultado duplicado).
- Frota inflada "por via das dúvidas" (diluição de atenção, custo 10×).
- Subagente respondendo ao usuário (respostas duplicadas/parciais).
- Prompt de worker como eco do pedido cru do usuário (re-escreva em tarefa
  específica de agente).
- Confiar em amostra única de benchmark (variação do provider); comparar
  rodadas.
- Escalar para forte demais por preguiça de medir (custo/latência sem byte de
  qualidade).

## Roster de subagentes deste ambiente

- `explore` — varredura read-only de código/arquivos, localizar padrões.
  Rápido e barato; use para mapear antes de agir.
- `general` — trabalho multietapa completo (rodar scripts, editar, benchmark).
  Use para shards de execução.

Regra de ouro: **explore para ler, general para fazer, orquestrador para
decidir.** Um subagente por shard; no máximo o que o orçamento de concorrência
permite.

## Arquivos

```text
skills/agent-orchestration/
├── SKILL.md
├── references/
│   ├── profiles.md       # perfil por modelo: função, tetos safe/extreme, papéis
│   └── routing-table.md  # classe de tarefa -> modelo/papel + regra de escalação
└── templates/
    ├── worker-prompt.md  # contrato de prompt de worker
    └── verifier-prompt.md# verificador/consolidador de resultados