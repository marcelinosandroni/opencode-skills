# opencode-skills

Skills do OpenCode usadas neste ambiente. Cada diretório é uma skill completa
(`SKILL.md` + scripts/references/templates).

## Skills

### nvidia-benchmark
Benchmark dos modelos chat do provider NVIDIA (NIM) pela API local do server
OpenCode. Quatro modos + descoberta dinâmica de modelos:

- `health.py` — quem responde, TTFT, tok/s (varredura rápida)
- `speed.py` — prompt determinístico (20 primos): TTFT, tok/s, wall
- `quality.py` — 5 tarefas verificáveis de conhecimento/instrução
- `code.py` — 5 tarefas de código com **verificação por execução real**
- `concurrency.py` — teto de agentes simultâneos por modelo (safe/extreme) e
  modo misto multi-modelo (prova que o limite do provider é por modelo)
- `analyze.py` — tabelas finais com merge por mérito

### agent-orchestration
Doutrina para orquestrar subagentes por perfil e função: 13 princípios,
roteamento em dois estágios, orçamento de concorrência com tetos medidos,
contratos de tarefa (templates de worker e verificador), protocolo
sweep→contrato→veredito e anti-padrões. Inclui `references/profiles.md` com o
perfil medido de cada modelo do provider e `references/routing-table.md` com
12 classes de tarefa roteadas.

## Uso

```bash
git clone https://github.com/marcelinosandroni/opencode-skills.git
cp -r opencode-skills/* ~/.config/opencode/skills/
```

ou aponte no `opencode.json`:

```jsonc
{ "skills": ["./opencode-skills"] }
```

Os dados de referência (notas de API, baselines medidos) ficam em
`references/` de cada skill e são atualizados pelas rodadas de benchmark.

### sdd-ai-stack
Base de todo projeto novo do usuário: o kit `create-sdd-ai-stack`
(`github.com/marcelinosandroni/sdd-ai-stack`) — regras SDD para agentes +
templates Next 16 / Vite + design system Matrix (carbon/phosphor), tudo em
inglês por lei do próprio kit.

- `SKILL.md` — fluxo de criação, gates, regras always-on, pitfalls
- `references/kit-repo.md` — mapa do repo do kit, gates, estado verificado
- `references/matrix-design.md` — como deixar o projeto com a cara do portfólio
