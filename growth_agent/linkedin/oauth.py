"""«Entrar com LinkedIn» (OpenID Connect) — fluxo OAuth 2.0 de 3 passos documentado pelo LinkedIn.

1. ``authorization_url()``: o utilizador é enviado para ``https://www.linkedin.com/oauth/v2/authorization``.
2. O LinkedIn devolve o utilizador ao ``redirect_uri`` com ``code`` e ``state``.
3. ``exchange_code()``: ``POST https://www.linkedin.com/oauth/v2/accessToken`` (x-www-form-urlencoded).
4. ``userinfo()``: ``GET https://api.linkedin.com/v2/userinfo`` devolve ``sub``, ``name``, ``email``…

Configuração por variáveis de ambiente (ficheiro .env, nunca no código):
``LINKEDIN_CLIENT_ID``, ``LINKEDIN_CLIENT_SECRET``, ``LINKEDIN_REDIRECT_URI`` (por defeito o endereço local da
aplicação) e ``LINKEDIN_SCOPES``. O segredo nunca é mostrado, registado no log nem enviado no URL.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from urllib.parse import urlencode

import requests

from growth_agent.config import load_dotenv
from growth_agent.services.errors import DomainError

AUTHORIZATION_URL = "https://www.linkedin.com/oauth/v2/authorization"
TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
USERINFO_URL = "https://api.linkedin.com/v2/userinfo"
DEFAULT_REDIRECT_URI = "http://localhost:8501/"
DEFAULT_SCOPES = "openid profile email w_member_social"


class LinkedInAuthError(DomainError):
    pass


@dataclass(frozen=True)
class LinkedInSettings:
    client_id: str
    client_secret: str
    redirect_uri: str = DEFAULT_REDIRECT_URI
    scopes: str = DEFAULT_SCOPES

    @property
    def configured(self) -> bool:
        return bool(self.client_id and self.client_secret)

    @property
    def can_publish(self) -> bool:
        return "w_member_social" in self.scopes.split()

    @classmethod
    def from_env(cls) -> LinkedInSettings:
        # A página de entrada é mostrada antes de qualquer outra configuração: o .env tem de ser lido aqui
        load_dotenv()
        return cls(
            client_id=os.environ.get("LINKEDIN_CLIENT_ID", "").strip(),
            client_secret=os.environ.get("LINKEDIN_CLIENT_SECRET", "").strip(),
            redirect_uri=os.environ.get("LINKEDIN_REDIRECT_URI", DEFAULT_REDIRECT_URI).strip() or DEFAULT_REDIRECT_URI,
            scopes=" ".join(os.environ.get("LINKEDIN_SCOPES", DEFAULT_SCOPES).split()) or DEFAULT_SCOPES,
        )


@dataclass
class LinkedInToken:
    access_token: str
    expires_at: float
    scope: str

    @property
    def expired(self) -> bool:
        return time.time() >= self.expires_at

    def has_scope(self, scope: str) -> bool:
        return scope in self.scope.replace(",", " ").split()


@dataclass(frozen=True)
class LinkedInIdentity:
    sub: str
    name: str
    email: str | None
    email_verified: bool
    picture: str | None


class LinkedInOAuth:
    def __init__(self, settings: LinkedInSettings, session: requests.Session | None = None) -> None:
        self.settings = settings
        self._session = session or requests.Session()

    def authorization_url(self, state: str) -> str:
        if not self.settings.configured:
            raise LinkedInAuthError("A ligação ao LinkedIn não está configurada (falta o Client ID ou o Client Secret).")
        query = urlencode({
            "response_type": "code",
            "client_id": self.settings.client_id,
            "redirect_uri": self.settings.redirect_uri,
            "state": state,
            "scope": self.settings.scopes,
        })
        return f"{AUTHORIZATION_URL}?{query}"

    def exchange_code(self, code: str) -> LinkedInToken:
        if not code:
            raise LinkedInAuthError("O LinkedIn não devolveu um código de autorização.")
        try:
            response = self._session.post(TOKEN_URL, data={
                "grant_type": "authorization_code",
                "code": code,
                "client_id": self.settings.client_id,
                "client_secret": self.settings.client_secret,
                "redirect_uri": self.settings.redirect_uri,
            }, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=(5, 20))
        except requests.RequestException as exc:
            raise LinkedInAuthError("Não foi possível contactar o LinkedIn. Verifica a ligação à Internet.") from exc
        if response.status_code != 200:
            raise LinkedInAuthError(
                "O LinkedIn recusou a autorização (o código pode ter expirado ou o endereço de retorno não "
                "corresponde ao configurado na aplicação LinkedIn). Tenta novamente."
            )
        try:
            payload = response.json()
            token = str(payload["access_token"])
            expires_in = int(payload.get("expires_in", 0))
        except (ValueError, KeyError, TypeError) as exc:
            raise LinkedInAuthError("O LinkedIn devolveu uma resposta inesperada.") from exc
        return LinkedInToken(token, time.time() + max(0, expires_in - 60),
                             str(payload.get("scope", self.settings.scopes)))

    def userinfo(self, token: LinkedInToken) -> LinkedInIdentity:
        try:
            response = self._session.get(USERINFO_URL, headers={"Authorization": f"Bearer {token.access_token}"},
                                         timeout=(5, 15))
        except requests.RequestException as exc:
            raise LinkedInAuthError("Não foi possível obter os dados do LinkedIn.") from exc
        if response.status_code != 200:
            raise LinkedInAuthError("O LinkedIn não autorizou o acesso aos dados básicos do perfil.")
        try:
            data = response.json()
        except ValueError as exc:
            raise LinkedInAuthError("O LinkedIn devolveu uma resposta inesperada.") from exc
        sub = str(data.get("sub") or "")
        if not sub:
            raise LinkedInAuthError("O LinkedIn não devolveu o identificador do membro.")
        name = str(data.get("name") or f"{data.get('given_name', '')} {data.get('family_name', '')}").strip()
        return LinkedInIdentity(sub=sub, name=name, email=data.get("email"),
                                email_verified=bool(data.get("email_verified")), picture=data.get("picture"))
