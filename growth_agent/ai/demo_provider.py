"""Fornecedor de demonstração: respostas predefinidas, sem IA real, sempre identificadas como tal."""

from __future__ import annotations

import json

from growth_agent.ai.base import AIError, AIErrorCode, AIProvider, AIRequest, ProviderResponse, ProviderStatus
from growth_agent.ai.demo_responses import RESPONDERS

DEMO_MODEL = "respostas-predefinidas"


class DemoAIProvider(AIProvider):
    name = "demo"
    is_real_ai = False

    @property
    def model(self) -> str:
        return DEMO_MODEL

    def status(self) -> ProviderStatus:
        return ProviderStatus(
            True,
            self.name,
            DEMO_MODEL,
            "Modo de demonstração: as respostas são predefinidas e não há IA real a ser executada.",
        )

    def complete(self, request: AIRequest) -> ProviderResponse:
        if request.task == "message.transform" and request.variables.get("operation") == "custom":
            raise AIError(
                AIErrorCode.UNSUPPORTED,
                "No modo de demonstração as instruções livres não estão disponíveis, porque exigiriam uma IA real. "
                "Usa uma das opções predefinidas ou ativa a IA local nas Definições.",
            )
        responder = RESPONDERS.get(request.task)
        if responder is None:
            raise AIError(AIErrorCode.UNSUPPORTED, "Esta funcionalidade não tem resposta predefinida no modo de demonstração.")
        output = responder(request.variables)
        text = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
        return ProviderResponse(text=text, model=DEMO_MODEL, duration_ms=0)
