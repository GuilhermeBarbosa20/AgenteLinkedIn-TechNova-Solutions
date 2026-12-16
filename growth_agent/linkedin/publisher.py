"""Publicação no perfil do utilizador (permissão ``w_member_social``), só por ação explícita do utilizador.

Dois caminhos, ambos documentados pelo LinkedIn (verificado a 22/11/2026):

* **Texto, imagem e vídeo** — produto «Share on LinkedIn» (self-serve):
  ``POST /v2/assets?action=registerUpload`` (receitas ``feedshare-image`` / ``feedshare-video``), envio do
  ficheiro para o ``uploadUrl`` e ``POST /v2/ugcPosts`` com ``shareMediaCategory`` ``NONE``/``IMAGE``/``VIDEO``.
* **Documento (PDF em carrossel) e sondagem** — API versionada ``/rest`` (Posts, Documents e Poll API), com os
  cabeçalhos ``Linkedin-Version`` e ``X-Restli-Protocol-Version: 2.0.0``. A documentação lista
  ``w_member_social`` para estes pedidos, mas não diz se o produto self-serve basta: se o LinkedIn recusar (403),
  a aplicação diz isso mesmo e nada é publicado.

Resposta de sucesso: ``201 Created`` com o identificador no cabeçalho ``X-RestLi-Id``.
Não há publicação agendada automática nem em segundo plano.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

import requests

from growth_agent.linkedin.oauth import LinkedInToken
from growth_agent.services.errors import DomainError

UGC_POSTS_URL = "https://api.linkedin.com/v2/ugcPosts"
REGISTER_UPLOAD_URL = "https://api.linkedin.com/v2/assets?action=registerUpload"
REST_POSTS_URL = "https://api.linkedin.com/rest/posts"
REST_DOCUMENTS_URL = "https://api.linkedin.com/rest/documents?action=initializeUpload"
DEFAULT_API_VERSION = "202611"  # versão mais recente da Marketing API a 22/11/2026 (suportada pelo menos 1 ano)
MAX_POST_CHARS = 3000
VISIBILITIES = {"PUBLIC": "Pública (qualquer pessoa no LinkedIn)", "CONNECTIONS": "Só as minhas ligações"}
MEDIA_KINDS = {"none": "Só texto", "image": "Imagem", "document": "Documento PDF (carrossel)", "video": "Vídeo",
               "poll": "Sondagem"}
# Limites documentados: imagens JPG/GIF/PNG; documentos até 100 MB; vídeo MP4 até 500 MB (o carregamento na
# aplicação fica limitado a 200 MB pelo Streamlit)
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_DOCUMENT_BYTES = 100 * 1024 * 1024
MAX_VIDEO_BYTES = 200 * 1024 * 1024
IMAGE_TYPES = {"png", "jpg", "jpeg", "gif"}
DOCUMENT_TYPES = {"pdf"}
VIDEO_TYPES = {"mp4"}
# Caracteres reservados do «little text format» (campo commentary da API /rest/posts)
_LITTLE_RESERVED = set("\\|{}@[]()<>*_~")


class LinkedInPublishError(DomainError):
    pass


@dataclass(frozen=True)
class PublishedPost:
    post_id: str
    url: str


@dataclass(frozen=True)
class PublishMedia:
    """Média a publicar. ``data`` são os bytes do ficheiro (imagem, PDF ou vídeo); ``poll`` a sondagem."""

    kind: str
    data: bytes = b""
    filename: str = ""
    title: str = ""
    poll: dict = field(default_factory=dict)


def api_version() -> str:
    value = os.environ.get("LINKEDIN_API_VERSION", "").strip()
    return value if re.fullmatch(r"20\d{4}", value) else DEFAULT_API_VERSION


def little_text(text: str) -> str:
    """Escapa o texto para o «little text format»; as hashtags (#palavra) continuam a ser hashtags."""
    out: list[str] = []
    for index, char in enumerate(text):
        if char in _LITTLE_RESERVED:
            out.append("\\" + char)
        elif char == "#":
            following = text[index + 1: index + 2]
            out.append("#" if following and (following.isalnum() or following == "_") else "\\#")
        else:
            out.append(char)
    return "".join(out)


def post_url(post_id: str) -> str:
    return f"https://www.linkedin.com/feed/update/{post_id}/" if post_id else ""


def validate_media(media: PublishMedia | None) -> None:
    if media is None or media.kind == "none":
        return
    if media.kind not in MEDIA_KINDS:
        raise LinkedInPublishError("Tipo de média desconhecido.")
    extension = media.filename.rsplit(".", 1)[-1].lower() if "." in media.filename else ""
    if media.kind == "poll":
        question = str(media.poll.get("question", "")).strip()
        options = [str(o).strip() for o in media.poll.get("options", []) if str(o).strip()]
        if not question or len(question) > 140:
            raise LinkedInPublishError("A pergunta da sondagem tem de ter entre 1 e 140 caracteres.")
        if not 2 <= len(options) <= 4 or any(len(o) > 30 for o in options):
            raise LinkedInPublishError("A sondagem precisa de 2 a 4 opções, cada uma com até 30 caracteres.")
        if len(set(options)) != len(options):
            raise LinkedInPublishError("As opções da sondagem têm de ser diferentes.")
        return
    if not media.data:
        raise LinkedInPublishError("Falta o ficheiro da média.")
    limits = {"image": (IMAGE_TYPES, MAX_IMAGE_BYTES), "document": (DOCUMENT_TYPES, MAX_DOCUMENT_BYTES),
              "video": (VIDEO_TYPES, MAX_VIDEO_BYTES)}
    types, max_bytes = limits[media.kind]
    if extension not in types:
        raise LinkedInPublishError(f"Formato não suportado para {MEDIA_KINDS[media.kind].lower()}: usa "
                                   + ", ".join(sorted(types)).upper() + ".")
    if len(media.data) > max_bytes:
        raise LinkedInPublishError(f"O ficheiro excede o limite de {max_bytes // (1024 * 1024)} MB.")


def build_payload(person_sub: str, text: str, visibility: str, *, category: str = "NONE",
                  asset: str = "", title: str = "") -> dict:
    content: dict = {"shareCommentary": {"text": text}, "shareMediaCategory": category}
    if asset:
        media = {"status": "READY", "media": asset}
        if title:
            media["title"] = {"text": title[:200]}
        content["media"] = [media]
    return {
        "author": f"urn:li:person:{person_sub}",
        "lifecycleState": "PUBLISHED",
        "specificContent": {"com.linkedin.ugc.ShareContent": content},
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": visibility},
    }


def build_rest_payload(person_sub: str, text: str, visibility: str, content: dict) -> dict:
    return {
        "author": f"urn:li:person:{person_sub}",
        "commentary": little_text(text),
        "visibility": visibility,
        "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
        "content": content,
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }


def poll_content(poll: dict) -> dict:
    return {"poll": {
        "question": str(poll["question"]).strip(),
        "options": [{"text": str(o).strip()} for o in poll["options"] if str(o).strip()],
        "settings": {"duration": poll.get("duration") or "SEVEN_DAYS"},
    }}


class _Client:
    def __init__(self, token: LinkedInToken, session: requests.Session | None) -> None:
        self.token = token
        self.http = session or requests.Session()

    def headers(self, *, rest: bool = False) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {self.token.access_token}", "X-Restli-Protocol-Version": "2.0.0",
                   "Content-Type": "application/json"}
        if rest:
            headers["Linkedin-Version"] = api_version()
        return headers

    def call(self, method: str, url: str, **kwargs) -> requests.Response:
        try:
            return self.http.request(method, url, timeout=(5, 120), **kwargs)
        except requests.RequestException as exc:
            raise LinkedInPublishError("Não foi possível contactar o LinkedIn. Nada foi publicado.") from exc

    def upload(self, url: str, data: bytes, extra_headers: dict | None = None) -> None:
        headers = {"Authorization": f"Bearer {self.token.access_token}", **(extra_headers or {})}
        response = self.call("PUT", url, data=data, headers=headers)
        if response.status_code == 405:  # a documentação mostra --upload-file (PUT) e fala em POST
            response = self.call("POST", url, data=data, headers=headers)
        if response.status_code not in (200, 201):
            raise LinkedInPublishError(f"O LinkedIn não aceitou o ficheiro (código {response.status_code}). "
                                       "Nada foi publicado.")


