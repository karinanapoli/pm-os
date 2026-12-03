"""Servidor MCP instalável do PM Studio para agentes locais (Cursor).

Idioma padrão das tools e respostas orientadas ao agente: português (pt-BR).
"""

from mcp.server.fastmcp import FastMCP

from pm_os.web.cursor_mcp_service import CursorMCPService


mcp = FastMCP("PM Studio")
service = CursorMCPService()


@mcp.tool()
def list_initiatives() -> list[str]:
    """Lista iniciativas compartilhadas com agentes externos (Cursor)."""
    return [item["id"] for item in service.list_initiatives()]


@mcp.tool()
def create_initiative(
    name: str,
    initiative_id: str = "",
    context: str = "",
    status: str = "discovery",
    share: bool = True,
) -> dict:
    """Cria uma iniciativa local e a compartilha com o Cursor por padrão.

    Sempre responda à pessoa usuária em português (pt-BR).
    """
    return service.create_initiative(
        name,
        initiative_id=initiative_id,
        context=context,
        status=status,
        share=share,
    )


@mcp.tool()
def share_initiative(initiative_name: str) -> dict:
    """Conecta e compartilha uma iniciativa existente para uso no Cursor MCP."""
    return service.share_initiative(initiative_name)


@mcp.tool()
def upsert_context_doc(initiative_name: str, filename: str, content: str) -> dict:
    """Cria ou atualiza um documento .md/.txt de contexto em iniciativa compartilhada."""
    return service.upsert_context_doc(initiative_name, filename, content)


@mcp.tool()
def get_initiative_context(initiative_name: str) -> str:
    """Retorna o contexto consolidado de uma iniciativa compartilhada."""
    return service.get_initiative_context(initiative_name)["context"]


@mcp.tool()
def get_initiative_specification(initiative_name: str) -> dict:
    """Retorna a especificação estruturada e versionada de uma iniciativa compartilhada."""
    return service.get_specification(initiative_name)


@mcp.tool()
def get_initiative_prd(initiative_name: str) -> str:
    """Retorna o PRD mais recente de uma iniciativa compartilhada."""
    return service.get_prd(initiative_name)


@mcp.tool()
def get_initiative_backlog(initiative_name: str) -> str:
    """Retorna o backlog (markdown) mais recente de uma iniciativa compartilhada."""
    return service.get_initiative_backlog(initiative_name)


@mcp.tool()
def get_prd_validation(initiative_name: str) -> dict:
    """Retorna o relatório atual de validação de PRD de uma iniciativa compartilhada."""
    return service.get_prd_validation(initiative_name)


@mcp.tool()
def submit_prd_validation(initiative_name: str, report_markdown: str) -> dict:
    """Persiste um relatório de validação de PRD escrito pelo agente (formato pt-BR).

    O relatório deve usar '**Nota Geral:** X.X/10'. Resuma o resultado em português.
    """
    return service.submit_prd_validation(initiative_name, report_markdown)


@mcp.tool()
def get_studio_urls(initiative_name: str) -> dict:
    """Retorna links da UI local do PM Studio para uma iniciativa compartilhada."""
    return service.get_studio_urls(initiative_name)


@mcp.tool()
def add_technical_discovery(
    initiative_name: str,
    summary: str,
    reason: str,
    specification_version: int,
    references: list[str] | None = None,
) -> dict:
    """Envia descoberta técnica baseada em código para revisão humana no PM Studio."""
    return service.add_technical_discovery(
        initiative_name,
        summary=summary,
        reason=reason,
        specification_version=specification_version,
        references=references,
    )


@mcp.tool()
def propose_changes(
    initiative_name: str,
    proposals: list[dict],
    specification_version: int,
) -> dict:
    """Envia mudanças estruturadas de produto sem aplicá-las automaticamente."""
    return service.propose_changes(
        initiative_name,
        proposals=proposals,
        specification_version=specification_version,
    )


@mcp.tool()
def get_proposal_status(initiative_name: str, proposal_ids: list[str]) -> list[dict]:
    """Retorna o status de revisão humana das propostas enviadas pelo agente."""
    return service.get_proposal_status(initiative_name, proposal_ids)


@mcp.tool()
def register_automation(
    initiative_name: str, name: str, tool: str, description: str = ""
) -> dict:
    """Registra uma automação externa para aparecer na aba Dados da iniciativa."""
    return service.register_automation(
        initiative_name, name=name, tool=tool, description=description
    )


@mcp.tool()
def propose_backlog_refinements(initiative_name: str, refinements: list[dict]) -> dict:
    """Sugere refinamentos de backlog para revisão humana sem alterar PRD nem backlog."""
    return service.propose_backlog_refinements(
        initiative_name, refinements=refinements
    )


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
