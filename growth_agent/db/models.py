"""Modelo de dados relacional (SQLAlchemy 2.x).

Convenções:
* Datas/horas (``*_at``) em UTC sem fuso; datas de calendário (``*_date``/``*_on``) em hora local.
* Estados guardados como texto estável (valores das enumerações em ``constants.py``).
* As eliminações em cascata estão definidas na base de dados (``ondelete``) e no ORM.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from growth_agent.constants import MessageStatus, OpportunityStage, PostStatus
from growth_agent.utils.dates import utcnow


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSON, list[Any]: JSON}


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class CompanyProfile(TimestampMixin, Base):
    __tablename__ = "company_profile"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # "company" (empresa) ou "person" (perfil pessoal/profissional)
    profile_type: Mapped[str] = mapped_column(String(10), default="company", server_default="company",
                                              nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    headline: Mapped[str] = mapped_column(String(220), default="", server_default="", nullable=False)
    skills: Mapped[list[Any]] = mapped_column(JSON, default=list, server_default="[]", nullable=False)
    sector: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    products_services: Mapped[str] = mapped_column(Text, nullable=False)
    value_proposition: Mapped[str] = mapped_column(Text, default="", nullable=False)
    competitive_advantages: Mapped[str] = mapped_column(Text, default="", nullable=False)
    geographic_market: Mapped[str] = mapped_column(String(300), nullable=False)
    target_audience: Mapped[str] = mapped_column(Text, nullable=False)
    target_sectors: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    target_sizes: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    target_regions: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    target_roles: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    commercial_goals: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tone: Mapped[str] = mapped_column(String(40), default="Profissional", nullable=False)
    post_language: Mapped[str] = mapped_column(String(40), default="Português (Portugal)", nullable=False)
    customer_pains: Mapped[str] = mapped_column(Text, default="", nullable=False)
    competitors: Mapped[str] = mapped_column(Text, default="", nullable=False)

    strategies: Mapped[list[MarketingStrategy]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", passive_deletes=True
    )


class MarketingStrategy(Base):
    __tablename__ = "marketing_strategy"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("company_profile.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    profile: Mapped[CompanyProfile] = relationship(back_populates="strategies")


class ContentPost(TimestampMixin, Base):
    """Publicação LinkedIn. O calendário editorial é uma vista destas publicações com data planeada."""

    __tablename__ = "content_post"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft','in_review','approved','scheduled','published','archived')",
            name="ck_post_status",
        ),
        CheckConstraint("status != 'scheduled' OR planned_date IS NOT NULL", name="ck_post_scheduled_date"),
        CheckConstraint("status != 'published' OR published_date IS NOT NULL", name="ck_post_published_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    post_type: Mapped[str] = mapped_column(String(30), nullable=False)
    objective: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    pillar: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=PostStatus.DRAFT, nullable=False, index=True)
    planned_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    published_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    published_url: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    provider: Mapped[str] = mapped_column(String(20), default="manual", nullable=False)
    model: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    # Média anexada (v3): none | image | document | video | poll. O ficheiro fica na pasta «media» da conta.
    media_kind: Mapped[str] = mapped_column(String(20), default="none", server_default="none", nullable=False)
    media_file: Mapped[str] = mapped_column(String(200), default="", server_default="", nullable=False)
    media_meta: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}", nullable=False)

    metrics: Mapped[list[PostMetric]] = relationship(
        back_populates="post", cascade="all, delete-orphan", passive_deletes=True
    )


class PostMetric(Base):
    """Métricas do LinkedIn introduzidas manualmente pelo utilizador (nunca recolhidas automaticamente)."""

    __tablename__ = "post_metric"
    __table_args__ = (
        CheckConstraint("impressions >= 0 AND reactions >= 0 AND comments >= 0", name="ck_metric_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("content_post.id", ondelete="CASCADE"), nullable=False, index=True)
    recorded_on: Mapped[date] = mapped_column(Date, nullable=False)
    impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reactions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    post: Mapped[ContentPost] = relationship(back_populates="metrics")


class ImportBatch(Base):
    __tablename__ = "import_batch"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    encoding: Mapped[str] = mapped_column(String(30), nullable=False)
    delimiter: Mapped[str] = mapped_column(String(5), nullable=False)
    rows_total: Mapped[int] = mapped_column(Integer, nullable=False)
    rows_imported: Mapped[int] = mapped_column(Integer, nullable=False)
    rows_rejected: Mapped[int] = mapped_column(Integer, nullable=False)
    rows_duplicated: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class Prospect(TimestampMixin, Base):
    __tablename__ = "prospect"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_name: Mapped[str] = mapped_column(String(150), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    website: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    domain: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    sector: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    location: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    size_raw: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    size_category: Mapped[str | None] = mapped_column(String(10), nullable=True)
    contact_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    contact_role: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    needs: Mapped[str] = mapped_column(Text, default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source: Mapped[str] = mapped_column(String(20), default="manual", nullable=False)
    import_batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("import_batch.id", ondelete="SET NULL"), nullable=True
    )

    scores: Mapped[list[LeadScore]] = relationship(
        back_populates="prospect", cascade="all, delete-orphan", passive_deletes=True, order_by="LeadScore.id"
    )
    opportunities: Mapped[list[Opportunity]] = relationship(
        back_populates="prospect", cascade="all, delete-orphan", passive_deletes=True
    )
    messages: Mapped[list[CommercialMessage]] = relationship(
        back_populates="prospect", cascade="all, delete-orphan", passive_deletes=True
    )
    interactions: Mapped[list[Interaction]] = relationship(
        back_populates="prospect", cascade="all, delete-orphan", passive_deletes=True
    )


class LeadScore(Base):
    """Histórico de pontuações. Guarda os pesos usados para que cada pontuação seja sempre explicável."""

    __tablename__ = "lead_score"
    __table_args__ = (
        CheckConstraint("total BETWEEN 0 AND 100", name="ck_score_range"),
        CheckConstraint("completeness BETWEEN 0 AND 100", name="ck_completeness_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    prospect_id: Mapped[int] = mapped_column(ForeignKey("prospect.id", ondelete="CASCADE"), nullable=False, index=True)
    total: Mapped[int] = mapped_column(Integer, nullable=False)
    completeness: Mapped[int] = mapped_column(Integer, nullable=False)
    breakdown: Mapped[list[Any]] = mapped_column(JSON, nullable=False)
    weights: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    prospect: Mapped[Prospect] = relationship(back_populates="scores")


class Opportunity(TimestampMixin, Base):
    __tablename__ = "opportunity"
    __table_args__ = (
        CheckConstraint(
            "stage IN ('identified','qualified','contacted','interested','meeting','proposal','won','lost')",
            name="ck_opportunity_stage",
        ),
        CheckConstraint("stage != 'lost' OR lost_reason != ''", name="ck_opportunity_lost_reason"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    prospect_id: Mapped[int] = mapped_column(ForeignKey("prospect.id", ondelete="CASCADE"), nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(20), default=OpportunityStage.IDENTIFIED, nullable=False, index=True)
    next_action: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    follow_up_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    estimated_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    lost_reason: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    stage_changed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    prospect: Mapped[Prospect] = relationship(back_populates="opportunities")
    history: Mapped[list[OpportunityHistory]] = relationship(
        back_populates="opportunity", cascade="all, delete-orphan", passive_deletes=True,
        order_by="OpportunityHistory.id",
    )


class OpportunityHistory(Base):
    __tablename__ = "opportunity_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    opportunity_id: Mapped[int] = mapped_column(
        ForeignKey("opportunity.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field: Mapped[str] = mapped_column(String(50), nullable=False)
    old_value: Mapped[str] = mapped_column(Text, default="", nullable=False)
    new_value: Mapped[str] = mapped_column(Text, default="", nullable=False)
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    opportunity: Mapped[Opportunity] = relationship(back_populates="history")


class Interaction(Base):
    __tablename__ = "interaction"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    prospect_id: Mapped[int] = mapped_column(ForeignKey("prospect.id", ondelete="CASCADE"), nullable=False, index=True)
    opportunity_id: Mapped[int | None] = mapped_column(
        ForeignKey("opportunity.id", ondelete="SET NULL"), nullable=True, index=True
    )
    message_id: Mapped[int | None] = mapped_column(
        ForeignKey("commercial_message.id", ondelete="SET NULL"), nullable=True
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    occurred_on: Mapped[date] = mapped_column(Date, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    prospect: Mapped[Prospect] = relationship(back_populates="interactions")


class CommercialMessage(TimestampMixin, Base):
    __tablename__ = "commercial_message"
    __table_args__ = (
        CheckConstraint("status IN ('draft','approved','sent','discarded')", name="ck_message_status"),
        CheckConstraint("status NOT IN ('approved','sent') OR approved_at IS NOT NULL", name="ck_message_approved"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    prospect_id: Mapped[int] = mapped_column(ForeignKey("prospect.id", ondelete="CASCADE"), nullable=False, index=True)
    opportunity_id: Mapped[int | None] = mapped_column(
        ForeignKey("opportunity.id", ondelete="SET NULL"), nullable=True
    )
    message_type: Mapped[str] = mapped_column(String(30), nullable=False)
    objective: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    tone: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=MessageStatus.DRAFT, nullable=False, index=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sent_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    provider: Mapped[str] = mapped_column(String(20), default="manual", nullable=False)
    model: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), default="", nullable=False)

    prospect: Mapped[Prospect] = relationship(back_populates="messages")


class AIConversation(Base):
    __tablename__ = "ai_conversation"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    messages: Mapped[list[AIMessage]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", passive_deletes=True, order_by="AIMessage.id"
    )


class AIMessage(Base):
    __tablename__ = "ai_message"
    __table_args__ = (CheckConstraint("role IN ('user','assistant')", name="ck_ai_message_role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("ai_conversation.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sources: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    provider: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    model: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    conversation: Mapped[AIConversation] = relationship(back_populates="messages")


class AIGeneration(Base):
    """Registo técnico de cada chamada à IA (sem guardar o conteúdo dos prompts)."""

    __tablename__ = "ai_generation"
    __table_args__ = (
        CheckConstraint("rating IS NULL OR rating IN (-1, 1)", name="ck_generation_rating"),
        Index("ix_ai_generation_task", "task"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task: Mapped[str] = mapped_column(String(50), nullable=False)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    error_code: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    feedback_comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class NetworkContact(Base):
    """Ligação de 1.º grau importada do ficheiro oficial «Obter uma cópia dos seus dados» do LinkedIn.

    Só se guardam os campos necessários (o email das ligações é ignorado, por minimização de dados).
    """

    __tablename__ = "network_contact"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    company: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    position: Mapped[str] = mapped_column(String(250), default="", nullable=False)
    profile_url: Mapped[str] = mapped_column(String(300), default="", nullable=False, index=True)
    connected_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    prospect_id: Mapped[int | None] = mapped_column(ForeignKey("prospect.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class LinkedInPost(TimestampMixin, Base):
    """Publicação do próprio utilizador, importada do LinkedIn (texto e/ou estatísticas exportadas)."""

    __tablename__ = "linkedin_post"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    post_key: Mapped[str] = mapped_column(String(120), default="", nullable=False, index=True)
    url: Mapped[str] = mapped_column(String(400), default="", nullable=False)
    published_on: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    impressions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    engagements: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reactions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comments: Mapped[int | None] = mapped_column(Integer, nullable=True)
    shares: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(30), default="", nullable=False)


class ApplicationSetting(Base):
    """Configuração do negócio (pesos e limiares do Lead Scoring), por espaço de dados."""

    __tablename__ = "application_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


ALL_MODELS: list[type[Base]] = [
    CompanyProfile,
    MarketingStrategy,
    ContentPost,
    PostMetric,
    ImportBatch,
    Prospect,
    LeadScore,
    Opportunity,
    OpportunityHistory,
    CommercialMessage,
    Interaction,
    AIConversation,
    AIMessage,
    AIGeneration,
    NetworkContact,
    LinkedInPost,
    ApplicationSetting,
]
