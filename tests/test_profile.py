"""Perfil empresarial: criação, atualização, validação e completude."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from growth_agent.db.models import CompanyProfile
from growth_agent.demo.seed import DEMO_PROFILE
from growth_agent.services.errors import NotFound, ValidationFailed


def test_create_and_read_profile(services):
    saved = services.profile.save(dict(DEMO_PROFILE))
    loaded = services.profile.get()
    assert loaded is not None
    assert loaded.id == saved.id
    assert loaded.name == "TechNova Solutions"
    assert loaded.target_sizes == ["small", "medium"]


def test_update_keeps_a_single_profile(services, db):
    services.profile.save(dict(DEMO_PROFILE))
    services.profile.save({**DEMO_PROFILE, "name": "TechNova Atualizada", "tone": "Direto"})
    with db.session() as s:
        assert s.scalar(select(func.count(CompanyProfile.id))) == 1
    profile = services.profile.get()
    assert profile.name == "TechNova Atualizada"
    assert profile.tone == "Direto"


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"name": ""}, "«Nome da empresa» deve ter pelo menos 2 caracteres."),
        ({"description": "curta"}, "«Descrição do negócio» deve ter pelo menos 20 caracteres."),
        ({"name": "x" * 121}, "«Nome da empresa» não pode ter mais de 120 caracteres."),
        ({"target_sectors": []}, "Indica pelo menos 1 valor(es) em «Setores-alvo»."),
        ({"target_sizes": ["gigante"]}, "«Dimensão das empresas pretendidas» tem um valor inválido."),
    ],
)
def test_profile_validation_messages_in_portuguese(services, changes, expected):
    with pytest.raises(ValidationFailed) as exc:
        services.profile.save({**DEMO_PROFILE, **changes})
    assert expected in exc.value.messages


def test_missing_required_field(services):
    data = dict(DEMO_PROFILE)
    del data["target_audience"]
    with pytest.raises(ValidationFailed) as exc:
        services.profile.save(data)
    assert "«Público-alvo» é obrigatório." in exc.value.messages


def test_lists_are_cleaned_and_deduplicated(services):
    profile = services.profile.save({**DEMO_PROFILE, "target_roles": [" CEO ", "ceo", "", "Diretor de Operações"]})
    assert profile.target_roles == ["CEO", "Diretor de Operações"]


def test_control_characters_are_removed(services):
    profile = services.profile.save({**DEMO_PROFILE, "name": "Tech\x07Nova"})
    assert profile.name == "TechNova"


def test_completeness_reports_missing_optional_fields(services):
    assert services.profile.completeness(None)[0] == 0
    profile = services.profile.save(dict(DEMO_PROFILE))
    pct, missing = services.profile.completeness(profile)
    assert 90 <= pct < 100
    assert missing == ["Principais concorrentes"]


def test_require_without_profile_raises(services):
    with pytest.raises(NotFound):
        services.profile.require()


def test_icp_is_built_from_profile(services):
    profile = services.profile.save(dict(DEMO_PROFILE))
    icp = services.profile.icp(profile)
    assert "Metalomecânica" in icp.sectors
    assert icp.regions == ["Norte", "Centro"]
    assert "folhas de cálculo" in icp.needs_reference
