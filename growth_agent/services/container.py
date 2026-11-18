"""Composição dos serviços de um espaço de dados (sem dependências da interface)."""

from __future__ import annotations

from dataclasses import dataclass

from growth_agent.ai.engine import AIEngine
from growth_agent.ai.factory import build_provider
from growth_agent.config import AppConfig
from growth_agent.db import Database
from growth_agent.services.assistant_service import AssistantService
from growth_agent.services.content_service import ContentService
from growth_agent.services.crm_service import CRMService
from growth_agent.services.dashboard_service import DashboardService
from growth_agent.services.generation_log import GenerationLogService
from growth_agent.services.insights_service import InsightsService
from growth_agent.services.linkedin_data_service import LinkedInDataService
from growth_agent.services.message_service import MessageService
from growth_agent.services.profile_service import ProfileService
from growth_agent.services.prospect_service import ProspectService
from growth_agent.services.settings_service import BusinessSettingsService
from growth_agent.services.strategy_service import StrategyService


@dataclass
class Services:
    db: Database
    profile: ProfileService
    settings: BusinessSettingsService
    generations: GenerationLogService
    strategy: StrategyService
    content: ContentService
    prospects: ProspectService
    crm: CRMService
    messages: MessageService
    dashboard: DashboardService
    assistant: AssistantService
    linkedin: LinkedInDataService
    insights: InsightsService


def build_services(db: Database, config: AppConfig | None = None) -> Services:
    limit = config.max_field_chars if config else 4000
    profile = ProfileService(db)
    settings = BusinessSettingsService(db)
    generations = GenerationLogService(db)
    strategy = StrategyService(db, profile, field_limit=limit)
    content = ContentService(db, profile, field_limit=limit)
    prospects = ProspectService(db, profile, settings, field_limit=limit)
    crm = CRMService(db)
    messages = MessageService(db, profile, prospects, crm, field_limit=limit)
    dashboard = DashboardService(db, settings)
    assistant = AssistantService(db, profile, strategy, content, prospects, crm, messages, field_limit=limit)
    linkedin = LinkedInDataService(db, prospects)
    insights = InsightsService(profile, strategy, content, linkedin, field_limit=limit)
    return Services(db, profile, settings, generations, strategy, content, prospects, crm, messages, dashboard,
                    assistant, linkedin, insights)


def build_engine(config: AppConfig, services: Services) -> AIEngine:
    return AIEngine(build_provider(config), services.generations, max_prompt_chars=config.max_prompt_chars)