def _check(response: requests.Response, *, rest: bool = False) -> None:
    if response.status_code == 401:
        raise LinkedInPublishError("A autorização do LinkedIn já não é válida. Liga novamente o LinkedIn.")
    if response.status_code == 403:
        if rest:
            raise LinkedInPublishError("O LinkedIn recusou este tipo de publicação para a tua aplicação. Documentos e "
                                       "sondagens usam a API de publicações mais recente, que pode exigir um produto "
                                       "aprovado pelo LinkedIn. Publica como imagem ou só texto. Nada foi publicado.")
        raise LinkedInPublishError("O LinkedIn recusou a publicação: a aplicação não tem o produto «Share on LinkedIn».")
    if response.status_code == 422 or response.status_code == 400:
        raise LinkedInPublishError(f"O LinkedIn rejeitou o conteúdo (código {response.status_code}). Revê o texto e a "
                                   "média. Nada foi publicado.")
    if response.status_code == 426:
        raise LinkedInPublishError("A versão da API do LinkedIn configurada já não é aceite. Atualiza "
                                   "LINKEDIN_API_VERSION no .env.")
    if response.status_code == 429:
        raise LinkedInPublishError("Atingiste o limite diário de pedidos do LinkedIn. Tenta mais tarde.")
    if response.status_code not in (200, 201):
        raise LinkedInPublishError(f"O LinkedIn não aceitou o pedido (código {response.status_code}). "
                                   "Nada foi publicado.")


