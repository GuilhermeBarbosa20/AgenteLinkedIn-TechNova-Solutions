"""Enumerações e listas de domínio partilhadas por toda a aplicação.

Os valores guardados na base de dados são identificadores estáveis em inglês;
as etiquetas apresentadas ao utilizador estão em português de Portugal.
"""

from __future__ import annotations

from enum import StrEnum


class Workspace(StrEnum):
    DEMO = "demo"
    REAL = "workspace"


WORKSPACE_LABELS: dict[str, str] = {
    Workspace.DEMO: "Demonstração (dados fictícios)",
    Workspace.REAL: "Os meus dados",
}


class AIMode(StrEnum):
    LOCAL = "local"
    CLAUDE = "claude"
    DEMO = "demo"


AI_MODE_LABELS: dict[str, str] = {
    AIMode.LOCAL: "IA local (Ollama)",
    AIMode.CLAUDE: "Claude (API da Anthropic, pago)",
    AIMode.DEMO: "Demonstração (respostas predefinidas)",
}


# --- Perfil de cliente ideal -------------------------------------------------

class CompanySize(StrEnum):
    MICRO = "micro"
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


COMPANY_SIZE_ORDER: list[CompanySize] = [
    CompanySize.MICRO,
    CompanySize.SMALL,
    CompanySize.MEDIUM,
    CompanySize.LARGE,
]

COMPANY_SIZE_LABELS: dict[str, str] = {
    CompanySize.MICRO: "Micro (1–9)",
    CompanySize.SMALL: "Pequena (10–49)",
    CompanySize.MEDIUM: "Média (50–249)",
    CompanySize.LARGE: "Grande (250+)",
}

SECTORS: list[str] = [
    "Indústria transformadora",
    "Metalomecânica",
    "Agroalimentar",
    "Têxtil e vestuário",
    "Construção",
    "Logística e transportes",
    "Retalho e comércio",
    "Distribuição grossista",
    "Saúde",
    "Serviços profissionais",
    "Tecnologia",
    "Educação",
    "Energia",
    "Turismo e hotelaria",
    "Banca e seguros",
    "Imobiliário",
    "Setor público",
]

PORTUGAL_ALL = "Portugal (todo o país)"

REGIONS: list[str] = [
    PORTUGAL_ALL,
    "Norte",
    "Centro",
    "Lisboa e Vale do Tejo",
    "Alentejo",
    "Algarve",
    "Açores",
    "Madeira",
    "Espanha",
]

# Correspondência simplificada distrito → região (documentada em ARCHITECTURE.md).
DISTRICT_TO_REGION: dict[str, str] = {
    "braga": "Norte",
    "braganca": "Norte",
    "porto": "Norte",
    "viana do castelo": "Norte",
    "vila real": "Norte",
    "aveiro": "Centro",
    "castelo branco": "Centro",
    "coimbra": "Centro",
    "guarda": "Centro",
    "leiria": "Centro",
    "viseu": "Centro",
    "lisboa": "Lisboa e Vale do Tejo",
    "santarem": "Lisboa e Vale do Tejo",
    "setubal": "Lisboa e Vale do Tejo",
    "beja": "Alentejo",
    "evora": "Alentejo",
    "portalegre": "Alentejo",
    "faro": "Algarve",
    "acores": "Açores",
    "ponta delgada": "Açores",
    "angra do heroismo": "Açores",
    "horta": "Açores",
    "madeira": "Madeira",
    "funchal": "Madeira",
}

DEFAULT_DECISION_ROLES: list[str] = [
    "Diretor de Operações",
    "Diretor de Informática",
    "Gestor de Transformação Digital",
    "Diretor-Geral",
    "Administrador",
    "Diretor Financeiro",
    "Diretor de Produção",
]

TONES: list[str] = ["Profissional", "Próximo", "Inspirador", "Técnico", "Direto", "Formal"]

POST_LANGUAGES: list[str] = ["Português (Portugal)", "Inglês", "Espanhol"]


# --- Conteúdos ----------------------------------------------------------------

class PostType(StrEnum):
    EDUCATIONAL = "educational"
    COMMERCIAL = "commercial"
    STORYTELLING = "storytelling"
    CASE_STUDY = "case_study"
    TIP = "tip"
    THOUGHT_LEADERSHIP = "thought_leadership"
    SERVICE = "service"
    NEWS = "news"
    AUTHORITY = "authority"
    CAROUSEL = "carousel"


