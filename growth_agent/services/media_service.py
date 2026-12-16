"""Média das publicações: texto gerado pela IA para gráficos/carrosséis/sondagens, desenho local e ficheiros.

Os ficheiros (gráficos desenhados, PDF, imagens e vídeos carregados) ficam na pasta ``media/<espaço>`` ao lado da
base de dados da conta; a base de dados guarda só o nome do ficheiro.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import replace
from pathlib import Path

from growth_agent.ai.engine import AIEngine, StructuredResult
from growth_agent.ai.prompts import media as media_prompt
from growth_agent.db import Database
from growth_agent.db.models import ContentPost
from growth_agent.media import cards
from growth_agent.schemas.ai_outputs import CardContent, CarouselContent, PollDraft
from growth_agent.services.errors import NotFound, ValidationFailed
from growth_agent.services.profile_service import ProfileService

_FILE_RE = re.compile(r"^[0-9a-f]{32}\.(png|jpg|jpeg|gif|pdf|mp4)$")
MEDIA_KINDS = ("none", "image", "document", "video", "poll")


def _digits(text: str) -> set[str]:
    return set(re.findall(r"\d+", text or ""))


class MediaService:
    def __init__(self, db: Database, profiles: ProfileService, *, field_limit: int = 4000) -> None:
        self.db = db
        self.profiles = profiles
        self.field_limit = field_limit
        self.media_dir = Path(db.path).parent / "media" / Path(db.path).stem

    # --- Texto gerado pela IA -----------------------------------------------------------------

    def _profile(self) -> dict:
        return ProfileService.as_context(self.profiles.require())

    def _require_text(self, text: str) -> str:
        if not text.strip():
            raise ValidationFailed("Escreve ou gera primeiro o texto da publicação.")
        return text

    def card_text(self, engine: AIEngine, text: str, *, template: str = "") -> StructuredResult[CardContent]:
        request = media_prompt.build_card(self._profile(), self._require_text(text), template=template,
                                          field_limit=self.field_limit)
        result = engine.structured(request, CardContent)
        return replace(result, data=self.safe_card(result.data, text))

    @staticmethod
    def safe_card(card: CardContent, source: str) -> CardContent:
        """Um «número-chave» só é aceite se o número constar do texto de origem (correção determinística)."""
        if card.template == "number" and (not card.highlight or not _digits(card.highlight) <= _digits(source)
                                          or not _digits(card.highlight)):
            return card.model_copy(update={"template": "statement", "highlight": ""})
        return card

    def carousel_text(self, engine: AIEngine, text: str, *, slides: int = 5) -> StructuredResult[CarouselContent]:
        request = media_prompt.build_carousel(self._profile(), self._require_text(text), slides=slides,
                                              field_limit=self.field_limit)
        return engine.structured(request, CarouselContent)

    def poll_draft(self, engine: AIEngine, text: str) -> StructuredResult[PollDraft]:
        request = media_prompt.build_poll(self._profile(), self._require_text(text), field_limit=self.field_limit)
        return engine.structured(request, PollDraft)

    # --- Desenho ------------------------------------------------------------------------------

    @staticmethod
    def render_card(card: CardContent, *, theme: str = "violeta", footer: str = "") -> bytes:
        return cards.render_card(card.template, title=card.title, lines=card.lines, highlight=card.highlight,
                                 footer=footer, theme=theme)

    @staticmethod
    def slides(carousel: CarouselContent) -> list[cards.Slide]:
        return [cards.Slide(s.title, s.body) for s in carousel.slides]

    def render_carousel(self, carousel: CarouselContent, *, theme: str = "violeta", footer: str = "") -> bytes:
        return cards.render_carousel(self.slides(carousel), footer=footer, theme=theme)

    def carousel_preview(self, carousel: CarouselContent, *, theme: str = "violeta", footer: str = "") -> list[bytes]:
        return cards.carousel_preview(self.slides(carousel), footer=footer, theme=theme)

    # --- Ficheiros ----------------------------------------------------------------------------

    def save_file(self, data: bytes, extension: str) -> str:
        extension = extension.lower().lstrip(".")
        name = f"{uuid.uuid4().hex}.{extension}"
        if not _FILE_RE.match(name):
            raise ValidationFailed("Formato de ficheiro não suportado.")
        self.media_dir.mkdir(parents=True, exist_ok=True)
        (self.media_dir / name).write_bytes(data)
        return name

    def load_file(self, name: str) -> bytes:
        if not _FILE_RE.match(name or ""):
            raise NotFound("O ficheiro de média não existe.")
        path = self.media_dir / name
        if not path.is_file():
            raise NotFound("O ficheiro de média já não existe (pode ter sido apagado).")
        return path.read_bytes()

    def delete_file(self, name: str) -> None:
        if _FILE_RE.match(name or ""):
            (self.media_dir / name).unlink(missing_ok=True)

    def attach(self, post_id: int, kind: str, *, file_name: str = "", meta: dict | None = None) -> ContentPost:
        if kind not in MEDIA_KINDS:
            raise ValidationFailed("Tipo de média desconhecido.")
        with self.db.session() as s:
            post = s.get(ContentPost, post_id)
            if post is None:
                raise NotFound("A publicação já não existe.")
            old_file = post.media_file
            post.media_kind = kind
            post.media_file = file_name if kind in ("image", "document", "video") else ""
            post.media_meta = dict(meta or {})
            s.flush()
        if old_file and old_file != file_name:
            self.delete_file(old_file)
        return post
