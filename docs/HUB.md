# Hub PM Studio (Cursor-first, pt-BR)

Este repositório **`pm-os`** é o projeto hub: concentra iniciativas, MCP e demos.

**Idioma padrão:** português (pt-BR) nas skills, nas descrições das tools MCP e nas respostas do agente.

## Onde ficam as iniciativas

```
workspace/initiatives/
  INT-.../
    metadata.yaml
    context/          ← discovery, fontes GB (via upsert)
    artifacts/        ← prd.md, prd-validation.md, backlog.md
```

## Camadas

| Camada | Onde | Função |
|--------|------|--------|
| Projeto Cursor | esta pasta `pm-os` | workspace + código do PM Studio |
| MCP `pm-studio` | `src/pm_os/mcp_server.py` | tools create/share/upsert/validate/propose… |
| Skills | `pm-studio*` no Cursor | playbooks do Agent em pt-BR |
| Fontes GB | MCP Grupo Boticário | Drive, Slack, BigQuery (Agent orquestra) |

## Ordem do dia a dia

1. create-initiative  
2. ingest-context  
3. PRD (`artifacts/prd.md` em português)  
4. validate-prd  
5. propose-changes / tech-discovery  
6. refine-backlog  

## Demo

`docs/demos/cursor-first/` — Visão lideranças multi-times na Central SafeGB.
