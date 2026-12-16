"""Publicar no LinkedIn a partir de qualquer ponto (criador, calendário, plano, agente).

Fluxo, sempre iniciado por um clique e uma confirmação explícita do utilizador:
1. a publicação é criada no calendário (ou atualizada) e marcada como «Aprovada» — a confirmação é a aprovação;
2. a média escolhida fica associada à publicação;
3. o pedido é enviado ao LinkedIn (``linkedin/publisher.py``);
4. só com sucesso a publicação passa a «Publicada», com o URL, e entra nas publicações analisadas.
Se o LinkedIn falhar, a publicação fica aprovada no calendário e nada é marcado como publicado.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from growth_agent.constants import PostStatus, PostType
from growth_agent.db.models import ContentPost
from growth_agent.linkedin.oauth import LinkedInToken
from growth_agent.linkedin.publisher import PublishedPost, PublishMedia, publish
from growth_agent.services.content_service import ContentService
from growth_agent.services.errors import InvalidTransition
from growth_agent.services.linkedin_data_service import LinkedInDataService
from growth_agent.services.media_service import MediaService
from growth_agent.utils.dates import today_local


@dataclass
class PublishRequest:
    text: str
    title: str
    visibility: str = "PUBLIC"
    media: PublishMedia | None = None
    media_meta: dict = field(default_factory=dict)
    post_id: int | None = None
    post_type: str = PostType.EDUCATIONAL
    objective: str = ""
    pillar: str = ""
    origin_provider: str = "manual"
    origin_model: str = ""
    prompt_version: str = ""


@dataclass(frozen=True)
class PublishOutcome:
    post: ContentPost
    url: str


class PublishingService:
    def __init__(self, content: ContentService, media: MediaService, linkedin: LinkedInDataService) -> None:
        self.content = content
        self.media = media
        self.linkedin = linkedin

    def prepare(self, req: PublishRequest) -> ContentPost:
        """Cria ou atualiza a publicação no calendário, aprova-a e associa a média (sem publicar)."""
        text = req.text.strip()
        if not text and req.media is not None and req.media.kind == "poll":
            text = str(req.media.poll.get("question", "")).strip()
        title = req.title.strip()[:150] or (text.splitlines()[0][:150] if text else "Publicação")
        data = {"title": title, "content": text, "post_type": req.post_type, "objective": req.objective,
                "pillar": req.pillar}
        if req.post_id is None:
            post = self.content.create(data, status=PostStatus.IN_REVIEW, origin_provider=req.origin_provider,
                                       origin_model=req.origin_model, prompt_version=req.prompt_version)
        else:
            post = self.content.get(req.post_id)
            if post.status in (PostStatus.PUBLISHED, PostStatus.ARCHIVED):
                raise InvalidTransition("Esta publicação já foi publicada ou está arquivada.")
            if post.content.strip() != req.text.strip():
                post = self.content.update(post.id, {**data, "title": post.title, "post_type": post.post_type,
                                                     "objective": post.objective, "pillar": post.pillar}).post
        if post.status in (PostStatus.DRAFT, PostStatus.IN_REVIEW):
            post = self.content.change_status(post.id, PostStatus.APPROVED)
        kind = req.media.kind if req.media is not None else "none"
        file_name = ""
        if req.media is not None and req.media.data and kind in ("image", "document", "video"):
            extension = (req.media.filename.rsplit(".", 1)[-1] if "." in req.media.filename else "bin").lower()
            file_name = self.media.save_file(req.media.data, extension)
        meta = dict(req.media_meta)
        if req.media is not None and kind == "poll":
            meta["poll"] = req.media.poll
        if req.media is not None and req.media.title:
            meta["title"] = req.media.title
        return self.media.attach(post.id, kind, file_name=file_name, meta=meta)

    def publish(self, token: LinkedInToken, person_sub: str, req: PublishRequest, *,
                publisher: Callable[..., PublishedPost] = publish) -> PublishOutcome:
        post = self.prepare(req)
        result = publisher(token, person_sub, req.text, visibility=req.visibility, media=req.media)
        post = self.content.change_status(post.id, PostStatus.PUBLISHED, published_date=today_local(),
                                          published_url=result.url)
        self.linkedin.record_app_post(url=result.url, text=req.text, published_on=today_local())
        return PublishOutcome(post, result.url)
