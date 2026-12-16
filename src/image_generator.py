"""Geração automática de cenas verticais 9:16 no estilo Lego 3D (com cache e fallback gratuito)."""

from __future__ import annotations

import random
import time
import urllib.parse
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import requests

from src.config import (
    GEMINI_API_KEY,
    LONG_HORROR_STYLE_PREFIX,
    LONG_VIDEO_HEIGHT,
    LONG_VIDEO_WIDTH,
    SHORT_HORROR_DEPTH_STYLE_PREFIX,
    VIDEO_HEIGHT,
    VIDEO_WIDTH,
)
from src.project_manifest import ProjectManifest
from src.story_adapter import AdaptedScript


def _fit_aspect_ratio(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Garante que qualquer imagem fique exatamente em target_w x target_h sem distorcer proporções."""
    img = img.convert("RGB")
    target_ratio = target_w / target_h
    src_ratio = img.width / img.height

    if abs(src_ratio - target_ratio) > 0.02:
        if src_ratio > target_ratio:
            new_w = int(img.height * target_ratio)
            left = (img.width - new_w) // 2
            img = img.crop((left, 0, left + new_w, img.height))
        else:
            new_h = int(img.width / target_ratio)
            top = (img.height - new_h) // 2
            img = img.crop((0, top, img.width, top + new_h))

    return img.resize((target_w, target_h), Image.Resampling.LANCZOS)


def _fit_vertical_9_16(img: Image.Image) -> Image.Image:
    """Garante que qualquer imagem fique exatamente em 1080x1920 sem distorcer proporções."""
    return _fit_aspect_ratio(img, VIDEO_WIDTH, VIDEO_HEIGHT)


def _generate_with_pollinations(
    prompt: str,
    seed: int,
    width: int = 832,
    height: int = 1472,
    max_prompt_chars: int = 380,
    delay_sec: float = 8.0,
) -> Image.Image | None:
    """Gerador gratuito sem API key via Pollinations (Flux) com controle anti-rate-limit."""
    compact_prompt = prompt[:max_prompt_chars].strip()
    encoded = urllib.parse.quote(compact_prompt)
    fallback_w = max(512, int(width * 0.8))
    fallback_h = max(512, int(height * 0.8))
    urls = [
        f"https://image.pollinations.ai/prompt/{encoded}?width={width}&height={height}&seed={seed}&model=flux&nologo=true",
        f"https://image.pollinations.ai/prompt/{encoded}?width={fallback_w}&height={fallback_h}&seed={seed}&nologo=true",
    ]
    headers = {"User-Agent": f"Mozilla/5.0 CanalDarkStudio/{seed}"}
    for url in urls:
        for attempt in range(3):
            try:
                resp = requests.get(url, headers=headers, timeout=65)
                if resp.status_code == 200 and len(resp.content) > 10_000:
                    img = Image.open(BytesIO(resp.content)).convert("RGB")
                    w, h = img.size
                    mx, my = int(w * 0.04), int(h * 0.04)
                    time.sleep(delay_sec)  # Evita HTTP 429 na próxima cena gratuita
                    return img.crop((mx, my, w - mx, h - my))
                if resp.status_code in (429, 502, 503):
                    time.sleep(10 * (attempt + 1))
            except Exception:
                pass
            time.sleep(3 * (attempt + 1))
    return None


def _generate_with_gemini_imagen(prompt: str, aspect_ratio: str = "9:16") -> Image.Image | None:
    """Tenta gerar via Google GenAI Imagen se GEMINI_API_KEY estiver configurada e habilitada."""
    if not GEMINI_API_KEY:
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=GEMINI_API_KEY)
        result = client.models.generate_images(
            model="imagen-3.0-generate-002",
            prompt=prompt,
            config=types.GenerateImagesConfig(
                number_of_images=1,
                aspect_ratio=aspect_ratio,
            ),
        )
        if result.generated_images:
            raw_bytes = result.generated_images[0].image.image_bytes
            return Image.open(BytesIO(raw_bytes))
    except Exception:
        return None
    return None


def _render_procedural_lego_fallback(scene_index: int) -> Image.Image:
    """Fallback visual de blocos estilo Lego caso a internet/API oscile temporariamente."""
    palettes = [
        ((28, 52, 98), (230, 57, 70), (255, 209, 102)),
        ((42, 34, 78), (244, 162, 97), (42, 157, 143)),
        ((25, 62, 58), (233, 196, 106), (231, 111, 81)),
    ]
    bg, brick_a, brick_b = palettes[(scene_index - 1) % len(palettes)]
    img = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), bg)
    draw = ImageDraw.Draw(img)

    # Desenha padrão de studs de placa base Lego
    step = 90
    for y in range(45, VIDEO_HEIGHT, step):
        for x in range(45, VIDEO_WIDTH, step):
            draw.ellipse((x - 24, y - 24, x + 24, y + 24), fill= tuple(max(0, c - 14) for c in bg))
            draw.ellipse((x - 22, y - 26, x + 22, y + 18), fill= tuple(min(255, c + 18) for c in bg))

    # Minifigura estilizada central
    cx, cy = VIDEO_WIDTH // 2, VIDEO_HEIGHT // 2 - 80
    # Torso
    draw.rounded_rectangle((cx - 150, cy + 70, cx + 150, cy + 340), radius=28, fill=brick_a)
    # Cabeça amarela clássica Lego + pino superior
    draw.rounded_rectangle((cx - 55, cy - 155, cx + 55, cy - 115), radius=10, fill=(255, 213, 0))
    draw.rounded_rectangle((cx - 115, cy - 120, cx + 115, cy + 75), radius=42, fill=(255, 213, 0))
    # Olhos e expressão
    draw.ellipse((cx - 52, cy - 48, cx - 24, cy - 16), fill=(25, 25, 25))
    draw.ellipse((cx + 24, cy - 48, cx + 52, cy - 16), fill=(25, 25, 25))
    draw.arc((cx - 48, cy - 5, cx + 48, cy + 38), start=190, end=350, fill=(25, 25, 25), width=8)
    # Blocos na base
    draw.rectangle((0, VIDEO_HEIGHT - 360, VIDEO_WIDTH, VIDEO_HEIGHT), fill=brick_b)
    return img


def generate_lego_scenes(script: AdaptedScript, scenes_dir: Path, force: bool = False) -> list[Path]:
    """Gera (ou reaproveita se já existir) uma imagem vertical 1080x1920 por cena."""
    scenes_dir.mkdir(parents=True, exist_ok=True)
    base_seed = random.randint(10000, 99999)
    paths: list[Path] = []

    for scene in script.scenes:
        out_path = scenes_dir / f"scene_{scene.index:02d}.png"
        if out_path.exists() and not force:
            # Garante que imagens pré-geradas (ex: externas) estejam em 1080x1920
            img = _fit_vertical_9_16(Image.open(out_path))
            img.save(out_path, "PNG")
            paths.append(out_path)
            continue

        print(f"  -> Gerando cena Lego {scene.index}/{len(script.scenes)}...")
        img = _generate_with_gemini_imagen(scene.lego_prompt)
        if img is None:
            img = _generate_with_pollinations(scene.lego_prompt, seed=base_seed + scene.index)
        if img is None:
            # Segunda tentativa com seed alternativo após respiro extra da API gratuita
            time.sleep(12.0)
            img = _generate_with_pollinations(scene.lego_prompt, seed=base_seed + scene.index + 500)
        if img is None:
            print(f"  [Aviso] API gratuita indisponível na cena {scene.index}; usando cenário Lego procedural.")
            img = _render_procedural_lego_fallback(scene.index)

        final_img = _fit_vertical_9_16(img)
        final_img.save(out_path, "PNG")
        paths.append(out_path)

    return paths


def generate_depth25d_short_scenes(
    script: AdaptedScript,
    scenes_dir: Path,
    force: bool = False,
    skip_remote_api: bool = False,
) -> list[Path]:
    """Gera ilustrações verticais 9:16 (1080x1920) para `depth25d` reutilizando imagem válida em falhas."""
    scenes_dir.mkdir(parents=True, exist_ok=True)
    prefix = SHORT_HORROR_DEPTH_STYLE_PREFIX
    base_seed = random.randint(10000, 99999)
    paths: list[Path] = []
    last_valid_img: Image.Image | None = None

    for scene in script.scenes:
        raw_prompt = (scene.lego_prompt or scene.narration or "").strip()
        if not raw_prompt.startswith(prefix):
            clean_desc = raw_prompt
            for lego_kw in ("3D miniature LEGO", "LEGO minifigure", "LEGO bricks", "brickfilm"):
                clean_desc = clean_desc.replace(lego_kw, "").strip(" ,.")
            scene.lego_prompt = f"{prefix} {clean_desc}".strip()

        out_path = scenes_dir / f"scene_{scene.index:02d}.png"
        if out_path.exists() and not force:
            img = _fit_vertical_9_16(Image.open(out_path))
            img.save(out_path, "PNG")
            last_valid_img = img.copy()
            paths.append(out_path)
            continue

        print(f"  -> Gerando cena 9:16 (depth25d) {scene.index}/{len(script.scenes)}...")
        img: Image.Image | None = None
        if not skip_remote_api:
            img = _generate_with_gemini_imagen(scene.lego_prompt, aspect_ratio="9:16")
            if img is None:
                img = _generate_with_pollinations(
                    scene.lego_prompt,
                    seed=base_seed + scene.index,
                    width=832,
                    height=1472,
                    max_prompt_chars=750,
                    delay_sec=4.5,
                )
            if img is None:
                time.sleep(6.0)
                img = _generate_with_pollinations(
                    scene.lego_prompt,
                    seed=base_seed + scene.index + 500,
                    width=832,
                    height=1472,
                    max_prompt_chars=750,
                    delay_sec=4.5,
                )

        if img is not None:
            final_img = _fit_vertical_9_16(img)
            last_valid_img = final_img.copy()
        elif last_valid_img is not None:
            print(
                f"  [Aviso] API indisponível na cena {scene.index}; "
                "reutilizando última imagem válida com novo enquadramento."
            )
            final_img = _reframe_cached_scene_image(
                last_valid_img,
                scene_id=scene.index,
                target_w=VIDEO_WIDTH,
                target_h=VIDEO_HEIGHT,
            )
        else:
            if not skip_remote_api:
                print(f"  [Aviso] API indisponível na cena {scene.index}; usando fallback atmosférico 9:16.")
            final_img = _fit_vertical_9_16(
                _render_procedural_horror_16_9_fallback(
                    scene_id=scene.index,
                    prompt=scene.lego_prompt,
                    width=LONG_VIDEO_WIDTH,
                    height=LONG_VIDEO_HEIGHT,
                )
            )

        final_img.save(out_path, "PNG")
        paths.append(out_path)

    return paths


def _render_procedural_horror_16_9_fallback(
    scene_id: int,
    prompt: str,
    width: int = LONG_VIDEO_WIDTH,
    height: int = LONG_VIDEO_HEIGHT,
) -> Image.Image:
    """Fallback minimalista 2D dark flat vector 16:9 na paleta slate blue / charcoal + acento quente."""
    sky_top = (15, 20, 30)
    sky_bot = (28, 37, 52)
    charcoal = (12, 14, 20)
    silhouette = (6, 8, 12)
    accent = (212, 92, 38) if (scene_id % 3 != 0) else (188, 38, 44)

    img = Image.new("RGB", (width, height), sky_top)
    draw = ImageDraw.Draw(img)

    # Gradiente plano em faixas verticais sutis
    bands = 24
    for b in range(bands):
        t = b / max(1, bands - 1)
        col = tuple(int(sky_top[i] + (sky_bot[i] - sky_top[i]) * t) for i in range(3))
        y0 = int(b * (height / bands))
        y1 = int((b + 1) * (height / bands)) + 1
        draw.rectangle((0, y0, width, y1), fill=col)

    low_p = prompt.lower()
    if any(k in low_p for k in ("corridor", "door", "hallway", "stairwell", "room", "bedroom", "window")):
        # Perspectiva vetorial de corredor/sala escura com fresta de luz quente
        draw.polygon([(0, 0), (540, 210), (540, 860), (0, height)], fill=(18, 24, 34))
        draw.polygon([(width, 0), (width - 540, 210), (width - 540, 860), (width, height)], fill=(18, 24, 34))
        draw.rectangle((540, 210, width - 540, 860), fill=(11, 14, 21))
        door_x = 860 if scene_id % 2 == 0 else 940
        draw.rectangle((door_x, 320, door_x + 170, 840), fill=(26, 20, 22))
        draw.rectangle((door_x + 12, 332, door_x + 56, 835), fill=accent)
        # Luz derramada no piso
        draw.polygon(
            [(door_x + 12, 840), (door_x + 56, 840), (door_x + 240, height), (door_x - 140, height)],
            fill=(58, 34, 24),
        )
    else:
        # Paisagem noturna / estrada / floresta com silhuetas de árvores e lua/farol
        moon_x = 380 + (scene_id * 173) % (width - 760)
        draw.ellipse((moon_x - 75, 130, moon_x + 75, 280), fill=(215, 222, 232))
        draw.rectangle((0, int(height * 0.72), width, height), fill=charcoal)
        rng = random.Random(scene_id * 97)
        for tx in range(-40, width + 60, 110):
            tw = rng.randint(28, 52)
            th = rng.randint(240, 440)
            base_y = int(height * 0.74)
            draw.polygon([(tx, base_y), (tx + tw // 2, base_y - th), (tx + tw, base_y)], fill=silhouette)
        # Ponto de acento quente (lanterna / janela distante / poste)
        lamp_x = 280 + (scene_id * 293) % (width - 560)
        draw.ellipse((lamp_x - 28, int(height * 0.58) - 28, lamp_x + 28, int(height * 0.58) + 28), fill=accent)

    # Silhueta do protagonista minimalista
    fig_x = 460 + (scene_id * 211) % (width - 920)
    base_y = int(height * 0.88)
    draw.ellipse((fig_x - 26, base_y - 290, fig_x + 26, base_y - 238), fill=silhouette)
    draw.rounded_rectangle((fig_x - 36, base_y - 234, fig_x + 36, base_y - 105), radius=14, fill=silhouette)
    draw.rectangle((fig_x - 28, base_y - 105, fig_x - 6, base_y), fill=silhouette)
    draw.rectangle((fig_x + 6, base_y - 105, fig_x + 28, base_y), fill=silhouette)
    return img


def _reframe_cached_scene_image(
    src_img: Image.Image,
    scene_id: int,
    target_w: int,
    target_h: int,
) -> Image.Image:
    """Reutiliza uma imagem real válida aplicando recorte sutil (~90%) e espelhamento leve para manter coesão visual."""
    base = _fit_aspect_ratio(src_img, target_w, target_h)
    if scene_id % 2 == 1:
        base = base.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    scale = 0.90
    cw = max(1, int(round(base.width * scale)))
    ch = max(1, int(round(base.height * scale)))
    max_dx = max(0, base.width - cw)
    max_dy = max(0, base.height - ch)
    offsets = ((0.15, 0.25), (0.85, 0.30), (0.25, 0.75), (0.75, 0.70))
    fx, fy = offsets[(scene_id - 1) % len(offsets)]
    x0 = int(round(max_dx * fx))
    y0 = int(round(max_dy * fy))
    cropped = base.crop((x0, y0, x0 + cw, y0 + ch))
    return cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)


def generate_long_scenes(
    manifest: ProjectManifest,
    scenes_dir: Path,
    force: bool = False,
    skip_remote_api: bool = False,
) -> list[Path]:
    """Gera (ou reaproveita do cache) ilustrações 16:9 (1920x1080) com o prefixo visual travado."""
    scenes_dir.mkdir(parents=True, exist_ok=True)
    prefix = manifest.video_config.style_prefix.strip() or LONG_HORROR_STYLE_PREFIX
    target_w = manifest.video_config.width or LONG_VIDEO_WIDTH
    target_h = manifest.video_config.height or LONG_VIDEO_HEIGHT
    base_seed = random.randint(10000, 99999)
    paths: list[Path] = []
    last_valid_img: Image.Image | None = None

    for scene in manifest.scenes:
        if not scene.visual_prompt.strip().startswith(prefix):
            scene.visual_prompt = f"{prefix} {scene.visual_prompt.strip()}"

        out_path = scenes_dir / f"scene_{scene.scene_id:03d}.png"
        scene.image_path = f"scenes/{out_path.name}"

        if out_path.exists() and not force:
            img = _fit_aspect_ratio(Image.open(out_path), target_w, target_h)
            img.save(out_path, "PNG")
            last_valid_img = img.copy()
            paths.append(out_path)
            continue

        print(f"  -> Gerando cena 16:9 {scene.scene_id}/{len(manifest.scenes)}...")
        img: Image.Image | None = None
        if not skip_remote_api:
            img = _generate_with_gemini_imagen(scene.visual_prompt, aspect_ratio="16:9")
            if img is None:
                img = _generate_with_pollinations(
                    scene.visual_prompt,
                    seed=base_seed + scene.scene_id,
                    width=1280,
                    height=720,
                    max_prompt_chars=750,
                    delay_sec=4.5,
                )
            if img is None:
                time.sleep(6.0)
                img = _generate_with_pollinations(
                    scene.visual_prompt,
                    seed=base_seed + scene.scene_id + 500,
                    width=1280,
                    height=720,
                    max_prompt_chars=750,
                    delay_sec=4.5,
                )

        if img is not None:
            final_img = _fit_aspect_ratio(img, target_w, target_h)
            last_valid_img = final_img.copy()
        elif last_valid_img is not None:
            print(
                f"  [Aviso] API indisponível na cena {scene.scene_id}; "
                "reutilizando última imagem válida com novo enquadramento."
            )
            final_img = _reframe_cached_scene_image(
                last_valid_img,
                scene_id=scene.scene_id,
                target_w=target_w,
                target_h=target_h,
            )
        else:
            if not skip_remote_api:
                print(f"  [Aviso] API indisponível na cena {scene.scene_id}; usando vetor 2D procedural 16:9.")
            final_img = _fit_aspect_ratio(
                _render_procedural_horror_16_9_fallback(
                    scene_id=scene.scene_id,
                    prompt=scene.visual_prompt,
                    width=target_w,
                    height=target_h,
                ),
                target_w,
                target_h,
            )

        final_img.save(out_path, "PNG")
        paths.append(out_path)

    return paths
