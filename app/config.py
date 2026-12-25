"""Environment-driven application configuration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
import os

from dotenv import load_dotenv

# Load local .env values without overwriting explicitly supplied environment variables.
load_dotenv(override=False)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _positive_int(value: str, field_name: str) -> int:
    """Convert a positive integer setting or raise a useful error."""
    try:
        converted = int(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a whole number.") from exc
    if converted <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")
    return converted


@dataclass(frozen=True, slots=True)
class Settings:
    """Validated settings used by the application."""

    environment: str
    log_level: str
    max_upload_bytes: int
    data_dir: Path
    reports_dir: Path
    llm_provider: str | None
    llm_model: str | None
    llm_api_key: str | None

    @property
    def llm_configured(self) -> bool:
        """Return whether all fields needed for an LLM provider are present."""
        return bool(self.llm_provider and self.llm_model and self.llm_api_key)


def load_settings(environ: dict[str, str] | None = None) -> Settings:
    """Load settings from an environment mapping without creating directories."""
    env = os.environ if environ is None else environ
    raw_log_level = env.get("DAA_LOG_LEVEL", "INFO").upper()
    if raw_log_level not in {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}:
        raise ValueError("DAA_LOG_LEVEL must be a standard Python log level.")

    max_upload_mb = _positive_int(env.get("DAA_MAX_UPLOAD_MB", "50"), "DAA_MAX_UPLOAD_MB")
    data_dir = _resolve_project_path(env.get("DAA_DATA_DIR", "data"))
    reports_dir = _resolve_project_path(env.get("DAA_REPORTS_DIR", "reports"))

    return Settings(
        environment=env.get("DAA_ENVIRONMENT", "development"),
        log_level=raw_log_level,
        max_upload_bytes=max_upload_mb * 1024 * 1024,
        data_dir=data_dir,
        reports_dir=reports_dir,
        llm_provider=_optional(env.get("DAA_LLM_PROVIDER")) or ("gemini" if _optional(env.get("GEMINI_API_KEY") or env.get("GOOGLE_API_KEY") or env.get("DAA_LLM_API_KEY")) else None),
        llm_model=_optional(env.get("GEMINI_MODEL") or env.get("DAA_LLM_MODEL")) or "gemini-3.8-flash",
        llm_api_key=_optional(env.get("GEMINI_API_KEY") or env.get("GOOGLE_API_KEY") or env.get("DAA_LLM_API_KEY")),
    )


def _resolve_project_path(value: str) -> Path:
    """Resolve a configured relative path inside the project root."""
    path = Path(value)
    if path.is_absolute() or PureWindowsPath(value).is_absolute():
        raise ValueError("Configured storage paths must be relative to the project.")
    resolved = (PROJECT_ROOT / path).resolve()
    if PROJECT_ROOT not in resolved.parents and resolved != PROJECT_ROOT:
        raise ValueError("Configured storage paths must remain inside the project.")
    return resolved


def _optional(value: str | None) -> str | None:
    """Normalise blank environment values to None."""
    return value.strip() if value and value.strip() else None

