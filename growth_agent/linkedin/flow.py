"""Orquestração do regresso do LinkedIn (callback OAuth): valida o state, obtém o token e a identidade e
entra/associa a conta. Sem dependências da interface, para poder ser testado sem rede."""

from __future__ import annotations

import contextlib
from dataclasses import dataclass

from growth_agent.accounts.models import UserAccount
from growth_agent.accounts.service import AccountService
from growth_agent.linkedin.oauth import LinkedInAuthError, LinkedInIdentity, LinkedInOAuth, LinkedInToken
from growth_agent.services.errors import DomainError


@dataclass
class CallbackResult:
    user: UserAccount
    token: LinkedInToken
    identity: LinkedInIdentity
    created: bool
    linked: bool


def complete_callback(accounts: AccountService, oauth: LinkedInOAuth, *, code: str, state: str,
                      error: str = "") -> CallbackResult:
    if error:
        if state:  # o state é invalidado mesmo em caso de erro (se já era inválido, não importa)
            with contextlib.suppress(DomainError):
                accounts.consume_oauth_state(state)
        if "cancel" in error:
            raise LinkedInAuthError("A autorização no LinkedIn foi cancelada. Nada foi alterado.")
        raise LinkedInAuthError("O LinkedIn não concluiu a autorização. Tenta novamente.")
    pending = accounts.consume_oauth_state(state)
    token = oauth.exchange_code(code)
    identity = oauth.userinfo(token)
    result = accounts.login_with_linkedin(
        sub=identity.sub, name=identity.name, email=identity.email, email_verified=identity.email_verified,
        link_user_id=pending.user_id if pending.purpose == "connect" else None,
    )
    return CallbackResult(result.user, token, identity, result.created, result.linked)
