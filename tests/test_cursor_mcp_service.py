from pathlib import Path

import pytest

from pm_os.web.ai_contribution_service import AIContributionService
from pm_os.web.cursor_mcp_service import CursorMCPService
from pm_os.web.product_specification_service import ProductSpecificationService, SPECIFICATION_FIELDS
from pm_os.web.config_manager import ConfigManager


def _initiative(workspace: Path, name: str = "INT-001") -> Path:
    path = workspace / "initiatives" / name
    (path / "context").mkdir(parents=True)
    (path / "context" / "brief.md").write_text("Users abandon onboarding.", encoding="utf-8")
    (path / "metadata.yaml").write_text("name: Onboarding\n", encoding="utf-8")
    sections = {field: "" for field in SPECIFICATION_FIELDS}
    sections.update({
        "problem": "Users abandon onboarding.",
        "requirements": "Show progress.",
    })
    ProductSpecificationService().save(path, sections, actor="pm@example.com")
    return path


def _share(path: Path) -> None:
    service = AIContributionService()
    service.connect(path, actor="pm@example.com")
    service.share(path, specification_version=1)


def test_discovers_workspace_from_private_pm_studio_config(tmp_path, monkeypatch):
    workspace = tmp_path / "private-workspace"
    monkeypatch.setenv("PM_OS_CONFIG_DIR", str(tmp_path / ".pm_os"))
    monkeypatch.delenv("PM_OS_WORKSPACE_DIR", raising=False)
    ConfigManager().set("workspace_dir", str(workspace))

    service = CursorMCPService()

    assert service.workspace_dir == workspace.resolve()


def test_lists_only_explicitly_shared_initiatives(tmp_path):
    shared = _initiative(tmp_path, "INT-SHARED")
    _initiative(tmp_path, "INT-PRIVATE")
    _share(shared)

    initiatives = CursorMCPService(tmp_path).list_initiatives()

    assert [item["id"] for item in initiatives] == ["INT-SHARED"]
    assert initiatives[0]["title"] == "Onboarding"


def test_rejects_context_access_for_private_initiative(tmp_path):
    _initiative(tmp_path)

    with pytest.raises(ValueError, match="não compartilhada|not shared"):
        CursorMCPService(tmp_path).get_initiative_context("INT-001")


def test_returns_context_and_structured_specification(tmp_path):
    path = _initiative(tmp_path)
    (path / "metadata.yaml").write_text(
        "name: Onboarding\nrepository_url: https://github.com/acme/onboarding\n",
        encoding="utf-8",
    )
    _share(path)

    result = CursorMCPService(tmp_path).get_initiative_context("INT-001")

    assert "Users abandon onboarding." in result["context"]
    assert result["specification"]["version"] == 1
    assert result["specification"]["sections"]["requirements"] == "Show progress."
    assert result["repository_url"] == "https://github.com/acme/onboarding"


def test_cursor_can_submit_proposals_for_human_review(tmp_path):
    path = _initiative(tmp_path)
    _share(path)
    service = CursorMCPService(tmp_path)

    receipt = service.propose_changes(
        "INT-001",
        specification_version=1,
        proposals=[{
            "field": "acceptance_criteria",
            "kind": "acceptance_criterion",
            "content": "Progress updates after each step.",
            "reason": "Makes the progress requirement testable.",
        }],
    )

    assert receipt["status"] == "pending_review"
    assert receipt["stale"] is False
    statuses = service.get_proposal_status("INT-001", receipt["proposal_ids"])
    assert statuses[0]["status"] == "pending"


def test_cursor_can_submit_referenced_technical_discovery(tmp_path):
    path = _initiative(tmp_path)
    _share(path)

    proposal = CursorMCPService(tmp_path).add_technical_discovery(
        "INT-001",
        summary="Partial progress is already persisted.",
        reason="This changes the implementation scope.",
        specification_version=1,
        references=["src/onboarding/store.py:42"],
    )

    assert proposal["kind"] == "technical_discovery"
    assert "store.py:42" in proposal["content"]
    assert proposal["status"] == "pending"


