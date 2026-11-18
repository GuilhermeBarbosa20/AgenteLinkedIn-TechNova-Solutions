"""Fornecedor de IA local através do serviço Ollama (API HTTP documentada em docs.ollama.com).

Endpoints usados: ``GET /api/tags`` (modelos instalados), ``POST /api/chat`` (geração) e
``POST /api/generate`` sem prompt (pré-carregar o modelo).
"""

from __future__ import annotations

import logging
import re
import time

import requests

from growth_agent.ai.base import AIError, AIErrorCode, AIProvider, AIRequest, ProviderResponse, ProviderStatus
from growth_agent.config import validate_local_url

logger = logging.getLogger(__name__)

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def strip_think_blocks(text: str) -> str:
    """Remove blocos de raciocínio que alguns modelos incluem na resposta."""
    return _THINK_RE.sub("", text)


def model_is_installed(model: str, installed: list[str]) -> bool:
    if model in installed:
        return True
    if ":" not in model and f"{model}:latest" in installed:
        return True
    return model.endswith(":latest") and model.removesuffix(":latest") in installed


class LocalAIProvider(AIProvider):
    name = "local"
    is_real_ai = True

    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        timeout_s: int = 120,
        num_ctx: int = 8192,
        max_output_tokens: int = 1200,
        session: requests.Session | None = None,
    ) -> None:
        self.base_url = validate_local_url(base_url)
        self._model = model
        self.timeout_s = timeout_s
        self.num_ctx = num_ctx
        self.max_output_tokens = max_output_tokens
        self._session = session or requests.Session()

    @property
    def model(self) -> str:
        return self._model

    def _not_running(self) -> AIError:
        return AIError(
            AIErrorCode.NOT_RUNNING,
            f"Não foi possível ligar ao Ollama em {self.base_url}. Confirma que o Ollama está instalado "
            "e em execução, ou muda para o modo de demonstração nas Definições.",
        )

    def _model_missing(self) -> AIError:
        return AIError(
            AIErrorCode.MODEL_MISSING,
            f"O modelo «{self._model}» não está instalado no Ollama. Instala-o com: ollama pull {self._model}",
        )

    def list_models(self) -> list[str]:
        try:
            response = self._session.get(f"{self.base_url}/api/tags", timeout=(3, 5))
        except requests.Timeout as exc:
            raise AIError(AIErrorCode.TIMEOUT, "O Ollama não respondeu a tempo.") from exc
        except requests.RequestException as exc:
            raise self._not_running() from exc
        if response.status_code != 200:
            raise AIError(AIErrorCode.HTTP_ERROR, "O Ollama respondeu com um erro ao listar os modelos.",
                          technical=f"HTTP {response.status_code}")
        try:
            payload = response.json()
        except ValueError as exc:
            raise AIError(AIErrorCode.INVALID_FORMAT, "O Ollama devolveu uma resposta inesperada.") from exc
        return [str(m.get("name", "")) for m in payload.get("models", []) if m.get("name")]

    def status(self) -> ProviderStatus:
        try:
            installed = self.list_models()
        except AIError as exc:
            return ProviderStatus(False, self.name, self._model, exc.user_message)
        if not model_is_installed(self._model, installed):
            return ProviderStatus(False, self.name, self._model, self._model_missing().user_message, tuple(installed))
        return ProviderStatus(True, self.name, self._model, f"IA local disponível ({self._model}).", tuple(installed))

    def complete(self, request: AIRequest) -> ProviderResponse:
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.prompt},
            ],
            "stream": False,
            "keep_alive": "30m",
            "options": {
                "temperature": request.temperature,
                "num_ctx": self.num_ctx,
                "num_predict": request.max_output_tokens or self.max_output_tokens,
            },
        }
        if request.json_schema:
            payload["format"] = request.json_schema
        started = time.perf_counter()
        try:
            response = self._session.post(f"{self.base_url}/api/chat", json=payload, timeout=(5, self.timeout_s))
        except requests.Timeout as exc:
            raise AIError(
                AIErrorCode.TIMEOUT,
                f"O modelo demorou mais de {self.timeout_s} segundos a responder. Tenta novamente, "
                "simplifica o pedido ou aumenta o tempo limite nas Definições.",
            ) from exc
        except requests.RequestException as exc:
            raise self._not_running() from exc
        duration_ms = int((time.perf_counter() - started) * 1000)

        if response.status_code == 404:
            raise self._model_missing()
        if response.status_code >= 400:
            logger.warning("Ollama devolveu HTTP %s: %s", response.status_code, response.text[:300])
            raise AIError(AIErrorCode.HTTP_ERROR, "O Ollama devolveu um erro ao gerar a resposta. Tenta novamente.",
                          technical=f"HTTP {response.status_code}")
        try:
            data = response.json()
        except ValueError as exc:
            raise AIError(AIErrorCode.INVALID_FORMAT, "O Ollama devolveu uma resposta que não foi possível ler.") from exc
        message = data.get("message") if isinstance(data, dict) else None
        text = strip_think_blocks(str((message or {}).get("content") or "")).strip()
        if not text:
            raise AIError(AIErrorCode.EMPTY, "O modelo devolveu uma resposta vazia. Tenta novamente.")
        return ProviderResponse(text=text, model=self._model, duration_ms=duration_ms)

    def warm_up(self) -> None:
        try:
            response = self._session.post(
                f"{self.base_url}/api/generate",
                json={"model": self._model, "keep_alive": "30m"},
                timeout=(5, self.timeout_s),
            )
        except requests.Timeout as exc:
            raise AIError(AIErrorCode.TIMEOUT, "O modelo demorou demasiado tempo a carregar.") from exc
        except requests.RequestException as exc:
            raise self._not_running() from exc
        if response.status_code == 404:
            raise self._model_missing()
        if response.status_code >= 400:
            raise AIError(AIErrorCode.HTTP_ERROR, "Não foi possível pré-carregar o modelo.",
                          technical=f"HTTP {response.status_code}")
