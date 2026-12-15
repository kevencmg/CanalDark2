"""Gera Cards personalizados de abertura (PNG transparente) para os 4 canais (Relatos, Terror, Lendas BR, Apocalipse)."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


THEME_PALETTES = {
    "reddit_orange": {
        "bg": (22, 24, 29, 246),
        "border": (65, 70, 82, 255),
        "accent": (255, 69, 0, 255),
        "pill": (38, 42, 51, 255),
        "sub_prefix": "r/",
        "meta_fmt": "Postado por u/{author} • em alta",
        "share_label": "Compartilhar",
        "scared_face": False,
    },
    "horror_red": {
        "bg": (14, 11, 15, 248),
        "border": (120, 24, 34, 255),
        "accent": (220, 28, 46, 255),
        "pill": (32, 20, 26, 255),
        "sub_prefix": "r/",
        "meta_fmt": "Relato noturno por u/{author} • 03:17",
        "share_label": "Não leia sozinho",
        "scared_face": True,
    },
    "folklore_gold": {
        "bg": (15, 22, 18, 248),
        "border": (150, 118, 42, 255),
        "accent": (235, 172, 32, 255),
        "pill": (28, 38, 31, 255),
        "sub_prefix": "",
        "meta_fmt": "Origem: {author} • Arquivo Sombrio BR",
        "share_label": "Lenda Real?",
        "scared_face": True,
    },
    "apocalypse_amber": {
        "bg": (18, 19, 16, 248),
        "border": (185, 102, 20, 255),
        "accent": (255, 136, 0, 255),
        "pill": (36, 33, 26, 255),
        "sub_prefix": "",
        "meta_fmt": "{author} • Transmissão de Emergência",
        "share_label": "Sinal Ativo",
        "scared_face": True,
    },
}


_BLOCKED_USER_SUBSTRINGS: tuple[str, ...] = (
    "poop", "fart", "meme", "troll", "69", "420", "lmao", "lmfao", "rofl",
    "butt", "shit", "turd", "dick", "penis", "boob", "fuck", "bitch", "pussy",
    "jizz", "yeet", "uwu", "skibidi", "gyatt", "derp", "booger", "diarrhea",
    "barf", "puke", "horny", "booty", "twerk", "shrek", "amogus",
    "peido", "merda", "porra", "caralho", "zoeira",
)

_BLOCKED_USER_TOKENS: frozenset[str] = frozenset(
    {
        "lol", "pee", "ass", "anus", "cock", "tits", "cum", "fap", "sus",
        "crap", "weed", "bong", "bruh", "owo", "noob", "snot", "simp",
        "pepe", "doge", "bunda", "coco", "puta", "pinto", "rola",
    }
)


def _split_username_tokens(raw_name: str) -> list[str]:
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", raw_name)
    spaced = re.sub(r"([A-Za-z])(\d)", r"\1 \2", spaced)
    spaced = re.sub(r"(\d)([A-Za-z])", r"\1 \2", spaced)
    return [t.lower() for t in re.split(r"[^A-Za-z0-9]+", spaced) if t]


def sanitize_reddit_username(author: str, title: str = "", include_prefix: bool = False) -> str:
    """Filtra usernames cômicos/escatológicos/meme e gera handle sóbrio determinístico para relatos de terror."""
    raw = str(author or "").strip()
    clean = re.sub(r"^u/", "", raw, flags=re.IGNORECASE).strip()
    low = clean.lower()

    is_empty_or_deleted = not clean or low in ("[deleted]", "[removed]", "deleted", "anon", "anonymous")
    has_blocked_sub = any(term in low for term in _BLOCKED_USER_SUBSTRINGS)
    tokens = _split_username_tokens(clean)
    has_blocked_tok = any(tok in _BLOCKED_USER_TOKENS for tok in tokens)

    if is_empty_or_deleted or has_blocked_sub or has_blocked_tok:
        digest = hashlib.sha256(f"{title.strip()}|{raw}".encode("utf-8")).hexdigest()
        num = int(digest[:8], 16) % 9000 + 1000
        handle = f"throwaway_{num}"
    else:
        handle = clean

    return f"u/{handle}" if include_prefix else handle


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    win_fonts = Path("C:/Windows/Fonts")
    candidates = (
        ["segoeuib.ttf", "arialbd.ttf", "calibrib.ttf"]
        if bold
        else ["segoeui.ttf", "arial.ttf", "calibri.ttf"]
    )
    for name in candidates:
        p = win_fonts / name
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        test = f"{current} {word}".strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if (bbox[2] - bbox[0]) <= max_width or not current:
            current = test
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines[:5]


def generate_reddit_card(
    subreddit: str,
    author: str,
    title: str,
    upvotes: str,
    comments: str,
    output_path: str | Path,
    theme: str = "reddit_orange",
    visual_style: str = "flat25d",
) -> Path:
    """Cria o card temático de abertura (920px largura) adaptado para cada canal."""
    output_path = Path(output_path)
    pal = THEME_PALETTES.get(theme, THEME_PALETTES["reddit_orange"])
    card_w = 920
    pad_x = 42
    pad_y = 36

    font_sub = _load_font(28, bold=True)
    font_meta = _load_font(23, bold=False)
    font_title = _load_font(40, bold=True)
    font_footer = _load_font(25, bold=True)

    dummy = Image.new("RGBA", (card_w, 600), (0, 0, 0, 0))
    d_draw = ImageDraw.Draw(dummy)
    lines = _wrap_text(d_draw, title, font_title, card_w - pad_x * 2)

    line_h = 52
    header_h = 74
    footer_h = 68
    body_h = len(lines) * line_h + 24
    card_h = pad_y * 2 + header_h + body_h + footer_h

    margin = 24
    canvas = Image.new("RGBA", (card_w + margin * 2, card_h + margin * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    # Sombra externa suave
    draw.rounded_rectangle(
        (margin + 6, margin + 10, margin + card_w + 6, margin + card_h + 10),
        radius=34,
        fill=(0, 0, 0, 165),
    )

    x0, y0 = margin, margin
    x1, y1 = margin + card_w, margin + card_h
    draw.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=32,
        fill=pal["bg"],
        outline=pal["border"],
        width=3,
    )

    # Avatar circular colorido + personagem minimalista (Flat 2.5D ou Lego)
    av_r = 28
    av_cx = x0 + pad_x + av_r
    av_cy = y0 + pad_y + av_r
    draw.ellipse(
        (av_cx - av_r, av_cy - av_r, av_cx + av_r, av_cy + av_r),
        fill=pal["accent"],
    )
    if visual_style == "lego":
        draw.rounded_rectangle(
            (av_cx - 14, av_cy - 12, av_cx + 14, av_cy + 15),
            radius=6,
            fill=(255, 213, 0, 255),
        )
        draw.rounded_rectangle(
            (av_cx - 7, av_cy - 18, av_cx + 7, av_cy - 11),
            radius=2,
            fill=(255, 213, 0, 255),
        )
    else:
        # Avatar Flat Vector minimalista (cabeça redonda limpa + ombros cápsula)
        draw.pieslice((av_cx - 18, av_cy + 5, av_cx + 18, av_cy + 30), start=180, end=360, fill=(255, 255, 255, 235))
        draw.ellipse((av_cx - 13, av_cy - 16, av_cx + 13, av_cy + 10), fill=(255, 224, 189, 255))
    eye_y_off = -2 if visual_style == "lego" else -5
    draw.ellipse((av_cx - 7, av_cy + eye_y_off - 2, av_cx - 3, av_cy + eye_y_off + 2), fill=(25, 25, 25, 255))
    draw.ellipse((av_cx + 3, av_cy + eye_y_off - 2, av_cx + 7, av_cy + eye_y_off + 2), fill=(25, 25, 25, 255))
    if pal["scared_face"]:
        my_off = 4 if visual_style == "lego" else 1
        draw.ellipse((av_cx - 4, av_cy + my_off, av_cx + 4, av_cy + my_off + 7), outline=(25, 25, 25, 255), width=2)

    # Cabeçalho e Subtítulo
    text_x = av_cx + av_r + 18
    prefix = pal["sub_prefix"]
    sub_label = f"{prefix}{subreddit}" if prefix and not subreddit.startswith(prefix) else subreddit
    draw.text((text_x, y0 + pad_y - 2), sub_label, font=font_sub, fill=(255, 255, 255, 255))
    safe_author = sanitize_reddit_username(author, title=title, include_prefix=False)
    draw.text(
        (text_x, y0 + pad_y + 31),
        pal["meta_fmt"].format(author=safe_author),
        font=font_meta,
        fill=(175, 180, 190, 255),
    )

    # Badges superiores
    badge_x = x1 - pad_x - 84
    badge_y = y0 + pad_y + 12
    badge_colors = (
        [pal["accent"], (255, 195, 0, 255), (140, 145, 160, 255)]
        if pal["scared_face"]
        else [(255, 195, 0, 255), (0, 195, 255, 255), (255, 85, 120, 255)]
    )
    for color in badge_colors:
        draw.ellipse((badge_x, badge_y, badge_x + 22, badge_y + 22), fill=color)
        badge_x += 28

    # Título principal
    cur_y = y0 + pad_y + header_h + 6
    for line in lines:
        draw.text((x0 + pad_x, cur_y), line, font=font_title, fill=(248, 250, 252, 255))
        cur_y += line_h

    # Rodapé vetorial
    foot_y = y1 - pad_y - 44
    draw.rounded_rectangle(
        (x0 + pad_x, foot_y, x0 + pad_x + 185, foot_y + 46),
        radius=23,
        fill=pal["pill"],
    )
    draw.text(
        (x0 + pad_x + 22, foot_y + 7),
        f"▲ {upvotes}  ▼",
        font=font_footer,
        fill=pal["accent"],
    )

    c_x = x0 + pad_x + 205
    draw.rounded_rectangle(
        (c_x, foot_y, c_x + 175, foot_y + 46),
        radius=23,
        fill=pal["pill"],
    )
    bx, by = c_x + 24, foot_y + 12
    draw.rounded_rectangle((bx, by, bx + 24, by + 18), radius=5, outline=(220, 226, 235, 255), width=3)
    draw.polygon([(bx + 6, by + 18), (bx + 13, by + 18), (bx + 5, by + 24)], fill=(220, 226, 235, 255))
    draw.text(
        (bx + 34, foot_y + 7),
        f"{comments}",
        font=font_footer,
        fill=(220, 226, 235, 255),
    )

    s_x = c_x + 195
    draw.rounded_rectangle(
        (s_x, foot_y, s_x + 275, foot_y + 46),
        radius=23,
        fill=pal["pill"],
    )
    ax, ay = s_x + 22, foot_y + 13
    draw.line([(ax, ay + 18), (ax + 18, ay)], fill=(220, 226, 235, 255), width=3)
    draw.line([(ax + 7, ay), (ax + 18, ay), (ax + 18, ay + 11)], fill=(220, 226, 235, 255), width=3)
    draw.text(
        (ax + 26, foot_y + 7),
        pal["share_label"],
        font=font_footer,
        fill=(220, 226, 235, 255),
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, "PNG")
    return output_path
