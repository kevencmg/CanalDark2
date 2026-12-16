"""Motor de Animação 2.5D por Mapa de Profundidade (Depth-Anything-V2 + Paralaxe ModernGL).

Responsabilidades:
1. Estimar e cachear o mapa de profundidade (`uint8`, branco = perto, preto = longe) com fallback local suave.
2. Renderizar clipes 9:16 ou 16:9 a 30fps em ponto flutuante (zero tremor) via ModernGL + pipe FFmpeg,
   com paralaxe iterativa multi-passo, névoa volumétrica guiada pela profundidade e partículas em 2 camadas.
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageFilter

DEPTH_CAMERA_MOTIONS: tuple[str, ...] = (
    "orbit_right",
    "orbit_left",
    "dolly_in",
    "dolly_out",
    "drift_up",
    "drift_down",
)

_LEGACY_TO_DEPTH_MOTION: dict[str, str] = {
    "slow_zoom_in": "dolly_in",
    "slow_zoom_out": "dolly_out",
    "pan_right": "orbit_right",
    "pan_left": "orbit_left",
    "drift_up_zoom": "drift_up",
    "drift_down_zoom": "drift_down",
}

_DEPTH_PIPELINE: Any = None
_DEPTH_PIPELINE_TRIED = False


def choose_depth_camera_motion(
    scene_idx: int,
    prev_motion: str = "",
    requested: str = "",
) -> str:
    """Seleciona movimento de câmera 2.5D evitando repetição consecutiva."""
    req = str(requested or "").strip().lower()
    if req == "pan_horizontal":
        req = "orbit_right" if scene_idx % 2 == 0 else "orbit_left"
    elif req in _LEGACY_TO_DEPTH_MOTION:
        req = _LEGACY_TO_DEPTH_MOTION[req]

    if req in DEPTH_CAMERA_MOTIONS and req != prev_motion:
        return req

    base_idx = max(0, int(scene_idx) - 1) % len(DEPTH_CAMERA_MOTIONS)
    ordered = list(DEPTH_CAMERA_MOTIONS[base_idx:]) + list(DEPTH_CAMERA_MOTIONS[:base_idx])
    for cand in ordered:
        if cand != prev_motion:
            return cand
    return DEPTH_CAMERA_MOTIONS[0]


def compute_depth25d_camera_state(
    camera_motion: str,
    prog: float,
    scene_idx: int = 1,
) -> tuple[float, float, float]:
    """Calcula `(pan_x, pan_y, zoom)` suaves com smoothstep e overscan >= 1.09 (zero shake)."""
    p = max(0.0, min(1.0, float(prog)))
    ease = p * p * (3.0 - 2.0 * p)

    motion = str(camera_motion or "dolly_in").strip().lower()
    if motion == "pan_horizontal":
        motion = "orbit_right" if scene_idx % 2 == 0 else "orbit_left"
    elif motion in _LEGACY_TO_DEPTH_MOTION:
        motion = _LEGACY_TO_DEPTH_MOTION[motion]

    if motion == "orbit_right":
        pan_x = -0.022 + 0.044 * ease
        pan_y = 0.0
        zoom = 1.10 + 0.03 * ease
    elif motion == "orbit_left":
        pan_x = 0.022 - 0.044 * ease
        pan_y = 0.0
        zoom = 1.10 + 0.03 * ease
    elif motion == "dolly_out":
        pan_x = 0.0
        pan_y = 0.0
        zoom = 1.18 - 0.08 * ease
    elif motion == "drift_up":
        pan_x = 0.0
        pan_y = 0.018 - 0.036 * ease
        zoom = 1.10 + 0.04 * ease
    elif motion == "drift_down":
        pan_x = 0.0
        pan_y = -0.018 + 0.036 * ease
        zoom = 1.10 + 0.04 * ease
    else:
        # dolly_in (padrão)
        pan_x = 0.0
        pan_y = 0.0
        zoom = 1.09 + 0.09 * ease

    return (float(pan_x), float(pan_y), max(1.09, float(zoom)))


def _get_depth_pipeline() -> Any:
    """Carrega `depth-anything/Depth-Anything-V2-Small-hf` em singleton de módulo."""
    global _DEPTH_PIPELINE, _DEPTH_PIPELINE_TRIED
    if _DEPTH_PIPELINE_TRIED:
        return _DEPTH_PIPELINE

    _DEPTH_PIPELINE_TRIED = True
    try:
        import torch
        from transformers import pipeline as hf_pipeline

        device = 0 if torch.cuda.is_available() else -1
        _DEPTH_PIPELINE = hf_pipeline(
            "depth-estimation",
            model="depth-anything/Depth-Anything-V2-Small-hf",
            device=device,
        )
    except Exception as exc:
        print(
            f"[Aviso] Depth-Anything-V2 indisponível ({exc}). "
            "Usando fallback determinístico de mapa de profundidade local."
        )
        _DEPTH_PIPELINE = None
    return _DEPTH_PIPELINE


def _build_procedural_depth_array(width: int, height: int) -> np.ndarray:
    """Gera mapa de profundidade suave (chão/base próximo + foco central) em `uint8` 0..255."""
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    x = np.linspace(-1.0, 1.0, width, dtype=np.float32)[None, :]

    # Fundo distante no topo (0.12), primeiro plano próximo na base (0.85)
    ground = 0.12 + 0.73 * np.power(y, 1.45)
    # Saliência radial suave para sujeito no centro-inferior
    radial = np.exp(-((x / 0.52) ** 2 + ((y - 0.56) / 0.42) ** 2)) * 0.34
    depth = np.clip(ground + radial, 0.0, 1.0)
    return (depth * 255.0).astype(np.uint8)


def estimate_depth_map(
    image_path: Path,
    out_depth_path: Path,
    force: bool = False,
) -> Path:
    """Estima (ou reaproveita do cache) o mapa de profundidade normalizado em 0..255 (`uint8`)."""
    out_depth_path.parent.mkdir(parents=True, exist_ok=True)
    if out_depth_path.exists() and not force:
        return out_depth_path

    with Image.open(image_path) as im:
        rgb_img = im.convert("RGB")
        rgb_img.load()
    w, h = rgb_img.size

    depth_u8: np.ndarray | None = None
    pipe = _get_depth_pipeline()
    if pipe is not None:
        try:
            res = pipe(rgb_img)
            raw_depth = res.get("depth") if isinstance(res, dict) else None
            if raw_depth is None and isinstance(res, dict) and "predicted_depth" in res:
                arr = np.asarray(res["predicted_depth"], dtype=np.float32)
            elif raw_depth is not None:
                arr = np.asarray(raw_depth.convert("F"), dtype=np.float32)
            else:
                arr = None

            if arr is not None and arr.size > 0:
                d_min = float(np.min(arr))
                d_max = float(np.max(arr))
                if d_max - d_min > 1e-6:
                    norm = (arr - d_min) / (d_max - d_min)
                else:
                    norm = np.full_like(arr, 0.5, dtype=np.float32)
                depth_u8 = np.clip(norm * 255.0, 0.0, 255.0).astype(np.uint8)
        except Exception as exc:
            print(f"[Aviso] Falha na inferência de profundidade ({exc}); usando fallback local.")
            depth_u8 = None

    if depth_u8 is None:
        depth_u8 = _build_procedural_depth_array(w, h)

    depth_img = Image.fromarray(depth_u8, mode="L")
    if depth_img.size != (w, h):
        depth_img = depth_img.resize((w, h), Image.Resampling.BILINEAR)

    blur_radius = max(2.0, round(min(w, h) * 0.015, 2))
    depth_img = depth_img.filter(ImageFilter.GaussianBlur(radius=blur_radius))
    depth_img.save(out_depth_path, "PNG")
    return out_depth_path


_DEPTH25D_VERT_SHADER = """
#version 330 core
in vec2 in_pos;
out vec2 v_uv;
void main() {
    v_uv = in_pos * 0.5 + 0.5;
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""

_DEPTH25D_FRAG_SHADER = """
#version 330 core
uniform sampler2D u_color;
uniform sampler2D u_depth;
uniform vec2 u_pan;
uniform float u_zoom;
uniform float u_strength;
uniform float u_time;
uniform float u_src_aspect;
uniform float u_dst_aspect;
uniform float u_is_horror;
uniform vec2 u_resolution;

in vec2 v_uv;
out vec4 fragColor;

float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float value_noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float fbm_fog(vec2 p) {
    float v = 0.0;
    float amp = 0.5;
    for (int i = 0; i < 3; i++) {
        v += amp * value_noise(p);
        p = p * 2.07 + vec2(13.1, 7.7);
        amp *= 0.5;
    }
    return v;
}

float dust_layer(vec2 uv, vec2 shift, float scale, float density) {
    vec2 g = uv * scale + shift;
    vec2 id = floor(g);
    vec2 f = fract(g) - 0.5;
    float rnd = hash21(id);
    if (rnd < density) {
        return 0.0;
    }
    vec2 offset = vec2(hash21(id + 3.1), hash21(id + 8.7)) - 0.5;
    float dist = length(f - offset * 0.55);
    float size = mix(0.035, 0.085, fract(rnd * 17.3));
    return smoothstep(size, 0.0, dist) * mix(0.25, 0.75, fract(rnd * 31.7));
}

void main() {
    vec2 centered = (v_uv - 0.5) / max(1.0, u_zoom);
    if (u_src_aspect > u_dst_aspect) {
        centered.x *= (u_dst_aspect / u_src_aspect);
    } else if (u_dst_aspect > u_src_aspect) {
        centered.y *= (u_src_aspect / u_dst_aspect);
    }

    vec2 base_uv = centered + 0.5 + u_pan * 0.35;
    vec2 parallax_vec = u_pan * u_strength;

    // 4 passos iterativos de parallax mapping para transições suaves entre planos
    vec2 p_uv = clamp(base_uv, 0.002, 0.998);
    float depth = texture(u_depth, p_uv).r;
    for (int i = 0; i < 4; i++) {
        p_uv = clamp(base_uv - parallax_vec * (depth - 0.5), 0.002, 0.998);
        depth = mix(depth, texture(u_depth, p_uv).r, 0.65);
    }

    vec3 col = texture(u_color, p_uv).rgb;

    // Névoa volumétrica guiada pela profundidade (mais intensa no fundo)
    float far_mask = pow(clamp(1.0 - depth, 0.0, 1.0), 1.35);
    vec2 fog_uv = vec2(p_uv.x * 2.6 + u_time * 0.032, p_uv.y * 2.1 - u_time * 0.014);
    float fog_n = fbm_fog(fog_uv);
    float fog_amount = (u_is_horror > 0.5 ? 0.24 : 0.12) * far_mask * smoothstep(0.25, 0.92, fog_n);
    vec3 fog_color = u_is_horror > 0.5 ? vec3(0.08, 0.11, 0.16) : vec3(0.16, 0.18, 0.22);
    col = mix(col, fog_color, clamp(fog_amount, 0.0, 0.35));

    // Partículas discretas de poeira/cinza em 2 camadas de profundidade
    vec2 aspect_uv = vec2(v_uv.x * (u_resolution.x / max(1.0, u_resolution.y)), v_uv.y);
    float dust_far = dust_layer(
        aspect_uv,
        vec2(u_time * 0.06, -u_time * 0.04) + u_pan * 0.55,
        14.0,
        0.92
    ) * (0.45 + 0.55 * far_mask);
    float dust_near = dust_layer(
        aspect_uv,
        vec2(-u_time * 0.09, -u_time * 0.06) + u_pan * 1.45,
        9.0,
        0.94
    ) * (0.35 + 0.65 * depth);
    vec3 dust_col = u_is_horror > 0.5 ? vec3(0.65, 0.72, 0.82) : vec3(0.82, 0.80, 0.76);
    col += dust_col * (dust_far * 0.11 + dust_near * 0.14);

    // Leve correção cinematográfica (contraste/saturação) + vinheta + grão sutil
    float luma = dot(col, vec3(0.299, 0.587, 0.114));
    col = mix(vec3(luma), col, u_is_horror > 0.5 ? 0.96 : 1.02);
    col = clamp((col - 0.5) * 1.04 + 0.5, 0.0, 1.0);

    vec2 vig_d = v_uv - 0.5;
    float vig = 1.0 - smoothstep(0.32, 0.88, dot(vig_d, vig_d) * 1.85) * (u_is_horror > 0.5 ? 0.42 : 0.24);
    col *= vig;

    float grain = (hash21(v_uv * u_resolution + fract(u_time * 19.7) * 97.0) - 0.5) * 0.022;
    col = clamp(col + grain, 0.0, 1.0);

    fragColor = vec4(col, 1.0);
}
"""


def _stream_depth25d_moderngl(
    proc_stdin: Any,
    rgb_arr: np.ndarray,
    depth_arr: np.ndarray,
    frames: int,
    camera_motion: str,
    scene_idx: int,
    width: int,
    height: int,
    fps: int,
    is_horror: bool,
) -> None:
    """Renderiza os frames em OpenGL/ModernGL e envia `rgb24` ao stdin do FFmpeg."""
    import moderngl

    src_h, src_w, _ = rgb_arr.shape
    ctx = moderngl.create_standalone_context()
    fbo = None
    fbo_tex = None
    tex_color = None
    tex_depth = None
    vbo = None
    vao = None
    prog = None

    try:
        prog = ctx.program(vertex_shader=_DEPTH25D_VERT_SHADER, fragment_shader=_DEPTH25D_FRAG_SHADER)
        quad = np.array(
            [-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0],
            dtype=np.float32,
        )
        vbo = ctx.buffer(quad.tobytes())
        vao = ctx.simple_vertex_array(prog, vbo, "in_pos")

        tex_color = ctx.texture((src_w, src_h), 3, rgb_arr.tobytes())
        tex_color.filter = (moderngl.LINEAR, moderngl.LINEAR)
        tex_color.repeat_x = False
        tex_color.repeat_y = False

        tex_depth = ctx.texture((src_w, src_h), 1, depth_arr.tobytes())
        tex_depth.filter = (moderngl.LINEAR, moderngl.LINEAR)
        tex_depth.repeat_x = False
        tex_depth.repeat_y = False

        fbo_tex = ctx.texture((width, height), 3)
        fbo = ctx.framebuffer(color_attachments=[fbo_tex])
        fbo.use()

        tex_color.use(location=0)
        tex_depth.use(location=1)
        prog["u_color"].value = 0
        prog["u_depth"].value = 1
        prog["u_strength"].value = 0.032
        prog["u_src_aspect"].value = float(src_w) / max(1.0, float(src_h))
        prog["u_dst_aspect"].value = float(width) / max(1.0, float(height))
        prog["u_is_horror"].value = 1.0 if is_horror else 0.0
        prog["u_resolution"].value = (float(width), float(height))

        denom = max(1, frames - 1)
        for idx in range(frames):
            prog_val = idx / denom
            t_sec = idx / max(1, fps)
            pan_x, pan_y, zoom = compute_depth25d_camera_state(
                camera_motion=camera_motion,
                prog=prog_val,
                scene_idx=scene_idx,
            )
            prog["u_pan"].value = (pan_x, pan_y)
            prog["u_zoom"].value = zoom
            prog["u_time"].value = float(t_sec)

            ctx.viewport = (0, 0, width, height)
            ctx.clear(0.0, 0.0, 0.0, 1.0)
            vao.render(moderngl.TRIANGLE_STRIP)
            raw_bytes = fbo.read(components=3, alignment=1)
            proc_stdin.write(raw_bytes)
    finally:
        for obj in (vao, vbo, tex_color, tex_depth, fbo, fbo_tex, prog, ctx):
            if obj is not None:
                try:
                    obj.release()
                except Exception:
                    pass


def _stream_depth25d_fallback(
    proc_stdin: Any,
    rgb_arr: np.ndarray,
    depth_arr: np.ndarray,
    frames: int,
    camera_motion: str,
    scene_idx: int,
    width: int,
    height: int,
    fps: int,
    is_horror: bool,
) -> None:
    """Fallback subpixel em NumPy/PIL caso o contexto OpenGL/ModernGL não esteja disponível."""
    src_h, src_w, _ = rgb_arr.shape
    src_f = rgb_arr.astype(np.float32) / 255.0
    depth_f = depth_arr.astype(np.float32) / 255.0

    src_aspect = float(src_w) / max(1.0, float(src_h))
    dst_aspect = float(width) / max(1.0, float(height))

    vx = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
    vy = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    cx = vx - 0.5
    cy = vy - 0.5
    if src_aspect > dst_aspect:
        cx = cx * (dst_aspect / src_aspect)
    elif dst_aspect > src_aspect:
        cy = cy * (src_aspect / dst_aspect)

    vig_r2 = (vx - 0.5) ** 2 + (vy - 0.5) ** 2
    vig = 1.0 - np.clip((vig_r2 * 1.85 - 0.32) / (0.88 - 0.32), 0.0, 1.0) * (0.42 if is_horror else 0.24)
    fog_col = np.array([0.08, 0.11, 0.16] if is_horror else [0.16, 0.18, 0.22], dtype=np.float32)

    denom = max(1, frames - 1)
    strength = 0.032
    for idx in range(frames):
        prog_val = idx / denom
        t_sec = idx / max(1, fps)
        pan_x, pan_y, zoom = compute_depth25d_camera_state(
            camera_motion=camera_motion,
            prog=prog_val,
            scene_idx=scene_idx,
        )
        base_u = np.clip((cx / zoom) + 0.5 + pan_x * 0.35, 0.002, 0.998)
        base_v = np.clip((cy / zoom) + 0.5 + pan_y * 0.35, 0.002, 0.998)

        # Amostragem rápida de depth para parallax
        dx_i = np.clip((base_u * (src_w - 1)).astype(np.int32), 0, src_w - 1)
        dy_i = np.clip((base_v * (src_h - 1)).astype(np.int32), 0, src_h - 1)
        d_val = depth_f[dy_i, dx_i]

        u_off = np.clip(base_u - (pan_x * strength) * (d_val - 0.5), 0.0, 0.999)
        v_off = np.clip(base_v - (pan_y * strength) * (d_val - 0.5), 0.0, 0.999)

        fx = u_off * (src_w - 1)
        fy = v_off * (src_h - 1)
        x0 = np.floor(fx).astype(np.int32)
        y0 = np.floor(fy).astype(np.int32)
        x1 = np.minimum(x0 + 1, src_w - 1)
        y1 = np.minimum(y0 + 1, src_h - 1)
        wx = (fx - x0)[..., None]
        wy = (fy - y0)[..., None]

        col = (
            src_f[y0, x0] * (1.0 - wx) * (1.0 - wy)
            + src_f[y0, x1] * wx * (1.0 - wy)
            + src_f[y1, x0] * (1.0 - wx) * wy
            + src_f[y1, x1] * wx * wy
        )

        # Névoa guiada pela profundidade
        far_mask = np.power(np.clip(1.0 - d_val, 0.0, 1.0), 1.35)
        fog_wave = 0.5 + 0.5 * np.sin((u_off * 6.0 + t_sec * 0.45)) * np.cos((v_off * 4.0 - t_sec * 0.25))
        fog_amt = ((0.22 if is_horror else 0.10) * far_mask * fog_wave)[..., None]
        col = col * (1.0 - fog_amt) + fog_col * fog_amt

        col = np.clip((col - 0.5) * 1.04 + 0.5, 0.0, 1.0) * vig[..., None]
        frame_u8 = np.clip(col * 255.0, 0.0, 255.0).astype(np.uint8)
        proc_stdin.write(frame_u8.tobytes())


def render_depth25d_clip(
    ffmpeg_bin: str,
    image_path: Path,
    depth_path: Path,
    duration_sec: float,
    camera_motion: str,
    scene_idx: int,
    out_clip: Path,
    width: int,
    height: int,
    fps: int = 30,
    is_horror: bool = True,
) -> Path:
    """Renderiza cena 2.5D com paralaxe por profundidade a 30fps (ModernGL + fallback NumPy/PIL)."""
    out_clip.parent.mkdir(parents=True, exist_ok=True)
    frames = max(15, int(round(float(duration_sec) * int(fps))))

    with Image.open(image_path) as im:
        rgb_img = im.convert("RGB")
        rgb_img.load()
    with Image.open(depth_path) as dm:
        depth_img = dm.convert("L")
        if depth_img.size != rgb_img.size:
            depth_img = depth_img.resize(rgb_img.size, Image.Resampling.BILINEAR)
        depth_img.load()

    rgb_arr = np.asarray(rgb_img, dtype=np.uint8)
    depth_arr = np.asarray(depth_img, dtype=np.uint8)

    cmd = [
        ffmpeg_bin,
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "19",
        "-pix_fmt",
        "yuv420p",
        "-an",
        str(out_clip),
    ]
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    assert proc.stdin is not None
    assert proc.stderr is not None

    try:
        try:
            _stream_depth25d_moderngl(
                proc_stdin=proc.stdin,
                rgb_arr=rgb_arr,
                depth_arr=depth_arr,
                frames=frames,
                camera_motion=camera_motion,
                scene_idx=scene_idx,
                width=width,
                height=height,
                fps=fps,
                is_horror=is_horror,
            )
        except BrokenPipeError:
            raise
        except Exception as exc:
            print(f"[Aviso] ModernGL indisponível para depth25d ({exc}); usando fallback NumPy/PIL.")
            _stream_depth25d_fallback(
                proc_stdin=proc.stdin,
                rgb_arr=rgb_arr,
                depth_arr=depth_arr,
                frames=frames,
                camera_motion=camera_motion,
                scene_idx=scene_idx,
                width=width,
                height=height,
                fps=fps,
                is_horror=is_horror,
            )
    except BrokenPipeError:
        pass
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace")
        ret = proc.wait()

    if ret != 0:
        raise RuntimeError(f"Erro ao renderizar cena depth25d {scene_idx}: {stderr_out[-1000:]}")
    return out_clip
