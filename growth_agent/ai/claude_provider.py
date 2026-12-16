"""Fornecedor de IA opcional: Claude, através da API da Anthropic (SDK oficial ``anthropic``).

Diferente do resto da aplicação, este modo **é pago por utilização, precisa de Internet e envia à Anthropic** os
dados incluídos em cada pedido (perfil, potenciais clientes, publicações). Só é usado se o utilizador o escolher nas
Definições e tiver ``ANTHROPIC_API_KEY`` no ficheiro ``.env``; a chave nunca é guardada noutro sítio nem registada.

Pedidos: ``messages.create`` com raciocínio adaptativo (ligado por defeito nos modelos atuais), esforço configurável
em ``output_config.effort`` e, nas saídas estruturadas, ``output_config.format`` com o esquema JSON. Nos modelos que o
suportam, ativa-se o recurso do servidor a outro modelo quando o primeiro recusa um pedido
(``fallbacks: "default"``, beta ``server-side-fallback-2026-07-01``).
"""

from __future__ import annotations

import copy
import logging
import os
import time
from typing import Any

import anthropic

from growth_agent.ai.base import AIError, AIErrorCode, AIProvider, AIRequest, ProviderResponse, ProviderStatus

logger = logging.getLogger(__name__)

ENV_API_KEY = "ANTHROPIC_API_KEY"
DEFAULT_CLAUDE_MODEL = "claude-opus-5-5"
CLAUDE_MODELS: dict[str, str] = {
    "claude-opus-5-5": "Claude Opus 5.5 — o mais capaz para escrita e raciocínio (recomendado).",
    "claude-sonnet-5-5": "Claude Sonnet 5.5 — rápido e capaz, cerca de metade do custo do Opus.",
    "claude-haiku-5-5": "Claude Haiku 5.5 — o mais rápido e barato; qualidade inferior em textos longos.",
}
EFFORT_LEVELS = ("low", "medium", "high")
# Modelos com recurso automático do servidor quando há uma recusa (o Haiku não tem)
_FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5"}
_FALLBACK_BETA = "server-side-fallback-2026-07-01"
# Restrições de esquema que a API não aceita nas saídas estruturadas (a validação Pydantic faz-se depois)
_UNSUPPORTED_KEYS = {"minLength", "maxLength", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum",
                     "multipleOf", "minItems", "maxItems", "uniqueItems", "pattern", "default", "title"}


def api_key_configured() -> bool:
    return bool(os.environ.get(ENV_API_KEY, "").strip())


