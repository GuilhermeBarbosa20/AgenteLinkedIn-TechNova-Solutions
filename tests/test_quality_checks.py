"""Verificações determinísticas dos textos gerados."""

from __future__ import annotations

from growth_agent.services import quality_checks as qc


def test_unsupported_numbers_are_flagged():
    text = "Reduzimos os custos em 35% e já ajudámos 120 empresas em 2024."
    assert qc.unsupported_numbers(text, context="") == ["35%", "120", "2024"]


def test_numbers_present_in_context_are_accepted():
    assert qc.unsupported_numbers("Somos uma equipa de 45 pessoas.", context="Equipa com 45 colaboradores") == []


def test_structural_numbers_are_ignored():
    text = "1. Primeiro passo\n2) Segundo passo\nDiapositivo 3: final\n5 dicas práticas\nConversa de 20 minutos"
    assert qc.unsupported_numbers(text, context="") == []


def test_ptbr_terms_are_detected():
    hits = dict(qc.ptbr_terms("Você pode contatar a nossa equipe pelo celular. Estamos fazendo o registro."))
    assert {"você", "equipe", "celular", "registro", "contatar"} <= set(hits)
    assert any("fazendo" in term for term in hits)


def test_pt_pt_text_has_no_ptbr_warnings():
    assert qc.ptbr_terms("A nossa equipa está a desenvolver o registo de contactos no telemóvel.") == []


def test_false_familiarity():
    assert qc.false_familiarity("Olá, como falámos na semana passada…") == ["como falámos"]
    assert qc.false_familiarity("Olá, sou da TechNova.") == []


def test_check_post_limits():
    text = "Texto " * 10 + "#a #b #c #d " + "🚀" * 6
    report = qc.check_post(text, context="", char_limit=20, max_hashtags=3)
    kinds = {w.kind for w in report.warnings}
    assert {"hashtags", "emojis", "length"} <= kinds
    assert report.hashtags == 4


def test_check_message_familiarity_only_without_history():
    text = "Na sequência da nossa conversa, envio a proposta."
    without = qc.check_message(text, context="", char_limit=1000, has_contact_history=False)
    with_history = qc.check_message(text, context="", char_limit=1000, has_contact_history=True)
    assert any(w.kind == "familiarity" for w in without.warnings)
    assert not any(w.kind == "familiarity" for w in with_history.warnings)