POST_TYPE_LABELS: dict[str, str] = {
    PostType.EDUCATIONAL: "Publicação educativa",
    PostType.COMMERCIAL: "Publicação comercial",
    PostType.STORYTELLING: "Storytelling empresarial",
    PostType.CASE_STUDY: "Caso de estudo",
    PostType.TIP: "Dica profissional",
    PostType.THOUGHT_LEADERSHIP: "Liderança de opinião",
    PostType.SERVICE: "Apresentação de serviço",
    PostType.NEWS: "Divulgação de novidade",
    PostType.AUTHORITY: "Conteúdo de autoridade",
    PostType.CAROUSEL: "Texto estruturado para carrossel",
}


class PostLength(StrEnum):
    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"


POST_LENGTH_LABELS: dict[str, str] = {
    PostLength.SHORT: "Curta (até ~700 caracteres)",
    PostLength.MEDIUM: "Média (~900–1 500 caracteres)",
    PostLength.LONG: "Longa (~1 600–2 500 caracteres)",
}

POST_OBJECTIVES: list[str] = [
    "Gerar notoriedade",
    "Educar o público",
    "Gerar contactos comerciais",
    "Reforçar autoridade",
    "Apresentar um serviço",
    "Anunciar uma novidade",
]


class PostStatus(StrEnum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    ARCHIVED = "archived"


POST_STATUS_LABELS: dict[str, str] = {
    PostStatus.DRAFT: "Rascunho",
    PostStatus.IN_REVIEW: "Em revisão",
    PostStatus.APPROVED: "Aprovada",
    PostStatus.SCHEDULED: "Planeada",
    PostStatus.PUBLISHED: "Publicada manualmente",
    PostStatus.ARCHIVED: "Arquivada",
}

POST_STATUS_COLORS: dict[str, str] = {
    PostStatus.DRAFT: "gray",
    PostStatus.IN_REVIEW: "orange",
    PostStatus.APPROVED: "blue",
    PostStatus.SCHEDULED: "violet",
    PostStatus.PUBLISHED: "green",
    PostStatus.ARCHIVED: "gray",
}

# Transições válidas entre estados de uma publicação.
POST_TRANSITIONS: dict[str, set[str]] = {
    PostStatus.DRAFT: {PostStatus.IN_REVIEW, PostStatus.APPROVED, PostStatus.ARCHIVED},
    PostStatus.IN_REVIEW: {PostStatus.DRAFT, PostStatus.APPROVED, PostStatus.ARCHIVED},
    PostStatus.APPROVED: {
        PostStatus.DRAFT,
        PostStatus.IN_REVIEW,
        PostStatus.SCHEDULED,
        PostStatus.PUBLISHED,
        PostStatus.ARCHIVED,
    },
    PostStatus.SCHEDULED: {PostStatus.APPROVED, PostStatus.PUBLISHED, PostStatus.ARCHIVED},
    PostStatus.PUBLISHED: {PostStatus.ARCHIVED},
    PostStatus.ARCHIVED: {PostStatus.DRAFT},
}

CONTENT_TRANSFORMS: dict[str, str] = {
    "rewrite": "Reescrever",
    "tone": "Alterar o tom",
    "shorten": "Encurtar",
    "expand": "Desenvolver",
    "improve_cta": "Melhorar a chamada para ação",
}


# --- Mensagens comerciais ------------------------------------------------------

class MessageType(StrEnum):
    INTRO = "intro"
    AFTER_INTERACTION = "after_interaction"
    FOLLOW_UP = "follow_up"
    INTEREST_REPLY = "interest_reply"
    MEETING_PROPOSAL = "meeting_proposal"
    OBJECTION_REPLY = "objection_reply"
    REACTIVATION = "reactivation"


MESSAGE_TYPE_LABELS: dict[str, str] = {
    MessageType.INTRO: "Apresentação inicial",
    MessageType.AFTER_INTERACTION: "Mensagem após uma interação",
    MessageType.FOLLOW_UP: "Seguimento comercial",
    MessageType.INTEREST_REPLY: "Resposta a interesse demonstrado",
    MessageType.MEETING_PROPOSAL: "Proposta de reunião",
    MessageType.OBJECTION_REPLY: "Resposta a objeção",
    MessageType.REACTIVATION: "Reativação de oportunidade",
}

# Tipos que pressupõem um contacto anterior registado no CRM.
MESSAGE_TYPES_REQUIRING_HISTORY: set[str] = {
    MessageType.AFTER_INTERACTION,
    MessageType.FOLLOW_UP,
    MessageType.INTEREST_REPLY,
    MessageType.REACTIVATION,
}

MESSAGE_OBJECTIVES: list[str] = [
    "Pedir uma primeira conversa",
    "Propor uma reunião",
    "Partilhar informação relevante",
    "Responder a uma questão",
    "Retomar o contacto",
]

MESSAGE_TRANSFORMS: dict[str, str] = {
    "shorten": "Encurtar",
    "formal": "Tornar mais formal",
    "warmer": "Tornar mais próxima",
    "stronger_ask": "Reforçar o pedido de reunião",
    "custom": "Instrução livre (apenas IA local)",
}


class MessageStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    SENT = "sent"
    DISCARDED = "discarded"


MESSAGE_STATUS_LABELS: dict[str, str] = {
    MessageStatus.DRAFT: "Rascunho",
    MessageStatus.APPROVED: "Aprovada",
    MessageStatus.SENT: "Enviada manualmente",
    MessageStatus.DISCARDED: "Descartada",
}

MESSAGE_STATUS_COLORS: dict[str, str] = {
    MessageStatus.DRAFT: "gray",
    MessageStatus.APPROVED: "blue",
    MessageStatus.SENT: "green",
    MessageStatus.DISCARDED: "red",
}

APPROVAL_STATEMENT = "Revi a mensagem e confirmo que não contém afirmações falsas."


# --- CRM -----------------------------------------------------------------------

class OpportunityStage(StrEnum):
    IDENTIFIED = "identified"
    QUALIFIED = "qualified"
    CONTACTED = "contacted"
    INTERESTED = "interested"
    MEETING = "meeting"
    PROPOSAL = "proposal"
    WON = "won"
    LOST = "lost"


STAGE_ORDER: list[OpportunityStage] = list(OpportunityStage)
ACTIVE_STAGES: list[OpportunityStage] = STAGE_ORDER[:6]
CLOSED_STAGES: list[OpportunityStage] = [OpportunityStage.WON, OpportunityStage.LOST]

STAGE_LABELS: dict[str, str] = {
    OpportunityStage.IDENTIFIED: "Identificado",
    OpportunityStage.QUALIFIED: "Qualificado",
    OpportunityStage.CONTACTED: "Contactado",
    OpportunityStage.INTERESTED: "Interessado",
    OpportunityStage.MEETING: "Reunião planeada",
    OpportunityStage.PROPOSAL: "Proposta enviada",
    OpportunityStage.WON: "Ganho",
    OpportunityStage.LOST: "Perdido",
}

LOST_REASONS: list[str] = [
    "Sem orçamento",
    "Escolheu outra solução",
    "Sem resposta",
    "Momento inadequado",
    "Sem necessidade real",
    "Outro",
]


class InteractionKind(StrEnum):
    MESSAGE = "message"
    CALL = "call"
    MEETING = "meeting"
    EMAIL = "email"
    NOTE = "note"
    OTHER = "other"


INTERACTION_LABELS: dict[str, str] = {
    InteractionKind.MESSAGE: "Mensagem enviada",
    InteractionKind.CALL: "Chamada",
    InteractionKind.MEETING: "Reunião",
    InteractionKind.EMAIL: "Email",
    InteractionKind.NOTE: "Nota",
    InteractionKind.OTHER: "Outra",
}

# Interações que representam contacto real com o potencial cliente (as notas não contam).
CONTACT_INTERACTIONS: set[str] = {
    InteractionKind.MESSAGE,
    InteractionKind.CALL,
    InteractionKind.MEETING,
    InteractionKind.EMAIL,
    InteractionKind.OTHER,
}


# --- Lead Scoring --------------------------------------------------------------

SCORING_CRITERIA: dict[str, str] = {
    "sector": "Setor",
    "size": "Dimensão",
    "location": "Localização",
    "role": "Cargo do contacto",
    "needs": "Necessidades",
}

DEFAULT_SCORING_WEIGHTS: dict[str, int] = {
    "sector": 30,
    "size": 20,
    "location": 15,
    "role": 15,
    "needs": 20,
}

DEFAULT_QUALIFIED_THRESHOLD = 60
DEFAULT_PRIORITY_THRESHOLD = 80
