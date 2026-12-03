"""Serviço de aplicação do MCP local do PM Studio para o Cursor."""

from __future__ import annotations

import os
from pathlib import Path

from pm_os.bootstrap import create_change_tracker
from pm_os.context_builder import ContextBuilder
from pm_os.infrastructure.utils import (
    parse_validation_score,
    read_validation_history,
    read_validation_score_from_file,
    safe_upload_filename,
    version_file,
)
from pm_os.repositories.initiative_repository import InitiativeRepository
from pm_os.web.ai_contribution_service import AIContributionService
from pm_os.web.config_manager import ConfigManager
from pm_os.web.initiative_data_service import InitiativeDataService
from pm_os.web.initiative_lifecycle_service import (
    InitiativeLifecycleService,
    InvalidInitiativeId,
)
from pm_os.web.product_specification_service import ProductSpecificationService

_DEFAULT_STUDIO_BASE_URL = "http://127.0.0.1:8000"
_CONTEXT_EXTENSIONS = frozenset({".md", ".txt"})


class CursorMCPService:
    """Expõe iniciativas compartilhadas a um agente local externo (Cursor)."""

    def __init__(self, workspace_dir: Path | str | None = None):
        configured = (
            workspace_dir
            or os.getenv("PM_OS_WORKSPACE_DIR")
            or ConfigManager().get("workspace_dir")
            or "workspace"
        )
        self.workspace_dir = Path(configured).expanduser().resolve()
        self.repository = InitiativeRepository(
            initiatives_path=str(self.workspace_dir / "initiatives")
        )
        self.lifecycle = InitiativeLifecycleService(
            self.repository, create_change_tracker
        )
        self.context_builder = ContextBuilder()
        self.specifications = ProductSpecificationService()
        self.contributions = AIContributionService()
        self.data = InitiativeDataService()

    def list_initiatives(self) -> list[dict]:
        result = []
        for name in self.repository.list_names():
            initiative = self.repository.get(name, load_content=False)
            if not initiative or not self._is_shared(initiative.path):
                continue
            specification = self.specifications.load(initiative.path)
            result.append({
                "id": initiative.name,
                "title": self._display_name(initiative.path, initiative.name),
                "specification_version": int(specification.get("version") or 0),
                "specification_status": str(specification.get("status") or "not_started"),
            })
        return result

    def create_initiative(
        self,
        name: str,
        *,
        initiative_id: str = "",
        context: str = "",
        status: str = "discovery",
        share: bool = True,
    ) -> dict:
        """Cria iniciativa no workspace local; compartilha com o Cursor por padrão."""
        title = (name or "").strip()
        if not title:
            raise ValueError("O nome da iniciativa é obrigatório.")
        try:
            created_id = self.lifecycle.create(
                name=title,
                initiative_id=initiative_id,
                status=status or "discovery",
                context=context or "",
            )
        except InvalidInitiativeId as exc:
            raise ValueError(
                f"Id de iniciativa inválido '{exc.args[0]}'. "
                "Use letras, números, _ ou -."
            ) from exc
        if share:
            self.share_initiative(created_id)
        initiative = self._require_initiative(created_id, load_content=False)
        specification = self.specifications.load(initiative.path)
        return {
            "id": created_id,
            "title": self._display_name(initiative.path, created_id),
            "status": status or "discovery",
            "shared": self._is_shared(initiative.path),
            "specification_version": int(specification.get("version") or 0),
            "studio_urls": self._studio_urls_for(created_id),
            "idioma": "pt-BR",
            "mensagem": "Iniciativa criada. Responda sempre em português (pt-BR).",
        }

    def share_initiative(self, initiative_name: str) -> dict:
        """Conecta e compartilha uma iniciativa existente com agentes Cursor."""
        initiative = self._require_initiative(initiative_name, load_content=False)
        self.contributions.connect(initiative.path, actor="cursor-mcp")
        specification = self.specifications.load(initiative.path)
        version = int(specification.get("version") or 0)
        state = self.contributions.share(
            initiative.path, specification_version=version
        )
        return {
            "id": initiative.name,
            "initiative_access": state.get("initiative_access"),
            "shared_specification_version": state.get("shared_specification_version"),
            "studio_urls": self._studio_urls_for(initiative.name),
            "mensagem": "Iniciativa compartilhada com o Cursor.",
        }

    def upsert_context_doc(
        self,
        initiative_name: str,
        filename: str,
        content: str,
    ) -> dict:
        """Cria ou substitui um documento de contexto em iniciativa compartilhada."""
        initiative = self._shared_initiative(initiative_name, load_content=False)
        safe_name = self._normalize_context_filename(filename)
        body = content if content is not None else ""
        context_dir = initiative.path / "context"
        context_dir.mkdir(parents=True, exist_ok=True)
        target = context_dir / safe_name
        created = not target.is_file()
        target.write_text(body, encoding="utf-8")
        create_change_tracker().update_manifest(str(initiative.path))
        return {
            "initiative_id": initiative.name,
            "filename": safe_name,
            "path": f"context/{safe_name}",
            "bytes": len(body.encode("utf-8")),
            "created": created,
            "studio_urls": self.get_studio_urls(initiative.name),
            "mensagem": (
                "Documento de contexto criado."
                if created
                else "Documento de contexto atualizado."
            ),
        }

    def get_initiative_context(self, initiative_name: str) -> dict:
        initiative = self._shared_initiative(initiative_name, load_content=True)
        specification = self.specifications.load(initiative.path)
        metadata = self._metadata(initiative.path)
        return {
            "initiative_id": initiative.name,
            "title": self._display_name(initiative.path, initiative.name),
            "context": self.context_builder.build(initiative),
            "specification": specification,
            "repository_url": str(metadata.get("repository_url") or ""),
        }

    def get_specification(self, initiative_name: str) -> dict:
        initiative = self._shared_initiative(initiative_name, load_content=False)
        return self.specifications.load(initiative.path)

    def get_prd(self, initiative_name: str) -> str:
        initiative = self._shared_initiative(initiative_name, load_content=False)
        path = initiative.path / "artifacts" / "prd.md"
        if not path.is_file():
            raise ValueError(
                f"PRD da iniciativa '{initiative_name}' não encontrado."
            )
        return path.read_text(encoding="utf-8")

    def get_initiative_backlog(self, initiative_name: str) -> str:
        initiative = self._shared_initiative(initiative_name, load_content=False)
        path = initiative.path / "artifacts" / "backlog.md"
        if not path.is_file():
            raise ValueError(
                f"Backlog da iniciativa '{initiative_name}' não encontrado."
            )
        return path.read_text(encoding="utf-8")

    def get_prd_validation(self, initiative_name: str) -> dict:
        initiative = self._shared_initiative(initiative_name, load_content=False)
        artifacts = initiative.path / "artifacts"
        report_path = artifacts / "prd-validation.md"
        if not report_path.is_file():
            raise ValueError(
                f"Validação de PRD da iniciativa '{initiative_name}' não encontrada."
            )
        report_markdown = report_path.read_text(encoding="utf-8")
        return {
            "initiative_id": initiative.name,
            "report_markdown": report_markdown,
            "score": read_validation_score_from_file(report_path),
            "history": read_validation_history(artifacts),
            "studio_urls": self.get_studio_urls(initiative.name),
        }

    def submit_prd_validation(
        self, initiative_name: str, report_markdown: str
    ) -> dict:
        """Persiste relatório de validação escrito pelo agente (Cursor-as-evaluator)."""
        initiative = self._shared_initiative(initiative_name, load_content=False)
        content = (report_markdown or "").strip()
        if not content:
            raise ValueError("O markdown do relatório de validação é obrigatório.")
        score = parse_validation_score(content)
        if score is None:
            raise ValueError(
                "O relatório deve incluir '**Nota Geral:** X.X/10' "
                "ou '**Overall Score:** X.X/10'."
            )
        artifacts = initiative.path / "artifacts"
        artifacts.mkdir(parents=True, exist_ok=True)
        report_path = artifacts / "prd-validation.md"
        version_file(report_path)
        report_path.write_text(content + "\n", encoding="utf-8")
        return {
            "status": "saved",
            "status_label": "salvo",
            "score": score,
            "initiative_id": initiative.name,
            "studio_urls": self.get_studio_urls(initiative.name),
            "mensagem": "Relatório de validação salvo. Responda o resumo em português.",
        }

    def get_studio_urls(self, initiative_name: str) -> dict:
        initiative = self._shared_initiative(initiative_name, load_content=False)
        return self._studio_urls_for(initiative.name)

    def add_technical_discovery(
        self,
        initiative_name: str,
        *,
        summary: str,
        reason: str,
        specification_version: int,
        references: list[str] | None = None,
    ) -> dict:
        initiative = self._shared_initiative(initiative_name, load_content=False)
        reference_text = ", ".join(
            str(item) for item in (references or []) if str(item).strip()
        )
        content = summary.strip()
        if reference_text:
            content += f"\nReferências técnicas: {reference_text}"
        received = self.contributions.receive_proposals(
            initiative.path,
            [{
                "field": "evidence",
                "kind": "technical_discovery",
                "content": content,
                "reason": reason,
            }],
            specification_version=specification_version,
            source="cursor",
        )
        return received[0]

    def propose_changes(
        self,
        initiative_name: str,
        *,
        proposals: list[dict],
        specification_version: int,
    ) -> dict:
        initiative = self._shared_initiative(initiative_name, load_content=False)
        current = self.specifications.load(initiative.path)
        accepted = self.contributions.receive_proposals(
            initiative.path,
            proposals,
            specification_version=specification_version,
            source="cursor",
        )
        return {
            "proposal_ids": [item["id"] for item in accepted],
            "status": "pending_review",
            "status_label": "aguardando_revisao_humana",
            "based_on_version": specification_version,
            "current_version": int(current.get("version") or 0),
            "stale": specification_version != int(current.get("version") or 0),
            "mensagem": "Propostas enviadas para revisão humana. Não foram aplicadas.",
        }

    def get_proposal_status(self, initiative_name: str, proposal_ids: list[str]) -> list[dict]:
        initiative = self._shared_initiative(initiative_name, load_content=False)
        return self.contributions.proposal_status(initiative.path, proposal_ids)

    def propose_backlog_refinements(
        self, initiative_name: str, *, refinements: list[dict]
    ) -> dict:
        initiative = self._shared_initiative(initiative_name, load_content=False)
        accepted = self.contributions.receive_backlog_refinements(
            initiative.path, refinements, source="external_agent"
        )
        return {
            "refinement_ids": [item["id"] for item in accepted],
            "status": "pending_human_review",
            "status_label": "aguardando_revisao_humana",
            "artifact_changed": False,
            "mensagem": "Sugestões de backlog registradas sem alterar backlog.md.",
        }

    def register_automation(
        self, initiative_name: str, *, name: str, tool: str, description: str = ""
    ) -> dict:
        """Registra automação criada pelo Cursor ou outro cliente MCP."""
        initiative = self._shared_initiative(initiative_name, load_content=False)
        return self.data.register_automation(
            initiative.path, name=name, tool=tool, description=description
        )

    def _shared_initiative(self, name: str, *, load_content: bool):
        initiative = self._require_initiative(name, load_content=load_content)
        if not self._is_shared(initiative.path):
            raise ValueError(
                "Iniciativa não encontrada ou não compartilhada com agentes externos."
            )
        return initiative

    def _require_initiative(self, name: str, *, load_content: bool):
        initiative = self.repository.get(name, load_content=load_content)
        if not initiative:
            raise ValueError(f"Iniciativa '{name}' não encontrada.")
        return initiative

    def _is_shared(self, initiative_path: Path) -> bool:
        state = self.contributions.load(initiative_path)
        return state.get("initiative_access") == "shared"

    def _studio_urls_for(self, initiative_name: str) -> dict:
        base = self._studio_base_url()
        name = initiative_name
        return {
            "base": base,
            "initiative": f"{base}/initiative/{name}",
            "validate": f"{base}/validate/{name}",
            "specification": f"{base}/initiative/{name}/specification",
            "data": f"{base}/initiative/{name}/data",
        }

    @staticmethod
    def _normalize_context_filename(filename: str) -> str:
        raw = (filename or "").strip()
        if not raw:
            raise ValueError("O nome do arquivo de contexto é obrigatório.")
        candidate = raw if Path(raw).suffix else f"{raw}.md"
        safe_name = safe_upload_filename(candidate)
        if not safe_name:
            raise ValueError("Nome de arquivo de contexto inválido.")
        suffix = Path(safe_name).suffix.lower()
        if suffix not in _CONTEXT_EXTENSIONS:
            raise ValueError("O arquivo de contexto deve terminar em .md ou .txt.")
        return safe_name

    @staticmethod
    def _studio_base_url() -> str:
        configured = (
            os.getenv("PM_STUDIO_URL")
            or os.getenv("PM_OS_PUBLIC_URL")
            or _DEFAULT_STUDIO_BASE_URL
        ).strip().rstrip("/")
        return configured or _DEFAULT_STUDIO_BASE_URL

    @staticmethod
    def _display_name(initiative_path: Path, fallback: str) -> str:
        return str(CursorMCPService._metadata(initiative_path).get("name") or fallback)

    @staticmethod
    def _metadata(initiative_path: Path) -> dict:
        metadata_path = initiative_path / "metadata.yaml"
        if not metadata_path.is_file():
            return {}
        try:
            import yaml

            metadata = yaml.safe_load(metadata_path.read_text(encoding="utf-8")) or {}
            return metadata
        except (OSError, yaml.YAMLError):
            return {}