def test_agent_returns_backlog_refinements_without_changing_artifacts(tmp_path):
    path = _initiative(tmp_path)
    _share(path)
    backlog = path / "artifacts" / "backlog.md"
    backlog.write_text("# Backlog original", encoding="utf-8")

    receipt = CursorMCPService(tmp_path).propose_backlog_refinements(
        "INT-001",
        refinements=[{
            "backlog_item": "História: mostrar progresso",
            "suggestion": "Adicionar tarefa para persistência do progresso.",
            "rationale": "O estado atual vive apenas em memória.",
            "code_references": ["src/progress/store.py:18"],
        }],
    )

    assert receipt["status"] == "pending_human_review"
    assert receipt["artifact_changed"] is False
    assert backlog.read_text(encoding="utf-8") == "# Backlog original"
    stored = AIContributionService().load(path)["backlog_refinements"][0]
    assert stored["status"] == "pending"
    assert stored["code_references"] == ["src/progress/store.py:18"]


def test_prd_is_available_only_after_sharing(tmp_path):
    path = _initiative(tmp_path)
    (path / "artifacts" / "prd.md").write_text("# PRD", encoding="utf-8")
    service = CursorMCPService(tmp_path)

    with pytest.raises(ValueError, match="não compartilhada|not shared"):
        service.get_prd("INT-001")

    _share(path)
    assert service.get_prd("INT-001") == "# PRD"


def test_create_initiative_shares_by_default_and_messages_pt(tmp_path):
    service = CursorMCPService(tmp_path)

    created = service.create_initiative(
        "Checkout Express",
        initiative_id="INT-CHECKOUT",
        context="Usuários abandonam o checkout.",
    )

    assert created["id"] == "INT-CHECKOUT"
    assert created["shared"] is True
    assert created["idioma"] == "pt-BR"
    assert "português" in created["mensagem"].lower()
    assert "INT-CHECKOUT" in [item["id"] for item in service.list_initiatives()]


def test_share_initiative_makes_private_visible(tmp_path):
    _initiative(tmp_path, "INT-PRIVATE")
    service = CursorMCPService(tmp_path)

    assert service.list_initiatives() == []
    receipt = service.share_initiative("INT-PRIVATE")

    assert receipt["initiative_access"] == "shared"
    assert [item["id"] for item in service.list_initiatives()] == ["INT-PRIVATE"]


def test_upsert_context_doc_writes_shared_initiative(tmp_path):
    path = _initiative(tmp_path)
    _share(path)
    service = CursorMCPService(tmp_path)

    receipt = service.upsert_context_doc(
        "INT-001",
        "entrevista-discovery",
        "# Entrevista\n\nUsuários esperam demais.",
    )

    assert receipt["filename"] == "entrevista-discovery.md"
    assert receipt["created"] is True
    saved = path / "context" / "entrevista-discovery.md"
    assert "esperam demais" in saved.read_text(encoding="utf-8")


def test_upsert_context_doc_rejects_private_and_bad_filename(tmp_path):
    _initiative(tmp_path)
    service = CursorMCPService(tmp_path)

    with pytest.raises(ValueError, match="não compartilhada"):
        service.upsert_context_doc("INT-001", "a.md", "x")

    path = _initiative(tmp_path, "INT-SHARED")
    _share(path)
    with pytest.raises(ValueError, match=r"\.md ou \.txt"):
        service.upsert_context_doc("INT-SHARED", "notes.pdf", "x")


def test_submit_prd_validation_versions_previous_and_saves(tmp_path):
    path = _initiative(tmp_path)
    _share(path)
    artifacts = path / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    (artifacts / "prd-validation.md").write_text(
        "# Antigo\n\n**Nota Geral:** 6.0/10\n", encoding="utf-8"
    )
    service = CursorMCPService(tmp_path)

    receipt = service.submit_prd_validation(
        "INT-001",
        "# Relatório de Validação de PRD\n\n**Nota Geral:** 7.5/10\n\n## Resumo\nOk.",
    )

    assert receipt["status"] == "saved"
    assert receipt["status_label"] == "salvo"
    assert receipt["score"] == 7.5
    assert list(artifacts.glob("prd-validation-*.md"))


def test_get_studio_urls_prefer_pm_studio_url(tmp_path, monkeypatch):
    path = _initiative(tmp_path)
    _share(path)
    monkeypatch.setenv("PM_OS_PUBLIC_URL", "http://public.example")
    monkeypatch.setenv("PM_STUDIO_URL", "http://studio.example")

    urls = CursorMCPService(tmp_path).get_studio_urls("INT-001")

    assert urls["base"] == "http://studio.example"
    assert urls["validate"] == "http://studio.example/validate/INT-001"
