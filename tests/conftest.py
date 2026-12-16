"""Fixtures partilhadas. Cada teste usa uma base de dados SQLite temporária e nunca depende do Ollama."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from growth_agent.ai.demo_provider import DemoAIProvider
from growth_agent.ai.engine import AIEngine
from growth_agent.db import Database
from growth_agent.demo.seed import DEMO_PROFILE
from growth_agent.services.container import Services, build_services


@pytest.fixture(autouse=True)
def _no_real_env_file(tmp_path, monkeypatch) -> None:  # noqa: ANN001
    """Os testes nunca leem o .env real (pode ter as credenciais do LinkedIn do utilizador)."""
    monkeypatch.setenv("GROWTH_AGENT_ENV_FILE", str(tmp_path / "sem-ficheiro.env"))
    for key in ("LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET", "LINKEDIN_REDIRECT_URI", "LINKEDIN_SCOPES"):
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def db(tmp_path) -> Iterator[Database]:  # noqa: ANN001
    database = Database(tmp_path / "test.db")
    yield database
    database.dispose()


@pytest.fixture
def services(db: Database) -> Services:
    return build_services(db)


@pytest.fixture
def profile(services: Services):  # noqa: ANN201
    return services.profile.save(dict(DEMO_PROFILE))


@pytest.fixture
def engine(services: Services) -> AIEngine:
    return AIEngine(DemoAIProvider(), services.generations)


PROSPECT_DATA = {
    "company_name": "Metalúrgica Teste, Lda.",
    "sector": "Metalomecânica",
    "location": "Aveiro",
    "size_raw": "80",
    "website": "www.metalurgica-teste.example",
    "contact_name": "Ana Teste",
    "contact_role": "Diretora de Operações",
    "description": "Empresa fictícia para testes.",
    "needs": "Planeamento em folhas de cálculo e falta de integração entre sistemas.",
    "notes": "",
}


@pytest.fixture
def prospect(services: Services, profile):  # noqa: ANN001, ANN201
    return services.prospects.create(dict(PROSPECT_DATA))
