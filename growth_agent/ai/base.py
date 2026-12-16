"""Contrato comum dos fornecedores de IA. A interface nunca depende diretamente do Ollama."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, ClassVar


class AIErrorCode(StrEnum):
    NOT_RUNNING = "not_running"
    MODEL_MISSING = "model_missing"
    TIMEOUT = "timeout"
    EMPTY = "empty_response"
    INVALID_FORMAT = "invalid_format"
    HTTP_ERROR = "http_error"
    INPUT_TOO_LARGE = "input_too_large"
    UNSUPPORTED = "unsupported"
    NOT_CONFIGURED = "not_configured"
    REFUSED = "refused"


class AIError(Exception):
    """Falha da IA com mensagem compreensível para o utilizador (o detalhe técnico vai para o log)."""

    def __init__(self, code: AIErrorCode, user_message: str, *, technical: str = "") -> None:
        self.code = code
        self.user_message = user_message
        self.technical = technical
        super().__init__(f"{code}: {user_message}")

    @property
    def retryable(self) -> bool:
        return self.code in {AIErrorCode.TIMEOUT, AIErrorCode.EMPTY, AIErrorCode.INVALID_FORMAT, AIErrorCode.HTTP_ERROR}


@dataclass(frozen=True)
class ProviderStatus:
    available: bool
    provider: str
    model: str
    message: str
    installed_models: tuple[str, ...] = ()


@dataclass(frozen=True)
class AIRequest:
    task: str
    prompt_version: str
    system: str
    prompt: str
    variables: Mapping[str, Any] = field(default_factory=dict)
    json_schema: dict[str, Any] | None = None
    temperature: float = 0.7
    max_output_tokens: int | None = None


@dataclass(frozen=True)
class ProviderResponse:
    text: str
    model: str
    duration_ms: int


class AIProvider(ABC):
    name: ClassVar[str]
    is_real_ai: ClassVar[bool]

    @property
    @abstractmethod
    def model(self) -> str: ...

    @abstractmethod
    def status(self) -> ProviderStatus: ...

    @abstractmethod
    def complete(self, request: AIRequest) -> ProviderResponse: ...

    def warm_up(self) -> None:  # noqa: B027 — opcional: só o fornecedor local precisa de o implementar
        """Pré-carrega o modelo em memória (opcional)."""
