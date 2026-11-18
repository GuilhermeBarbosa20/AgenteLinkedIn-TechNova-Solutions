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


# --- Casos encontrados na avaliação com o modelo real (qwen2.5:7b, prompts v1) -------------------

def test_invented_sender_name_is_flagged():
    assert qc.invented_sender("Olá Nuno,\n\nSou a Ana da TechNova. sou o João.", "TechNova") == ["Ana", "João"]
    assert qc.invented_sender("Sou a consultora responsável.", "") == []
    assert qc.invented_sender("Sou o Rui da TechNova.", "assinar como Rui") == []
    report = qc.check_message("Sou a Ana da TechNova.", context="", char_limit=1000, has_contact_history=False)
    assert any(w.kind == "sender" for w in report.warnings)


def test_offers_not_in_profile_are_flagged():
    assert qc.unsupported_offers("Peça já um diagnóstico gratuito, sem custos!", "perfil") == ["gratuito", "sem custos"]
    assert qc.unsupported_offers("Diagnóstico gratuito.", "Oferecemos diagnóstico gratuito") == []


def test_english_fragments_are_flagged():
    assert qc.english_words("Reaching a broader audience and increasing brand awareness.")
    assert qc.english_words("A equipa usa o ERP e o CRM para gerir clientes.") == []


def test_more_familiarity_and_ptbr_terms():
    assert qc.false_familiarity("Ajudamos com os registos de entregas que mencionou.") == ["que mencionou"]
    terms = dict(qc.ptbr_terms("Vamos compartilhar cases para aumentar o engajamento."))
    assert {"compartilhar", "cases", "engajamento"} <= set(terms)


def test_check_strategy_reports_language_but_allows_recommended_initiatives():
    report = qc.check_strategy("Compartilhar cases. Organizar webinars gratuitos. Reaching the audience and brand.",
                               context="perfil")
    kinds = {w.kind for w in report.warnings}
    assert {"ptbr", "english"} <= kinds
    assert "offers" not in kinds  # recomendar uma iniciativa gratuita é legítimo numa estratégia interna


def test_markdown_in_post_is_flagged():
    report = qc.check_post("**Chamada para ação**: contacte-nos.", context="", char_limit=3000, max_hashtags=3)
    assert any(w.kind == "markdown" for w in report.warnings)


def test_assistant_contradiction_is_detected():
    from growth_agent.services.assistant_service import consistency_warnings

    sources = [{"name": "overdue_followups", "text": "- A · seguimento (EM ATRASO há 2 dia(s))\n- B (EM ATRASO há 1 dia(s))"}]
    assert consistency_warnings("Nenhuma oportunidade está em atraso.", sources)
    assert consistency_warnings("Há 2 seguimentos em atraso: A e B.", sources) == []
    assert consistency_warnings("Não há nada em atraso.", [{"name": "overdue_followups", "text": "Não há."}]) == []
