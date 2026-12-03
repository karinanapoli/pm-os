import importlib


def test_server_registers_cursor_tools(monkeypatch, tmp_path):
    monkeypatch.setenv("PM_OS_WORKSPACE_DIR", str(tmp_path))
    import pm_os.mcp_server as server_module
    module = importlib.reload(server_module)

    names = {tool.name for tool in module.mcp._tool_manager.list_tools()}

    assert names == {
        "list_initiatives",
        "create_initiative",
        "share_initiative",
        "upsert_context_doc",
        "get_initiative_context",
        "get_initiative_specification",
        "get_initiative_prd",
        "get_initiative_backlog",
        "get_prd_validation",
        "submit_prd_validation",
        "get_studio_urls",
        "add_technical_discovery",
        "propose_changes",
        "get_proposal_status",
        "register_automation",
        "propose_backlog_refinements",
    }


def test_server_tool_descriptions_are_portuguese(monkeypatch, tmp_path):
    monkeypatch.setenv("PM_OS_WORKSPACE_DIR", str(tmp_path))
    import pm_os.mcp_server as server_module
    module = importlib.reload(server_module)

    tools = {tool.name: tool for tool in module.mcp._tool_manager.list_tools()}
    assert "Lista iniciativas" in (tools["list_initiatives"].description or "")
    assert "português" in (tools["create_initiative"].description or "").lower()
    assert "Nota Geral" in (tools["submit_prd_validation"].description or "")


def test_server_delegates_proposals_without_applying_them(monkeypatch, tmp_path):
    monkeypatch.setenv("PM_OS_WORKSPACE_DIR", str(tmp_path))
    import pm_os.mcp_server as server_module
    module = importlib.reload(server_module)

    class FakeService:
        def propose_changes(self, initiative_name, *, proposals, specification_version):
            return {
                "initiative": initiative_name,
                "count": len(proposals),
                "version": specification_version,
                "status": "pending_review",
            }

    module.service = FakeService()
    result = module.propose_changes(
        "INT-001",
        [{"field": "requirements"}],
        4,
    )

    assert result == {
        "initiative": "INT-001",
        "count": 1,
        "version": 4,
        "status": "pending_review",
    }
