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


# --- Experiência anterior não sustentada --------------------------------------------------------

def _claims(text: str, context: str = "", recipient: str = "") -> list[tuple[str, str, bool, bool]]:
    return [(c.phrase, c.name, c.about_recipient, c.mention)
            for c in qc.unsupported_experience(text, context, recipient=recipient)]


def test_claim_of_past_work_with_the_recipient_is_flagged():
    # Frase real da avaliação v6 (qwen2.5:7b): o nome está no contexto porque é o destinatário
    text = ("Muitas empresas de logística enfrentam desafios como a integração entre sistemas de armazém e "
            "faturação, algo que já resolvemos para a Transluz Logística. Gostaríamos de conversar.")
    claims = _claims(text, context="Transluz Logística, S.A. Logística", recipient="Transluz Logística, S.A.")
    assert claims == [("já resolvemos para a Transluz Logística", "Transluz Logística", True, False)]
    assert _claims("Olá, Teste. Já trabalhámos juntos em 2023.", recipient="Empresa Teste")[0][2] is True
    assert _claims("Implementámos para a Vougametal um sistema.", context="Vougametal Componentes",
                   recipient="Vougametal Componentes, Lda.")[0][2] is True


def test_named_client_must_exist_in_the_data():
    assert _claims("Ajudámos a LogisticaSoluções a reduzir erros de faturação.", context="TechNova PME") == [
        ("Ajudámos a LogisticaSoluções", "LogisticaSoluções", False, False)]
    assert _claims("Ajudámos a Fábrica Lusa a reduzir erros.", context="Clientes: Fábrica Lusa") == []
    # Perfil pessoal: experiência numa empresa que não consta do perfil
    assert _claims("Trabalhei na Sonae durante três anos.", context="Analista de dados")[0][1] == "Sonae"
    assert _claims("Trabalhei na Sonae durante três anos.", context="Experiência: Sonae (analista)") == []


def test_invented_company_presented_as_a_real_case_is_flagged():
    # Frase real da avaliação v1
    text = "Numa manhã típica, a equipa da PME LogisticaSoluções enfrenta uma série de tarefas manuais."
    assert _claims(text, context="TechNova Solutions PME")[0][1:] == ("PME LogisticaSoluções", False, True)
    assert _claims("Na empresa TechNova Solutions acompanhamos cada projeto.", context="TechNova Solutions") == []
    # Falso positivo encontrado na avaliação de 19/11: o nome do destinatário começa por «Empresa»
    assert _claims("Gostaríamos de apoiar a Empresa Teste de Injeção nesse processo.",
                   recipient="Empresa Teste de Injeção") == []


def test_generic_experience_claims_need_support_in_the_data():
    assert [c[0] for c in _claims("Temos casos de sucesso e clientes como grandes grupos.")] == [
        "casos de sucesso", "clientes como"]
    assert _claims("Já ajudámos várias PME do Norte.", context="Já ajudámos mais de 20 PME") == []
    assert _claims("Já ajudámos várias PME do Norte.", context="Ajudamos PME a digitalizar")  # presente ≠ passado


def test_present_tense_and_generic_terms_are_not_claims():
    text = ("Ajudamos PME a digitalizar processos. Desenvolvemos software à medida para PME industriais. "
            "Integrámos no ERP os registos de produção. Trabalhamos com equipas de operações.")
    assert _claims(text) == []
    # O nome do cliente não continua na linha seguinte
    assert _claims("algo que já resolvemos para a Transluz\nGostaríamos de falar")[0][1] == "Transluz"


def test_experience_warning_in_messages_and_posts():
    message = qc.check_message("Olá, Nuno. Algo que já resolvemos para a Transluz Logística.",
                               context="Transluz Logística, S.A.", char_limit=1000, has_contact_history=False,
                               recipient="Transluz Logística, S.A.")
    warning = next(w for w in message.warnings if w.kind == "experience")
    assert "próprio destinatário" in warning.message
    post = qc.check_post("Ajudámos a LogisticaSoluções a poupar tempo.", context="TechNova", char_limit=3000,
                         max_hashtags=3)
    assert any(w.kind == "experience" and "LogisticaSoluções" in w.message for w in post.warnings)
    # A estratégia pode recomendar «casos de sucesso» (documento interno)
    assert not any(w.kind == "experience" for w in qc.check_strategy("Partilhar casos de sucesso.",
                                                                     context="").warnings)
