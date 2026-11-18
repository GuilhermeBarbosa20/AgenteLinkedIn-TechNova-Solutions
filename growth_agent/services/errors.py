"""Erros de domínio com mensagens prontas a mostrar ao utilizador (PT-PT, sem detalhes técnicos)."""

from __future__ import annotations

from pydantic import ValidationError


class DomainError(Exception):
    def __init__(self, messages: str | list[str]) -> None:
        self.messages = [messages] if isinstance(messages, str) else list(messages)
        super().__init__("; ".join(self.messages))

    @property
    def user_message(self) -> str:
        return " ".join(self.messages)


class ValidationFailed(DomainError):
    pass


class NotFound(DomainError):
    pass


class InvalidTransition(DomainError):
    pass


def translate_validation_error(exc: ValidationError, labels: dict[str, str]) -> ValidationFailed:
    """Converte erros do Pydantic em mensagens compreensíveis em português."""
    messages: list[str] = []
    for error in exc.errors():
        loc = error.get("loc", ())
        field = str(loc[0]) if loc else ""
        label = labels.get(field, field or "Campo")
        kind = error.get("type", "")
        ctx = error.get("ctx", {}) or {}
        if kind == "value_error" and not field:  # regra que envolve vários campos (validador de modelo)
            msg = str(ctx.get("error", "Dados inválidos."))
        elif kind == "missing":
            msg = f"«{label}» é obrigatório."
        elif kind == "string_too_short":
            minimum = ctx.get("min_length", 1)
            msg = f"«{label}» é obrigatório." if minimum <= 1 else f"«{label}» deve ter pelo menos {minimum} caracteres."
        elif kind == "string_too_long":
            msg = f"«{label}» não pode ter mais de {ctx.get('max_length')} caracteres."
        elif kind == "too_short":
            msg = f"Indica pelo menos {ctx.get('min_length', 1)} valor(es) em «{label}»."
        elif kind == "too_long":
            msg = f"«{label}» aceita no máximo {ctx.get('max_length')} valores."
        elif kind in {"greater_than_equal", "greater_than"}:
            msg = f"«{label}» tem de ser maior ou igual a {ctx.get('ge', ctx.get('gt'))}."
        elif kind in {"less_than_equal", "less_than"}:
            msg = f"«{label}» tem de ser menor ou igual a {ctx.get('le', ctx.get('lt'))}."
        elif kind == "enum" or kind == "literal_error":
            msg = f"«{label}» tem um valor inválido."
        elif kind == "value_error":
            original = ctx.get("error")
            msg = f"«{label}»: {original}" if original else f"«{label}» é inválido."
        else:
            msg = f"«{label}» é inválido."
        if msg not in messages:
            messages.append(msg)
    return ValidationFailed(messages)
