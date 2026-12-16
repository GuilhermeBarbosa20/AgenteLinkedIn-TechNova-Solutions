"""Motor de IA: valida entradas e saídas, repete uma vez em caso de JSON inválido e regista cada chamada."""

from __future__ import annotations

import copy
import json
import logging
import re
from dataclasses import dataclass, replace
from typing import Any, Generic, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from growth_agent.ai.base import AIError, AIErrorCode, AIProvider, AIRequest

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

CORRECTION_NOTE = (
    "A tua resposta anterior não cumpria o formato pedido. Responde novamente apenas com um objeto JSON "
    "válido que respeite exatamente o esquema indicado, sem texto antes ou depois."
)
MAX_TEXT_OUTPUT_CHARS = 12000


@dataclass(frozen=True)
class Origin:
    provider: str
    model: str
    prompt_version: str
    duration_ms: int
    generation_id: int | None = None

    @property
    def is_demo(self) -> bool:
        return self.provider == "demo"

    @property
    def label(self) -> str:
        if self.is_demo:
            return "Resposta predefinida (modo de demonstração — não foi executada IA)"
        seconds = f"{self.duration_ms / 1000:.1f}".replace(".", ",")
        if self.provider == "claude":
            return f"Gerado pelo Claude ({self.model}, API da Anthropic) em {seconds} s · prompt {self.prompt_version}"
        return f"Gerado pela IA local ({self.model}) em {seconds} s · prompt {self.prompt_version}"


@dataclass(frozen=True)
class TextResult:
    text: str
    origin: Origin


@dataclass(frozen=True)
class StructuredResult(Generic[T]):
    data: T
    origin: Origin


class GenerationLogger(Protocol):
    def log(
        self,
        *,
        task: str,
        provider: str,
        model: str,
        prompt_version: str,
        duration_ms: int,
        success: bool,
        error_code: str,
        attempts: int,
    ) -> int | None: ...


def inline_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Resolve referências ``$ref`` internas, para enviar ao Ollama um esquema autocontido."""
    defs = schema.get("$defs", {})

    def resolve(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node and isinstance(node["$ref"], str) and node["$ref"].startswith("#/$defs/"):
                name = node["$ref"].split("/")[-1]
                return resolve(copy.deepcopy(defs.get(name, {})))
            return {k: resolve(v) for k, v in node.items() if k != "$defs"}
        if isinstance(node, list):
            return [resolve(v) for v in node]
        return node

    return resolve(schema)


_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def parse_json_model(text: str, schema: type[T]) -> T:
    cleaned = _FENCE_RE.sub("", text.strip()).strip()
    if not cleaned.startswith("{"):
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("a resposta não contém um objeto JSON")
        cleaned = cleaned[start : end + 1]
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON inválido ({exc.msg})") from exc
    try:
        return schema.model_validate(payload)
    except ValidationError as exc:
        first = exc.errors()[0]
        location = ".".join(str(p) for p in first.get("loc", ()))
        raise ValueError(f"campo «{location}»: {first.get('msg')}") from exc


class AIEngine:
    def __init__(self, provider: AIProvider, logger_: GenerationLogger | None = None, *, max_prompt_chars: int = 24000):
        self.provider = provider
        self._logger = logger_
        self.max_prompt_chars = max_prompt_chars

    def _check_size(self, request: AIRequest) -> None:
        size = len(request.system) + len(request.prompt)
        if size > self.max_prompt_chars:
            raise AIError(
                AIErrorCode.INPUT_TOO_LARGE,
                f"O pedido tem {size} caracteres e o limite é {self.max_prompt_chars}. "
                "Reduz o texto ou as informações adicionais.",
            )

    def _log(self, request: AIRequest, *, model: str, duration_ms: int, success: bool, error_code: str = "",
             attempts: int = 1) -> int | None:
        if self._logger is None:
            return None
        try:
            return self._logger.log(
                task=request.task,
                provider=self.provider.name,
                model=model,
                prompt_version=request.prompt_version,
                duration_ms=duration_ms,
                success=success,
                error_code=error_code,
                attempts=attempts,
            )
        except Exception:  # o registo nunca deve impedir a resposta
            logger.exception("Não foi possível registar a geração")
            return None

    def _call(self, request: AIRequest):
        try:
            return self.provider.complete(request)
        except AIError as exc:
            logger.warning("Falha da IA (%s) na tarefa %s: %s", exc.code, request.task, exc.technical or exc.user_message)
            self._log(request, model=self.provider.model, duration_ms=0, success=False, error_code=exc.code)
            raise

    def text(self, request: AIRequest) -> TextResult:
        self._check_size(request)
        response = self._call(request)
        text = response.text.strip()[:MAX_TEXT_OUTPUT_CHARS]
        generation_id = self._log(request, model=response.model, duration_ms=response.duration_ms, success=True)
        return TextResult(
            text=text,
            origin=Origin(self.provider.name, response.model, request.prompt_version, response.duration_ms, generation_id),
        )

    def structured(self, request: AIRequest, schema: type[T]) -> StructuredResult[T]:
        request = replace(
            request,
            json_schema=inline_schema(schema.model_json_schema()),
            temperature=min(request.temperature, 0.4),
        )
        self._check_size(request)
        response = self._call(request)
        total_ms = response.duration_ms
        attempts = 1
        try:
            data = parse_json_model(response.text, schema)
        except ValueError as first_error:
            logger.warning("Resposta estruturada inválida na tarefa %s: %s", request.task, first_error)
            if not self.provider.is_real_ai:
                self._log(request, model=response.model, duration_ms=total_ms, success=False,
                          error_code=AIErrorCode.INVALID_FORMAT)
                raise AIError(AIErrorCode.INVALID_FORMAT, "A resposta predefinida não tem o formato esperado.") from first_error
            retry = replace(request, prompt=f"{request.prompt}\n\n{CORRECTION_NOTE}\nProblema detetado: {first_error}")
            response = self._call(retry)
            total_ms += response.duration_ms
            attempts = 2
            try:
                data = parse_json_model(response.text, schema)
            except ValueError as second_error:
                self._log(request, model=response.model, duration_ms=total_ms, success=False,
                          error_code=AIErrorCode.INVALID_FORMAT, attempts=attempts)
                raise AIError(
                    AIErrorCode.INVALID_FORMAT,
                    "A IA devolveu uma resposta num formato inválido, mesmo depois de uma nova tentativa. "
                    "Nada foi guardado. Tenta novamente.",
                    technical=str(second_error),
                ) from second_error
        generation_id = self._log(request, model=response.model, duration_ms=total_ms, success=True, attempts=attempts)
        return StructuredResult(
            data=data,
            origin=Origin(self.provider.name, response.model, request.prompt_version, total_ms, generation_id),
        )
