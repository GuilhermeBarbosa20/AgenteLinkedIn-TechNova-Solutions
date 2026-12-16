"""Gráficos para publicações, desenhados localmente com o Pillow (sem IA de imagem, sem custos).

- ``render_card``: imagem quadrada 1080×1080 (PNG) a partir de um modelo — citação, lista de dicas, número-chave
  ou frase de destaque.
- ``render_carousel``: documento PDF com diapositivos 1080×1350 (o LinkedIn mostra os documentos como carrossel).

O texto vem do utilizador ou da IA (revisto pelo utilizador); a aplicação só trata do desenho.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CARD_SIZE = (1080, 1080)
SLIDE_SIZE = (1080, 1350)
TEMPLATES = {
    "quote": "Citação",
    "tips": "Lista de dicas",
    "number": "Número-chave",
    "statement": "Frase de destaque",
}


@dataclass(frozen=True)
class Theme:
    label: str
    background: str
    text: str
    muted: str
    accent: str


THEMES: dict[str, Theme] = {
    "violeta": Theme("Violeta", "#4F46E5", "#FFFFFF", "#E0E7FF", "#FDE68A"),
    "escuro": Theme("Escuro", "#111827", "#F9FAFB", "#9CA3AF", "#60A5FA"),
    "claro": Theme("Claro", "#FFFFFF", "#111827", "#6B7280", "#4F46E5"),
}

_FONT_CANDIDATES = {
    "regular": ["C:/Windows/Fonts/segoeui.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf"],
    "bold": ["C:/Windows/Fonts/segoeuib.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
             "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf"],
}


@lru_cache(maxsize=64)
def _font(weight: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in _FONT_CANDIDATES[weight]:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default(size)  # fonte incluída no Pillow (sem negrito)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        words, current = paragraph.split(), ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if draw.textlength(candidate, font=font) <= width or not current:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def _fit(draw: ImageDraw.ImageDraw, text: str, weight: str, width: int, height: int, start: int,
         minimum: int = 26, spacing: float = 1.25) -> tuple[ImageFont.ImageFont, list[str], int]:
    """Maior tamanho de letra (até ``start``) em que o texto cabe na caixa."""
    size = start
    while True:
        font = _font(weight, size)
        lines = _wrap(draw, text, font, width)
        line_height = int(size * spacing)
        if line_height * len(lines) <= height or size <= minimum:
            return font, lines, line_height
        size -= 4


def _draw_lines(draw: ImageDraw.ImageDraw, lines: list[str], font: ImageFont.ImageFont, x: int, y: int,
                line_height: int, fill: str) -> int:
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += line_height
    return y


def _footer(draw: ImageDraw.ImageDraw, size: tuple[int, int], theme: Theme, footer: str, page: str = "") -> None:
    width, height = size
    draw.rectangle((80, height - 150, 200, height - 144), fill=theme.accent)
    font = _font("regular", 34)
    if footer:
        draw.text((80, height - 120), footer[:60], font=font, fill=theme.muted)
    if page:
        draw.text((width - 80 - draw.textlength(page, font=font), height - 120), page, font=font, fill=theme.muted)


def render_card(template: str, *, title: str, lines: list[str] | None = None, highlight: str = "",
                footer: str = "", theme: str = "violeta") -> bytes:
    """Desenha um cartão quadrado e devolve os bytes PNG."""
    if template not in TEMPLATES:
        raise ValueError(f"Modelo de gráfico desconhecido: {template}")
    palette = THEMES.get(theme, THEMES["violeta"])
    image = Image.new("RGB", CARD_SIZE, palette.background)
    draw = ImageDraw.Draw(image)
    width = CARD_SIZE[0] - 160
    items = [line.strip() for line in (lines or []) if line.strip()]
    if template == "quote":
        draw.text((70, 40), "“", font=_font("bold", 260), fill=palette.accent)
        font, wrapped, lh = _fit(draw, title, "bold", width, 560, 78)
        y = _draw_lines(draw, wrapped, font, 80, 300, lh, palette.text)
        if items:
            _draw_lines(draw, _wrap(draw, items[0], _font("regular", 38), width), _font("regular", 38), 80, y + 30,
                        48, palette.muted)
    elif template == "tips":
        font, wrapped, lh = _fit(draw, title, "bold", width, 260, 70)
        y = _draw_lines(draw, wrapped, font, 80, 110, lh, palette.text) + 40
        body = _font("regular", 42 if len(items) <= 4 else 36)
        for index, item in enumerate(items[:6], start=1):
            draw.ellipse((80, y + 4, 136, y + 60), fill=palette.accent)
            label = str(index)
            number_font = _font("bold", 32)
            draw.text((108 - draw.textlength(label, font=number_font) / 2, y + 12), label, font=number_font,
                      fill=palette.background)
            wrapped_item = _wrap(draw, item, body, width - 90)
            y = _draw_lines(draw, wrapped_item, body, 166, y + 6, int(body.size * 1.25), palette.text) + 26
    elif template == "number":
        value = (highlight or "").strip()[:12] or "?"
        big = _font("bold", 300 if len(value) <= 4 else 200)
        draw.text((80, 150), value, font=big, fill=palette.accent)
        font, wrapped, lh = _fit(draw, title, "bold", width, 330, 64)
        y = _draw_lines(draw, wrapped, font, 80, 520, lh, palette.text)
        if items:
            _draw_lines(draw, _wrap(draw, items[0], _font("regular", 36), width), _font("regular", 36), 80, y + 24,
                        46, palette.muted)
    else:  # statement
        font, wrapped, lh = _fit(draw, title, "bold", width, 620, 92)
        y = _draw_lines(draw, wrapped, font, 80, 180, lh, palette.text)
        if items:
            _draw_lines(draw, _wrap(draw, items[0], _font("regular", 40), width), _font("regular", 40), 80, y + 40,
                        52, palette.muted)
    _footer(draw, CARD_SIZE, palette, footer)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


@dataclass(frozen=True)
class Slide:
    title: str
    body: str = ""


def render_slide(slide: Slide, *, index: int, total: int, footer: str, theme: str = "violeta",
                 cover: bool = False) -> Image.Image:
    palette = THEMES.get(theme, THEMES["violeta"])
    image = Image.new("RGB", SLIDE_SIZE, palette.background)
    draw = ImageDraw.Draw(image)
    width = SLIDE_SIZE[0] - 160
    if cover:
        draw.rectangle((80, 200, 240, 212), fill=palette.accent)
        font, wrapped, lh = _fit(draw, slide.title, "bold", width, 640, 100)
        y = _draw_lines(draw, wrapped, font, 80, 260, lh, palette.text)
        if slide.body:
            sub = _font("regular", 42)
            _draw_lines(draw, _wrap(draw, slide.body, sub, width), sub, 80, y + 40, 54, palette.muted)
        hint = _font("regular", 34)
        draw.text((80, SLIDE_SIZE[1] - 230), "Desliza para o lado  →", font=hint, fill=palette.accent)
    else:
        number = _font("bold", 40)
        draw.text((80, 110), f"{index:02d}", font=number, fill=palette.accent)
        font, wrapped, lh = _fit(draw, slide.title, "bold", width, 330, 72)
        y = _draw_lines(draw, wrapped, font, 80, 180, lh, palette.text) + 40
        if slide.body:
            body_font, body_lines, body_lh = _fit(draw, slide.body, "regular", width, SLIDE_SIZE[1] - y - 260, 46, 30)
            _draw_lines(draw, body_lines, body_font, 80, y, body_lh, palette.text)
    _footer(draw, SLIDE_SIZE, palette, footer, f"{index}/{total}")
    return image


def render_carousel(slides: list[Slide], *, footer: str = "", theme: str = "violeta") -> bytes:
    """Desenha os diapositivos (o primeiro é a capa) e devolve os bytes de um PDF."""
    if not slides:
        raise ValueError("O carrossel precisa de pelo menos um diapositivo.")
    total = len(slides)
    pages = [render_slide(slide, index=i + 1, total=total, footer=footer, theme=theme, cover=i == 0)
             for i, slide in enumerate(slides)]
    buffer = io.BytesIO()
    pages[0].save(buffer, format="PDF", save_all=True, append_images=pages[1:], resolution=150)
    return buffer.getvalue()


def carousel_preview(slides: list[Slide], *, footer: str = "", theme: str = "violeta") -> list[bytes]:
    """Imagens PNG (reduzidas) dos diapositivos, para pré-visualização na interface."""
    total = len(slides)
    previews: list[bytes] = []
    for i, slide in enumerate(slides):
        image = render_slide(slide, index=i + 1, total=total, footer=footer, theme=theme, cover=i == 0)
        image.thumbnail((540, 675))
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        previews.append(buffer.getvalue())
    return previews
