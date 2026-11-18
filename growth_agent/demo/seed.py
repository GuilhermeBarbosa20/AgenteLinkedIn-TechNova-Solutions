"""Dados de demonstração — TOTALMENTE FICTÍCIOS.

Empresa, potenciais clientes, contactos e métricas foram inventados para demonstrar a aplicação.
Os websites usam o domínio reservado ``.example`` (RFC 2606) e as datas são relativas ao dia da
reposição, para que o calendário e os gráficos façam sentido em qualquer dia da apresentação.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select

from growth_agent.ai.demo_responses import _build_post, message_generate, strategy
from growth_agent.ai.prompts.common import profile_variables
from growth_agent.constants import (
    STAGE_LABELS,
    CompanySize,
    InteractionKind,
    MessageStatus,
    MessageType,
    OpportunityStage,
    PostLength,
    PostStatus,
    PostType,
)
from growth_agent.db import Database
from growth_agent.db.models import (
    CommercialMessage,
    CompanyProfile,
    ContentPost,
    Interaction,
    LeadScore,
    LinkedInPost,
    MarketingStrategy,
    NetworkContact,
    Opportunity,
    OpportunityHistory,
    PostMetric,
    Prospect,
)
from growth_agent.schemas.ai_outputs import MarketingStrategyOutput
from growth_agent.services import scoring
from growth_agent.services.profile_service import ProfileService
from growth_agent.utils.dates import LOCAL_TZ, today_local
from growth_agent.utils.text import extract_domain, normalize_company_name

DEMO_PROFILE = {
    "name": "TechNova Solutions",
    "sector": "Tecnologia",
    "description": (
        "Empresa fictícia criada para demonstração. Consultora tecnológica que ajuda PME portuguesas a "
        "digitalizar e automatizar processos, com projetos por fases e acompanhamento próximo."
    ),
    "products_services": (
        "Desenvolvimento de software à medida; Automatização de processos; Consultoria tecnológica; "
        "Soluções empresariais com IA"
    ),
    "value_proposition": (
        "Projetos de digitalização com âmbito claro e entregas quinzenais, pensados para PME sem equipa de "
        "informática dedicada."
    ),
    "competitive_advantages": (
        "Equipa multidisciplinar; metodologia por fases; integração com sistemas já existentes (ERP e folhas de "
        "cálculo); linguagem não técnica"
    ),
    "geographic_market": "Portugal continental, com foco nas regiões Norte e Centro",
    "target_audience": (
        "PME industriais, de logística e de distribuição com 10 a 249 colaboradores que ainda dependem de "
        "processos manuais"
    ),
    "target_sectors": ["Indústria transformadora", "Metalomecânica", "Logística e transportes", "Agroalimentar",
                       "Retalho e comércio"],
    "target_sizes": [CompanySize.SMALL.value, CompanySize.MEDIUM.value],
    "target_regions": ["Norte", "Centro"],
    "target_roles": ["Diretor de Operações", "Diretor de Informática", "Gestor de Transformação Digital",
                     "Administrador"],
    "commercial_goals": (
        "Marcar reuniões de diagnóstico com decisores de PME industriais; posicionar a TechNova como referência "
        "em automatização de processos para PME."
    ),
    "tone": "Profissional",
    "post_language": "Português (Portugal)",
    "customer_pains": (
        "Processos manuais e repetitivos; dados dispersos em folhas de cálculo; falta de integração entre "
        "sistemas; pouca visibilidade sobre a produção; dificuldade em encontrar talento técnico"
    ),
    "competitors": "",
}

# (nome, setor, localização, dimensão, website, contacto, cargo, descrição, necessidades, notas, dias atrás)
DEMO_PROSPECTS: list[tuple[str, ...]] = [
    ("Vougametal Componentes, Lda.", "Metalomecânica", "Aveiro", "120", "www.vougametal.example",
     "Rita Almeida", "Diretora de Operações", "Fabrico de componentes metálicos para a indústria automóvel.",
     "Planeamento da produção feito em folhas de cálculo; falta de visibilidade sobre o estado das encomendas.",
     "Contacto fictício de demonstração.", "54"),
    ("Transluz Logística, S.A.", "Logística e transportes", "Porto", "85", "www.transluz-logistica.example",
     "Nuno Carvalho", "Diretor de Informática", "Operador logístico com armazéns no Norte.",
     "Integração entre o sistema de armazém e a faturação; registos manuais de entregas.",
     "Contacto fictício de demonstração.", "52"),
    ("Agroserra Alimentar, Lda.", "Agroalimentar", "Viseu", "40", "www.agroserra.example",
     "Sofia Martins", "Gestora de Qualidade", "Transformação de produtos hortícolas.",
     "Rastreabilidade de lotes registada em papel.", "", "45"),
    ("Clínica Horizonte Azul", "Saúde", "Lisboa", "30", "www.horizonteazul-clinica.example",
     "Pedro Sousa", "Administrador", "Clínica de medicina dentária.",
     "Marcações por telefone e lembretes manuais.", "Fora do perfil de cliente ideal.", "42"),
    ("Têxteis Cávado Moda", "Têxtil e vestuário", "Braga", "210", "www.cavadomoda.example",
     "", "", "Confeção de vestuário para marcas próprias.", "", "Faltam dados de contacto e necessidades.", "35"),
    ("Construções Mondego Norte", "Construção", "Coimbra", "260", "www.mondegonorte.example",
     "Carlos Ribeiro", "Diretor Financeiro", "Construção civil e obras públicas.",
     "Controlo de custos de obra disperso em vários ficheiros.", "", "30"),
    ("Distribuidora Atlântico Sul", "Retalho e comércio", "Faro", "60", "www.atlanticosul.example",
     "Inês Gomes", "Diretora-Geral", "Distribuição de produtos alimentares ao retalho.",
     "Encomendas recebidas por email e introduzidas à mão no ERP.", "", "58"),
    ("Pneumáticos Lis Indústria", "Indústria transformadora", "Leiria", "150", "www.pneumaticoslis.example",
     "Hugo Ferreira", "Responsável de Transformação Digital", "Fabrico de componentes em borracha.",
     "Automatizar relatórios de produção e integrar máquinas com o sistema de gestão.", "", "24"),
    ("Cerâmicas Ribeira Velha", "Indústria transformadora", "Aveiro", "8", "www.ribeiravelha-ceramicas.example",
     "Marta Lopes", "Sócia-gerente", "Produção artesanal de cerâmica decorativa.",
     "Orçamentos demorados para clientes de exportação.", "", "12"),
    ("Frescos do Tâmega", "Agroalimentar", "Amarante, Porto", "", "www.frescostamega.example",
     "João Pinto", "Diretor de Operações", "Produção e distribuição de frescos.",
     "Gestão de stocks e validades feita manualmente; dados dispersos entre armazém e loja.", "", "9"),
]

# empresa -> (fase, dias até ao seguimento ou None, próxima ação, valor estimado, motivo de perda, dias desde o fecho)
DEMO_OPPORTUNITIES: dict[str, tuple] = {
    "Vougametal Componentes, Lda.": (OpportunityStage.MEETING, 3, "Preparar a agenda da reunião de diagnóstico",
                                     18000.0, "", None),
    "Transluz Logística, S.A.": (OpportunityStage.PROPOSAL, -2, "Confirmar a receção da proposta", 32000.0, "", None),
    "Pneumáticos Lis Indústria": (OpportunityStage.INTERESTED, 5, "Enviar exemplos de relatórios automatizados",
                                  15000.0, "", None),
    "Frescos do Tâmega": (OpportunityStage.CONTACTED, -1, "Fazer seguimento da primeira mensagem", None, "", None),
    "Cerâmicas Ribeira Velha": (OpportunityStage.QUALIFIED, 7, "Preparar mensagem de apresentação", None, "", None),
    "Agroserra Alimentar, Lda.": (OpportunityStage.IDENTIFIED, None, "Confirmar o decisor para sistemas", None, "", None),
    "Clínica Horizonte Azul": (OpportunityStage.LOST, None, "", None, "Sem necessidade real", 20),
    "Distribuidora Atlântico Sul": (OpportunityStage.WON, None, "Planear o arranque do projeto", 12000.0, "", 10),
}

# empresa -> [(dias atrás, tipo, resumo)]
DEMO_INTERACTIONS: dict[str, list[tuple[int, InteractionKind, str]]] = {
    "Vougametal Componentes, Lda.": [
        (40, InteractionKind.MESSAGE, "Apresentação inicial enviada manualmente pelo LinkedIn."),
        (30, InteractionKind.CALL, "Chamada de 15 minutos: interesse no planeamento da produção."),
        (10, InteractionKind.EMAIL, "Confirmada a data da reunião de diagnóstico."),
    ],
    "Transluz Logística, S.A.": [
        (50, InteractionKind.MESSAGE, "Apresentação inicial enviada manualmente."),
        (42, InteractionKind.CALL, "Chamada de qualificação com o diretor de informática."),
        (35, InteractionKind.MEETING, "Reunião de levantamento de necessidades."),
        (21, InteractionKind.MEETING, "Apresentação da abordagem por fases."),
        (12, InteractionKind.EMAIL, "Proposta enviada por email."),
    ],
    "Pneumáticos Lis Indústria": [
        (20, InteractionKind.MESSAGE, "Apresentação inicial enviada manualmente."),
        (8, InteractionKind.CALL, "Pediu exemplos de relatórios de produção automatizados."),
    ],
    "Distribuidora Atlântico Sul": [
        (55, InteractionKind.MESSAGE, "Apresentação inicial enviada manualmente."),
        (45, InteractionKind.MEETING, "Reunião de diagnóstico."),
        (28, InteractionKind.MEETING, "Apresentação da proposta."),
        (10, InteractionKind.EMAIL, "Adjudicação confirmada por email."),
    ],
    "Clínica Horizonte Azul": [
        (35, InteractionKind.MESSAGE, "Apresentação inicial enviada manualmente."),
        (21, InteractionKind.CALL, "Sem necessidade neste momento; fora do perfil de cliente ideal."),
    ],
    "Cerâmicas Ribeira Velha": [
        (3, InteractionKind.NOTE, "Empresa identificada numa feira do setor (dados fictícios)."),
    ],
}

# (título, tipo, objetivo, pilar, estado, dias até à data planeada, dias desde a criação, tema, métricas)
DEMO_POSTS: list[tuple] = [
    ("Sinais de que um processo deve ser automatizado", PostType.EDUCATIONAL, "Educar o público",
     "Guias práticos", PostStatus.PUBLISHED, -12, 50, "Sinais de que um processo deve ser automatizado",
     (840, 31, 6)),
    ("Da folha de cálculo ao sistema integrado", PostType.CAROUSEL, "Educar o público", "Como fazemos",
     PostStatus.PUBLISHED, -5, 40, "Da folha de cálculo ao sistema integrado", (1120, 44, 9)),
    ("Perguntas antes de contratar software à medida", PostType.TIP, "Reforçar autoridade", "Guias práticos",
     PostStatus.SCHEDULED, 2, 25, "Perguntas antes de contratar software à medida", None),
    ("IA aplicada a PME: onde faz sentido começar", PostType.THOUGHT_LEADERSHIP, "Reforçar autoridade",
     "Problemas do dia a dia", PostStatus.SCHEDULED, 6, 18, "Inteligência artificial aplicada a PME", None),
    ("Bastidores: como organizamos um projeto por fases", PostType.STORYTELLING, "Gerar notoriedade",
     "Bastidores da equipa", PostStatus.APPROVED, 9, 10, "Projetos por fases", None),
    ("Erros comuns em projetos de digitalização", PostType.AUTHORITY, "Reforçar autoridade",
     "Problemas do dia a dia", PostStatus.IN_REVIEW, 13, 7, "Erros comuns em projetos de digitalização", None),
    ("Mês da automatização — anúncio", PostType.NEWS, "Gerar contactos comerciais", "Como fazemos",
     PostStatus.DRAFT, None, 3, "Mês da automatização", None),
    ("Convite para sessão de esclarecimento (antiga)", PostType.COMMERCIAL, "Gerar contactos comerciais",
     "Como fazemos", PostStatus.ARCHIVED, None, 60, "Sessão de esclarecimento sobre automatização", None),
]

# Publicações «importadas» do LinkedIn (FICTÍCIAS): dias atrás, texto, impressões, interações
DEMO_LINKEDIN_POSTS: list[tuple[int, str, int, int]] = [
    (68, "Três sinais de que um processo deve ser automatizado. #Automatização #PME", 1420, 61),
    (64, "Porque é que a digitalização falha quando começa pela ferramenta. #TransformaçãoDigital", 980, 33),
    (57, "Checklist: antes de contratar software à medida. #PME #SoftwareÀMedida", 1650, 74),
    (51, "Bastidores: como organizamos um projeto por fases. #Equipa", 610, 19),
    (44, "Da folha de cálculo ao sistema integrado, em 5 passos. #Automatização #Indústria", 2210, 96),
    (38, "IA aplicada a PME: onde faz sentido começar (e onde não). #IA #PME", 1890, 88),
    (30, "Novidade: novo serviço de integração de sistemas. #TransformaçãoDigital", 540, 14),
    (23, "Erros comuns em projetos de digitalização. #Automatização #Indústria", 1730, 79),
    (17, "Como medir o tempo perdido em tarefas manuais. #PME #Produtividade", 1310, 52),
    (9, "Uma opinião: a tecnologia é o meio, não o objetivo. #TransformaçãoDigital", 870, 27),
]

# Ligações de 1.º grau «importadas» (FICTÍCIAS): nome, empresa, cargo, dias desde a ligação
DEMO_NETWORK: list[tuple[str, str, str, int]] = [
    ("Beatriz Couto", "Moldes Atlântico (fictícia)", "Diretora de Operações", 400),
    ("Tiago Ramos", "LogiNorte Transportes (fictícia)", "Diretor de Informática", 250),
    ("Carla Mendes", "Agro Douro Alimentar (fictícia)", "Gestora de Transformação Digital", 180),
    ("Ricardo Neves", "Metalúrgica Serra (fictícia)", "Administrador", 900),
    ("Joana Pires", "Consultora Independente", "Consultora de Marketing", 60),
    ("André Faria", "Têxteis do Ave (fictícia)", "Diretor Financeiro", 330),
    ("Mariana Lopes", "Clínica Boa Saúde (fictícia)", "Diretora Clínica", 500),
    ("Pedro Antunes", "Componentes Lis (fictícia)", "Diretor de Produção", 120),
    ("Sara Monteiro", "Distribuição Centro (fictícia)", "Responsável de Compras", 45),
    ("Hugo Teixeira", "Software Aberto (fictícia)", "Programador Sénior", 700),
    ("Luísa Correia", "Indústria Vouga (fictícia)", "Diretora de Operações", 30),
    ("Nuno Barros", "Universidade (fictícia)", "Professor Auxiliar", 1200),
]


def _at(day: date, hour: int = 10) -> datetime:
    """Data/hora local convertida para UTC sem fuso (formato da base de dados)."""
    local = datetime.combine(day, time(hour, 0), tzinfo=LOCAL_TZ)
    return local.astimezone(UTC).replace(tzinfo=None)


def is_seeded(db: Database) -> bool:
    with db.session() as s:
        return bool(s.scalar(select(func.count(CompanyProfile.id))))


def seed_demo_data(db: Database, *, today: date | None = None) -> None:
    today = today or today_local()
    with db.session() as s:
        profile = CompanyProfile(**DEMO_PROFILE)
        profile.created_at = _at(today - timedelta(days=60))
        s.add(profile)
        s.flush()
        context = ProfileService.as_context(profile)
        variables = profile_variables(context)

        strategy_data = MarketingStrategyOutput.model_validate(strategy(variables))
        s.add(MarketingStrategy(profile_id=profile.id, version=1, is_active=True,
                                content=strategy_data.model_dump(mode="json"), provider="demo",
                                model="respostas-predefinidas", prompt_version="strategy-v1",
                                created_at=_at(today - timedelta(days=55))))

        for title, ptype, objective, pillar, status, planned, created, topic, metrics in DEMO_POSTS:
            planned_date = today + timedelta(days=planned) if planned is not None else None
            text = _build_post({**variables, "topic": topic, "post_type": ptype, "length": PostLength.MEDIUM,
                                "objective": objective})
            post = ContentPost(
                title=title, content=text, post_type=ptype, objective=objective, pillar=pillar, status=status,
                planned_date=planned_date,
                published_date=planned_date if status == PostStatus.PUBLISHED else None,
                provider="demo", model="respostas-predefinidas", prompt_version="content-v1",
                created_at=_at(today - timedelta(days=created)),
                updated_at=_at(today - timedelta(days=max(0, created - 2))),
            )
            s.add(post)
            s.flush()
            if metrics and planned_date is not None:
                impressions, reactions, comments = metrics
                s.add(PostMetric(post_id=post.id, recorded_on=min(today, planned_date + timedelta(days=3)),
                                 impressions=impressions, reactions=reactions, comments=comments))

        icp = ProfileService.icp(profile)
        weights = dict(scoring.DEFAULT_SCORING_WEIGHTS)
        prospects: dict[str, Prospect] = {}
        for (name, sector, location, size, website, contact, role, description, needs, notes, ago) in DEMO_PROSPECTS:
            size_cat = scoring.parse_company_size(size)
            created_at = _at(today - timedelta(days=int(ago)))
            prospect = Prospect(
                company_name=name, normalized_name=normalize_company_name(name), website=website,
                domain=extract_domain(website), sector=sector, location=location, size_raw=size,
                size_category=size_cat.value if size_cat else None, contact_name=contact, contact_role=role,
                description=description, needs=needs, notes=notes, source="demo",
                created_at=created_at, updated_at=created_at,
            )
            s.add(prospect)
            s.flush()
            result = scoring.score_prospect(
                scoring.ProspectFacts(sector, prospect.size_category, location, role, needs), icp, weights)
            s.add(LeadScore(prospect_id=prospect.id, total=result.total, completeness=result.completeness,
                            breakdown=result.breakdown(), weights=weights, created_at=created_at))
            prospects[name] = prospect

        opportunities: dict[str, Opportunity] = {}
        for name, (stage, follow, action, value, lost_reason, closed_ago) in DEMO_OPPORTUNITIES.items():
            prospect = prospects[name]
            closed_at = _at(today - timedelta(days=closed_ago)) if closed_ago is not None else None
            opp = Opportunity(
                prospect_id=prospect.id, stage=stage, next_action=action,
                follow_up_date=today + timedelta(days=follow) if follow is not None else None,
                estimated_value=value, lost_reason=lost_reason, notes="Oportunidade fictícia de demonstração.",
                created_at=prospect.created_at, updated_at=closed_at or prospect.created_at,
                stage_changed_at=closed_at or prospect.created_at, closed_at=closed_at,
            )
            s.add(opp)
            s.flush()
            s.add(OpportunityHistory(opportunity_id=opp.id, field="created", old_value="",
                                     new_value="Identificado", changed_at=prospect.created_at))
            if stage != OpportunityStage.IDENTIFIED:
                s.add(OpportunityHistory(opportunity_id=opp.id, field="stage", old_value="Identificado",
                                         new_value=_stage_label(stage), changed_at=closed_at or prospect.created_at))
            opportunities[name] = opp

        for name, items in DEMO_INTERACTIONS.items():
            for ago, kind, summary in items:
                s.add(Interaction(prospect_id=prospects[name].id, opportunity_id=opportunities[name].id, kind=kind,
                                  occurred_on=today - timedelta(days=ago), summary=summary,
                                  created_at=_at(today - timedelta(days=ago))))

        # Mensagens: uma enviada, uma aprovada e um rascunho
        frescos = prospects["Frescos do Tâmega"]
        sent_msg = CommercialMessage(
            prospect_id=frescos.id, opportunity_id=opportunities["Frescos do Tâmega"].id,
            message_type=MessageType.INTRO, objective="Pedir uma primeira conversa", tone="Profissional",
            content=message_generate({**variables, "prospect": _ctx(frescos), "message_type": MessageType.INTRO,
                                      "interactions": []}),
            status=MessageStatus.SENT, approved_at=_at(today - timedelta(days=6)),
            sent_on=today - timedelta(days=6), provider="demo", model="respostas-predefinidas",
            prompt_version="message-v1", created_at=_at(today - timedelta(days=7)),
        )
        s.add(sent_msg)
        s.flush()
        s.add(Interaction(prospect_id=frescos.id, opportunity_id=opportunities["Frescos do Tâmega"].id,
                          message_id=sent_msg.id, kind=InteractionKind.MESSAGE, occurred_on=today - timedelta(days=6),
                          summary="Apresentação inicial enviada manualmente.", created_at=_at(today - timedelta(days=6))))

        lis = prospects["Pneumáticos Lis Indústria"]
        s.add(CommercialMessage(
            prospect_id=lis.id, opportunity_id=opportunities["Pneumáticos Lis Indústria"].id,
            message_type=MessageType.MEETING_PROPOSAL, objective="Propor uma reunião", tone="Profissional",
            content=message_generate({**variables, "prospect": _ctx(lis), "message_type": MessageType.MEETING_PROPOSAL,
                                      "interactions": []}),
            status=MessageStatus.APPROVED, approved_at=_at(today - timedelta(days=2)), provider="demo",
            model="respostas-predefinidas", prompt_version="message-v1", created_at=_at(today - timedelta(days=2)),
        ))
        ceramicas = prospects["Cerâmicas Ribeira Velha"]
        s.add(CommercialMessage(
            prospect_id=ceramicas.id, opportunity_id=opportunities["Cerâmicas Ribeira Velha"].id,
            message_type=MessageType.INTRO, objective="Pedir uma primeira conversa", tone="Próximo",
            content=message_generate({**variables, "prospect": _ctx(ceramicas), "message_type": MessageType.INTRO,
                                      "interactions": []}),
            status=MessageStatus.DRAFT, provider="demo", model="respostas-predefinidas", prompt_version="message-v1",
            created_at=_at(today - timedelta(days=1)),
        ))

        for i, (ago, text, impressions, engagements) in enumerate(DEMO_LINKEDIN_POSTS):
            s.add(LinkedInPost(
                post_key=f"activity:demo{i}", url=f"https://www.linkedin.example/feed/update/demo-{i}",
                published_on=today - timedelta(days=ago), text=text, impressions=impressions,
                engagements=engagements, source="demo",
            ))
        for name, company, position, ago in DEMO_NETWORK:
            s.add(NetworkContact(full_name=name, company=company, position=position, profile_url="",
                                 connected_on=today - timedelta(days=ago)))


def _ctx(prospect: Prospect) -> dict:
    return {"company_name": prospect.company_name, "contact_name": prospect.contact_name,
            "sector": prospect.sector, "needs": prospect.needs}


def _stage_label(stage: OpportunityStage) -> str:
    return STAGE_LABELS[stage]
