"""Criação do fornecedor de IA a partir da configuração."""

from __future__ import annotations

from growth_agent.ai.base import AIProvider
from growth_agent.ai.demo_provider import DemoAIProvider
from growth_agent.ai.local_provider import LocalAIProvider
from growth_agent.config import AppConfig
from growth_agent.constants import AIMode


def build_provider(config: AppConfig) -> AIProvider:
    if config.ai_mode == AIMode.LOCAL:
        return LocalAIProvider(
            config.ollama_url,
            config.ollama_model,
            timeout_s=config.ollama_timeout_s,
            num_ctx=config.ollama_num_ctx,
            max_output_tokens=config.max_output_tokens,
        )
    return DemoAIProvider()
