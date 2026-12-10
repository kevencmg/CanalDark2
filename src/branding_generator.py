"""Gerador do Kit de Identidade Visual (Avatares 800x800 + Banners YouTube 2560x1440) para os 4 Canais."""

from __future__ import annotations

import time
import urllib.parse
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import requests

from src.config import OUTPUT_DIR


BRANDING_SPECS = [
    {
        "key": "relatos",
        "name": "RELATOS EM BLOCOS",
        "handle": "@RelatosEmBlocos",
        "tagline": "AS HISTÓRIAS MAIS ABSURDAS DO REDDIT EM LEGO • VÍDEO NOVO TODO DIA",
        "bio": "🧱 Dramas e relatos reais do Reddit em versão LEGO!\n🎬 Vídeo novo todo dia — Quem é o babaca? Comente seu veredito 👇",
        "bg_dark": (20, 24, 34),
        "accent": (255, 82, 20),
        "secondary": (255, 213, 0),
        "avatar_prompt": (
            "3D LEGO minifigure portrait icon, expressive yellow LEGO minifigure wearing headphones and a bright orange hoodie "
            "holding a tiny studio microphone with a shocked gossip expression, glossy ABS plastic, studio rim lighting, "
            "clean dark background, centered square avatar, The LEGO Movie 3D render, no text"
        ),
    },
    {
        "key": "terror",
        "name": "TERROR EM BLOCOS",
        "handle": "@TerrorEmBlocos",
        "tagline": "RELATOS REAIS DE TERROR DO REDDIT • NÃO ASSISTA SOZINHO ÀS 03:00",
        "bio": "🕯️ Histórias reais e sobrenaturais do Reddit em LEGO.\n😨 Assista de luz acesa • Relato sombrio novo todo dia!",
        "bg_dark": (14, 10, 15),
        "accent": (220, 28, 46),
        "secondary": (180, 20, 35),
        "avatar_prompt": (
            "3D horror LEGO minifigure portrait icon, terrified yellow LEGO minifigure in a dark black hoodie holding up "
            "a glowing flashlight in dark fog with red and cold blue rim lighting, glossy ABS plastic, centered square avatar, "
            "The LEGO Movie 3D render, no text"
        ),
    },
    {
        "key": "lendas",
        "name": "LENDAS EM BLOCOS BR",
        "handle": "@LendasEmBlocos",
        "tagline": "FOLCLORE SOMBRIO, MISTÉRIOS E LENDAS URBANAS DO BRASIL EM LEGO",
        "bio": "🇧🇷 As lendas urbanas e mistérios mais assustadores do Brasil em LEGO!\n🕯️ Setealém • Caso Varginha • Folclore Sombrio 👇",
        "bg_dark": (14, 22, 17),
        "accent": (235, 172, 32),
        "secondary": (46, 140, 82),
        "avatar_prompt": (
            "3D mystery LEGO minifigure portrait icon, curious yellow LEGO minifigure explorer holding an old glowing golden lantern "
            "in a misty dark Brazilian forest at night, warm amber and emerald rim lighting, glossy plastic, square avatar, no text"
        ),
    },
    {
        "key": "apocalipse",
        "name": "SOBREVIVENTE EM BLOCOS",
        "handle": "@SobreviventeEmBlocos",
        "tagline": "MINI-SÉRIES DE SOBREVIVÊNCIA NO APOCALIPSE • ZUMBI • ALIEN • FIM DO MUNDO",
        "bio": "☢️ Séries completas de sobrevivência no Apocalipse em LEGO!\n📺 Acompanhe desde a Parte 1 no perfil e tente sobreviver 👇",
        "bg_dark": (18, 18, 15),
        "accent": (255, 136, 0),
        "secondary": (210, 85, 15),
        "avatar_prompt": (
            "3D post-apocalyptic survivor LEGO minifigure portrait icon, gritty yellow LEGO minifigure wearing an olive tactical jacket, "
            "goggles on forehead, and backpack with dramatic orange firelight rim glow, glossy plastic, square avatar, no text"
        ),
    },
]


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    win_fonts = Path("C:/Windows/Fonts")
    names = ["arialbd.ttf", "segoeuib.ttf", "impact.ttf"] if bold else ["segoeui.ttf", "arial.ttf"]
    for n in names:
        p = win_fonts / n
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _fetch_square_lego_portrait(prompt: str, seed: int, fallback_bg: tuple[int, int, int], accent: tuple[int, int, int]) -> Image.Image:
    encoded = urllib.parse.quote(prompt[:350])
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=768&height=768&seed={seed}&model=flux&nologo=true"
    for attempt in range(2):
        try:
            resp = requests.get(url, headers={"User-Agent": f"CanalDarkBranding/{seed}"}, timeout=55)
            if resp.status_code == 200 and len(resp.content) > 10_000:
                img = Image.open(BytesIO(resp.content)).convert("RGB")
                w, h = img.size
                m = int(w * 0.05)
                img = img.crop((m, m, w - m, h - m)).resize((800, 800), Image.Resampling.LANCZOS)
                time.sleep(7.0)
                return img
        except Exception:
            pass
        time.sleep(5.0)

    # Fallback vetorial limpo estilo cabeça Lego icônica
    img = Image.new("RGB", (800, 800), fallback_bg)
    d = ImageDraw.Draw(img)
    d.ellipse((90, 90, 710, 710), fill=accent)
    d.rounded_rectangle((310, 175, 490, 240), radius=18, fill=(255, 213, 0))
    d.rounded_rectangle((225, 230, 575, 575), radius=80, fill=(255, 213, 0))
    d.ellipse((305, 345, 355, 405), fill=(22, 22, 22))
    d.ellipse((445, 345, 495, 405), fill=(22, 22, 22))
    d.ellipse((375, 445, 425, 495), outline=(22, 22, 22), width=12)
    return img


