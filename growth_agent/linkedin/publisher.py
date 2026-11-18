"""Publicação de texto no perfil do utilizador (produto «Share on LinkedIn», permissão ``w_member_social``).

Pedido documentado: ``POST https://api.linkedin.com/v2/ugcPosts`` com o cabeçalho
``X-Restli-Protocol-Version: 2.0.0``; o autor é ``urn:li:person:<sub>`` (o ``sub`` do login OpenID Connect).
Resposta: ``201 Created`` com o identificador no cabeçalho ``X-RestLi-Id``.

Só é chamado por ação explícita do utilizador, depois de aprovar o texto. Não há publicação agendada
automática nem em segundo plano.
"""

from __future__ import annotations

from dataclasses import dataclass

import requests

from growth_agent.linkedin.oauth import LinkedInToken
from growth_agent.services.errors import DomainError

UGC_POSTS_URL = "https://api.linkedin.com/v2/ugcPosts"
MAX_POST_CHARS = 3000
VISIBILITIES = {"PUBLIC": "Pública (qualquer pessoa no LinkedIn)", "CONNECTIONS": "Só as minhas ligações"}


class LinkedInPublishError(DomainError):
    pass


@dataclass(frozen=True)
class PublishedPost:
    post_id: str
    url: str


def build_payload(person_sub: str, text: str, visibility: str) -> dict:
    return {
        "author": f"urn:li:person:{person_sub}",
        "lifecycleState": "PUBLISHED",
        "specificContent": {
            "com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": text},
                "shareMediaCategory": "NONE",
            }
        },
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": visibility},
    }


def publish_text(token: LinkedInToken, person_sub: str, text: str, *, visibility: str = "PUBLIC",
                 session: requests.Session | None = None) -> PublishedPost:
    text = text.strip()
    if not text:
        raise LinkedInPublishError("O texto da publicação está vazio.")
    if len(text) > MAX_POST_CHARS:
        raise LinkedInPublishError(f"O texto tem {len(text)} caracteres; o limite configurado é {MAX_POST_CHARS}.")
    if visibility not in VISIBILITIES:
        raise LinkedInPublishError("Visibilidade inválida.")
    if token.expired:
        raise LinkedInPublishError("A autorização do LinkedIn expirou. Liga novamente o LinkedIn nas Definições.")
    if not token.has_scope("w_member_social"):
        raise LinkedInPublishError("A ligação ao LinkedIn não tem permissão para publicar (w_member_social).")
    http = session or requests.Session()
    try:
        response = http.post(UGC_POSTS_URL, json=build_payload(person_sub, text, visibility), headers={
            "Authorization": f"Bearer {token.access_token}",
            "X-Restli-Protocol-Version": "2.0.0",
            "Content-Type": "application/json",
        }, timeout=(5, 30))
    except requests.RequestException as exc:
        raise LinkedInPublishError("Não foi possível contactar o LinkedIn. Nada foi publicado.") from exc
    if response.status_code == 401:
        raise LinkedInPublishError("A autorização do LinkedIn já não é válida. Liga novamente o LinkedIn.")
    if response.status_code == 403:
        raise LinkedInPublishError("O LinkedIn recusou a publicação: a aplicação não tem o produto «Share on LinkedIn».")
    if response.status_code == 429:
        raise LinkedInPublishError("Atingiste o limite diário de pedidos do LinkedIn. Tenta mais tarde.")
    if response.status_code != 201:
        raise LinkedInPublishError(f"O LinkedIn não aceitou a publicação (código {response.status_code}). "
                                   "Nada foi publicado.")
    post_id = response.headers.get("X-RestLi-Id") or response.headers.get("x-restli-id") or ""
    url = f"https://www.linkedin.com/feed/update/{post_id}/" if post_id else ""
    return PublishedPost(post_id=post_id, url=url)
