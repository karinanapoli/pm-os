# Prompt de teste — Visão liderança multi-times (Cursor-first, pt-BR, sem UI)

Cole no **Agent** (MCP `pm-studio` reiniciado). Responda **sempre em português**.

---

Use o hub **pm-studio**. Fluxo Cursor-first, **sem abrir UI**. Idioma: **pt-BR**.

1. `create_initiative`:
   - name: `Visão geral de lideranças multi-times na Central SafeGB`
   - initiative_id: `INT-CENTRAL-LIDERANCA-MULTITIME`
   - context: resumo de @docs/demos/cursor-first/transcricao-fake.md

2. `upsert_context_doc` na iniciativa:
   - `discovery-interview.md` ← @docs/demos/cursor-first/transcricao-fake.md
   - `fonte-drive.md` ← @docs/demos/cursor-first/fake-gb-drive.md
   - `fonte-slack.md` ← @docs/demos/cursor-first/fake-gb-slack.md
   - `fonte-bigquery.md` ← @docs/demos/cursor-first/fake-gb-bigquery.md
   - `fonte-clarity.md` ← @docs/demos/cursor-first/fake-gb-clarity.md

3. Grave um rascunho de PRD em português em `artifacts/prd.md`.

4. Rode **pm-studio-validate-prd** (só MCP), relatório com `**Nota Geral:** X.X/10`.

5. Resuma em português: id, nota, 5 ações, `list_initiatives`.