def _add_avatar_ring(img: Image.Image, accent: tuple[int, int, int], bg_dark: tuple[int, int, int]) -> Image.Image:
    """Recorta em medalhão circular limpo sobre fundo escuro + aro neon na borda (ideal para YouTube/TikTok/Reels)."""
    base = Image.new("RGB", (800, 800), bg_dark)
    mask = Image.new("L", (760, 760), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 760, 760), fill=255)
    cropped = img.resize((760, 760), Image.Resampling.LANCZOS)
    base.paste(cropped, (20, 20), mask)
    draw = ImageDraw.Draw(base)
    draw.ellipse((16, 16, 784, 784), outline=accent, width=20)
    return base


def _build_youtube_banner(spec: dict, avatar_img: Image.Image) -> Image.Image:
    """Cria Banner 2560x1440 com toda informação crítica centralizada na Safe Area oficial (1546x423)."""
    W, H = 2560, 1440
    bg = spec["bg_dark"]
    accent = spec["accent"]
    banner = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(banner)

    # Textura de studs de placa LEGO no fundo inteiro
    step = 80
    stud_dark = tuple(max(0, c - 7) for c in bg)
    stud_light = tuple(min(255, c + 12) for c in bg)
    for y in range(40, H, step):
        for x in range(40, W, step):
            draw.ellipse((x - 22, y - 22, x + 22, y + 22), fill=stud_dark)
            draw.ellipse((x - 20, y - 24, x + 20, y + 16), fill=stud_light)

    # Faixa central da Safe Area (y=508..931, x=507..2053)
    sx0, sy0, sx1, sy1 = 507, 508, 2053, 931
    draw.rounded_rectangle(
        (sx0 + 20, sy0 + 20, sx1 - 20, sy1 - 20),
        radius=36,
        fill=tuple(max(0, c - 4) for c in bg),
        outline=accent,
        width=6,
    )

    # Cola medalhão do avatar na esquerda da Safe Area
    av_size = 290
    av_resized = avatar_img.resize((av_size, av_size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (av_size, av_size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, av_size, av_size), fill=255)
    av_x = sx0 + 75
    av_y = (H - av_size) // 2
    banner.paste(av_resized, (av_x, av_y), mask)
    draw.ellipse((av_x, av_y, av_x + av_size, av_y + av_size), outline=accent, width=8)

    # Textos na Safe Area
    tx = av_x + av_size + 52
    font_title = _load_font(68, bold=True)
    font_tag = _load_font(26, bold=True)
    font_handle = _load_font(34, bold=True)

    draw.text((tx, sy0 + 95), spec["name"], font=font_title, fill=(255, 255, 255))
    draw.text((tx, sy0 + 188), spec["tagline"], font=font_tag, fill=(215, 220, 230))

    # Pílula de Handle com largura dinâmica exata
    pill_y = sy0 + 250
    pill_text = f"{spec['handle']}  •  INSCREVA-SE"
    tb = draw.textbbox((0, 0), pill_text, font=font_handle)
    pill_w = (tb[2] - tb[0]) + 64
    draw.rounded_rectangle((tx, pill_y, tx + pill_w, pill_y + 64), radius=32, fill=accent)
    draw.text((tx + 32, pill_y + 11), pill_text, font=font_handle, fill=(255, 255, 255))

    return banner


def generate_all_branding() -> Path:
    brand_dir = OUTPUT_DIR / "kit_identidade_canais"
    brand_dir.mkdir(parents=True, exist_ok=True)

    guide_lines = ["# KIT DE CRIAÇÃO DOS 4 CANAIS (NOMES, ARROBAS E BIOS PRONTAS)\n"]

    for idx, spec in enumerate(BRANDING_SPECS, start=1):
        ch_dir = brand_dir / f"canal_{idx}_{spec['key']}"
        ch_dir.mkdir(parents=True, exist_ok=True)

        avatar_path = ch_dir / f"avatar_{spec['key']}_800x800.png"
        banner_path = ch_dir / f"banner_youtube_{spec['key']}_2560x1440.png"

        print(f"[{idx}/4] Gerando avatar e banner para {spec['name']}...")
        # Usa cena 3D protagonista existente se disponível ou busca retrato 3D novo
        existing_heroes = {
            "relatos": OUTPUT_DIR / "canal_1_relatos" / "piloto_01_gta6" / "scenes" / "scene_06.png",
            "terror": OUTPUT_DIR / "canal_2_terror_reddit" / "piloto_terror_1y2grsz" / "scenes" / "scene_01.png",
            "lendas": OUTPUT_DIR / "canal_3_lendas_br" / "piloto_lendas_corpo_seco" / "scenes" / "scene_03.png",
            "apocalipse": OUTPUT_DIR / "canal_4_apocalipse" / "piloto_zumbi_parte_01" / "scenes" / "scene_01.png",
        }
        hero_path = existing_heroes.get(spec["key"])
        if hero_path and hero_path.exists():
            src_img = Image.open(hero_path).convert("RGB")
            w, h = src_img.size
            side = min(w, h)
            top = max(0, int(h * 0.18))
            if top + side > h:
                top = (h - side) // 2
            left = (w - side) // 2
            raw_av = src_img.crop((left, top, left + side, top + side)).resize((800, 800), Image.Resampling.LANCZOS)
        else:
            raw_av = _fetch_square_lego_portrait(
                spec["avatar_prompt"],
                seed=8000 + idx * 37,
                fallback_bg=spec["bg_dark"],
                accent=spec["accent"],
            )
        final_av = _add_avatar_ring(raw_av, spec["accent"], spec["bg_dark"])
        final_av.save(avatar_path, "PNG")

        banner = _build_youtube_banner(spec, final_av)
        banner.save(banner_path, "PNG")

        info_txt = (
            f"NOME DO CANAL: {spec['name']}\n"
            f"HANDLE SUGERIDO: {spec['handle']}\n\n"
            f"BIO (INSTAGRAM / TIKTOK / DESCRIÇÃO DO YOUTUBE):\n{spec['bio']}\n"
        )
        (ch_dir / "dados_do_perfil.txt").write_text(info_txt, encoding="utf-8")
        guide_lines.append(f"## Canal {idx}: {spec['name']} ({spec['handle']})\n{spec['bio']}\n")

    (brand_dir / "RESUMO_TODOS_OS_CANAIS.md").write_text("\n".join(guide_lines), encoding="utf-8")
    return brand_dir


if __name__ == "__main__":
    out = generate_all_branding()
    print(f"Kit gerado em: {out}")
