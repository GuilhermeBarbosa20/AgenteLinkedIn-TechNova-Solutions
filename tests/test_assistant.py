"""Assistente central: encaminhamento determinístico, só leitura e registo das fontes."""

from __future__ import annotations

import pytest

from growth_agent.services.assistant_service import route
from growth_agent.services.data_management import table_counts
from growth_agent.services.errors import ValidationFailed


@pytest.mark.parametrize(
    ("question", "expected"),
    [("Que conteúdos devo publicar esta semana?", "upcoming_posts"),
     ("Quais são os potenciais clientes mais relevantes?", "top_prospects"),
     ("Que oportunidades precisam de acompanhamento?", "overdue_followups"),
     ("Qual é o meu público-alvo prioritário?", "icp"),
     ("Como posso melhorar esta mensagem comercial?", "recent_messages")],
)
def test_router(question, expected):
    assert expected in route(question)


def test_router_default():
    assert route("Olá") == ["strategy", "pipeline"]


def test_ask_uses_internal_data_and_stores_sources(services, prospect, engine):
    convo = services.assistant.new_conversation()
    answer = services.assistant.ask(engine, convo.id, "Quais são os potenciais clientes mais relevantes?")
    assert "Metalúrgica Teste, Lda." in answer.text
    assert "Potenciais clientes com maior pontuação" in [s["label"] for s in answer.sources]
    messages = services.assistant.messages_of(convo.id)
    assert [m.role for m in messages] == ["user", "assistant"]
    assert messages[1].sources == answer.sources
    top = next(s for s in messages[1].sources if s["name"] == "top_prospects")
    assert "Metalúrgica Teste, Lda." in top["text"]  # dados exatos guardados, não só o nome da fonte
    assert services.assistant.conversations()[0].title.startswith("Quais são")


AI_TABLES = {"ai_conversation", "ai_message", "ai_generation"}


def _business_counts(db) -> dict[str, int]:  # noqa: ANN001
    return {table: n for table, n in table_counts(db).items() if table not in AI_TABLES}


def test_assistant_is_read_only(services, prospect, engine, db):
    before = _business_counts(db)
    convo = services.assistant.new_conversation()
    for question in ("Que oportunidades precisam de acompanhamento?", "Que conteúdos devo publicar esta semana?",
                     "Como posso melhorar a minha estratégia B2B?"):
        services.assistant.ask(engine, convo.id, question)
    assert _business_counts(db) == before


def test_assistant_states_missing_data(services, profile, engine):
    convo = services.assistant.new_conversation()
    answer = services.assistant.ask(engine, convo.id, "Que oportunidades precisam de acompanhamento?")
    assert "Ainda não há oportunidades" in answer.text or "Não há seguimentos em atraso" in answer.text


def test_empty_or_long_question_is_rejected(services, profile, engine):
    convo = services.assistant.new_conversation()
    with pytest.raises(ValidationFailed):
        services.assistant.ask(engine, convo.id, "   ")
    with pytest.raises(ValidationFailed):
        services.assistant.ask(engine, convo.id, "x" * 2000)


def test_delete_conversation(services, profile):
    convo = services.assistant.new_conversation()
    services.assistant.delete_conversation(convo.id)
    assert services.assistant.conversations() == []
