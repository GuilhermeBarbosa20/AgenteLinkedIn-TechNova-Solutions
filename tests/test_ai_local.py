"""Fornecedor local (Ollama) com respostas HTTP simuladas: indisponibilidade, timeouts e respostas inválidas."""

from __future__ import annotations

import json

import pytest
import requests

from growth_agent.ai.base import AIError, AIErrorCode, AIRequest
from growth_agent.ai.engine import AIEngine
from growth_agent.ai.local_provider import LocalAIProvider, model_is_installed, strip_think_blocks
from growth_agent.schemas.ai_outputs import TextAlternatives


class FakeResponse:
    def __init__(self, status: int = 200, payload: object | None = None, text: str = "") -> None:
        self.status_code = status
        self._payload = payload
        self.text = text or json.dumps(payload)

    def json(self) -> object:
        if self._payload is None:
            raise ValueError("sem JSON")
        return self._payload


class FakeSession:
    """Simula requests.Session: devolve as respostas ou levanta as exceções indicadas, por ordem."""

    def __init__(self, *, get: list | None = None, post: list | None = None) -> None:
        self._get = list(get or [])
        self._post = list(post or [])
        self.posted: list[dict] = []

    def _next(self, queue: list):  # noqa: ANN202
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def get(self, url, timeout=None):  # noqa: ANN001, ANN201, ARG002
        return self._next(self._get)

    def post(self, url, json=None, timeout=None):  # noqa: ANN001, ANN201, ARG002
        self.posted.append({"url": url, "json": json})
        return self._next(self._post)


def chat(content: str) -> FakeResponse:
    return FakeResponse(200, {"message": {"role": "assistant", "content": content}})


REQUEST = AIRequest(task="content.generate", prompt_version="v1", system="sistema", prompt="pedido")


def provider(session: FakeSession) -> LocalAIProvider:
    return LocalAIProvider("http://127.0.0.1:11434", "qwen2.5:7b", timeout_s=30, session=session)  # type: ignore[arg-type]


def test_ollama_not_installed_or_not_running():
    status = provider(FakeSession(get=[requests.ConnectionError("recusado")])).status()
    assert not status.available
    assert "Não foi possível ligar ao Ollama" in status.message


def test_model_not_available():
    session = FakeSession(get=[FakeResponse(200, {"models": [{"name": "llama3.2:3b"}]})])
    status = provider(session).status()
    assert not status.available
    assert "ollama pull qwen2.5:7b" in status.message
    assert status.installed_models == ("llama3.2:3b",)


def test_model_available():
    session = FakeSession(get=[FakeResponse(200, {"models": [{"name": "qwen2.5:7b"}]})])
    assert provider(session).status().available


def test_model_name_matching():
    assert model_is_installed("llama3", ["llama3:latest"])
    assert model_is_installed("qwen2.5:7b", ["qwen2.5:7b"])
    assert not model_is_installed("qwen2.5:7b", ["qwen2.5:14b"])


def test_generation_success_sends_expected_payload():
    session = FakeSession(post=[chat("Texto gerado")])
    response = provider(session).complete(REQUEST)
    assert response.text == "Texto gerado"
    payload = session.posted[0]["json"]
    assert session.posted[0]["url"].endswith("/api/chat")
    assert payload["stream"] is False
    assert payload["messages"][0]["role"] == "system"
    assert payload["options"]["num_predict"] == 1200


def test_timeout():
    with pytest.raises(AIError) as exc:
        provider(FakeSession(post=[requests.Timeout()])).complete(REQUEST)
    assert exc.value.code == AIErrorCode.TIMEOUT
    assert exc.value.retryable


def test_connection_lost_during_generation():
    with pytest.raises(AIError) as exc:
        provider(FakeSession(post=[requests.ConnectionError()])).complete(REQUEST)
    assert exc.value.code == AIErrorCode.NOT_RUNNING


def test_model_missing_on_generation():
    with pytest.raises(AIError) as exc:
        provider(FakeSession(post=[FakeResponse(404, {"error": "model not found"})])).complete(REQUEST)
    assert exc.value.code == AIErrorCode.MODEL_MISSING


def test_http_error_does_not_expose_details():
    with pytest.raises(AIError) as exc:
        provider(FakeSession(post=[FakeResponse(500, {"error": "stack trace interno"})])).complete(REQUEST)
    assert exc.value.code == AIErrorCode.HTTP_ERROR
    assert "stack trace" not in exc.value.user_message


def test_empty_response():
    with pytest.raises(AIError) as exc:
        provider(FakeSession(post=[chat("   ")])).complete(REQUEST)
    assert exc.value.code == AIErrorCode.EMPTY


def test_non_json_response():
    with pytest.raises(AIError) as exc:
        provider(FakeSession(post=[FakeResponse(200, None, text="<html>")])).complete(REQUEST)
    assert exc.value.code == AIErrorCode.INVALID_FORMAT


def test_think_blocks_are_removed():
    assert strip_think_blocks("<think>raciocínio</think>Resposta") == "Resposta"
    session = FakeSession(post=[chat("<think>x</think>Final")])
    assert provider(session).complete(REQUEST).text == "Final"


def test_non_local_url_is_rejected():
    with pytest.raises(ValueError, match="endereços locais"):
        LocalAIProvider("http://exemplo.com:11434", "qwen2.5:7b")


def test_invalid_json_is_retried_once_then_succeeds(services):
    valid = json.dumps({"alternatives": ["Versão A", "Versão B", "Versão C"]})
    session = FakeSession(post=[chat("isto não é JSON"), chat(valid)])
    engine = AIEngine(provider(session), services.generations)
    result = engine.structured(REQUEST, TextAlternatives)
    assert result.data.alternatives == ["Versão A", "Versão B", "Versão C"]
    assert "format" in session.posted[0]["json"]
    assert "não cumpria o formato" in session.posted[1]["json"]["messages"][1]["content"]
    summary = services.generations.quality_summary()[0]
    assert summary.calls == 1 and summary.failures == 0


def test_invalid_json_twice_raises_and_is_logged(services):
    session = FakeSession(post=[chat("{"), chat('{"alternatives": []}')])
    engine = AIEngine(provider(session), services.generations)
    with pytest.raises(AIError) as exc:
        engine.structured(REQUEST, TextAlternatives)
    assert exc.value.code == AIErrorCode.INVALID_FORMAT
    assert "Nada foi guardado" in exc.value.user_message
    summary = services.generations.quality_summary()[0]
    assert summary.failures == 1


def test_json_inside_code_fence_is_accepted(services):
    fenced = '```json\n{"alternatives": ["A", "B"]}\n```'
    engine = AIEngine(provider(FakeSession(post=[chat(fenced)])), services.generations)
    assert engine.structured(REQUEST, TextAlternatives).data.alternatives == ["A", "B"]


def test_failure_is_logged_without_prompt_content(services, db):
    engine = AIEngine(provider(FakeSession(post=[requests.Timeout()])), services.generations)
    with pytest.raises(AIError):
        engine.text(REQUEST)
    from growth_agent.db.models import AIGeneration

    with db.session() as s:
        row = s.query(AIGeneration).one()
    assert row.success is False
    assert row.error_code == "timeout"
    assert not hasattr(row, "prompt")


@pytest.mark.ollama
def test_real_ollama_if_available():  # pragma: no cover — só corre com o Ollama real (pytest -m ollama)
    real = LocalAIProvider("http://127.0.0.1:11434", "qwen2.5:7b")
    status = real.status()
    if not status.available:
        pytest.skip(status.message)
    assert real.complete(REQUEST).text
