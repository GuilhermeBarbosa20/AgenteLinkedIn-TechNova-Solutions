"""Configuração da aplicação.

Há dois níveis de configuração:

* **Configuração da aplicação** (este módulo): modo de IA, ligação ao Ollama, limites
  e espaço de dados ativo. Fica em ``app_state.json`` na pasta de dados, fora das
  bases de dados, para não se perder ao repor a demonstração.
* **Configuração do negócio** (pesos e limiares do Lead Scoring): fica na tabela
  ``application_settings`` de cada base de dados (ver ``services/settings_service.py``).

Precedência: valores guardados em ``app_state.json`` > variáveis de ambiente
(ou ficheiro ``.env``) > valores por defeito.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from growth_agent.constants import AIMode, Workspace

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}

ENV_DATA_DIR = "GROWTH_AGENT_DATA_DIR"
ENV_AI_MODE = "GROWTH_AGENT_AI_MODE"
ENV_OLLAMA_URL = "OLLAMA_URL"
ENV_OLLAMA_MODEL = "OLLAMA_MODEL"
ENV_OLLAMA_TIMEOUT = "OLLAMA_TIMEOUT_S"
ENV_CLAUDE_MODEL = "CLAUDE_MODEL"

RECOMMENDED_MODELS: dict[str, str] = {
    "qwen2.5:7b": "Recomendado (≈4,7 GB). Bom equilíbrio entre qualidade em português e velocidade. Licença Apache 2.0.",
    "llama3.2:3b": "Leve (≈2 GB), para computadores sem GPU. Qualidade inferior. Licença Llama 3.2 Community License.",
}


def load_dotenv(path: Path | None = None) -> None:
    """Carrega um ficheiro .env simples (CHAVE=valor) sem sobrepor variáveis já definidas.

    ``GROWTH_AGENT_ENV_FILE`` indica outro ficheiro (os testes usam-no para nunca lerem o .env real).
    """
    env_path = path or Path(os.environ.get("GROWTH_AGENT_ENV_FILE") or PROJECT_ROOT / ".env")
    if not env_path.is_file():
        return
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        logger.warning("Não foi possível ler o ficheiro .env: %s", exc)
        return
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def data_dir() -> Path:
    raw = os.environ.get(ENV_DATA_DIR, "data/runtime")
    path = Path(raw)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path


def validate_local_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("O endereço do Ollama tem de começar por http:// ou https://")
    if parsed.hostname not in LOCAL_HOSTS:
        raise ValueError(
            "Por segurança, só são aceites endereços locais (localhost, 127.0.0.1 ou ::1): "
            "os dados não devem sair deste computador."
        )
    return url.strip().rstrip("/")


class AppConfig(BaseModel):
    model_config = ConfigDict(validate_assignment=True, extra="ignore")

    workspace: Workspace | None = None
    ai_mode: AIMode = AIMode.DEMO
    ollama_url: str = "http://127.0.0.1:11434"
    # Claude (opcional, pago): só o modelo e o esforço ficam aqui; a chave fica apenas no .env
    claude_model: str = Field(default="claude-opus-5-5", min_length=1, max_length=80)
    claude_effort: str = Field(default="medium", pattern="^(low|medium|high)$")
    claude_max_tokens: int = Field(default=16000, ge=1024, le=64000)
    ollama_model: str = Field(default="qwen2.5:7b", min_length=1, max_length=120)
    ollama_timeout_s: int = Field(default=120, ge=10, le=900)
    ollama_num_ctx: int = Field(default=8192, ge=2048, le=131072)
    max_output_tokens: int = Field(default=1200, ge=128, le=8192)
    max_field_chars: int = Field(default=4000, ge=200, le=20000)
    max_prompt_chars: int = Field(default=24000, ge=2000, le=200000)
    post_char_limit: int = Field(default=3000, ge=200, le=10000)
    max_hashtags: int = Field(default=3, ge=0, le=10)
    message_char_limit: int = Field(default=1000, ge=100, le=8000)
    csv_max_bytes: int = Field(default=2_000_000, ge=10_000, le=5_000_000)
    csv_max_rows: int = Field(default=1000, ge=10, le=10000)

    @field_validator("ollama_url")
    @classmethod
    def _local_only(cls, value: str) -> str:
        return validate_local_url(value)


def _env_defaults() -> dict[str, object]:
    values: dict[str, object] = {}
    if mode := os.environ.get(ENV_AI_MODE):
        values["ai_mode"] = mode
    if url := os.environ.get(ENV_OLLAMA_URL):
        values["ollama_url"] = url
    if model := os.environ.get(ENV_OLLAMA_MODEL):
        values["ollama_model"] = model
    if timeout := os.environ.get(ENV_OLLAMA_TIMEOUT):
        values["ollama_timeout_s"] = timeout
    if claude_model := os.environ.get(ENV_CLAUDE_MODEL):
        values["claude_model"] = claude_model
    return values


class ConfigStore:
    """Lê e grava a configuração da aplicação em JSON, com recuperação de ficheiros inválidos."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.last_error: str | None = None

    def load(self) -> AppConfig:
        self.last_error = None
        base: dict[str, object] = {}
        try:
            base = AppConfig(**_env_defaults()).model_dump()
        except ValidationError:
            self.last_error = "Algumas variáveis de ambiente têm valores inválidos e foram ignoradas."
            base = AppConfig().model_dump()
        stored: dict[str, object] = {}
        if self.path.is_file():
            try:
                stored = json.loads(self.path.read_text(encoding="utf-8"))
                if not isinstance(stored, dict):
                    raise ValueError("formato inesperado")
            except (OSError, ValueError) as exc:
                logger.warning("Configuração inválida em %s: %s", self.path, exc)
                self.last_error = "O ficheiro de configuração estava danificado; foram usados os valores por defeito."
                stored = {}
        merged = {**base, **stored}
        try:
            return AppConfig(**merged)
        except ValidationError as exc:
            logger.warning("Configuração com valores inválidos: %s", exc)
            self.last_error = "Alguns valores da configuração eram inválidos e foram repostos."
            valid = {}
            for key, value in stored.items():
                try:
                    AppConfig(**{**base, key: value})
                    valid[key] = value
                except ValidationError:
                    continue
            return AppConfig(**{**base, **valid})

    def save(self, config: AppConfig) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(config.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def update(self, **changes: object) -> AppConfig:
        """Valida e grava alterações. Lança ValidationError se algum valor for inválido."""
        current = self.load()
        updated = AppConfig(**{**current.model_dump(), **changes})
        self.save(updated)
        return updated


def default_store() -> ConfigStore:
    load_dotenv()
    return ConfigStore(data_dir() / "app_state.json")