def _post_id(response: requests.Response) -> str:
    return response.headers.get("X-RestLi-Id") or response.headers.get("x-restli-id") or ""


def _register_upload(client: _Client, person_sub: str, recipe: str) -> tuple[str, str]:
    body = {"registerUploadRequest": {
        "recipes": [f"urn:li:digitalmediaRecipe:{recipe}"],
        "owner": f"urn:li:person:{person_sub}",
        "serviceRelationships": [{"relationshipType": "OWNER", "identifier": "urn:li:userGeneratedContent"}],
    }}
    response = client.call("POST", REGISTER_UPLOAD_URL, json=body, headers=client.headers())
    _check(response)
    try:
        value = response.json()["value"]
        upload_url = value["uploadMechanism"]["com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest"]["uploadUrl"]
        return upload_url, value["asset"]
    except (KeyError, TypeError, ValueError) as exc:
        raise LinkedInPublishError("Resposta inesperada do LinkedIn ao preparar o envio do ficheiro.") from exc


def _initialize_document(client: _Client, person_sub: str) -> tuple[str, str]:
    body = {"initializeUploadRequest": {"owner": f"urn:li:person:{person_sub}"}}
    response = client.call("POST", REST_DOCUMENTS_URL, json=body, headers=client.headers(rest=True))
    _check(response, rest=True)
    try:
        value = response.json()["value"]
        return value["uploadUrl"], value["document"]
    except (KeyError, TypeError, ValueError) as exc:
        raise LinkedInPublishError("Resposta inesperada do LinkedIn ao preparar o documento.") from exc


def publish(token: LinkedInToken, person_sub: str, text: str, *, visibility: str = "PUBLIC",
            media: PublishMedia | None = None, session: requests.Session | None = None) -> PublishedPost:
    text = text.strip()
    kind = media.kind if media is not None else "none"
    if not text and kind != "poll":
        raise LinkedInPublishError("O texto da publicação está vazio.")
    if len(text) > MAX_POST_CHARS:
        raise LinkedInPublishError(f"O texto tem {len(text)} caracteres; o limite configurado é {MAX_POST_CHARS}.")
    if visibility not in VISIBILITIES:
        raise LinkedInPublishError("Visibilidade inválida.")
    if token.expired:
        raise LinkedInPublishError("A autorização do LinkedIn expirou. Liga novamente o LinkedIn nas Definições.")
    if not token.has_scope("w_member_social"):
        raise LinkedInPublishError("A ligação ao LinkedIn não tem permissão para publicar (w_member_social).")
    validate_media(media)
    client = _Client(token, session)

    if kind in ("none", "image", "video"):
        category, asset, title = "NONE", "", ""
        if kind != "none":
            assert media is not None
            upload_url, asset = _register_upload(client, person_sub, f"feedshare-{kind}")
            client.upload(upload_url, media.data)
            category, title = kind.upper(), media.title
        payload = build_payload(person_sub, text, visibility, category=category, asset=asset, title=title)
        response = client.call("POST", UGC_POSTS_URL, json=payload, headers=client.headers())
        _check(response)
    else:
        assert media is not None
        if kind == "document":
            upload_url, document = _initialize_document(client, person_sub)
            client.upload(upload_url, media.data)
            content = {"media": {"title": (media.title or media.filename or "Documento")[:200], "id": document}}
        else:
            content = poll_content(media.poll)
        payload = build_rest_payload(person_sub, text, visibility, content)
        response = client.call("POST", REST_POSTS_URL, json=payload, headers=client.headers(rest=True))
        _check(response, rest=True)
    if response.status_code != 201:
        raise LinkedInPublishError(f"O LinkedIn não confirmou a publicação (código {response.status_code}).")
    post_id = _post_id(response)
    return PublishedPost(post_id=post_id, url=post_url(post_id))


def publish_text(token: LinkedInToken, person_sub: str, text: str, *, visibility: str = "PUBLIC",
                 session: requests.Session | None = None) -> PublishedPost:
    """Compatibilidade: publicação só de texto."""
    return publish(token, person_sub, text, visibility=visibility, session=session)