def claude_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Adapta um esquema Pydantic ao subconjunto aceite pela API (``additionalProperties: false`` em objetos)."""

    def clean(node: Any) -> Any:
        if isinstance(node, list):
            return [clean(item) for item in node]
        if not isinstance(node, dict):
            return node
        result: dict[str, Any] = {}
        for key, value in node.items():
            if key in ("properties", "$defs"):
                # Aqui as chaves são nomes de campos/definições (um campo pode chamar-se «title»), não palavras-chave
                result[key] = {name: clean(sub) for name, sub in value.items()}
            elif key not in _UNSUPPORTED_KEYS:
                result[key] = clean(value)
        if result.get("type") == "object" or "properties" in result:
            result["additionalProperties"] = False
        return result

    return clean(copy.deepcopy(schema))


class ClaudeProvider(AIProvider):
    name = "claude"
    is_real_ai = True

    def __init__(self, model: str = DEFAULT_CLAUDE_MODEL, *, effort: str = "medium", max_tokens: int = 16000,
                 timeout_s: int = 180, client: Any | None = None) -> None:
        self._model = model
        self.effort = effort if effort in EFFORT_LEVELS else "medium"
        self.max_tokens = max_tokens
        self.timeout_s = timeout_s
        self._client = client

    @property
    def model(self) -> str:
        return self._model

    def _get_client(self) -> Any:
        if self._client is None:
            if not api_key_configured():
                raise AIError(AIErrorCode.NOT_CONFIGURED, "Falta a chave da API da Anthropic. Acrescenta "
                              "ANTHROPIC_API_KEY=<a tua chave> ao ficheiro .env e reinicia a aplicação.")
            # A chave é lida da variável de ambiente pelo SDK; nunca passa pelo código da aplicação
            self._client = anthropic.Anthropic(timeout=float(self.timeout_s), max_retries=2)
        return self._client

    def _translate(self, exc: Exception) -> AIError:
        if isinstance(exc, anthropic.AuthenticationError):
            return AIError(AIErrorCode.NOT_CONFIGURED, "A chave da API da Anthropic foi recusada. Confirma o valor "
                           "de ANTHROPIC_API_KEY no .env.", technical=str(exc))
        if isinstance(exc, anthropic.PermissionDeniedError):
            return AIError(AIErrorCode.NOT_CONFIGURED, "A tua conta da Anthropic não tem acesso a este modelo ou "
                           "não tem crédito disponível.", technical=str(exc))
        if isinstance(exc, anthropic.NotFoundError):
            return AIError(AIErrorCode.MODEL_MISSING, f"O modelo «{self._model}» não existe ou não está disponível "
                           "para a tua conta. Escolhe outro nas Definições.", technical=str(exc))
        if isinstance(exc, anthropic.RateLimitError):
            return AIError(AIErrorCode.HTTP_ERROR, "Limite de pedidos da Anthropic atingido. Aguarda um pouco e tenta "
                           "novamente.", technical=str(exc))
        if isinstance(exc, anthropic.APITimeoutError):
            return AIError(AIErrorCode.TIMEOUT, "O Claude não respondeu a tempo. Tenta novamente.", technical=str(exc))
        if isinstance(exc, anthropic.APIConnectionError):
            return AIError(AIErrorCode.NOT_RUNNING, "Não foi possível ligar à API da Anthropic. Confirma a ligação à "
                           "Internet.", technical=str(exc))
        if isinstance(exc, anthropic.BadRequestError):
            return AIError(AIErrorCode.HTTP_ERROR, "A API da Anthropic recusou o pedido (pedido inválido). O detalhe "
                           "ficou no registo.", technical=str(exc))
        if isinstance(exc, anthropic.APIStatusError):
            return AIError(AIErrorCode.HTTP_ERROR, f"A API da Anthropic devolveu um erro ({exc.status_code}). Tenta "
                           "novamente.", technical=str(exc))
        return AIError(AIErrorCode.HTTP_ERROR, "Erro inesperado ao comunicar com o Claude.", technical=str(exc))

    def status(self) -> ProviderStatus:
        if not api_key_configured():
            return ProviderStatus(False, self.name, self._model, "Claude não configurado: falta ANTHROPIC_API_KEY no "
                                  "ficheiro .env.")
        try:
            # Consulta gratuita: confirma a chave e o modelo sem gerar texto
            self._get_client().models.retrieve(self._model)
        except AIError as exc:
            return ProviderStatus(False, self.name, self._model, exc.user_message)
        except anthropic.AnthropicError as exc:
            error = self._translate(exc)
            logger.warning("Estado do Claude: %s", error.technical)
            return ProviderStatus(False, self.name, self._model, error.user_message)
        return ProviderStatus(True, self.name, self._model, f"Claude disponível ({self._model}). Cada pedido é pago "
                              "e enviado à Anthropic.")

    def complete(self, request: AIRequest) -> ProviderResponse:
        client = self._get_client()
        output_config: dict[str, Any] = {"effort": self.effort}
        if request.json_schema is not None:
            output_config["format"] = {"type": "json_schema", "schema": claude_schema(request.json_schema)}
        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": self.max_tokens,
            "system": request.system,
            "messages": [{"role": "user", "content": request.prompt}],
            "output_config": output_config,
        }
        started = time.perf_counter()
        try:
            if self._model in _FALLBACK_MODELS:
                response = client.beta.messages.create(betas=[_FALLBACK_BETA], fallbacks="default", **kwargs)
            else:
                response = client.messages.create(**kwargs)
        except anthropic.AnthropicError as exc:
            error = self._translate(exc)
            logger.warning("Pedido ao Claude falhou (%s): %s", request.task, error.technical)
            raise error from exc
        duration_ms = int((time.perf_counter() - started) * 1000)
        if response.stop_reason == "refusal":
            raise AIError(AIErrorCode.REFUSED, "O Claude recusou este pedido. Reformula o pedido ou usa outro modo de "
                          "IA.", technical=str(getattr(response, "stop_details", "")))
        text = "".join(block.text for block in response.content if block.type == "text").strip()
        if not text:
            raise AIError(AIErrorCode.EMPTY, "O Claude devolveu uma resposta vazia. Tenta novamente.")
        if response.stop_reason == "max_tokens" and request.json_schema is not None:
            raise AIError(AIErrorCode.INVALID_FORMAT, "A resposta do Claude ficou incompleta (limite de tokens). "
                          "Aumenta o limite nas Definições.")
        return ProviderResponse(text=text, model=getattr(response, "model", self._model) or self._model,
                                duration_ms=duration_ms)
