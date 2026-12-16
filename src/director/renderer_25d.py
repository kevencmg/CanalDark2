"""Motor de renderização 2.5D em PyCairo (cenários, props, atores, câmera e composição de cena)."""

from __future__ import annotations

import math
import sys
from typing import Any

import cairo
import numpy as np

from src.director.cast_and_rules import _INDOOR_WALL_ENVS
from src.director.models import (
    CharacterLook,
    ENTITY_APPEARANCE_PRESETS,
    SceneDirective,
    StoryCast,
    _ENT_DEER_SKULL_RE,
    _WOODS_BRIDGE_RE,
    _WOODS_CAMPFIRE_RE,
    _WOODS_TRACKS_RE,
    compute_auto_facing,
)
from src.flat25d_animator import (
    H,
    W,
    _draw_snow_or_dust,
    _draw_stylized_rig,
    _draw_vignette_and_grain,
    _rounded_rect,
)


def _facade_fn(name: str, default: Any) -> Any:
    mod = sys.modules.get("src.story_director")
    return getattr(mod, name, default) if mod is not None else default


def _is_companion_on_left(d: SceneDirective) -> bool:
    return (
        "companion" in d.extras
        and d.action_beat not in _COMPANION_SELF_HANDLED_BEATS
        and d.action_beat != "flee_escape"
        and d.env_id not in ("car_road_night", "car_driving_night")
    )


def _roadside_min_x(cam_x: float) -> float:
    return 560.0 - cam_x * 0.78


def _roadside_clamp_prot_x(
    env_id: str,
    x: float,
    cam_x: float,
    has_companion: bool = False,
    prot_facing: int = 1,
) -> float:
    if env_id != "roadside_car_night":
        return x
    floor_x = _roadside_min_x(cam_x)
    if has_companion and prot_facing >= 0:
        return max(x, floor_x + 130.0)
    return max(x, floor_x)

# ==============================================================================
# 3. COMPONENTES ARQUITETÔNICOS DETALHADOS (TEXTURAS, QUADROS, JANELAS, PORTAS)
# ==============================================================================

def _draw_wall_clock(ctx: cairo.Context, x: float, y: float, r: float, clock_text: str, dim: float = 1.0) -> None:
    """Relógio de parede ou digital que mostra o horário exato mencionado na história!"""
    ctx.save()
    ctx.set_source_rgb(0.14 * dim, 0.16 * dim, 0.22 * dim)
    ctx.arc(x, y, r, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.90 * dim, 0.92 * dim, 0.96 * dim)
    ctx.arc(x, y, r * 0.82, 0, math.tau)
    ctx.fill()

    parts = clock_text.split(":")
    hh = int(parts[0]) if parts and parts[0].isdigit() else 3
    mm = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 15
    h_ang = -math.pi * 0.5 + ((hh % 12) + mm / 60.0) * (math.tau / 12.0)
    m_ang = -math.pi * 0.5 + (mm / 60.0) * math.tau

    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(0.12, 0.14, 0.18)
    ctx.set_line_width(3.8)
    ctx.move_to(x, y)
    ctx.line_to(x + math.cos(h_ang) * r * 0.46, y + math.sin(h_ang) * r * 0.46)
    ctx.stroke()
    ctx.set_source_rgb(0.78, 0.18, 0.22)
    ctx.set_line_width(2.6)
    ctx.move_to(x, y)
    ctx.line_to(x + math.cos(m_ang) * r * 0.66, y + math.sin(m_ang) * r * 0.66)
    ctx.stroke()
    ctx.restore()


def _draw_framed_art(ctx: cairo.Context, x: float, y: float, w: float, h: float, dim: float = 1.0, crooked: float = 0.0) -> None:
    ctx.save()
    ctx.translate(x + w * 0.5, y + h * 0.5)
    ctx.rotate(crooked)
    ctx.translate(-w * 0.5, -h * 0.5)
    # Sombra do quadro
    ctx.set_source_rgba(0, 0, 0, 0.32)
    _rounded_rect(ctx, 5, 7, w, h, 5)
    ctx.fill()
    # Moldura de madeira
    ctx.set_source_rgb(0.28 * dim, 0.20 * dim, 0.15 * dim)
    _rounded_rect(ctx, 0, 0, w, h, 5)
    ctx.fill()
    # Passe-partout + arte abstrata de paisagem noturna
    ctx.set_source_rgb(0.82 * dim, 0.84 * dim, 0.88 * dim)
    _rounded_rect(ctx, 9, 9, w - 18, h - 18, 3)
    ctx.fill()
    ctx.set_source_rgb(0.18 * dim, 0.28 * dim, 0.42 * dim)
    _rounded_rect(ctx, 16, 16, w - 32, h - 32, 2)
    ctx.fill()
    ctx.set_source_rgba(0.92 * dim, 0.72 * dim, 0.42 * dim, 0.75)
    ctx.arc(w * 0.65, h * 0.38, min(w, h) * 0.12, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.10 * dim, 0.15 * dim, 0.24 * dim)
    ctx.move_to(16, h - 16)
    ctx.line_to(w * 0.42, h * 0.54)
    ctx.line_to(w - 16, h - 16)
    ctx.close_path()
    ctx.fill()
    ctx.restore()


def _draw_potted_plant(ctx: cairo.Context, x: float, floor_y: float, scale: float = 1.0, dim: float = 1.0) -> None:
    ctx.save()
    ctx.translate(x, floor_y)
    ctx.scale(scale, scale)
    # Vaso cerâmico terracota/grafite
    ctx.set_source_rgb(0.26 * dim, 0.28 * dim, 0.34 * dim)
    ctx.move_to(-38, -88)
    ctx.line_to(38, -88)
    ctx.line_to(28, 0)
    ctx.line_to(-28, 0)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.32 * dim, 0.35 * dim, 0.42 * dim)
    _rounded_rect(ctx, -43, -98, 86, 16, 6)
    ctx.fill()
    # Folhas orgânicas em camadas
    leaf_cols = [
        (0.12 * dim, 0.38 * dim, 0.26 * dim),
        (0.16 * dim, 0.48 * dim, 0.32 * dim),
        (0.20 * dim, 0.56 * dim, 0.38 * dim),
    ]
    leaves = [(-18, -145, -0.45), (20, -155, 0.42), (-6, -182, -0.12), (28, -125, 0.72), (-30, -122, -0.68)]
    for idx_l, (lx, ly, rot) in enumerate(leaves):
        ctx.save()
        ctx.translate(0, -92)
        ctx.rotate(rot)
        ctx.set_source_rgb(*leaf_cols[idx_l % len(leaf_cols)])
        _rounded_rect(ctx, -14, ly + 92, 28, 72, 14)
        ctx.fill()
        ctx.restore()
    ctx.restore()


def _draw_window_with_night_sky(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    t: float,
    weather: str = "clear_night",
    dim: float = 1.0,
    curtains: bool = True,
) -> None:
    """Janela arquitetônica detalhada com luar, prédios distantes, chuva/neblina e cortinas de tecido."""
    sky = cairo.LinearGradient(x, y, x, y + h)
    sky.add_color_stop_rgb(0.0, 0.03, 0.05, 0.11)
    sky.add_color_stop_rgb(1.0, 0.08, 0.13, 0.24)
    ctx.set_source(sky)
    _rounded_rect(ctx, x, y, w, h, 8)
    ctx.fill()

    ctx.save()
    _rounded_rect(ctx, x, y, w, h, 8)
    ctx.clip()

    # Lua + halo suave
    ctx.set_source_rgba(0.86, 0.92, 1.0, 0.85)
    ctx.arc(x + w * 0.74, y + h * 0.24, 28, 0, math.tau)
    ctx.fill()

    # Silhueta urbana distante
    ctx.set_source_rgb(0.05, 0.07, 0.13)
    for bi in range(5):
        bw = w * 0.22
        bh = h * (0.32 + (bi % 3) * 0.12)
        bx = x + bi * (w * 0.21)
        ctx.rectangle(bx, y + h - bh, bw, bh)
    ctx.fill()

    # Janelinhas acesas ao longe
    ctx.set_source_rgba(0.95, 0.80, 0.45, 0.45)
    for wi in range(7):
        ctx.rectangle(x + 28 + wi * (w * 0.13), y + h - 95 - (wi % 3) * 38, 10, 14)
    ctx.fill()

    if weather == "rain":
        ctx.set_source_rgba(0.65, 0.82, 1.0, 0.34)
        ctx.set_line_width(2.0)
        for ri in range(26):
            rx = x + ((ri * 43 + t * 95) % w)
            ry = y + ((ri * 67 + t * 440) % h)
            ctx.move_to(rx, ry)
            ctx.line_to(rx - 7, ry + 24)
        ctx.stroke()
    ctx.restore()

    # Esquadria dupla + travessas
    ctx.set_source_rgb(0.16 * dim, 0.19 * dim, 0.25 * dim)
    ctx.set_line_width(12)
    _rounded_rect(ctx, x, y, w, h, 8)
    ctx.stroke()
    ctx.rectangle(x + w * 0.5 - 5, y, 10, h)
    ctx.rectangle(x, y + h * 0.52 - 4, w, 8)
    ctx.fill()
    # Peitoril saliente
    ctx.set_source_rgb(0.22 * dim, 0.25 * dim, 0.32 * dim)
    _rounded_rect(ctx, x - 14, y + h - 4, w + 28, 16, 5)
    ctx.fill()

    # Cortinas laterais com dobras verticais
    if curtains:
        for side_x in (x - 10, x + w - 46):
            c_grad = cairo.LinearGradient(side_x, y, side_x + 56, y)
            c_grad.add_color_stop_rgb(0.0, 0.22 * dim, 0.26 * dim, 0.36 * dim)
            c_grad.add_color_stop_rgb(0.5, 0.30 * dim, 0.35 * dim, 0.48 * dim)
            c_grad.add_color_stop_rgb(1.0, 0.18 * dim, 0.21 * dim, 0.30 * dim)
            ctx.set_source(c_grad)
            _rounded_rect(ctx, side_x, y - 16, 56, h + 46, 10)
            ctx.fill()

    # Feixe de luar diagonal sutil projetado na sala
    moon_spill = cairo.LinearGradient(x + w * 0.5, y + h * 0.3, x + w * 0.2, y + h + 320)
    moon_spill.add_color_stop_rgba(0.0, 0.62, 0.78, 1.0, 0.12)
    moon_spill.add_color_stop_rgba(1.0, 0.62, 0.78, 1.0, 0.0)
    ctx.set_source(moon_spill)
    ctx.move_to(x + 20, y + h)
    ctx.line_to(x + w - 20, y + h)
    ctx.line_to(x + w - 120, y + h + 340)
    ctx.line_to(x - 110, y + h + 340)
    ctx.close_path()
    ctx.fill()


def _draw_interior_door(
    ctx: cairo.Context,
    x: float,
    floor_y: float,
    door_state: str = "closed",
    t: float = 0.0,
    prog: float = 0.0,
    dim: float = 1.0,
    peeking_eyes: bool = False,
) -> None:
    """Porta de madeira em escala arquitetônica real (2,10m vs adulto 1,78m) com maçaneta na altura da mão."""
    dw, dh = 232.0, 565.0
    dy = floor_y - dh
    vib_x = math.sin(t * 42.0) * 4.5 if door_state == "pounding" else 0.0

    # Vão escuro atrás da porta (visível quando entreaberta ou aberta!)
    ctx.set_source_rgb(0.02, 0.03, 0.05)
    _rounded_rect(ctx, x, dy, dw, dh, 6)
    ctx.fill()

    # Batente arquitetônico
    ctx.set_source_rgb(0.18 * dim, 0.14 * dim, 0.12 * dim)
    ctx.set_line_width(14)
    _rounded_rect(ctx, x - 4, dy - 4, dw + 8, dh + 4, 6)
    ctx.stroke()

    open_ratio = 0.0
    if door_state == "creaking":
        open_ratio = min(0.32, max(0.05, prog * 0.36))
    elif door_state == "open_dark":
        open_ratio = 0.58

    leaf_w = dw * (1.0 - open_ratio)
    ctx.save()
    ctx.translate(vib_x, 0)
    d_grad = cairo.LinearGradient(x, dy, x + leaf_w, dy)
    d_grad.add_color_stop_rgb(0.0, 0.25 * dim, 0.18 * dim, 0.14 * dim)
    d_grad.add_color_stop_rgb(1.0, 0.33 * dim, 0.24 * dim, 0.18 * dim)
    ctx.set_source(d_grad)
    _rounded_rect(ctx, x, dy, leaf_w, dh, 4)
    ctx.fill()

    # Almofadas clássicas da porta de madeira + maçaneta na altura da cintura/mão (floor_y - 255)
    ctx.set_source_rgba(0.14 * dim, 0.09 * dim, 0.07 * dim, 0.65)
    ctx.set_line_width(3)
    if leaf_w > 80:
        _rounded_rect(ctx, x + 22, dy + 32, leaf_w - 44, 215, 4)
        _rounded_rect(ctx, x + 22, dy + 285, leaf_w - 44, 235, 4)
        ctx.stroke()
        ctx.set_source_rgb(0.82 * dim, 0.74 * dim, 0.48 * dim)
        ctx.arc(x + leaf_w - 26, dy + 305, 9, 0, math.tau)
        ctx.fill()
    ctx.restore()

    # Olhos pálidos espiando na fresta escura na altura real de um rosto humano!
    if peeking_eyes and open_ratio >= 0.14:
        ex_base = x + leaf_w + (dw - leaf_w) * 0.45
        ctx.set_source_rgba(0.92, 0.96, 1.0, 0.90)
        ctx.arc(ex_base - 7, floor_y - 420, 4.2, 0, math.tau)
        ctx.arc(ex_base + 9, floor_y - 420, 4.2, 0, math.tau)
        ctx.fill()

    # Ondas visuais de impacto quando há batida/pancada na porta!
    if door_state in ("pounding", "creaking"):
        pulse = (t * 2.6) % 1.0
        ctx.set_source_rgba(0.95, 0.35, 0.35 if door_state == "pounding" else 0.85, (1.0 - pulse) * 0.55)
        ctx.set_line_width(4.0)
        cx_d, cy_d = x + dw * 0.5, dy + 250
        for r_off in (0.0, 28.0):
            ctx.arc(cx_d, cy_d, 35 + pulse * 95 + r_off, -0.65 * math.pi, 0.65 * math.pi)
            ctx.stroke()


# ==============================================================================
# 4. OS 10 CENÁRIOS 2.5D DETALHADOS COM PARALAXE REAL
# ==============================================================================

def _draw_base_room_shell(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    top_rgb: tuple[float, float, float],
    bot_rgb: tuple[float, float, float],
    wainscot_rgb: tuple[float, float, float],
    floor_rgb: tuple[float, float, float],
    dim: float = 1.0,
) -> None:
    """Estrutura arquitetônica interna com pintura degradê, boiserie/lambril, sanca no teto, rodapé e tábuas do piso."""
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, top_rgb[0] * dim, top_rgb[1] * dim, top_rgb[2] * dim)
    wall.add_color_stop_rgb(1.0, bot_rgb[0] * dim, bot_rgb[1] * dim, bot_rgb[2] * dim)
    ctx.set_source(wall)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Sanca superior
    ctx.set_source_rgba(1, 1, 1, 0.06 * dim)
    ctx.rectangle(-120, 140, W + 240, 14)
    ctx.fill()

    # Boiserie / meia-parede arquitetônica elegante
    wain_top = floor_y - 340
    ctx.set_source_rgb(wainscot_rgb[0] * dim, wainscot_rgb[1] * dim, wainscot_rgb[2] * dim)
    ctx.rectangle(-120, wain_top, W + 240, 340)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.08 * dim)
    ctx.rectangle(-120, wain_top - 8, W + 240, 10)
    ctx.fill()

    # Molduras retangulares da boiserie com paralaxe
    ctx.set_source_rgba(0, 0, 0, 0.18)
    ctx.set_line_width(3)
    off_w = (-cam_x * 0.55) % 220
    for bx in np.arange(off_w - 220, W + 220, 220):
        _rounded_rect(ctx, float(bx) + 18, wain_top + 28, 180, 265, 4)
    ctx.stroke()

    # Piso de madeira corrida com brilho sutil + rodapé alto
    f_grad = cairo.LinearGradient(0, floor_y, 0, H + 80)
    f_grad.add_color_stop_rgb(0.0, floor_rgb[0] * dim, floor_rgb[1] * dim, floor_rgb[2] * dim)
    f_grad.add_color_stop_rgb(1.0, floor_rgb[0] * 0.55 * dim, floor_rgb[1] * 0.55 * dim, floor_rgb[2] * 0.55 * dim)
    ctx.set_source(f_grad)
    ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
    ctx.fill()

    ctx.set_source_rgba(0, 0, 0, 0.22)
    ctx.set_line_width(2)
    for py in range(int(floor_y) + 46, H + 40, 56):
        ctx.move_to(-120, py)
        ctx.line_to(W + 120, py)
    ctx.stroke()

    # Rodapé
    ctx.set_source_rgb(wainscot_rgb[0] * 1.18 * dim, wainscot_rgb[1] * 1.18 * dim, wainscot_rgb[2] * 1.18 * dim)
    ctx.rectangle(-120, floor_y - 18, W + 240, 20)
    ctx.fill()


def _draw_env_bedroom(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> None:
    _draw_base_room_shell(ctx, cam_x, floor_y, (0.09, 0.12, 0.20), (0.14, 0.18, 0.28), (0.11, 0.14, 0.22), (0.15, 0.11, 0.09), dim)
    _draw_window_with_night_sky(ctx, 590 - cam_x * 0.45, 340, 360, 460, t, d.weather, dim, curtains=True)
    _draw_interior_door(ctx, 65 - cam_x * 0.55, floor_y, d.door_state, t, prog, dim, peeking_eyes=("entity" in d.extras and d.door_state != "closed"))
    if d.prop_main == "tv":
        # TV na parede do quarto (citada no relato)
        tvx = 330 - cam_x * 0.50
        ctx.set_source_rgb(0.05, 0.06, 0.08)
        _rounded_rect(ctx, tvx, 440, 230, 140, 8)
        ctx.fill()
        ctx.set_source_rgba(0.35, 0.45, 0.62, 0.18 + 0.06 * math.sin(t * 9.0))
        _rounded_rect(ctx, tvx + 8, 448, 214, 124, 5)
        ctx.fill()
    else:
        _draw_framed_art(ctx, 365 - cam_x * 0.50, 420, 155, 195, dim)

    # Cama elevada com vão escuro visível embaixo, cabeceira, travesseiros e edredom
    bx = 520 - cam_x * 0.68
    ctx.set_source_rgb(0.24 * dim, 0.17 * dim, 0.13 * dim)
    _rounded_rect(ctx, bx + 280, floor_y - 320, 210, 320, 12)  # cabeceira
    ctx.fill()
    # Vão escuro sob a cama + pés da cama
    ctx.set_source_rgb(0.02, 0.02, 0.04)
    ctx.rectangle(bx + 14, floor_y - 44, 462, 44)
    ctx.fill()
    ctx.set_source_rgb(0.18 * dim, 0.12 * dim, 0.09 * dim)
    _rounded_rect(ctx, bx - 6, floor_y - 44, 22, 44, 4)
    _rounded_rect(ctx, bx + 468, floor_y - 44, 22, 44, 4)
    ctx.fill()
    ctx.set_source_rgb(0.86 * dim, 0.88 * dim, 0.94 * dim)
    _rounded_rect(ctx, bx + 310, floor_y - 235, 135, 55, 18)   # travesseiro
    ctx.fill()
    ctx.set_source_rgb(0.20 * dim, 0.34 * dim, 0.52 * dim)
    _rounded_rect(ctx, bx, floor_y - 195, 475, 145, 18)        # colchão/edredom
    ctx.fill()
    ctx.set_source_rgb(0.20 * dim, 0.14 * dim, 0.10 * dim)
    _rounded_rect(ctx, bx - 8, floor_y - 78, 492, 36, 6)       # estrado elevado
    ctx.fill()

    if "crib" in d.extras:
        # Berço posicionado entre a porta e a cama (sem colidir com criado-mudo ou mãos) + relógio na parede
        _draw_baby_crib(
            ctx,
            310 - cam_x * 0.64,
            floor_y,
            t,
            dim,
            crying=(d.action_beat == "crib_scoop_to_bed" and prog < 0.12),
            has_baby=(d.action_beat not in ("crib_scoop_to_bed", "under_bed_ominous_ending") or prog < 0.12),
        )
        _draw_wall_clock(ctx, 225 - cam_x * 0.50, 520, 38, d.clock_text, dim)
    else:
        # Criado-mudo + abajur aceso + relógio digital vermelho/ciano mostrando a hora da história!
        nx = 360 - cam_x * 0.66
        ctx.set_source_rgb(0.22 * dim, 0.16 * dim, 0.12 * dim)
        _rounded_rect(ctx, nx, floor_y - 165, 130, 165, 8)
        ctx.fill()
        # Abajur
        lamp_glow = cairo.RadialGradient(nx + 45, floor_y - 235, 10, nx + 45, floor_y - 235, 220)
        lamp_glow.add_color_stop_rgba(0.0, 1.0, 0.82, 0.48, 0.30 * dim)
        lamp_glow.add_color_stop_rgba(1.0, 1.0, 0.82, 0.48, 0.0)
        ctx.set_source(lamp_glow)
        ctx.arc(nx + 45, floor_y - 235, 220, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.92 * dim, 0.82 * dim, 0.62 * dim)
        ctx.move_to(nx + 18, floor_y - 205)
        ctx.line_to(nx + 72, floor_y - 205)
        ctx.line_to(nx + 60, floor_y - 258)
        ctx.line_to(nx + 30, floor_y - 258)
        ctx.close_path()
        ctx.fill()
        # Despertador digital
        ctx.set_source_rgb(0.06, 0.07, 0.10)
        _rounded_rect(ctx, nx + 74, floor_y - 196, 52, 28, 5)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.26, 0.30) if d.is_horror else ctx.set_source_rgb(0.28, 0.90, 0.78)
        ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(15)
        ctx.move_to(nx + 80, floor_y - 177)
        ctx.show_text(d.clock_text)


def _draw_env_living_room(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> float:
    """Retorna a coordenada X do sofá para permitir sentar personagens ou invasores exatamente nele!"""
    _draw_base_room_shell(ctx, cam_x, floor_y, (0.11, 0.14, 0.21), (0.17, 0.21, 0.30), (0.13, 0.16, 0.24), (0.17, 0.12, 0.10), dim)
    _draw_interior_door(ctx, 55 - cam_x * 0.55, floor_y, d.door_state, t, prog, dim, peeking_eyes=("entity" in d.extras and d.action_beat != "intruder_on_couch_reveal"))
    _draw_window_with_night_sky(ctx, 735 - cam_x * 0.45, 330, 290, 440, t, d.weather, dim, curtains=True)
    _draw_framed_art(ctx, 355 - cam_x * 0.50, 390, 145, 185, dim)
    _draw_wall_clock(ctx, 595 - cam_x * 0.50, 445, 44, d.clock_text, dim)
    if d.prop_main == "piano":
        _draw_upright_piano(ctx, 880 - cam_x * 0.62, floor_y, dim)
    else:
        _draw_potted_plant(ctx, 1015 - cam_x * 0.62, floor_y, scale=0.95, dim=dim)

    # Luminária de piso alta criando atmosfera acolhedora ou tensa
    lx = 345 - cam_x * 0.62
    ctx.set_source_rgb(0.26 * dim, 0.28 * dim, 0.34 * dim)
    ctx.rectangle(lx - 4, floor_y - 430, 8, 430)
    _rounded_rect(ctx, lx - 32, floor_y - 12, 64, 12, 5)
    ctx.fill()
    lg = cairo.RadialGradient(lx, floor_y - 445, 15, lx, floor_y - 340, 340)
    lg.add_color_stop_rgba(0.0, 1.0, 0.84, 0.52, 0.26 * dim)
    lg.add_color_stop_rgba(1.0, 1.0, 0.84, 0.52, 0.0)
    ctx.set_source(lg)
    ctx.arc(lx, floor_y - 360, 340, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.90 * dim, 0.82 * dim, 0.65 * dim)
    _rounded_rect(ctx, lx - 44, floor_y - 490, 88, 62, 12)
    ctx.fill()

    # Tapete sala
    sofa_x = 435 - cam_x * 0.68
    ctx.set_source_rgba(0.24 * dim, 0.30 * dim, 0.42 * dim, 0.85)
    _rounded_rect(ctx, sofa_x - 45, floor_y + 18, 560, 52, 24)
    ctx.fill()

    # Sofá estofado de 3 lugares com encosto, braços e almofadas
    ctx.set_source_rgb(0.26 * dim, 0.31 * dim, 0.42 * dim)
    _rounded_rect(ctx, sofa_x, floor_y - 265, 470, 195, 28)       # encosto
    ctx.fill()
    ctx.set_source_rgb(0.31 * dim, 0.37 * dim, 0.50 * dim)
    _rounded_rect(ctx, sofa_x + 18, floor_y - 155, 434, 118, 20)  # assento
    _rounded_rect(ctx, sofa_x - 16, floor_y - 195, 52, 165, 20)   # braço esq
    _rounded_rect(ctx, sofa_x + 434, floor_y - 195, 52, 165, 20)  # braço dir
    ctx.fill()
    # Almofadas decorativas
    ctx.set_source_rgb(0.76 * dim, 0.52 * dim, 0.30 * dim)
    _rounded_rect(ctx, sofa_x + 42, floor_y - 225, 76, 72, 16)
    _rounded_rect(ctx, sofa_x + 352, floor_y - 225, 76, 72, 16)
    ctx.fill()
    return sofa_x


def _draw_env_bathroom_mirror(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    t: float,
    prog: float,
    d: SceneDirective,
    cast: StoryCast,
    dim: float,
) -> None:
    """Banheiro azulejado com pia, iluminação fria e ESPELHO REAL refletindo o protagonista e a porta atrás!"""
    # Parede superior + revestimento de azulejos claros com rejunte
    ctx.set_source_rgb(0.10 * dim, 0.16 * dim, 0.21 * dim)
    ctx.rectangle(-100, -60, W + 200, floor_y + 60)
    ctx.fill()

    tile_y = 690
    ctx.set_source_rgb(0.58 * dim, 0.68 * dim, 0.74 * dim)
    ctx.rectangle(-100, tile_y, W + 200, floor_y - tile_y)
    ctx.fill()
    ctx.set_source_rgba(0.36 * dim, 0.45 * dim, 0.52 * dim, 0.48)
    ctx.set_line_width(2)
    off_t = (-cam_x * 0.55) % 64
    for tx in np.arange(off_t - 64, W + 64, 64):
        ctx.move_to(float(tx), tile_y)
        ctx.line_to(float(tx), floor_y)
    for ty in range(tile_y + 48, int(floor_y), 48):
        ctx.move_to(-100, ty)
        ctx.line_to(W + 100, ty)
    ctx.stroke()
    ctx.set_source_rgb(0.18 * dim, 0.52 * dim, 0.62 * dim)
    ctx.rectangle(-100, tile_y - 12, W + 200, 14)
    ctx.fill()

    # Piso cerâmico escuro
    ctx.set_source_rgb(0.11 * dim, 0.15 * dim, 0.19 * dim)
    ctx.rectangle(-100, floor_y, W + 200, H - floor_y + 100)
    ctx.fill()

    # Porta do banheiro à esquerda
    _draw_interior_door(ctx, 65 - cam_x * 0.52, floor_y, d.door_state, t, prog, dim, peeking_eyes=("entity" in d.extras and d.door_state != "closed"))

    # Grande Espelho sobre a pia à direita (com reflexo dinâmico lá dentro!)
    mx = 515 - cam_x * 0.65
    my, mw, mh = 430, 390, 490
    ctx.set_source_rgb(0.22 * dim, 0.27 * dim, 0.33 * dim)
    _rounded_rect(ctx, mx - 14, my - 14, mw + 28, mh + 28, 18)
    ctx.fill()

    ctx.save()
    _rounded_rect(ctx, mx, my, mw, mh, 12)
    ctx.clip()
    # Fundo refletido no espelho
    m_bg = cairo.LinearGradient(mx, my, mx, my + mh)
    m_bg.add_color_stop_rgb(0.0, 0.14 * dim, 0.22 * dim, 0.28 * dim)
    m_bg.add_color_stop_rgb(1.0, 0.26 * dim, 0.36 * dim, 0.44 * dim)
    ctx.set_source(m_bg)
    ctx.rectangle(mx, my, mw, mh)
    ctx.fill()

    # Se for scare no espelho, uma silhueta sombria passa/aparece atrás no reflexo após prog > 0.36!
    if d.action_beat == "mirror_scare" and prog > 0.36:
        appear_a = min(1.0, (prog - 0.36) * 2.8)
        ctx.save()
        ctx.translate(mx + 95, my + mh + 135)
        ctx.scale(0.68, 0.68)
        ctx.set_source_rgba(0.03, 0.04, 0.07, 0.88 * appear_a)
        ctx.arc(0, -390, 38, 0, math.tau)
        _rounded_rect(ctx, -42, -350, 84, 210, 30)
        ctx.fill()
        ctx.set_source_rgba(0.95, 0.96, 1.0, 0.92 * appear_a)
        ctx.arc(-10, -392, 4.5, 0, math.tau)
        ctx.arc(10, -392, 4.5, 0, math.tau)
        ctx.fill()
        ctx.restore()

    # Reflexo frontal do protagonista no espelho (mesma ação do plano!)
    p = cast.protagonist
    brushing = d.action_beat in ("mirror_scare", "alone_routine")
    _draw_stylized_rig(
        ctx,
        x=mx + mw * 0.62,
        foot_y=my + mh + 210,
        scale=0.86,
        facing=-1,
        coat_rgb=tuple(c * 0.88 for c in p.coat_rgb),
        pants_rgb=p.pants_rgb,
        hair_rgb=p.hair_rgb,
        skin_rgb=p.skin_rgb,
        hair_style=p.hair_style,
        pose="brush_teeth" if brushing else "stand_watch",
        emotion="terrified" if (d.action_beat == "mirror_scare" and prog > 0.42) else ("calm" if brushing else "uneasy"),
        t=t,
        prop="toothbrush" if brushing else "",
        outfit_style=p.outfit_style,
        glasses=p.glasses,
        is_female=p.is_female,
    )
    # Brilho diagonal de vidro no espelho
    ctx.set_source_rgba(1, 1, 1, 0.12)
    ctx.move_to(mx + 40, my)
    ctx.line_to(mx + 125, my)
    ctx.line_to(mx + 20, my + mh)
    ctx.line_to(mx - 40, my + mh)
    ctx.close_path()
    ctx.fill()
    ctx.restore()

    # Arandela LED branca acima do espelho
    ctx.set_source_rgb(0.92, 0.98, 1.0)
    _rounded_rect(ctx, mx + 65, my - 42, mw - 130, 16, 8)
    ctx.fill()

    # Bancada e cuba de porcelana da pia + torneira cromada + copo com escovas
    ctx.set_source_rgb(0.24 * dim, 0.29 * dim, 0.36 * dim)
    _rounded_rect(ctx, mx - 20, floor_y - 350, mw + 40, 350, 10)
    ctx.fill()
    ctx.set_source_rgb(0.90 * dim, 0.94 * dim, 0.97 * dim)
    _rounded_rect(ctx, mx - 30, floor_y - 372, mw + 60, 32, 8)
    _rounded_rect(ctx, mx + 85, floor_y - 405, 220, 42, 16)
    ctx.fill()
    ctx.set_source_rgb(0.68 * dim, 0.74 * dim, 0.80 * dim)
    _rounded_rect(ctx, mx + 188, floor_y - 450, 14, 48, 5)
    _rounded_rect(ctx, mx + 162, floor_y - 450, 40, 12, 5)
    ctx.fill()


def _draw_env_hallway(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> None:
    flick = 0.55 if (d.is_horror and math.sin(t * 19.0) > 0.78) else 1.0
    L = dim * flick
    _draw_base_room_shell(ctx, cam_x, floor_y, (0.08, 0.09, 0.14), (0.13, 0.14, 0.21), (0.10, 0.11, 0.17), (0.12, 0.09, 0.09), L)
    _draw_framed_art(ctx, 180 - cam_x * 0.50, 450, 135, 175, L, crooked=0.06 if d.is_horror else 0.0)
    _draw_framed_art(ctx, 825 - cam_x * 0.50, 465, 135, 175, L, crooked=-0.04 if d.is_horror else 0.0)
    _draw_wall_clock(ctx, 395 - cam_x * 0.52, 465, 42, d.clock_text, L)

    # Arandelas de parede
    for sx in (360 - cam_x * 0.52, 760 - cam_x * 0.52):
        sg = cairo.RadialGradient(sx, 360, 8, sx, 380, 210)
        sg.add_color_stop_rgba(0.0, 1.0, 0.76, 0.42, 0.28 * L)
        sg.add_color_stop_rgba(1.0, 1.0, 0.76, 0.42, 0.0)
        ctx.set_source(sg)
        ctx.arc(sx, 380, 210, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.95 * L, 0.80 * L, 0.52 * L)
        _rounded_rect(ctx, sx - 14, 340, 28, 42, 8)
        ctx.fill()

    # Porta focal no centro-direita do corredor
    _draw_interior_door(ctx, 485 - cam_x * 0.58, floor_y, d.door_state, t, prog, L, peeking_eyes=("entity" in d.extras and d.door_state != "closed"))

    # Passadeira vermelha/bordô no corredor
    ctx.set_source_rgba(0.42 * L, 0.12 * L, 0.16 * L, 0.82)
    _rounded_rect(ctx, -80, floor_y + 22, W + 160, 56, 8)
    ctx.fill()


def _draw_env_kitchen_dining(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> float:
    _draw_base_room_shell(ctx, cam_x, floor_y, (0.13, 0.15, 0.20), (0.19, 0.22, 0.28), (0.16, 0.19, 0.24), (0.18, 0.14, 0.11), dim)
    _draw_window_with_night_sky(ctx, 730 - cam_x * 0.45, 340, 270, 360, t, d.weather, dim, curtains=False)
    _draw_wall_clock(ctx, 590 - cam_x * 0.48, 390, 40, d.clock_text, dim)

    # Armários planejados + bancada na altura real da cintura (0,90m ≈ 245px) à esquerda
    kx = 50 - cam_x * 0.55
    ctx.set_source_rgb(0.22 * dim, 0.26 * dim, 0.32 * dim)
    _rounded_rect(ctx, kx, floor_y - 590, 430, 195, 8)  # armário aéreo proporcional
    _rounded_rect(ctx, kx, floor_y - 235, 430, 235, 8)  # balcão inferior na altura da cintura
    ctx.fill()
    ctx.set_source_rgb(0.78 * dim, 0.80 * dim, 0.84 * dim)
    _rounded_rect(ctx, kx - 8, floor_y - 252, 446, 20, 6)  # pedra granito
    ctx.fill()
    # Cafeteira proporcional sobre a pedra
    ctx.set_source_rgb(0.12, 0.14, 0.18)
    _rounded_rect(ctx, kx + 295, floor_y - 332, 66, 80, 10)
    ctx.fill()
    ctx.set_source_rgba(0.95, 0.96, 1.0, 0.30)
    ctx.arc(kx + 328, floor_y - 348 - (t * 22) % 30, 12, 0, math.tau)
    ctx.fill()

    # Lustre pendente quente sobre a mesa de jantar
    tbl_x = 560 - cam_x * 0.68
    lx = tbl_x + 190
    ctx.set_source_rgb(0.12, 0.13, 0.16)
    ctx.rectangle(lx - 3, 0, 6, 330)
    ctx.fill()
    lg = cairo.RadialGradient(lx, 365, 18, lx, 520, 380)
    lg.add_color_stop_rgba(0.0, 1.0, 0.84, 0.52, 0.30 * dim)
    lg.add_color_stop_rgba(1.0, 1.0, 0.84, 0.52, 0.0)
    ctx.set_source(lg)
    ctx.arc(lx, 480, 380, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.28 * dim, 0.22 * dim, 0.16 * dim)
    ctx.arc(lx, 355, 56, math.pi, math.tau)
    ctx.fill()

    # Mesa de jantar posta (com pratos + garrafa/taças de vinho ou xícaras de café conforme a cena!)
    ctx.set_source_rgb(0.28 * dim, 0.19 * dim, 0.13 * dim)
    _rounded_rect(ctx, tbl_x, floor_y - 210, 380, 24, 8)
    ctx.rectangle(tbl_x + 32, floor_y - 186, 18, 186)
    ctx.rectangle(tbl_x + 330, floor_y - 186, 18, 186)
    ctx.fill()

    if d.prop_main == "wine_glass":
        # Garrafa de vinho verde-escura + 2 taças rubi sobre a mesa!
        ctx.set_source_rgb(0.10, 0.28, 0.16)
        _rounded_rect(ctx, tbl_x + 176, floor_y - 305, 28, 95, 8)
        ctx.rectangle(tbl_x + 185, floor_y - 332, 10, 30)
        ctx.fill()
        for gx in (tbl_x + 115, tbl_x + 255):
            ctx.set_source_rgba(0.88, 0.94, 1.0, 0.72)
            _rounded_rect(ctx, gx, floor_y - 258, 22, 24, 8)
            ctx.rectangle(gx + 9.5, floor_y - 234, 3, 24)
            ctx.fill()
            ctx.set_source_rgba(0.68, 0.10, 0.18, 0.90)
            _rounded_rect(ctx, gx + 3, floor_y - 246, 16, 11, 5)
            ctx.fill()
    else:
        # Canecas fumegantes
        ctx.set_source_rgb(0.92 * dim, 0.90 * dim, 0.86 * dim)
        _rounded_rect(ctx, tbl_x + 120, floor_y - 244, 30, 34, 6)
        _rounded_rect(ctx, tbl_x + 235, floor_y - 244, 30, 34, 6)
        ctx.fill()
    return tbl_x


def _draw_env_office(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> float:
    _draw_base_room_shell(ctx, cam_x, floor_y, (0.08, 0.11, 0.17), (0.13, 0.17, 0.25), (0.11, 0.14, 0.20), (0.12, 0.14, 0.18), dim)
    _draw_window_with_night_sky(ctx, 95 - cam_x * 0.45, 290, 560, 440, t, d.weather, dim, curtains=False)
    _draw_wall_clock(ctx, 760 - cam_x * 0.50, 360, 42, d.clock_text, dim)
    _draw_potted_plant(ctx, 985 - cam_x * 0.58, floor_y, scale=0.92, dim=dim)

    # Estante corporativa com pastas arquivadas
    sx = 835 - cam_x * 0.55
    ctx.set_source_rgb(0.18 * dim, 0.21 * dim, 0.28 * dim)
    _rounded_rect(ctx, sx, 460, 185, floor_y - 460, 8)
    ctx.fill()
    for sy in (590, 740, 890, 1040):
        ctx.set_source_rgb(0.12 * dim, 0.14 * dim, 0.19 * dim)
        ctx.rectangle(sx + 10, sy, 165, 10)
        ctx.fill()
        for bi in range(5):
            ctx.set_source_rgb(0.22 + (bi % 3) * 0.18, 0.42, 0.68)
            _rounded_rect(ctx, sx + 18 + bi * 29, sy - 62, 22, 62, 3)
            ctx.fill()

    # Estação de trabalho executiva com 2 monitores (mostrando gráficos / faturas!)
    dx = 260 - cam_x * 0.68
    ctx.set_source_rgb(0.24 * dim, 0.19 * dim, 0.15 * dim)
    _rounded_rect(ctx, dx, floor_y - 195, 510, 24, 6)
    ctx.fill()
    ctx.set_source_rgb(0.15 * dim, 0.17 * dim, 0.22 * dim)
    ctx.rectangle(dx + 28, floor_y - 171, 18, 171)
    ctx.rectangle(dx + 464, floor_y - 171, 18, 171)
    ctx.fill()

    for m_idx, mx_off in enumerate((75, 285)):
        mx, my, mw, mh = dx + mx_off, floor_y - 365, 190, 125
        ctx.set_source_rgb(0.06, 0.07, 0.10)
        _rounded_rect(ctx, mx - 7, my - 7, mw + 14, mh + 14, 8)
        ctx.rectangle(mx + mw * 0.5 - 10, my + mh + 7, 20, 38)
        ctx.fill()
        is_alert = d.overlay_cue == "invoice_call" and m_idx == 1
        ctx.set_source_rgb(*(0.78, 0.18, 0.22) if is_alert else (0.12, 0.28, 0.48))
        _rounded_rect(ctx, mx, my, mw, mh, 5)
        ctx.fill()
        # Barras de dados / linhas de sistema na tela!
        ctx.set_source_rgba(0.75, 0.94, 1.0, 0.80)
        for li in range(4):
            bar_w = 55 + ((li * 37 + int(t * 15)) % 95)
            _rounded_rect(ctx, mx + 16, my + 20 + li * 24, bar_w, 10, 4)
        ctx.fill()
    return dx


def _draw_env_cafe_restaurant(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> float:
    _draw_base_room_shell(ctx, cam_x, floor_y, (0.13, 0.09, 0.10), (0.21, 0.14, 0.13), (0.16, 0.10, 0.09), (0.16, 0.11, 0.08), dim)
    _draw_window_with_night_sky(ctx, 85 - cam_x * 0.45, 310, 520, 480, t, d.weather, dim, curtains=False)

    # Prateleira iluminada do bar/bistrô à direita
    bx = 685 - cam_x * 0.58
    glow = cairo.RadialGradient(bx + 160, 520, 20, bx + 160, 520, 260)
    glow.add_color_stop_rgba(0.0, 1.0, 0.58, 0.24, 0.32 * dim)
    glow.add_color_stop_rgba(1.0, 1.0, 0.58, 0.24, 0.0)
    ctx.set_source(glow)
    ctx.arc(bx + 160, 520, 260, 0, math.tau)
    ctx.fill()

    ctx.set_source_rgb(0.24 * dim, 0.15 * dim, 0.11 * dim)
    _rounded_rect(ctx, bx, 380, 320, 280, 12)
    ctx.fill()
    for row_y in (475, 595):
        ctx.set_source_rgb(0.38 * dim, 0.24 * dim, 0.16 * dim)
        ctx.rectangle(bx + 14, row_y, 292, 10)
        ctx.fill()
        for gi in range(6):
            ctx.set_source_rgba(0.35 + (gi % 3) * 0.25, 0.72, 0.55, 0.75)
            _rounded_rect(ctx, bx + 28 + gi * 46, row_y - 54, 18, 54, 5)
            ctx.fill()

    # Mesa de encontro com luminária intimista / vela
    tx = 395 - cam_x * 0.68
    ctx.set_source_rgb(0.14, 0.10, 0.08)
    ctx.rectangle(tx + 125, floor_y - 190, 20, 190)
    ctx.fill()
    ctx.set_source_rgb(0.88 * dim, 0.84 * dim, 0.80 * dim)
    _rounded_rect(ctx, tx, floor_y - 210, 270, 28, 10)
    ctx.fill()
    # Vela acesa no centro da mesa
    ctx.set_source_rgb(0.95, 0.92, 0.84)
    _rounded_rect(ctx, tx + 127, floor_y - 242, 16, 32, 4)
    ctx.fill()
    ctx.set_source_rgba(1.0, 0.76, 0.22, 0.92)
    ctx.arc(tx + 135, floor_y - 250 + math.sin(t * 9.0) * 1.5, 7, 0, math.tau)
    ctx.fill()
    return tx


def _draw_env_street_night(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> None:
    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    sky.add_color_stop_rgb(0.0, 0.03, 0.05, 0.10)
    sky.add_color_stop_rgb(1.0, 0.09, 0.14, 0.25)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Skyline de prédios urbanos com janelas acesas em 2 camadas de paralaxe
    for i in range(6):
        bx = -140 + i * 245 - cam_x * 0.38
        bh = 620 + (i % 3) * 150
        ctx.set_source_rgb(0.08 * dim, 0.11 * dim, 0.18 * dim)
        _rounded_rect(ctx, bx, floor_y - bh, 210, bh, 8)
        ctx.fill()
        for wy in range(int(floor_y - bh + 45), int(floor_y - 110), 76):
            for wx_o in (28, 92, 152):
                if (i * 7 + wy + wx_o) % 4 == 0:
                    ctx.set_source_rgba(0.96, 0.80, 0.46, 0.42)
                    _rounded_rect(ctx, bx + wx_o, wy, 26, 38, 4)
                    ctx.fill()

    # Postes de iluminação pública em escala urbana real (3,5m = 760px, bem acima dos humanos!)
    for lx_b in (230, 810):
        lx = lx_b - cam_x * 0.56
        ctx.set_source_rgb(0.22, 0.26, 0.34)
        ctx.rectangle(lx - 6, floor_y - 760, 12, 760)
        _rounded_rect(ctx, lx - 8, floor_y - 772, 92, 16, 6)
        ctx.fill()
        flick = 0.45 if (d.is_horror and lx_b == 810 and math.sin(t * 16.0) > 0.72) else 1.0
        cone = cairo.LinearGradient(lx + 46, floor_y - 756, lx + 46, floor_y + 30)
        cone.add_color_stop_rgba(0.0, 1.0, 0.82, 0.48, 0.32 * flick)
        cone.add_color_stop_rgba(1.0, 1.0, 0.82, 0.48, 0.0)
        ctx.set_source(cone)
        ctx.move_to(lx + 46, floor_y - 756)
        ctx.line_to(lx - 155, floor_y + 30)
        ctx.line_to(lx + 245, floor_y + 30)
        ctx.close_path()
        ctx.fill()

    # Abrigo iluminado de ponto de ônibus em escala real (2,55m = 560px, teto acima da cabeça dos passageiros!)
    bs_x = 75 - cam_x * 0.62
    ctx.set_source_rgba(0.14, 0.20, 0.28, 0.90)
    _rounded_rect(ctx, bs_x, floor_y - 555, 275, 555, 8)
    ctx.fill()
    ctx.set_source_rgb(0.24, 0.31, 0.42)
    _rounded_rect(ctx, bs_x - 20, floor_y - 575, 315, 24, 6)
    ctx.fill()
    ctx.set_source_rgba(0.55, 0.84, 1.0, 0.24)
    _rounded_rect(ctx, bs_x + 18, floor_y - 520, 165, 360, 6)
    ctx.fill()
    # Painel luminoso de mapa/horários no ponto + banco de espera (altura do joelho = 110px)
    ctx.set_source_rgba(0.92, 0.96, 1.0, 0.78)
    _rounded_rect(ctx, bs_x + 198, floor_y - 470, 58, 190, 5)
    ctx.fill()
    ctx.set_source_rgb(0.28, 0.34, 0.44)
    _rounded_rect(ctx, bs_x + 22, floor_y - 112, 158, 18, 5)
    ctx.fill()
    # Placa azul de parada de ônibus
    ctx.set_source_rgb(0.16, 0.48, 0.82)
    _rounded_rect(ctx, bs_x + 302, floor_y - 615, 52, 68, 8)
    ctx.fill()
    ctx.set_source_rgb(0.22, 0.26, 0.34)
    ctx.rectangle(bs_x + 325, floor_y - 547, 6, 547)
    ctx.fill()

    # Fiação urbana sutil no alto conectando os postes
    ctx.set_source_rgba(0.04, 0.05, 0.08, 0.75)
    ctx.set_line_width(2.5)
    ctx.move_to(-80, floor_y - 755)
    ctx.curve_to(320, floor_y - 705, 680, floor_y - 710, W + 80, floor_y - 760)
    ctx.stroke()

    # Calçada ladrilhada + meio-fio + asfalto úmido com faixas e reflexos noturnos!
    ctx.set_source_rgb(0.14, 0.17, 0.23)
    ctx.rectangle(-120, floor_y, W + 240, 82)
    ctx.fill()
    ctx.set_source_rgba(0.08, 0.10, 0.14, 0.55)
    ctx.set_line_width(2)
    for sx_t in range(-100, W + 140, 78):
        px_t = sx_t - (cam_x * 0.65) % 78
        ctx.move_to(px_t, floor_y)
        ctx.line_to(px_t - 24, floor_y + 82)
    ctx.stroke()
    ctx.set_source_rgb(0.28, 0.33, 0.42)
    ctx.rectangle(-120, floor_y + 78, W + 240, 12)
    ctx.fill()

    # Asfalto escuro com reflexos dourados dos postes e faixa tracejada
    ctx.set_source_rgb(0.06, 0.08, 0.12)
    ctx.rectangle(-120, floor_y + 90, W + 240, H - floor_y)
    ctx.fill()
    ctx.set_source_rgba(1.0, 0.80, 0.42, 0.10)
    _rounded_rect(ctx, 160 - cam_x * 0.56, floor_y + 115, 190, 26, 12)
    _rounded_rect(ctx, 740 - cam_x * 0.56, floor_y + 125, 190, 26, 12)
    ctx.fill()
    ctx.set_source_rgba(0.75, 0.78, 0.84, 0.22)
    for rx_d in range(-80, W + 160, 180):
        ctx.rectangle(rx_d - (cam_x * 0.75) % 180, floor_y + 230, 95, 10)
    ctx.fill()

    if d.prop_main in ("newspaper", "letter"):
        _draw_newsstand(ctx, 650 - cam_x * 0.60, floor_y, dim)


def _draw_env_car_or_bus(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, cast: StoryCast, dim: float) -> None:
    """Cena em movimento ou parado na estrada à noite (ônibus com motorista, máquina de bilhetes, garrafa térmica, espelho retrovisor e portas abrindo)."""
    is_stopped = d.action_beat in ("bus_stopped_open_doors", "bus_driver_turns_climax") or d.door_state == "open_dark"
    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    sky.add_color_stop_rgb(0.0, 0.03, 0.05, 0.11)
    sky.add_color_stop_rgb(1.0, 0.10, 0.14, 0.24)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, H + 160)
    ctx.fill()

    # Árvores e postes lá fora (param quando o ônibus para!)
    scroll = 0.0 if is_stopped else (t * 460.0) % 300.0
    for ti in range(-1, 6):
        tx = ti * 300.0 - scroll
        ctx.set_source_rgb(0.05, 0.08, 0.13)
        ctx.move_to(tx, 950)
        ctx.line_to(tx + 70, 500)
        ctx.line_to(tx + 140, 950)
        ctx.close_path()
        ctx.fill()
        if ti % 2 == 0 and not is_stopped:
            ctx.set_source_rgba(1.0, 0.82, 0.45, 0.35)
            ctx.arc(tx + 190, 580, 14, 0, math.tau)
            ctx.fill()

    # Embaçamento sutil nas janelas do ônibus a partir da 2ª cena
    if d.scene_index >= 2:
        fog_w = cairo.LinearGradient(0, 815, 0, 945)
        fog_w.add_color_stop_rgba(0.0, 0.72, 0.84, 0.96, 0.0)
        fog_w.add_color_stop_rgba(1.0, 0.72, 0.84, 0.96, 0.18)
        ctx.set_source(fog_w)
        ctx.rectangle(-100, 815, W + 200, 130)
        ctx.fill()

    # Cabine interna do ônibus em corte cinematográfico + teto iluminado + balaústres metálicos!
    ctx.set_source_rgb(0.11 * dim, 0.14 * dim, 0.20 * dim)
    ctx.rectangle(-100, 0, W + 200, 410)
    ctx.rectangle(-100, 940, W + 200, H - 940 + 100)
    ctx.fill()
    for lx_c in (280, 780):
        ctx.set_source_rgba(0.85, 0.94, 1.0, 0.65)
        _rounded_rect(ctx, lx_c - 90, 365, 180, 14, 6)
        ctx.fill()

    if cast.driver is not None:
        # Colunas das janelas + porta dianteira articulada do ônibus (entre x=655 e x=755)
        ctx.set_source_rgb(0.16 * dim, 0.20 * dim, 0.27 * dim)
        for wx_p in (80, 520, 980):
            ctx.rectangle(wx_p, 395, 36, 560)
        ctx.fill()
        ctx.set_source_rgb(0.76 * dim, 0.64 * dim, 0.22 * dim)
        ctx.rectangle(-80, 445, W + 160, 10)
        ctx.rectangle(410, 445, 10, floor_y - 445)
        ctx.rectangle(640, 445, 10, floor_y - 445)
        ctx.fill()

        # Porta dianteira do ônibus (x=655..755): fechada ou escancarada para a escuridão com névoa fria entrando!
        door_x, door_w = 655.0, 100.0
        if is_stopped:
            ctx.set_source_rgb(0.02, 0.03, 0.05)
            _rounded_rect(ctx, door_x, 430, door_w, floor_y - 430, 6)
            ctx.fill()
            # Folhas dobradas nos cantos
            ctx.set_source_rgb(0.18 * dim, 0.23 * dim, 0.30 * dim)
            _rounded_rect(ctx, door_x - 6, 430, 18, floor_y - 430, 4)
            _rounded_rect(ctx, door_x + door_w - 12, 430, 18, floor_y - 430, 4)
            ctx.fill()
            # Ar frio entrando pelas portas abertas
            cold = cairo.LinearGradient(door_x + door_w * 0.5, floor_y - 140, 310, floor_y + 20)
            cold.add_color_stop_rgba(0.0, 0.65, 0.85, 1.0, 0.30)
            cold.add_color_stop_rgba(1.0, 0.65, 0.85, 1.0, 0.0)
            ctx.set_source(cold)
            ctx.move_to(door_x, 680)
            ctx.line_to(door_x + door_w, 680)
            ctx.line_to(door_x + door_w + 40, floor_y + 40)
            ctx.line_to(260, floor_y + 40)
            ctx.close_path()
            ctx.fill()
        else:
            ctx.set_source_rgba(0.18, 0.25, 0.34, 0.55)
            _rounded_rect(ctx, door_x, 430, door_w, floor_y - 430, 6)
            ctx.fill()
            ctx.set_source_rgb(0.16 * dim, 0.20 * dim, 0.27 * dim)
            ctx.rectangle(door_x + door_w * 0.5 - 3, 430, 6, floor_y - 430)
            ctx.fill()

        # Bancos dos passageiros (atrás x=235, meio x=465) + poltrona do motorista (x=780)
        for bx_s in (235, 465):
            ctx.set_source_rgb(0.18 * dim, 0.27 * dim, 0.42 * dim)
            _rounded_rect(ctx, bx_s, floor_y - 290, 58, 250, 18)
            _rounded_rect(ctx, bx_s + 18, floor_y - 135, 148, 60, 16)
            ctx.fill()
            ctx.set_source_rgb(0.12, 0.14, 0.18)
            ctx.rectangle(bx_s + 42, floor_y - 75, 16, 75)
            ctx.fill()

        # Poltrona do motorista (x=790)
        ctx.set_source_rgb(0.16 * dim, 0.22 * dim, 0.32 * dim)
        _rounded_rect(ctx, 785, floor_y - 310, 58, 270, 18)
        _rounded_rect(ctx, 800, floor_y - 135, 140, 60, 16)
        ctx.fill()
        ctx.set_source_rgb(0.12, 0.14, 0.18)
        ctx.rectangle(830, floor_y - 75, 16, 75)
        ctx.fill()

        # Piso emborrachado do ônibus
        ctx.set_source_rgb(0.08, 0.09, 0.12)
        ctx.rectangle(-100, floor_y, W + 200, H - floor_y + 100)
        ctx.fill()

        # Console dianteiro, volante, máquina de bilhetes e garrafa térmica xadrez do Len!
        ctx.set_source_rgb(0.15 * dim, 0.17 * dim, 0.22 * dim)
        _rounded_rect(ctx, 905, floor_y - 245, 95, 245, 14)
        ctx.fill()
        # Coluna e volante
        ctx.set_source_rgb(0.09, 0.10, 0.13)
        ctx.set_line_width(10)
        ctx.move_to(940, floor_y - 220)
        ctx.line_to(902, floor_y - 285)
        ctx.stroke()
        ctx.set_line_width(9)
        ctx.move_to(876, floor_y - 296)
        ctx.line_to(926, floor_y - 274)
        ctx.stroke()
        # Máquina de bilhetes cinza
        ctx.set_source_rgb(0.32, 0.36, 0.42)
        _rounded_rect(ctx, 868, floor_y - 238, 34, 42, 5)
        ctx.fill()
        # Garrafa térmica xadrez (vermelho/verde/tampa metálica) ao lado da máquina de bilhetes
        ctx.set_source_rgb(0.68, 0.14, 0.18)
        _rounded_rect(ctx, 892, floor_y - 302, 24, 52, 5)
        ctx.fill()
        ctx.set_source_rgba(0.12, 0.48, 0.24, 0.78)
        ctx.rectangle(892, floor_y - 284, 24, 10)
        ctx.rectangle(900, floor_y - 302, 7, 52)
        ctx.fill()
        ctx.set_source_rgb(0.76, 0.80, 0.84)
        _rounded_rect(ctx, 894, floor_y - 314, 20, 12, 3)
        ctx.fill()

        # Espelho retrovisor interno superior (que mostra os assentos!)
        ctx.set_source_rgb(0.12, 0.14, 0.18)
        ctx.rectangle(912, 395, 8, 36)
        _rounded_rect(ctx, 868, 426, 94, 34, 6)
        ctx.fill()
        ctx.set_source_rgb(0.24, 0.34, 0.46)
        _rounded_rect(ctx, 874, 432, 82, 22, 4)
        ctx.fill()
        if d.action_beat == "bus_driver_turns_climax":
            ctx.set_source_rgba(0.95, 0.96, 1.0, 0.92)
            ctx.arc(902, 443, 3.0, 0, math.tau)
            ctx.arc(916, 443, 3.0, 0, math.tau)
            ctx.fill()

        # Motorista Len sentado na cabine dianteira (no clímax, vira-se na cadeira olhando para trás!)
        turn_back = d.action_beat == "bus_driver_turns_climax" and prog > 0.26
        _draw_char(
            ctx,
            cast.driver,
            x=845,
            foot_y=floor_y + 24,
            scale=1.00,
            facing=-1 if turn_back else 1,
            pose="talk_gesture" if turn_back else "sit_bench",
            emotion="creepy_smile" if turn_back else "calm",
            t=t * 0.8,
            look_offset=-3.0 if turn_back else 0.0,
        )

        # Narrador(a) único sentado no banco dos passageiros (x=315) olhando para frente
        _draw_char(
            ctx,
            cast.protagonist,
            x=315,
            foot_y=floor_y + 24,
            scale=1.02,
            facing=1,
            pose="sit_bench",
            emotion="terrified" if d.action_beat == "bus_driver_turns_climax" else ("uneasy" if d.is_horror else "calm"),
            t=t,
            prop=d.prop_main,
        )
        return

    # Colunas das janelas + barra horizontal superior de apoio com alças (ônibus sem motorista identificado)
    ctx.set_source_rgb(0.16 * dim, 0.20 * dim, 0.27 * dim)
    for wx_p in (80, 520, 960):
        ctx.rectangle(wx_p, 395, 38, 560)
    ctx.fill()
    ctx.set_source_rgb(0.76 * dim, 0.64 * dim, 0.22 * dim)
    ctx.rectangle(-80, 445, W + 160, 10)
    ctx.rectangle(430, 445, 10, floor_y - 445)
    ctx.rectangle(850, 445, 10, floor_y - 445)
    ctx.fill()

    # 3 filas de assentos voltadas para frente (+X = direita): trás x=185, meio x=495, frente x=805
    for bx_s in (185, 495, 805):
        ctx.set_source_rgb(0.18 * dim, 0.27 * dim, 0.42 * dim)
        _rounded_rect(ctx, bx_s, floor_y - 290, 58, 250, 18)
        _rounded_rect(ctx, bx_s + 18, floor_y - 135, 148, 60, 16)
        ctx.fill()
        ctx.set_source_rgb(0.12, 0.14, 0.18)
        ctx.rectangle(bx_s + 42, floor_y - 75, 16, 75)
        ctx.fill()

    ctx.set_source_rgb(0.08, 0.09, 0.12)
    ctx.rectangle(-100, floor_y, W + 200, H - floor_y + 100)
    ctx.fill()

    beat = d.action_beat
    if beat == "bus_stalker_behind":
        # Protagonista no banco do meio (570) e cara atrás (260) cantando e olhando
        _draw_char(
            ctx,
            cast.antagonist,
            x=260,
            foot_y=floor_y + 24,
            scale=1.00,
            facing=1,
            pose="sit_bench",
            emotion="creepy_smile",
            t=t * 0.8,
            look_offset=3.0,
        )
        if d.prop_main == "music_notes":
            # Notas musicais flutuando atrás do assento (cara cantando!)
            for ni, (nx_o, ny_o, ph_o) in enumerate(((295, -355, 0.0), (345, -395, 1.4), (390, -345, 2.7))):
                ny_f = floor_y + ny_o + math.sin(t * 3.5 + ph_o) * 10.0
                ctx.set_source_rgba(0.62, 0.86, 1.0, 0.86)
                ctx.arc(nx_o, ny_f, 7.5, 0, math.tau)
                ctx.fill()
                ctx.set_line_width(3.5)
                ctx.move_to(nx_o + 5.5, ny_f)
                ctx.line_to(nx_o + 5.5, ny_f - 28)
                ctx.line_to(nx_o + 18, ny_f - 22)
                ctx.stroke()
        _draw_char(
            ctx,
            cast.protagonist,
            x=570,
            foot_y=floor_y + 24,
            scale=1.02,
            facing=1,
            pose="sit_bench",
            emotion="uneasy",
            t=t,
            look_offset=-2.0,
        )
    elif beat == "bus_stalker_moves_next":
        # Cara sai do banco de trás (260) e senta bem ao lado dela (505) encarando!
        if prog < 0.42:
            wp = prog / 0.42
            _draw_char(
                ctx,
                cast.antagonist,
                x=260 + 245 * wp,
                foot_y=floor_y + 32,
                scale=1.00,
                facing=1,
                pose="walk",
                emotion="creepy_smile",
                t=t,
                look_offset=3.0,
            )
        else:
            _draw_char(
                ctx,
                cast.antagonist,
                x=505,
                foot_y=floor_y + 24,
                scale=1.00,
                facing=1,
                pose="sit_bench",
                emotion="creepy_smile",
                t=t * 0.5,
                look_offset=3.5,
            )
        _draw_char(
            ctx,
            cast.protagonist,
            x=615,
            foot_y=floor_y + 24,
            scale=1.02,
            facing=1 if prog < 0.45 else -1,
            pose="sit_bench",
            emotion="uneasy" if prog < 0.45 else "angry",
            t=t,
            look_offset=-3.0 if prog >= 0.45 else 0.0,
        )
    elif beat == "bus_stalker_harasses_other":
        # Protagonista atrás observando (535); outra garota no banco da frente (885); cara inclinado nela (765)
        other_girl = cast.bystander_female or CharacterLook(
            coat_rgb=(0.56, 0.34, 0.58),
            pants_rgb=(0.14, 0.16, 0.22),
            hair_rgb=(0.24, 0.15, 0.10),
            skin_rgb=(0.90, 0.74, 0.62),
            hair_style="bob",
            outfit_style="sweater",
            is_female=True,
        )
        _draw_char(
            ctx,
            cast.protagonist,
            x=535,
            foot_y=floor_y + 24,
            scale=1.00,
            facing=1,
            pose="sit_bench",
            emotion="tense",
            t=t,
            look_offset=2.0,
        )
        _draw_char(
            ctx,
            other_girl,
            x=895,
            foot_y=floor_y + 24,
            scale=1.00,
            facing=1,
            pose="sit_bench",
            emotion="terrified",
            t=t * 0.7,
            look_offset=-3.0,
        )
        _draw_char(
            ctx,
            cast.antagonist,
            x=770,
            foot_y=floor_y + 24,
            scale=1.00,
            facing=1,
            pose="talk_gesture" if prog > 0.25 else "walk",
            emotion="creepy_smile",
            t=t,
            look_offset=3.0,
        )
    else:
        _draw_char(
            ctx,
            cast.protagonist,
            x=595,
            foot_y=floor_y + 24,
            scale=1.02,
            facing=1,
            pose="sit_bench",
            emotion="uneasy" if d.is_horror else "calm",
            t=t,
            prop=d.prop_main,
        )
        if d.is_horror and cast.has_visible_threat:
            _draw_char(
                ctx,
                cast.antagonist,
                x=260,
                foot_y=floor_y + 24,
                scale=0.98,
                facing=1,
                pose="sit_bench",
                emotion="shadow_eyes" if cast.antagonist.hair_style == "silhouette" else "creepy_smile",
                t=t * 0.4,
                look_offset=3.0,
            )


def _draw_env_woods_or_basement(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> None:
    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    sky.add_color_stop_rgb(0.0, 0.03, 0.06, 0.10)
    sky.add_color_stop_rgb(1.0, 0.08, 0.15, 0.18)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Lua cheia com halo místico entre as copas das árvores
    mx_l = 760 - cam_x * 0.15
    halo = cairo.RadialGradient(mx_l, 330, 20, mx_l, 330, 240)
    halo.add_color_stop_rgba(0.0, 0.78, 0.90, 1.0, 0.28)
    halo.add_color_stop_rgba(1.0, 0.78, 0.90, 1.0, 0.0)
    ctx.set_source(halo)
    ctx.arc(mx_l, 330, 240, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgba(0.90, 0.95, 0.98, 0.86)
    ctx.arc(mx_l, 330, 54, 0, math.tau)
    ctx.fill()

    # Pinheiros e árvores retorcidas orgânicas em 3 planos de profundidade + galhos e arbustos!
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for layer_idx, (par, col_v, w_tr) in enumerate(((0.25, 0.13, 30), (0.48, 0.09, 44), (0.70, 0.05, 58))):
        ctx.set_source_rgb(col_v * 0.72, col_v, col_v * 1.05)
        for ti in range(5):
            tx = -70 + ti * 265 + layer_idx * 75 - cam_x * par
            # Copa densa de pinheiro/floresta no topo
            for cy_f, r_f in ((220, 115), (340, 135), (470, 110)):
                ctx.arc(tx, cy_f + (ti % 2) * 35, r_f, 0, math.tau)
            ctx.fill()
            # Tronco curvo + galhos laterais
            ctx.set_line_width(w_tr)
            ctx.move_to(tx, floor_y)
            ctx.curve_to(tx - 16, floor_y - 350, tx + 18, floor_y - 700, tx - 6, 320)
            ctx.stroke()
            ctx.set_line_width(w_tr * 0.42)
            ctx.move_to(tx - 4, 680 + (ti % 2) * 60)
            ctx.line_to(tx - 95, 560 + (ti % 2) * 40)
            ctx.move_to(tx + 4, 620)
            ctx.line_to(tx + 105, 505)
            ctx.stroke()

    # Cerca de madeira rústica ao longo da trilha
    ctx.set_source_rgb(0.11, 0.09, 0.08)
    for fx_p in range(-100, W + 200, 135):
        px_f = fx_p - (cam_x * 0.58) % 135
        ctx.rectangle(px_f, floor_y - 105, 12, 105)
    ctx.rectangle(-120, floor_y - 80, W + 240, 7)
    ctx.rectangle(-120, floor_y - 42, W + 240, 7)
    ctx.fill()

    # Solo de trilha + arbustos baixos + neblina rasteira volumétrica
    ctx.set_source_rgb(0.06, 0.08, 0.08)
    ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
    ctx.fill()

    extras_set = set(d.extras)
    scene_txt = str(getattr(d, "scene_text", "") or "")
    has_bridge = "stone_bridge" in extras_set or d.prop_main == "stone_bridge" or bool(_WOODS_BRIDGE_RE.search(scene_txt))
    has_tracks = "train_tracks" in extras_set or d.prop_main == "train_tracks" or bool(_WOODS_TRACKS_RE.search(scene_txt))
    has_campfire = "campfire" in extras_set or d.prop_main == "campfire" or bool(_WOODS_CAMPFIRE_RE.search(scene_txt))

    # Ponte de pedra arqueada sobre riacho escuro (quando texto/extras citam "ponte")
    if has_bridge:
        bx_br = 680.0 - cam_x * 0.56
        # Riacho escuro sob o arco
        water = cairo.LinearGradient(bx_br - 260, floor_y + 20, bx_br + 260, floor_y + 160)
        water.add_color_stop_rgba(0.0, 0.04, 0.09, 0.14, 0.92)
        water.add_color_stop_rgba(1.0, 0.02, 0.05, 0.09, 0.96)
        ctx.set_source(water)
        ctx.move_to(bx_br - 260, floor_y + 150)
        ctx.line_to(bx_br - 110, floor_y - 10)
        ctx.line_to(bx_br + 110, floor_y - 10)
        ctx.line_to(bx_br + 290, floor_y + 150)
        ctx.close_path()
        ctx.fill()
        # Reflexo lunar na água
        ctx.set_source_rgba(0.70, 0.84, 0.96, 0.22)
        for ri in range(5):
            ctx.rectangle(bx_br - 55 + ri * 10, floor_y + 26 + ri * 20, 95 - ri * 12, 4)
        ctx.fill()
        # Estrutura da ponte de pedra com arco central e parapeito
        ctx.set_source_rgb(0.22 * dim, 0.23 * dim, 0.26 * dim)
        ctx.new_path()
        ctx.move_to(bx_br - 255, floor_y + 8)
        ctx.line_to(bx_br - 255, floor_y - 168)
        ctx.line_to(bx_br + 255, floor_y - 168)
        ctx.line_to(bx_br + 255, floor_y + 8)
        ctx.line_to(bx_br + 118, floor_y + 8)
        ctx.arc_negative(bx_br, floor_y + 8, 118, 0.0, math.pi)
        ctx.close_path()
        ctx.fill()
        # Parapeito superior + juntas de alvenaria
        ctx.set_source_rgb(0.30 * dim, 0.31 * dim, 0.34 * dim)
        _rounded_rect(ctx, bx_br - 262, floor_y - 186, 524, 24, 6)
        ctx.fill()
        ctx.set_source_rgba(0.08, 0.09, 0.11, 0.55)
        ctx.set_line_width(2.2)
        for row_y in (floor_y - 150, floor_y - 122, floor_y - 94):
            ctx.move_to(bx_br - 250, row_y)
            ctx.line_to(bx_br + 250, row_y)
        for st_i in range(-4, 5):
            sx_b = bx_br + st_i * 55
            ctx.move_to(sx_b, floor_y - 168)
            ctx.line_to(sx_b, floor_y - 115)
        ctx.stroke()

    # Trilhos de trem com dormentes de madeira e brita (quando texto/extras citam "trilhos")
    if has_tracks:
        track_y = floor_y + 38
        ctx.set_source_rgb(0.11, 0.11, 0.13)
        ctx.rectangle(-120, track_y - 24, W + 240, 74)
        ctx.fill()
        ctx.set_source_rgb(0.16 * dim, 0.11 * dim, 0.08 * dim)
        for tx_i in range(-120, W + 220, 62):
            tx_pos = tx_i - (cam_x * 0.72) % 62
            _rounded_rect(ctx, tx_pos, track_y - 16, 22, 58, 3)
            ctx.fill()
        for ry_off in (-8.0, 26.0):
            ctx.set_source_rgb(0.26, 0.30, 0.36)
            ctx.rectangle(-120, track_y + ry_off, W + 240, 8)
            ctx.fill()
            ctx.set_source_rgba(0.76, 0.86, 0.96, 0.52)
            ctx.rectangle(-120, track_y + ry_off, W + 240, 2.5)
            ctx.fill()

    # Fogueira acesa no chão com brilho quente, lenha e faíscas (quando texto/extras citam "fogueira"/"acampamento")
    if has_campfire:
        fx_c = 770.0 - cam_x * 0.72
        fy_c = floor_y + 44.0
        fire_glow = cairo.RadialGradient(fx_c, fy_c - 30, 12, fx_c, fy_c - 30, 270)
        fire_glow.add_color_stop_rgba(0.0, 1.0, 0.62, 0.18, 0.55)
        fire_glow.add_color_stop_rgba(0.45, 0.96, 0.40, 0.10, 0.24)
        fire_glow.add_color_stop_rgba(1.0, 0.90, 0.28, 0.05, 0.0)
        ctx.set_source(fire_glow)
        ctx.arc(fx_c, fy_c - 30, 270, 0, math.tau)
        ctx.fill()
        # Anel de pedras no chão
        for si in range(7):
            rx_s = fx_c - 48 + si * 16
            ry_s = fy_c + 4 + (si % 2) * 5
            ctx.set_source_rgb(0.24, 0.25, 0.28)
            ctx.arc(rx_s, ry_s, 10, 0, math.tau)
            ctx.fill()
        # Toras cruzadas
        ctx.save()
        ctx.translate(fx_c, fy_c - 4)
        for ang in (-0.32, 0.32):
            ctx.save()
            ctx.rotate(ang)
            ctx.set_source_rgb(0.18, 0.10, 0.06)
            _rounded_rect(ctx, -44, -7, 88, 14, 5)
            ctx.fill()
            ctx.restore()
        ctx.restore()
        # Chamas animadas em 3 camadas + faíscas
        flick = math.sin(t * 9.5) * 6.0
        flick2 = math.cos(t * 13.0) * 4.5
        ctx.set_source_rgba(0.95, 0.30, 0.08, 0.90)
        ctx.move_to(fx_c - 32, fy_c - 6)
        ctx.curve_to(fx_c - 38, fy_c - 64, fx_c - 6 + flick, fy_c - 95, fx_c + flick * 0.6, fy_c - 122)
        ctx.curve_to(fx_c + 16 + flick2, fy_c - 86, fx_c + 38, fy_c - 58, fx_c + 32, fy_c - 6)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgba(1.0, 0.68, 0.16, 0.92)
        ctx.move_to(fx_c - 20, fy_c - 6)
        ctx.curve_to(fx_c - 22, fy_c - 48, fx_c + flick2 * 0.7, fy_c - 78, fx_c + flick * 0.4, fy_c - 92)
        ctx.curve_to(fx_c + 14, fy_c - 64, fx_c + 22, fy_c - 40, fx_c + 20, fy_c - 6)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgba(1.0, 0.94, 0.56, 0.92)
        ctx.arc(fx_c + flick * 0.2, fy_c - 26, 12, 0, math.tau)
        ctx.fill()
        for sp_i in range(4):
            sp_prog = (t * 0.8 + sp_i * 0.25) % 1.0
            sx_e = fx_c + math.sin(t * 4.0 + sp_i * 1.7) * 26.0
            sy_e = fy_c - 55.0 - sp_prog * 145.0
            ctx.set_source_rgba(1.0, 0.78, 0.28, max(0.0, 1.0 - sp_prog) * 0.85)
            ctx.arc(sx_e, sy_e, 3.0, 0, math.tau)
            ctx.fill()

    mist = cairo.LinearGradient(0, floor_y - 230, 0, floor_y + 130)
    mist.add_color_stop_rgba(0.0, 0.52, 0.72, 0.78, 0.0)
    mist.add_color_stop_rgba(1.0, 0.52, 0.72, 0.78, 0.30)
    ctx.set_source(mist)
    ctx.rectangle(-120, floor_y - 230, W + 240, 360)
    ctx.fill()


def _draw_env_recreation_park(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, dim: float = 1.0) -> None:
    """Ginásio / Parque de Trampolins indoor com iluminação néon ciano/roxa, redes de proteção e camas elásticas!"""
    bg = cairo.LinearGradient(0, 0, 0, floor_y)
    bg.add_color_stop_rgb(0.0, 0.08 * dim, 0.06 * dim, 0.16 * dim)
    bg.add_color_stop_rgb(1.0, 0.14 * dim, 0.10 * dim, 0.26 * dim)
    ctx.set_source(bg)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Treliças metálicas de teto + tubos LED néon magenta e ciano
    ctx.set_source_rgb(0.18 * dim, 0.16 * dim, 0.28 * dim)
    ctx.rectangle(-120, 220, W + 240, 22)
    ctx.fill()
    for ni, nx_b in enumerate((210, 560, 910)):
        nx = nx_b - cam_x * 0.42
        ncol = (0.95, 0.24, 0.68) if ni % 2 == 0 else (0.18, 0.84, 0.98)
        glow = cairo.RadialGradient(nx, 290, 15, nx, 420, 320)
        glow.add_color_stop_rgba(0.0, ncol[0], ncol[1], ncol[2], 0.26)
        glow.add_color_stop_rgba(1.0, ncol[0], ncol[1], ncol[2], 0.0)
        ctx.set_source(glow)
        ctx.arc(nx, 360, 320, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(*ncol)
        _rounded_rect(ctx, nx - 110, 255, 220, 12, 6)
        ctx.fill()

    # Parede acolchoada geométrica + grade/rede de segurança ao fundo
    pad_top = floor_y - 460
    ctx.set_source_rgba(0.22, 0.28, 0.48, 0.55)
    ctx.set_line_width(2.5)
    for gx in range(-60, W + 120, 58):
        px_g = gx - (cam_x * 0.52) % 58
        ctx.move_to(px_g, pad_top)
        ctx.line_to(px_g, floor_y - 120)
    ctx.stroke()

    for pi in range(5):
        px_pad = -40 + pi * 245 - cam_x * 0.55
        pcol = (0.20, 0.52, 0.86) if pi % 2 == 0 else (0.86, 0.30, 0.52)
        ctx.set_source_rgb(*(c * 0.78 for c in pcol))
        _rounded_rect(ctx, px_pad, floor_y - 250, 225, 145, 16)
        ctx.fill()

    # Piso de camas elásticas (lonas pretas esticadas + bordas acolchoadas vibrantes!)
    ctx.set_source_rgb(0.10, 0.11, 0.16)
    ctx.rectangle(-120, floor_y - 105, W + 240, H - floor_y + 225)
    ctx.fill()
    for m_i in range(3):
        mx_t = 70 + m_i * 340 - cam_x * 0.68
        # Borda de espuma neon
        ctx.set_source_rgb(0.95, 0.42, 0.16)
        _rounded_rect(ctx, mx_t - 18, floor_y - 46, 316, 68, 18)
        ctx.fill()
        # Lona elástica central
        ctx.set_source_rgb(0.06, 0.07, 0.10)
        _rounded_rect(ctx, mx_t + 8, floor_y - 34, 264, 44, 12)
        ctx.fill()


# ==============================================================================
# 4B. NOVOS CENÁRIOS DE TERROR (PORÃO, FACHADA DA CASA) + PROPS NARRATIVOS
# ==============================================================================

def _draw_sedan(
    ctx: cairo.Context,
    x: float,
    ground_y: float,
    scale: float = 1.0,
    facing: int = 1,
    dim: float = 1.0,
    headlights: bool = True,
    has_driver: bool = False,
) -> None:
    """Carro sedã em escala humana real (~396px alt x 920px comp vs adulto 489px, pneus touching y=0)."""
    ctx.save()
    ctx.translate(x, ground_y)
    ctx.scale(scale * facing, scale)
    if headlights:
        cone = cairo.LinearGradient(448, -180, 1120, -140)
        cone.add_color_stop_rgba(0.0, 1.0, 0.94, 0.72, 0.44)
        cone.add_color_stop_rgba(0.55, 1.0, 0.94, 0.72, 0.18)
        cone.add_color_stop_rgba(1.0, 1.0, 0.94, 0.72, 0.0)
        ctx.set_source(cone)
        ctx.move_to(452, -202)
        ctx.line_to(1140, -350)
        ctx.line_to(1140, 55)
        ctx.line_to(452, -160)
        ctx.close_path()
        ctx.fill()
    ctx.save()
    ctx.scale(1.0, 0.14)
    ctx.set_source_rgba(0, 0, 0, 0.46)
    ctx.arc(0, 0, 465, 0, math.tau)
    ctx.fill()
    ctx.restore()

    b_grad = cairo.LinearGradient(0, -396, 0, -76)
    b_grad.add_color_stop_rgb(0.0, 0.24 * dim, 0.27 * dim, 0.36 * dim)
    b_grad.add_color_stop_rgb(0.55, 0.19 * dim, 0.22 * dim, 0.30 * dim)
    b_grad.add_color_stop_rgb(1.0, 0.12 * dim, 0.14 * dim, 0.20 * dim)
    ctx.set_source(b_grad)
    ctx.new_path()
    ctx.move_to(-454, -84)
    ctx.line_to(-455, -236)
    ctx.line_to(-355, -392)
    ctx.line_to(105, -396)
    ctx.line_to(235, -242)
    ctx.line_to(448, -222)
    ctx.line_to(458, -92)
    ctx.line_to(436, -74)
    ctx.line_to(-438, -74)
    ctx.close_path()
    ctx.fill()

    # Janelas laterais com coluna B
    ctx.set_source_rgb(0.08, 0.12, 0.19)
    ctx.move_to(-332, -248)
    ctx.line_to(-272, -372)
    ctx.line_to(-52, -372)
    ctx.line_to(-52, -248)
    ctx.close_path()
    ctx.fill()
    ctx.move_to(-28, -248)
    ctx.line_to(-28, -372)
    ctx.line_to(96, -372)
    ctx.line_to(206, -248)
    ctx.close_path()
    ctx.fill()

    if has_driver:
        ctx.set_source_rgb(0.68 * dim, 0.56 * dim, 0.48 * dim)
        ctx.arc(46, -322, 24, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.16 * dim, 0.14 * dim, 0.16 * dim)
        ctx.arc(42, -330, 25, math.pi, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.20 * dim, 0.22 * dim, 0.28 * dim)
        _rounded_rect(ctx, 14, -296, 64, 48, 12)
        ctx.fill()

    # Vinco das portas, maçanetas e retrovisor lateral
    ctx.set_source_rgba(0, 0, 0, 0.28)
    ctx.set_line_width(3.0)
    ctx.move_to(-40, -248)
    ctx.line_to(-40, -86)
    ctx.move_to(210, -244)
    ctx.line_to(205, -86)
    ctx.stroke()
    ctx.set_source_rgb(0.42 * dim, 0.46 * dim, 0.54 * dim)
    _rounded_rect(ctx, -12, -214, 34, 10, 4)
    _rounded_rect(ctx, -205, -214, 34, 10, 4)
    _rounded_rect(ctx, 178, -252, 28, 18, 6)
    ctx.fill()

    # Arcos de roda e pneus reais (diâmetro = 152px)
    for wx in (-282.0, 290.0):
        ctx.set_source_rgb(0.03, 0.04, 0.06)
        ctx.arc(wx, -76, 86, math.pi, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.06, 0.07, 0.09)
        ctx.arc(wx, -76, 76, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.58, 0.62, 0.68)
        ctx.arc(wx, -76, 42, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.24, 0.27, 0.34)
        ctx.arc(wx, -76, 13, 0, math.tau)
        ctx.fill()

    ctx.set_source_rgb(1.0, 0.94, 0.72) if headlights else ctx.set_source_rgb(0.55, 0.55, 0.52)
    _rounded_rect(ctx, 434, -198, 24, 32, 8)
    ctx.fill()
    ctx.set_source_rgb(0.86, 0.12, 0.14)
    _rounded_rect(ctx, -458, -198, 18, 30, 6)
    ctx.fill()
    ctx.restore()


def _draw_env_car_driving_night(
    ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, cast: "StoryCast", dim: float
) -> None:
    """Cena dirigindo carro próprio à noite ou confronto janela-a-janela com carro perseguidor."""
    if d.action_beat == "car_window_confrontation":
        sky = cairo.LinearGradient(0, 0, 0, floor_y)
        sky.add_color_stop_rgb(0.0, 0.03, 0.04, 0.09)
        sky.add_color_stop_rgb(1.0, 0.09, 0.13, 0.22)
        ctx.set_source(sky)
        ctx.rectangle(-120, -80, W + 240, floor_y + 80)
        ctx.fill()
        for ti in range(5):
            tx = -40 + ti * 260 - cam_x * 0.25
            ctx.set_source_rgb(0.05, 0.08, 0.12)
            ctx.move_to(tx, floor_y)
            ctx.line_to(tx + 95, floor_y - 420)
            ctx.line_to(tx + 190, floor_y)
            ctx.close_path()
            ctx.fill()
        ctx.set_source_rgb(0.07, 0.08, 0.11)
        ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
        ctx.fill()
        ctx.set_source_rgba(0.80, 0.76, 0.42, 0.30)
        for rx_d in range(-80, W + 160, 180):
            ctx.rectangle(rx_d - cam_x * 0.6, floor_y + 165, 90, 10)
        ctx.fill()
        # Carro do perseguidor fazendo meia-volta / encostado à esquerda + carro do protagonista à direita
        _draw_sedan(ctx, 290 - cam_x * 0.50, floor_y + 150, scale=0.84, facing=1, dim=dim, headlights=True, has_driver=True)
        _draw_sedan(ctx, 845 - cam_x * 0.60, floor_y + 150, scale=0.84, facing=1, dim=dim, headlights=True, has_driver=True)
        # Ondas de fala saindo da janela do carro perseguidor
        pulse = (t * 2.2) % 1.0
        ctx.set_source_rgba(0.95, 0.45, 0.45, (1.0 - pulse) * 0.60)
        ctx.set_line_width(3.5)
        for r_off in (0.0, 22.0):
            ctx.arc(365 - cam_x * 0.50, floor_y - 110, 24 + pulse * 55 + r_off, -0.45 * math.pi, 0.45 * math.pi)
            ctx.stroke()
        if d.prop_main == "phone":
            px = 865 - cam_x * 0.60
            py = floor_y - 125
            ctx.set_source_rgb(0.28, 0.88, 1.0)
            _rounded_rect(ctx, px, py, 14, 24, 3)
            ctx.fill()
        return

    # Corte interno do carro em movimento na estrada noturna
    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    sky.add_color_stop_rgb(0.0, 0.02, 0.04, 0.09)
    sky.add_color_stop_rgb(1.0, 0.08, 0.12, 0.22)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, H + 160)
    ctx.fill()

    scroll = (t * 480.0) % 300.0
    for ti in range(-1, 6):
        tx = ti * 300.0 - scroll
        ctx.set_source_rgb(0.04, 0.07, 0.11)
        ctx.move_to(tx, 960)
        ctx.line_to(tx + 70, 520)
        ctx.line_to(tx + 140, 960)
        ctx.close_path()
        ctx.fill()
        if ti % 2 == 0:
            ctx.set_source_rgba(1.0, 0.84, 0.46, 0.36)
            ctx.arc(tx + 190, 585, 13, 0, math.tau)
            ctx.fill()

    # Teto e assoalho da cabine de carro sedã (janelas mais baixas e painel dianteiro à direita)
    ctx.set_source_rgb(0.10 * dim, 0.12 * dim, 0.18 * dim)
    ctx.rectangle(-100, 0, W + 200, 455)
    ctx.rectangle(-100, 960, W + 200, H - 960 + 100)
    ctx.fill()
    ctx.set_source_rgb(0.14 * dim, 0.17 * dim, 0.24 * dim)
    for px_c in (60, 485, 985):
        ctx.rectangle(px_c, 435, 34, 540)
    ctx.fill()

    # Faróis do carro perseguidor pela janela traseira quando seguido
    if d.action_beat == "car_followed_night":
        hl_glow = cairo.RadialGradient(210, 825, 10, 210, 825, 190)
        hl_glow.add_color_stop_rgba(0.0, 1.0, 0.94, 0.72, 0.65)
        hl_glow.add_color_stop_rgba(1.0, 1.0, 0.94, 0.72, 0.0)
        ctx.set_source(hl_glow)
        ctx.arc(210, 825, 190, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.96, 0.82)
        ctx.arc(178, 825, 12, 0, math.tau)
        ctx.arc(242, 825, 12, 0, math.tau)
        ctx.fill()

    # Bancos do carro (traseiro x=215, motorista x=615)
    for bx_s in (215, 615):
        ctx.set_source_rgb(0.18 * dim, 0.21 * dim, 0.28 * dim)
        _rounded_rect(ctx, bx_s, floor_y - 310, 62, 270, 20)
        _rounded_rect(ctx, bx_s + 22, floor_y - 135, 160, 62, 18)
        ctx.fill()
        ctx.set_source_rgb(0.11, 0.12, 0.16)
        ctx.rectangle(bx_s + 46, floor_y - 75, 18, 75)
        ctx.fill()

    # Caixas de pizza térmicas no banco traseiro se for entrega de pizza
    if cast.is_delivery:
        for pi in range(3):
            ctx.set_source_rgb(0.76 * dim, 0.58 * dim, 0.36 * dim)
            _rounded_rect(ctx, 256, floor_y - 156 - pi * 20, 105, 18, 4)
            ctx.fill()
            ctx.set_source_rgb(0.84, 0.22, 0.20)
            _rounded_rect(ctx, 290, floor_y - 156 - pi * 20, 34, 6, 2)
            ctx.fill()

    # Assoalho + painel + coluna e aro nítido de volante + retrovisor
    ctx.set_source_rgb(0.07, 0.08, 0.11)
    ctx.rectangle(-100, floor_y, W + 200, H - floor_y + 100)
    ctx.fill()
    ctx.set_source_rgb(0.14 * dim, 0.16 * dim, 0.21 * dim)
    _rounded_rect(ctx, 845, floor_y - 255, 175, 255, 18)
    ctx.fill()
    ctx.set_source_rgba(0.28, 0.85, 0.96, 0.80)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(20)
    ctx.move_to(885, floor_y - 210)
    ctx.show_text(d.clock_text)
    # Coluna de direção e volante claro na altura das mãos do motorista
    ctx.set_source_rgb(0.12, 0.13, 0.17)
    ctx.set_line_width(12)
    ctx.move_to(855, floor_y - 222)
    ctx.line_to(795, floor_y - 268)
    ctx.stroke()
    ctx.set_source_rgb(0.28, 0.31, 0.38)
    ctx.set_line_width(10)
    ctx.move_to(776, floor_y - 294)
    ctx.line_to(814, floor_y - 242)
    ctx.stroke()

    # Espelho retrovisor interno (mostra dois faróis atrás quando seguido!)
    ctx.set_source_rgb(0.11, 0.13, 0.17)
    ctx.rectangle(875, 455, 8, 30)
    _rounded_rect(ctx, 825, 482, 108, 36, 6)
    ctx.fill()
    ctx.set_source_rgb(0.18, 0.24, 0.34)
    _rounded_rect(ctx, 831, 488, 96, 24, 4)
    ctx.fill()
    if d.action_beat == "car_followed_night":
        ctx.set_source_rgba(1.0, 0.95, 0.72, 0.94)
        ctx.arc(864, 500, 4.5, 0, math.tau)
        ctx.arc(894, 500, 4.5, 0, math.tau)
        ctx.fill()

    _draw_char(
        ctx,
        cast.protagonist,
        x=695,
        foot_y=floor_y + 24,
        scale=1.02,
        facing=1,
        pose="hold_phone" if d.prop_main == "phone" else "sit_bench",
        emotion="uneasy" if d.action_beat == "car_night_drive" else "terrified",
        t=t,
        look_offset=-3.0 if d.action_beat == "car_followed_night" else 0.0,
        prop=d.prop_main,
    )


def _draw_env_roadside_car_night(
    ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float
) -> None:
    """Carro parado no acostamento com faróis acesos iluminando a estrada e floresta à noite."""
    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    sky.add_color_stop_rgb(0.0, 0.02, 0.04, 0.09)
    sky.add_color_stop_rgb(1.0, 0.07, 0.12, 0.20)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Lua cheia entre as copas
    mx_l = 820 - cam_x * 0.18
    halo = cairo.RadialGradient(mx_l, 290, 16, mx_l, 290, 210)
    halo.add_color_stop_rgba(0.0, 0.76, 0.88, 1.0, 0.25)
    halo.add_color_stop_rgba(1.0, 0.76, 0.88, 1.0, 0.0)
    ctx.set_source(halo)
    ctx.arc(mx_l, 290, 210, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgba(0.90, 0.94, 0.98, 0.85)
    ctx.arc(mx_l, 290, 48, 0, math.tau)
    ctx.fill()

    # Floresta na borda da rodovia
    for layer_idx, (par, col_v) in enumerate(((0.24, 0.11), (0.48, 0.07))):
        ctx.set_source_rgb(col_v * 0.72, col_v, col_v * 1.15)
        for ti in range(6):
            tx = -90 + ti * 235 + layer_idx * 65 - cam_x * par
            ctx.move_to(tx - 85, floor_y - 40)
            ctx.line_to(tx, floor_y - 510 - (ti % 2) * 80)
            ctx.line_to(tx + 85, floor_y - 40)
            ctx.close_path()
            ctx.fill()

    # Guard-rail rústico na beira do acostamento
    ctx.set_source_rgb(0.16 * dim, 0.17 * dim, 0.20 * dim)
    for gx in range(-120, W + 220, 145):
        px_g = gx - (cam_x * 0.52) % 145
        ctx.rectangle(px_g, floor_y - 96, 12, 66)
    ctx.rectangle(-120, floor_y - 82, W + 240, 10)
    ctx.fill()

    # Acostamento de cascalho + asfalto escuro com faixa amarela tracejada
    ctx.set_source_rgb(0.10 * dim, 0.10 * dim, 0.11 * dim)
    ctx.rectangle(-120, floor_y - 34, W + 240, 62)
    ctx.fill()
    ctx.set_source_rgb(0.06, 0.07, 0.10)
    ctx.rectangle(-120, floor_y + 24, W + 240, H - floor_y + 120)
    ctx.fill()
    ctx.set_source_rgba(0.86, 0.74, 0.30, 0.45)
    for rx_d in range(-80, W + 220, 175):
        ctx.rectangle(rx_d - (cam_x * 0.68) % 175, floor_y + 175, 92, 10)
    ctx.fill()

    # Carro sedã parado no acostamento à esquerda com faróis acesos iluminando a frente
    car_x = 250.0 - cam_x * 0.72
    car_ground_y = floor_y + 18.0
    _facade_fn("_draw_sedan", _draw_sedan)(ctx, car_x, car_ground_y, scale=0.88, facing=1, dim=dim, headlights=True, has_driver=False)

    # Pisca-alerta âmbar pulsante (dianteiro e traseiro)
    blink = 0.20 + 0.80 * max(0.0, math.sin(t * 6.5))
    for hx in (car_x + 382.0, car_x - 398.0):
        hy = car_ground_y - 154.0
        hglow = cairo.RadialGradient(hx, hy, 4, hx, hy, 42)
        hglow.add_color_stop_rgba(0.0, 1.0, 0.68, 0.14, 0.55 * blink)
        hglow.add_color_stop_rgba(1.0, 1.0, 0.62, 0.10, 0.0)
        ctx.set_source(hglow)
        ctx.arc(hx, hy, 42, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgba(1.0, 0.65, 0.14, 0.90 * blink)
        ctx.arc(hx, hy, 11, 0, math.tau)
        ctx.fill()

    # Neblina baixa iluminada pelos faróis
    mist = cairo.LinearGradient(0, floor_y - 160, 0, floor_y + 110)
    mist.add_color_stop_rgba(0.0, 0.56, 0.68, 0.78, 0.0)
    mist.add_color_stop_rgba(1.0, 0.56, 0.68, 0.78, 0.24)
    ctx.set_source(mist)
    ctx.rectangle(-120, floor_y - 160, W + 240, 270)
    ctx.fill()


def _draw_env_gas_station_night(
    ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, cast: "StoryCast", dim: float
) -> None:
    """Posto de gasolina 24h com marquise iluminada, bombas, loja com geladeiras e carro em escala real."""
    is_dawn = "dawn" in d.extras
    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    if is_dawn:
        sky.add_color_stop_rgb(0.0, 0.18, 0.25, 0.36)
        sky.add_color_stop_rgb(1.0, 0.42, 0.48, 0.56)
    else:
        sky.add_color_stop_rgb(0.0, 0.03, 0.05, 0.10)
        sky.add_color_stop_rgb(1.0, 0.09, 0.13, 0.22)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Loja de conveniência iluminada à direita (x=540..1040) com geladeiras no fundo!
    sx = 540 - cam_x * 0.55
    ctx.set_source_rgb(0.18 * dim, 0.22 * dim, 0.29 * dim)
    _rounded_rect(ctx, sx, floor_y - 540, 500, 540, 10)
    ctx.fill()
    # Vitrine de vidro acesa
    ctx.set_source_rgb(0.84, 0.90, 0.96) if not is_dawn else ctx.set_source_rgb(0.72, 0.80, 0.88)
    _rounded_rect(ctx, sx + 28, floor_y - 440, 444, 320, 8)
    ctx.fill()
    # Geladeiras de bebidas visíveis lá dentro
    for fi in range(3):
        fx_g = sx + 55 + fi * 95
        ctx.set_source_rgb(0.24, 0.36, 0.48)
        _rounded_rect(ctx, fx_g, floor_y - 415, 78, 250, 6)
        ctx.fill()
        ctx.set_source_rgba(0.68, 0.90, 1.0, 0.72)
        _rounded_rect(ctx, fx_g + 8, floor_y - 402, 62, 185, 4)
        ctx.fill()
    # Balcão do caixa à direita
    ctx.set_source_rgb(0.24, 0.20, 0.18)
    _rounded_rect(ctx, sx + 355, floor_y - 250, 105, 128, 6)
    ctx.fill()
    # Letreiro da loja
    ctx.set_source_rgb(0.12, 0.52, 0.38)
    _rounded_rect(ctx, sx + 120, floor_y - 520, 260, 56, 8)
    ctx.fill()
    ctx.set_source_rgb(0.98, 0.98, 0.94)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(26)
    ctx.move_to(sx + 162, floor_y - 483)
    ctx.show_text("POSTO 24H")

    # Marquise e bombas de combustível à esquerda (x=60..480)
    cx_p = 50 - cam_x * 0.58
    ctx.set_source_rgb(0.16, 0.24, 0.36)
    _rounded_rect(ctx, cx_p, floor_y - 720, 460, 74, 10)
    ctx.fill()
    ctx.set_source_rgb(0.92, 0.28, 0.24)
    ctx.rectangle(cx_p, floor_y - 662, 460, 14)
    ctx.fill()
    ctx.set_source_rgb(0.26, 0.30, 0.38)
    ctx.rectangle(cx_p + 210, floor_y - 648, 32, 648)
    ctx.fill()
    # Bomba de gasolina
    ctx.set_source_rgb(0.76, 0.20, 0.22)
    _rounded_rect(ctx, cx_p + 130, floor_y - 235, 92, 235, 10)
    ctx.fill()
    ctx.set_source_rgb(0.88, 0.94, 0.98)
    _rounded_rect(ctx, cx_p + 144, floor_y - 210, 64, 52, 5)
    ctx.fill()

    # Piso de concreto + pista asfáltica
    ctx.set_source_rgb(0.18, 0.20, 0.25)
    ctx.rectangle(-120, floor_y, W + 240, 86)
    ctx.fill()
    ctx.set_source_rgb(0.08, 0.10, 0.14)
    ctx.rectangle(-120, floor_y + 86, W + 240, H - floor_y)
    ctx.fill()

    _draw_sedan(
        ctx,
        290 - cam_x * 0.65,
        floor_y + 185,
        scale=0.86,
        facing=1,
        dim=dim,
        headlights=not is_dawn,
    )


def _draw_env_basement_cellar(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> None:
    """Porão de tijolos: escada de madeira com porta no topo (esq.), arco do quarto selado (centro) e fornalha (dir.)."""
    k = 0.6
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.06 * dim, 0.05 * dim, 0.05 * dim)
    wall.add_color_stop_rgb(1.0, 0.14 * dim, 0.10 * dim, 0.09 * dim)
    ctx.set_source(wall)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Alvenaria de tijolos aparentes com paralaxe
    bh, bw = 38.0, 92.0
    for row, by in enumerate(range(180, int(floor_y), int(bh))):
        off = (row % 2) * bw * 0.5 - (cam_x * 0.55) % bw
        for bxp in np.arange(off - bw, W + bw, bw):
            shade = 0.82 + 0.18 * (((row * 7 + int(bxp)) // 13) % 3) / 2.0
            ctx.set_source_rgb(0.30 * dim * shade, 0.16 * dim * shade, 0.12 * dim * shade)
            _rounded_rect(ctx, float(bxp) + 3, by + 3, bw - 6, bh - 6, 3)
            ctx.fill()

    # Canos e vigas no teto
    ctx.set_source_rgb(0.16 * dim, 0.12 * dim, 0.10 * dim)
    ctx.rectangle(-120, 120, W + 240, 46)
    ctx.fill()
    ctx.set_source_rgb(0.30 * dim, 0.30 * dim, 0.32 * dim)
    ctx.rectangle(-120, 190, W + 240, 14)
    ctx.fill()

    # Arco do quarto de tijolos nos fundos (antes "selado") — vão escuro ao centro
    ax = 520 - cam_x * k
    aw, ah = 300.0, 480.0
    ctx.set_source_rgb(0.20 * dim, 0.11 * dim, 0.08 * dim)
    ctx.move_to(ax - 26, floor_y)
    ctx.line_to(ax - 26, floor_y - ah + aw * 0.5)
    ctx.arc(ax + aw * 0.5, floor_y - ah + aw * 0.5, aw * 0.5 + 26, math.pi, math.tau)
    ctx.line_to(ax + aw + 26, floor_y)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.02, 0.02, 0.03)
    ctx.move_to(ax, floor_y)
    ctx.line_to(ax, floor_y - ah + aw * 0.5)
    ctx.arc(ax + aw * 0.5, floor_y - ah + aw * 0.5, aw * 0.5, math.pi, math.tau)
    ctx.line_to(ax + aw, floor_y)
    ctx.close_path()
    ctx.fill()
    # Tijolos soltos/arrancados no chão em frente ao arco
    ctx.set_source_rgb(0.32 * dim, 0.17 * dim, 0.12 * dim)
    for bi, (ox, oy) in enumerate(((-40, 18), (310, 26), (-10, 40), (285, 8))):
        ctx.save()
        ctx.translate(ax + ox, floor_y + oy)
        ctx.rotate(0.3 * (bi - 1.5))
        _rounded_rect(ctx, -26, -10, 52, 20, 3)
        ctx.fill()
        ctx.restore()

    # Fornalha / caldeira antiga de ferro com brilho alaranjado na grade
    fx = 860 - cam_x * k
    ctx.set_source_rgb(0.12 * dim, 0.12 * dim, 0.14 * dim)
    _rounded_rect(ctx, fx, floor_y - 430, 190, 430, 18)
    ctx.fill()
    ctx.rectangle(fx + 78, 160, 34, floor_y - 430 - 160)
    ctx.fill()
    flick = 0.75 + 0.25 * math.sin(t * 11.0) * math.sin(t * 3.7)
    glow = cairo.RadialGradient(fx + 95, floor_y - 150, 10, fx + 95, floor_y - 150, 260)
    glow.add_color_stop_rgba(0.0, 1.0, 0.45, 0.12, 0.42 * flick)
    glow.add_color_stop_rgba(1.0, 1.0, 0.45, 0.12, 0.0)
    ctx.set_source(glow)
    ctx.arc(fx + 95, floor_y - 150, 260, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.98 * flick, 0.46 * flick, 0.14)
    for gi in range(4):
        _rounded_rect(ctx, fx + 40 + gi * 30, floor_y - 190, 18, 70, 4)
    ctx.fill()

    # Piso de cimento
    ctx.set_source_rgb(0.10 * dim, 0.09 * dim, 0.09 * dim)
    ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
    ctx.fill()

    # Escada de madeira descendo da porta (topo à esquerda) até o piso
    sx = 40 - cam_x * k
    top_y = floor_y - 600
    # Porta no topo da escada (aberta e iluminada só no plano da armadilha)
    ctx.set_source_rgb(0.16 * dim, 0.11 * dim, 0.08 * dim)
    _rounded_rect(ctx, sx - 52, top_y - 312, 174, 314, 6)
    ctx.fill()
    if d.action_beat == "trap_locked":
        lg = cairo.LinearGradient(sx, top_y - 300, sx, top_y)
        lg.add_color_stop_rgb(0.0, 0.85, 0.70, 0.45)
        lg.add_color_stop_rgb(1.0, 0.55, 0.42, 0.26)
        ctx.set_source(lg)
    else:
        ctx.set_source_rgb(0.26 * dim, 0.17 * dim, 0.12 * dim)
    _rounded_rect(ctx, sx - 40, top_y - 300, 150, 300, 4)
    ctx.fill()
    # Patamar
    ctx.set_source_rgb(0.24 * dim, 0.16 * dim, 0.11 * dim)
    ctx.rectangle(sx - 70, top_y, 200, 22)
    ctx.fill()
    # Longarina diagonal + degraus
    ctx.set_line_width(22)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(sx + 100, top_y + 14)
    ctx.line_to(sx + 410, floor_y)
    ctx.stroke()
    for i in range(8):
        s = (i + 1) / 8.0
        stx = sx + 100 + 300 * s
        sty = top_y + 600 * s
        ctx.set_source_rgb(0.30 * dim, 0.20 * dim, 0.14 * dim)
        _rounded_rect(ctx, stx - 46, sty - 10, 70, 14, 3)
        ctx.fill()
    # Corrimão
    ctx.set_source_rgb(0.20 * dim, 0.14 * dim, 0.10 * dim)
    ctx.set_line_width(8)
    ctx.move_to(sx + 110, top_y - 170)
    ctx.line_to(sx + 420, floor_y - 170)
    ctx.stroke()

    # Lâmpada nua pendurada balançando (apagada, só um brilho fraco)
    lx = 420 - cam_x * 0.5 + math.sin(t * 1.3) * 10
    ctx.set_source_rgb(0.08, 0.08, 0.08)
    ctx.set_line_width(2.5)
    ctx.move_to(420 - cam_x * 0.5, 166)
    ctx.line_to(lx, 330)
    ctx.stroke()
    ctx.set_source_rgba(0.95, 0.88, 0.62, 0.55)
    ctx.arc(lx, 342, 13, 0, math.tau)
    ctx.fill()

    # Escuridão geral do porão
    ctx.set_source_rgba(0.0, 0.0, 0.02, 0.22)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()


def _draw_env_house_exterior(
    ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, cast: "StoryCast", dim: float
) -> None:
    """Fachada da casa (noite/manhã, luzes acesas/apagadas, porta abrindo e carro em escala real)."""
    is_dawn = "dawn" in d.extras
    house_dark = "house_dark" in d.extras
    if d.action_beat == "ring_bell_door_opens_reveal":
        house_dark = prog < 0.14
    elif d.action_beat == "approach_ring_bell":
        house_dark = prog < 0.72
    elif d.action_beat == "handover_and_flee_house":
        house_dark = prog >= 0.42

    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    if is_dawn:
        sky.add_color_stop_rgb(0.0, 0.18, 0.24, 0.34)
        sky.add_color_stop_rgb(1.0, 0.38, 0.44, 0.52)
    else:
        sky.add_color_stop_rgb(0.0, 0.03, 0.05, 0.10)
        sky.add_color_stop_rgb(1.0, 0.10, 0.14, 0.24)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()
    if not is_dawn:
        ctx.set_source_rgba(0.88, 0.93, 1.0, 0.85)
        ctx.arc(880 - cam_x * 0.12, 260, 46, 0, math.tau)
        ctx.fill()
    ctx.set_source_rgb(0.07, 0.11, 0.12) if is_dawn else ctx.set_source_rgb(0.05, 0.08, 0.10)
    for ti in range(6):
        tx = -60 + ti * 230 - cam_x * 0.25
        ctx.arc(tx, floor_y - 640 + (ti % 2) * 60, 150, 0, math.tau)
    ctx.fill()

    hx = 40 - cam_x * 0.6
    hw = 640.0
    wall_top = floor_y - 720
    ctx.set_source_rgb(0.10 * dim, 0.09 * dim, 0.12 * dim)
    ctx.move_to(hx - 50, wall_top + 10)
    ctx.line_to(hx + hw * 0.5, wall_top - 250)
    ctx.line_to(hx + hw + 50, wall_top + 10)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.22 * dim, 0.24 * dim, 0.32 * dim)
    ctx.rectangle(hx, wall_top, hw, 720)
    ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.18)
    ctx.set_line_width(2)
    for ly in range(int(wall_top + 34), int(floor_y), 34):
        ctx.move_to(hx, ly)
        ctx.line_to(hx + hw, ly)
    ctx.stroke()

    # Porta da frente + luz da varanda + abertura dinâmica revelando quem está dentro
    dxp = hx + 110
    lights_on_house = (not is_dawn) and (not house_dark)
    if lights_on_house:
        porch = cairo.RadialGradient(dxp + 100, floor_y - 520, 10, dxp + 100, floor_y - 420, 340)
        porch.add_color_stop_rgba(0.0, 1.0, 0.80, 0.45, 0.40)
        porch.add_color_stop_rgba(1.0, 1.0, 0.80, 0.45, 0.0)
        ctx.set_source(porch)
        ctx.arc(dxp + 100, floor_y - 420, 340, 0, math.tau)
        ctx.fill()
    ctx.set_source_rgb(0.14 * dim, 0.10 * dim, 0.08 * dim)
    _rounded_rect(ctx, dxp - 10, floor_y - 482, 220, 482, 6)
    ctx.fill()

    door_open_ratio = 0.0
    if d.action_beat == "ring_bell_door_opens_reveal":
        if prog >= 0.46:
            door_open_ratio = min(0.68, (prog - 0.46) / 0.18 * 0.68)
    elif d.action_beat == "handover_and_flee_house":
        if prog < 0.44:
            door_open_ratio = 0.68
        else:
            door_open_ratio = max(0.0, 0.68 * (1.0 - (prog - 0.44) / 0.16))
    elif d.door_state == "open_dark":
        door_open_ratio = 0.64
    elif d.door_state == "creaking":
        door_open_ratio = 0.30

    if door_open_ratio > 0.04:
        ctx.set_source_rgb(0.24, 0.20, 0.14) if lights_on_house else ctx.set_source_rgb(0.03, 0.04, 0.06)
        _rounded_rect(ctx, dxp, floor_y - 470, 200, 470, 4)
        ctx.fill()
        if d.action_beat in ("ring_bell_door_opens_reveal", "handover_and_flee_house") and door_open_ratio > 0.25:
            _draw_char(
                ctx,
                cast.antagonist,
                dxp + 104,
                floor_y + 4,
                0.96,
                1,
                "stand_watch",
                _entity_emotion(cast.antagonist),
                t * 0.5,
            )

    leaf_w = max(14.0, 200.0 * (1.0 - door_open_ratio))
    ctx.set_source_rgb(0.34 * dim, 0.20 * dim, 0.14 * dim)
    _rounded_rect(ctx, dxp, floor_y - 470, leaf_w, 470, 4)
    ctx.fill()
    if leaf_w > 45:
        ctx.set_source_rgb(0.86, 0.76, 0.46)
        ctx.arc(dxp + leaf_w - 28, floor_y - 230, 9, 0, math.tau)
        ctx.fill()
    ctx.set_source_rgb(1.0, 0.88, 0.55) if lights_on_house else ctx.set_source_rgb(0.36, 0.38, 0.42)
    ctx.arc(dxp - 34, floor_y - 410, 12, 0, math.tau)
    ctx.fill()

    # Janela da sala (acesa só se house_dark=False)
    wx, wy, ww, wh = hx + 390, floor_y - 600, 220.0, 270.0
    if is_dawn:
        w_rgb = (0.36, 0.46, 0.58)
    elif house_dark:
        w_rgb = (0.05, 0.07, 0.12)
    else:
        w_rgb = (0.95, 0.80, 0.50)
    ctx.set_source_rgb(*w_rgb)
    _rounded_rect(ctx, wx, wy, ww, wh, 6)
    ctx.fill()
    if d.action_beat == "arrival_at_door":
        ctx.save()
        _rounded_rect(ctx, wx, wy, ww, wh, 6)
        ctx.clip()
        _draw_char(ctx, cast.protagonist, wx + ww * 0.45, wy + wh + 160, 0.70, 1, "peek_window", "terrified", t * 0.5)
        ctx.restore()
    ctx.set_source_rgba(0.20, 0.16, 0.12, 0.55)
    for si in range(6):
        ctx.rectangle(wx, wy + 8 + si * 18, ww, 9)
    ctx.fill()
    ctx.set_source_rgb(0.16 * dim, 0.14 * dim, 0.16 * dim)
    ctx.set_line_width(10)
    _rounded_rect(ctx, wx, wy, ww, wh, 6)
    ctx.stroke()
    ctx.rectangle(wx + ww * 0.5 - 4, wy, 8, wh)
    ctx.fill()

    # Gramado + folhas secas no quintal abandonado + calçada + rua
    ctx.set_source_rgb(0.07, 0.12, 0.09)
    ctx.rectangle(-120, floor_y, W + 240, 70)
    ctx.fill()
    if "abandoned_yard" in d.extras:
        for li in range(18):
            lx_f = hx + 18 + (li * 47) % 620
            ly_f = floor_y + 14 + (li * 29) % 52
            ctx.set_source_rgb(0.38, 0.24, 0.12) if li % 2 == 0 else ctx.set_source_rgb(0.46, 0.30, 0.14)
            _rounded_rect(ctx, lx_f, ly_f, 18, 8, 3)
            ctx.fill()
    ctx.set_source_rgb(0.24, 0.24, 0.28)
    ctx.rectangle(-120, floor_y + 70, W + 240, 60)
    ctx.fill()
    ctx.set_source_rgb(0.34, 0.34, 0.38)
    ctx.rectangle(-120, floor_y + 128, W + 240, 10)
    ctx.fill()
    ctx.set_source_rgb(0.06, 0.07, 0.10)
    ctx.rectangle(-120, floor_y + 138, W + 240, H - floor_y)
    ctx.fill()
    ctx.set_source_rgb(0.26, 0.26, 0.30)
    _rounded_rect(ctx, dxp + 40, floor_y, 120, 72, 4)
    ctx.fill()

    # Poste
    lpx = 990 - cam_x * 0.62
    ctx.set_source_rgb(0.22, 0.26, 0.34)
    ctx.rectangle(lpx - 6, floor_y - 700, 12, 830)
    _rounded_rect(ctx, lpx - 90, floor_y - 712, 98, 16, 6)
    ctx.fill()
    if not is_dawn:
        cone = cairo.LinearGradient(lpx - 50, floor_y - 700, lpx - 50, floor_y + 140)
        cone.add_color_stop_rgba(0.0, 1.0, 0.82, 0.48, 0.28)
        cone.add_color_stop_rgba(1.0, 1.0, 0.82, 0.48, 0.0)
        ctx.set_source(cone)
        ctx.move_to(lpx - 50, floor_y - 700)
        ctx.line_to(lpx - 260, floor_y + 140)
        ctx.line_to(lpx + 160, floor_y + 140)
        ctx.close_path()
        ctx.fill()

    # Par de botas sujas de lama e carrapichos na soleira da porta da frente!
    if d.prop_main == "boots" or d.action_beat == "muddy_boots_doorstep":
        bx_b, by_b = dxp + 86, floor_y + 18
        for idx_b, ox_b in enumerate((0.0, 38.0)):
            ctx.set_source_rgb(0.18, 0.14, 0.11)
            _rounded_rect(ctx, bx_b + ox_b, by_b - 48, 22, 34, 5)
            _rounded_rect(ctx, bx_b + ox_b, by_b - 18, 34, 16, 6)
            ctx.fill()
            # Lama espessa na sola e lateral
            ctx.set_source_rgb(0.36, 0.22, 0.12)
            _rounded_rect(ctx, bx_b + ox_b - 2, by_b - 10, 38, 10, 4)
            ctx.fill()
            # Carrapatos/espinhos cinzentos presos nos cadarços
            ctx.set_source_rgb(0.60, 0.62, 0.58)
            ctx.arc(bx_b + ox_b + 14, by_b - 22 + idx_b * 3, 3.8, 0, math.tau)
            ctx.arc(bx_b + ox_b + 22, by_b - 18, 3.2, 0, math.tau)
            ctx.fill()


def _should_draw_house_car(d: SceneDirective, cast: "StoryCast") -> bool:
    return cast.has_car or d.action_beat in (
        "arrival_at_door",
        "approach_abandoned_house",
        "approach_ring_bell",
        "ring_bell_door_opens_reveal",
        "handover_and_flee_house",
    )


def _draw_newsstand(ctx: cairo.Context, x: float, floor_y: float, dim: float = 1.0) -> None:
    """Banca de jornal verde com toldo, revistas penduradas e pilha de jornais no balcão."""
    ctx.set_source_rgb(0.12 * dim, 0.34 * dim, 0.26 * dim)
    _rounded_rect(ctx, x, floor_y - 440, 340, 440, 10)
    ctx.fill()
    for si in range(7):
        ctx.set_source_rgb(*((0.80, 0.80, 0.76) if si % 2 == 0 else (0.14, 0.40, 0.30)))
        ctx.move_to(x - 20 + si * 54, floor_y - 440)
        ctx.line_to(x + 34 + si * 54, floor_y - 440)
        ctx.line_to(x + 38 + si * 54, floor_y - 390)
        ctx.line_to(x - 16 + si * 54, floor_y - 390)
        ctx.close_path()
        ctx.fill()
    ctx.set_source_rgb(0.06, 0.08, 0.08)
    _rounded_rect(ctx, x + 20, floor_y - 370, 300, 200, 6)
    ctx.fill()
    for ri in range(2):
        for ci in range(5):
            col = ((0.85, 0.30, 0.30), (0.30, 0.55, 0.85), (0.92, 0.80, 0.30), (0.75, 0.75, 0.78), (0.40, 0.75, 0.50))[(ri + ci) % 5]
            ctx.set_source_rgb(col[0] * dim, col[1] * dim, col[2] * dim)
            _rounded_rect(ctx, x + 34 + ci * 56, floor_y - 356 + ri * 92, 44, 78, 4)
            ctx.fill()
    ctx.set_source_rgb(0.20 * dim, 0.24 * dim, 0.22 * dim)
    _rounded_rect(ctx, x - 10, floor_y - 160, 360, 26, 6)
    ctx.fill()
    ctx.set_source_rgb(0.90 * dim, 0.88 * dim, 0.82 * dim)
    for pi in range(3):
        _rounded_rect(ctx, x + 40 + pi * 95, floor_y - 182 - pi * 3, 80, 22, 3)
    ctx.fill()
    ctx.set_source_rgb(0.96, 0.96, 0.92)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(30)
    ctx.move_to(x + 120, floor_y - 402)
    ctx.show_text("BANCA")


def _draw_upright_piano(ctx: cairo.Context, x: float, floor_y: float, dim: float = 1.0) -> None:
    ctx.set_source_rgb(0.16 * dim, 0.09 * dim, 0.07 * dim)
    _rounded_rect(ctx, x, floor_y - 330, 210, 330, 10)
    ctx.fill()
    ctx.set_source_rgb(0.95, 0.95, 0.92)
    ctx.rectangle(x - 8, floor_y - 186, 226, 24)
    ctx.fill()
    ctx.set_source_rgb(0.05, 0.05, 0.06)
    for ki in range(13):
        if ki % 7 not in (2, 6):
            ctx.rectangle(x + 4 + ki * 16, floor_y - 186, 8, 14)
    ctx.fill()
    ctx.set_source_rgb(0.22 * dim, 0.13 * dim, 0.10 * dim)
    ctx.rectangle(x - 8, floor_y - 162, 226, 18)
    ctx.fill()
    ctx.set_source_rgb(0.92, 0.90, 0.84)
    _rounded_rect(ctx, x + 70, floor_y - 270, 70, 54, 3)
    ctx.fill()


def _draw_moving_boxes(ctx: cairo.Context, x: float, floor_y: float, dim: float = 1.0) -> None:
    for ox, oy, w, h in ((0, 0, 150, 120), (160, 0, 130, 160), (40, -120, 110, 90)):
        ctx.set_source_rgb(0.62 * dim, 0.46 * dim, 0.30 * dim)
        _rounded_rect(ctx, x + ox, floor_y + 40 + oy - h, w, h, 4)
        ctx.fill()
        ctx.set_source_rgba(0.85, 0.80, 0.62, 0.65)
        ctx.rectangle(x + ox + w * 0.5 - 8, floor_y + 40 + oy - h, 16, h)
        ctx.fill()
    ctx.set_source_rgb(0.46 * dim, 0.14 * dim, 0.16 * dim)
    _rounded_rect(ctx, x + 310, floor_y - 110, 110, 150, 14)
    ctx.fill()
    ctx.set_source_rgb(0.16, 0.16, 0.18)
    ctx.set_line_width(6)
    ctx.arc(x + 365, floor_y - 112, 22, math.pi, math.tau)
    ctx.stroke()


def _draw_house_cat(ctx: cairo.Context, x: float, floor_y: float, t: float, dim: float = 1.0) -> None:
    """Desenha um gato doméstico sentado (~75px de altura) com cauda balançando."""
    ctx.save()
    ctx.translate(x, floor_y)
    # Sombra suave
    ctx.save()
    ctx.scale(1.0, 0.25)
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.arc(0, 0, 34, 0, math.tau)
    ctx.fill()
    ctx.restore()

    fur = (0.76 * dim, 0.44 * dim, 0.20 * dim)
    stripe = (0.56 * dim, 0.28 * dim, 0.12 * dim)
    # Cauda curvada balançando
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(8.0)
    ctx.set_source_rgb(*fur)
    sway = math.sin(t * 2.5) * 10.0
    ctx.move_to(14, -12)
    ctx.curve_to(38, -22 + sway, 46, -54 + sway, 32, -68 + sway)
    ctx.stroke()
    # Corpo sentado
    ctx.set_source_rgb(*fur)
    _rounded_rect(ctx, -18, -50, 36, 50, 16)
    ctx.fill()
    # Listras sutis no dorso
    ctx.set_source_rgb(*stripe)
    _rounded_rect(ctx, -15, -36, 16, 5, 2)
    _rounded_rect(ctx, -15, -24, 14, 5, 2)
    ctx.fill()
    # Cabeça + orelhas triangulares
    ctx.set_source_rgb(*fur)
    ctx.arc(0, -60, 16, 0, math.tau)
    ctx.fill()
    for sx in (-1, 1):
        ctx.move_to(sx * 4, -71)
        ctx.line_to(sx * 14, -84)
        ctx.line_to(sx * 15, -66)
        ctx.close_path()
        ctx.fill()
    # Olhos âmbar brilhantes + focinho + bigodes
    ctx.set_source_rgb(0.98, 0.80, 0.24)
    ctx.arc(-6, -62, 2.8, 0, math.tau)
    ctx.arc(6, -62, 2.8, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.95, 0.65, 0.68)
    ctx.arc(0, -56, 2.0, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgba(0.92, 0.92, 0.96, 0.72)
    ctx.set_line_width(1.2)
    for sx in (-1, 1):
        ctx.move_to(sx * 6, -56)
        ctx.line_to(sx * 22, -58)
        ctx.move_to(sx * 6, -54)
        ctx.line_to(sx * 22, -51)
    ctx.stroke()
    ctx.restore()


def _draw_window_view_car(ctx: cairo.Context, wx: float, wy: float, ww: float, wh: float, t: float) -> None:
    """Vista pela janela: o carro parado lá fora com os faróis acesos + persiana entreaberta."""
    ctx.save()
    _rounded_rect(ctx, wx, wy, ww, wh, 8)
    ctx.clip()
    ctx.set_source_rgba(0.12, 0.13, 0.18, 0.95)
    ctx.rectangle(wx, wy + wh * 0.70, ww, wh * 0.30)
    ctx.fill()
    _draw_sedan(ctx, wx + ww * 0.52, wy + wh - 24, scale=0.22, facing=-1, dim=0.9, headlights=True)
    ctx.restore()
    ctx.set_source_rgba(0.80, 0.78, 0.70, 0.85)
    for si in range(9):
        ctx.rectangle(wx, wy + 6 + si * 20, ww, 9)
    ctx.fill()


def _draw_baby_crib(
    ctx: cairo.Context, x: float, floor_y: float, t: float, dim: float = 1.0, crying: bool = True, has_baby: bool = True
) -> None:
    """Berço do bebê no quarto com grades, mantinha e ondas de choro."""
    ctx.set_source_rgb(0.46 * dim, 0.34 * dim, 0.26 * dim)
    _rounded_rect(ctx, x, floor_y - 165, 185, 14, 5)
    _rounded_rect(ctx, x, floor_y - 76, 185, 22, 6)
    ctx.rectangle(x + 8, floor_y - 165, 14, 165)
    ctx.rectangle(x + 163, floor_y - 165, 14, 165)
    ctx.fill()
    for gi in range(6):
        ctx.rectangle(x + 32 + gi * 22, floor_y - 154, 7, 80)
    ctx.fill()
    if has_baby:
        ctx.set_source_rgb(0.76 * dim, 0.85 * dim, 0.94 * dim)
        _rounded_rect(ctx, x + 34, floor_y - 108, 114, 34, 14)
        ctx.fill()
        ctx.set_source_rgb(0.92 * dim, 0.78 * dim, 0.68 * dim)
        ctx.arc(x + 54, floor_y - 104, 16, 0, math.tau)
        ctx.fill()
        if crying:
            pulse = (t * 2.4) % 1.0
            ctx.set_source_rgba(0.95, 0.68, 0.72, (1.0 - pulse) * 0.65)
            ctx.set_line_width(3.0)
            for ro in (0.0, 20.0):
                ctx.arc(x + 54, floor_y - 140, 18 + pulse * 48 + ro, 1.1 * math.pi, 1.9 * math.pi)
                ctx.stroke()


def _draw_under_bed_monster(
    ctx: cairo.Context, bx: float, floor_y: float, t: float, prog: float, mode: str = "eyes"
) -> None:
    """Olhos brilhantes, garras sombrias e sussurros saindo DEBAIXO da cama."""
    # Olhos pálidos/avermelhados espiando no vão escuro sob a cama (y = floor_y - 22)
    ex = bx + 115.0
    ey = floor_y - 22.0
    alpha_e = 0.75 + 0.25 * math.sin(t * 4.0)
    ctx.set_source_rgba(0.96, 0.26, 0.30, alpha_e) if mode in ("claw", "climax") else ctx.set_source_rgba(0.90, 0.95, 1.0, alpha_e)
    ctx.arc(ex, ey, 5.2, 0, math.tau)
    ctx.arc(ex + 24, ey, 5.2, 0, math.tau)
    ctx.fill()

    if mode in ("claw", "climax"):
        reach = min(1.0, prog * 1.4) if mode == "claw" else 1.0
        cx_arm = bx + 45 - 85 * reach
        ctx.set_source_rgb(0.04, 0.05, 0.08)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_width(22)
        ctx.move_to(bx + 100, floor_y - 18)
        ctx.line_to(cx_arm, floor_y - 28 - (65 * reach if mode == "claw" else 22))
        ctx.stroke()
        # Três garras afiadas pálidas
        ctx.set_source_rgba(0.86, 0.88, 0.94, 0.92)
        ctx.set_line_width(3.2)
        top_y = floor_y - 28 - (65 * reach if mode == "claw" else 22)
        for dy_c in (-8, 0, 8):
            ctx.move_to(cx_arm - 2, top_y + dy_c)
            ctx.line_to(cx_arm - 26, top_y + dy_c - (12 if mode == "claw" else 4))
        ctx.stroke()

    if mode == "whisper":
        for wi in range(3):
            ph = (t * 1.6 + wi * 0.33) % 1.0
            ctx.set_source_rgba(0.75, 0.88, 1.0, (1.0 - ph) * 0.55)
            ctx.set_line_width(3.0)
            ctx.arc(bx + 125, floor_y - 34, 24 + ph * 85, 1.12 * math.pi, 1.88 * math.pi)
            ctx.stroke()


def _draw_bed_blanket(ctx: cairo.Context, bx: float, floor_y: float, dim: float) -> None:
    ctx.set_source_rgb(0.22 * dim, 0.36 * dim, 0.56 * dim)
    _rounded_rect(ctx, bx - 6, floor_y - 212, 318, 150, 26)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.10)
    _rounded_rect(ctx, bx + 252, floor_y - 212, 60, 150, 20)
    ctx.fill()


# ==============================================================================
# 4C. ATORES: DESENHO UNIFICADO (FEMININO/CRIANÇA/FANTASMA) + PLANOS DE TERROR
# ==============================================================================

def _draw_entity_deer_skull(
    ctx: cairo.Context,
    scale: float,
    facing: int,
    pose: str,
    emotion: str,
    t: float,
    preset: str = "",
) -> None:
    """Desenha crânio de cervo / galhada alinhado exatamente à cabeça do rig 2.5D."""
    walk_spd = 3.2 if pose == "search_look" else (7.4 if pose in ("rush_out", "kids_play") else 4.5)
    is_walking = pose in ("walk", "carry_basket", "rush_out", "kids_play", "search_look")
    is_sitting = pose in ("sit_bench", "sit_couch", "sit_desk", "recline_headache", "play_piano")
    stride = math.sin(t * walk_spd) if is_walking else 0.0
    bob = (
        abs(math.sin(t * walk_spd)) * (13.0 if pose == "kids_play" else (10.5 if pose == "rush_out" else (4.0 if pose == "search_look" else 6.0)))
        if is_walking
        else math.sin(t * 2.1) * 2.2
    )
    if pose == "rush_out":
        torso_lean = 0.17
    elif pose == "recline_headache":
        torso_lean = -0.20
    elif pose in ("step_back", "hands_on_head"):
        torso_lean = -0.13
    elif pose == "search_look":
        torso_lean = 0.08
    elif pose in ("point_argue", "knock_door", "reach_claws", "peek_window", "pack_items"):
        torso_lean = 0.14 if pose == "pack_items" else 0.09
    elif pose in ("crouch_hide", "captive_floor"):
        torso_lean = 0.22
    else:
        torso_lean = 0.03 * stride

    tremble_x = math.sin(t * 29.0) * 2.2 if (emotion in ("terrified", "shocked") or pose == "captive_floor") else 0.0
    if pose == "captive_floor":
        hip_y = -88.0 + math.sin(t * 2.6) * 1.2
    elif is_sitting:
        hip_y = -112.0 + math.sin(t * 1.6) * 1.2
    elif pose == "crouch_hide":
        hip_y = -158.0 + bob
    else:
        hip_y = -215.0 + bob

    shoulder_y = -152.0
    head_tilt = (
        -0.08
        if emotion in ("terrified", "shocked")
        else (0.06 if emotion == "angry" else 0.04 * math.sin(t * 1.6))
    )

    ctx.save()
    ctx.scale(scale * facing, scale)
    ctx.translate(tremble_x, hip_y)
    ctx.rotate(torso_lean)
    ctx.translate(4.0, shoulder_y - 20.0)
    ctx.rotate(head_tilt)

    # Galhada escura/ossificada ramificada acima da cabeça
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    antler_col = (0.72, 0.67, 0.58) if preset == "white_glow" else (0.19, 0.17, 0.16)
    ctx.set_source_rgb(*antler_col)
    for side in (-1.0, 1.0):
        # Haste principal curvada para fora e para cima
        ctx.set_line_width(8.5)
        ctx.move_to(side * 16.0, -90.0)
        ctx.curve_to(side * 46.0, -134.0, side * 74.0, -175.0, side * 58.0, -238.0)
        ctx.stroke()
        # Pontas secundárias da galhada
        ctx.set_line_width(5.5)
        ctx.move_to(side * 38.0, -138.0)
        ctx.line_to(side * 16.0, -178.0)
        ctx.move_to(side * 54.0, -172.0)
        ctx.line_to(side * 94.0, -198.0)
        ctx.move_to(side * 60.0, -206.0)
        ctx.line_to(side * 32.0, -246.0)
        ctx.stroke()

    # Crânio de cervo pálido sobreposto ao rosto (focinho alongado, órbitas e fissura nasal)
    bone_grad = cairo.LinearGradient(-34, -104, 46, -16)
    bone_grad.add_color_stop_rgb(0.0, 0.72, 0.69, 0.63)
    bone_grad.add_color_stop_rgb(0.65, 0.87, 0.84, 0.77)
    bone_grad.add_color_stop_rgb(1.0, 0.68, 0.65, 0.58)
    ctx.set_source(bone_grad)
    ctx.new_path()
    ctx.move_to(-32, -92)
    ctx.curve_to(-14, -110, 22, -106, 34, -84)
    ctx.line_to(54, -40)
    ctx.curve_to(56, -24, 42, -18, 28, -22)
    ctx.line_to(-8, -26)
    ctx.curve_to(-28, -32, -38, -62, -32, -92)
    ctx.close_path()
    ctx.fill()

    # Contorno e rachaduras sutis do osso
    ctx.set_source_rgba(0.14, 0.13, 0.12, 0.65)
    ctx.set_line_width(2.2)
    ctx.move_to(6, -98)
    ctx.line_to(14, -76)
    ctx.line_to(26, -68)
    ctx.stroke()

    # Órbitas oculares profundas + brilho espectral opcional
    for ex, ey, er in ((4.0, -60.0, 9.0), (26.0, -58.0, 8.2)):
        ctx.set_source_rgb(0.04, 0.04, 0.06)
        ctx.arc(ex, ey, er, 0, math.tau)
        ctx.fill()
        if emotion == "hollow_red_eyes" or preset == "silhouette_red_eyes":
            ctx.set_source_rgba(1.0, 0.22, 0.25, 0.95)
            ctx.arc(ex, ey, 3.6, 0, math.tau)
            ctx.fill()
        else:
            ctx.set_source_rgba(0.86, 0.92, 0.98, 0.75)
            ctx.arc(ex, ey, 2.8, 0, math.tau)
            ctx.fill()

    # Cavidade nasal no focinho
    ctx.set_source_rgb(0.06, 0.06, 0.08)
    _rounded_rect(ctx, 36, -42, 12, 8, 4)
    ctx.fill()

    ctx.restore()


def _draw_char(
    ctx: cairo.Context,
    look: CharacterLook | None,
    x: float,
    foot_y: float,
    scale: float,
    facing: int,
    pose: str,
    emotion: str,
    t: float,
    look_offset: float = 0.0,
    prop: str = "",
    alpha: float = 1.0,
    rotate: float = 0.0,
    entity_preset: str = "",
    accessory: str = "",
) -> None:
    """Desenha qualquer personagem respeitando gênero, idade (criança = 64%), fantasma translúcido e rotação (deitado)."""
    if look is None:
        return
    s = scale * (0.64 if look.is_child else 1.0)
    preset = str(entity_preset or "").strip().lower()
    acc = str(accessory or getattr(look, "accessory", "") or "").strip().lower()
    preset_alpha = float(ENTITY_APPEARANCE_PRESETS.get(preset, {}).get("alpha", 1.0)) if preset else 1.0
    a = alpha * (0.60 if look.is_ghost else preset_alpha)
    if look.is_ghost and emotion != "asleep":
        emotion = "faceless"
    use_group = a < 0.995 or look.is_ghost
    ctx.save()
    ctx.translate(x, foot_y)
    if rotate:
        ctx.rotate(rotate)
    if use_group:
        ctx.push_group()
    if look.is_ghost:
        glow = cairo.RadialGradient(0, -230 * s, 20, 0, -230 * s, 270 * s)
        glow.add_color_stop_rgba(0.0, 0.70, 0.86, 1.0, 0.38)
        glow.add_color_stop_rgba(1.0, 0.70, 0.86, 1.0, 0.0)
        ctx.set_source(glow)
        ctx.arc(0, -230 * s, 270 * s, 0, math.tau)
        ctx.fill()
    _draw_stylized_rig(
        ctx,
        x=0.0,
        foot_y=0.0,
        scale=s,
        facing=facing,
        coat_rgb=look.coat_rgb,
        pants_rgb=look.pants_rgb,
        hair_rgb=look.hair_rgb,
        skin_rgb=look.skin_rgb,
        hair_style=look.hair_style,
        pose=pose,
        emotion=emotion,
        t=t,
        look_offset=look_offset,
        prop=prop,
        outfit_style=look.outfit_style,
        glasses=look.glasses,
        is_female=look.is_female,
        entity_preset=preset,
    )
    if acc == "deer_skull" and (
        look.hair_style == "silhouette"
        or preset in ("shadow", "white_glow", "ghost_pale", "silhouette_red_eyes")
        or look.is_ghost
    ):
        _draw_entity_deer_skull(ctx, scale=s, facing=facing, pose=pose, emotion=emotion, t=t, preset=preset)
    if use_group:
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(max(0.0, min(1.0, a)))
    ctx.restore()


def _draw_kids(
    ctx: cairo.Context, cast: StoryCast, cam_x: float, floor_y: float, t: float, mode: str,
    x0: float = 560.0, x1: float = 960.0, skip: int = 0,
) -> None:
    kids = cast.children[skip:]
    n = len(kids)
    for i, kid in enumerate(kids):
        base = x0 + (x1 - x0) * (i + 0.5) / max(1, n)
        if mode == "play":
            ph = t * 1.6 + i * 1.9
            x = base + math.sin(ph) * 70
            facing = 1 if math.cos(ph) > 0 else -1
            pose, em = "kids_play", "happy"
        elif mode == "pack":
            x, facing, pose, em = base, (1 if i % 2 else -1), "pack_items", ("sad" if i else "uneasy")
        else:  # freeze
            x, facing, pose, em = base, -1, "stand_watch", "uneasy"
        _draw_char(ctx, kid, x - cam_x * 0.78, floor_y + 52 + (i % 2) * 14, 1.0, facing, pose, em, t + i * 0.7)


_HORROR_BEATS = {
    "bed_intruder_reveal", "wake_spouse", "entity_retreat", "lights_on_empty",
    "descend_flashlight", "captive_reveal", "captive_warning", "trap_locked",
    "recline_noise", "kids_piano", "kids_chaos", "family_packing", "window_peek_outside",
    "arrival_at_door", "doorstep_visitors", "muddy_boots_doorstep",
    "street_stalker_following", "street_followed_then_rescued", "safe_home_exhausted",
    "gas_station_night_stop", "gas_station_check",
    "approach_abandoned_house", "approach_ring_bell", "ring_bell_door_opens_reveal", "handover_and_flee_house",
    "child_in_bed_tucked", "under_bed_claw_reach", "under_bed_whisper",
    "crib_scoop_to_bed", "under_bed_ominous_ending",
    "read_document", "phone_message", "spouse_dialogue", "search_look",
}


def _effective_entity_preset(d: SceneDirective, cast: StoryCast) -> str:
    app = str(getattr(d, "entity_appearance", "") or "").strip().lower()
    if app in ("white_glow", "ghost_pale", "silhouette_red_eyes"):
        return app
    if cast.antagonist.is_ghost:
        return "ghost_pale"
    if cast.antagonist.hair_style == "silhouette":
        return "shadow"
    return ""


def _effective_entity_accessory(d: SceneDirective, cast: StoryCast) -> str:
    if "deer_skull" in d.extras:
        return "deer_skull"
    if _ENT_DEER_SKULL_RE.search(str(getattr(d, "scene_text", "") or "")):
        return "deer_skull"
    return str(getattr(cast.antagonist, "accessory", "") or "").strip().lower()


def _entity_emotion(look: CharacterLook, preset: str = "") -> str:
    if preset in ("white_glow", "ghost_pale", "silhouette_red_eyes"):
        return str(ENTITY_APPEARANCE_PRESETS[preset]["emotion"])
    if look.default_emotion:
        return look.default_emotion
    if look.is_ghost:
        return "faceless"
    return "shadow_eyes" if look.hair_style == "silhouette" else "creepy_smile"


def _render_bed_scene(ctx: cairo.Context, d: SceneDirective, cast: StoryCast, prog: float, t: float, cam_x: float, floor_y: float, dim: float) -> None:
    """Casal na cama (cônjuge deitado/acordando) + figura parada ao pé da cama, fiel ao relato."""
    _dc = _facade_fn("_draw_char", _draw_char)
    beat = d.action_beat
    bx = 520 - cam_x * 0.68
    P, S, E = cast.protagonist, cast.spouse, cast.antagonist
    ent_preset = _effective_entity_preset(d, cast)
    ent_acc = _effective_entity_accessory(d, cast)

    spouse_up = beat in ("lights_on_empty", "entity_retreat") or (beat == "wake_spouse" and prog > 0.42)
    if S is not None:
        if spouse_up:
            _dc(ctx, S, bx + 395, floor_y - 80, 0.92, -1, "sit_couch",
                       "uneasy" if beat == "lights_on_empty" else "terrified", t * 0.8, look_offset=-3.0)
        else:
            _dc(ctx, S, bx + 40, floor_y - 222, 0.80, -1, "stand_watch", "asleep", t * 0.3, rotate=math.pi / 2)

    if beat == "bed_intruder_reveal":
        p_em = "uneasy" if prog < 0.30 else "terrified"
    elif beat == "lights_on_empty":
        p_em = "shocked"
    else:
        p_em = "terrified"
    ent_x = (bx - 90 - 230 * prog) if beat == "entity_retreat" else (bx - 100)
    prot_facing = compute_auto_facing(
        bx + 285,
        ent_x,
        -1,
        beat,
        beat != "lights_on_empty",
        has_flashlight=(d.prop_main == "flashlight"),
        companion_on_left=_is_companion_on_left(d),
    )
    _dc(ctx, P, bx + 285, floor_y - 82, 0.94, prot_facing, "sit_couch", p_em, t, look_offset=-3.0)
    _draw_bed_blanket(ctx, bx, floor_y, dim)

    if beat == "lights_on_empty":
        return
    if beat == "entity_retreat":
        _dc(
            ctx, E, ent_x, floor_y + 30, 1.12, -1, "walk",
            _entity_emotion(E, ent_preset), t * 0.5, alpha=1.0 - 0.65 * prog, entity_preset=ent_preset, accessory=ent_acc,
        )
    else:
        a = min(1.0, 0.12 + prog * 2.2) if beat == "bed_intruder_reveal" else 1.0
        _dc(
            ctx, E, ent_x, floor_y + 30, 1.12, 1, "stand_watch",
            _entity_emotion(E, ent_preset), t * 0.4, alpha=a, entity_preset=ent_preset, accessory=ent_acc,
        )


def _render_horror_beat(
    ctx: cairo.Context, d: SceneDirective, cast: StoryCast, prog: float, t: float,
    cam_x: float, floor_y: float, anchor_x: float, dim: float,
    extras_entity_x: float | None = None,
    prot_state: dict[str, float | int | None] | None = None,
) -> bool:
    """Encena os planos de terror com TODOS os personagens presentes. Retorna False se o beat não for deste módulo."""
    _dc = _facade_fn("_draw_char", _draw_char)
    beat = d.action_beat
    if beat not in _HORROR_BEATS:
        return False
    P = cast.protagonist
    ent_preset = _effective_entity_preset(d, cast)
    ent_acc = _effective_entity_accessory(d, cast)
    comp_left = _is_companion_on_left(d)
    has_comp = "companion" in d.extras

    def _set_prot_state(px: float, pfac: int) -> None:
        if prot_state is not None:
            prot_state["x"] = px
            prot_state["facing"] = pfac

    if beat in ("bed_intruder_reveal", "wake_spouse", "entity_retreat", "lights_on_empty"):
        if d.env_id == "bedroom_night":
            _render_bed_scene(ctx, d, cast, prog, t, cam_x, floor_y, dim)
            _set_prot_state(520 - cam_x * 0.68 + 285, -1)
            return True
        # Fora do quarto: protagonista reage e a figura aparece/some no ambiente
        prot_x = 330 - cam_x * 0.78
        ent_x = 760 - cam_x * 0.74
        ent_vis = beat != "lights_on_empty"
        prot_fac = compute_auto_facing(
            prot_x, ent_x, 1, beat, ent_vis,
            has_flashlight=(d.prop_main == "flashlight"),
            companion_on_left=comp_left,
        )
        prot_x = _roadside_clamp_prot_x(d.env_id, prot_x, cam_x, has_comp, prot_fac)
        if d.env_id == "roadside_car_night":
            ent_x = max(ent_x, prot_x + 190.0)
        _set_prot_state(prot_x, prot_fac)
        _dc(ctx, P, prot_x, floor_y + 46, 1.02, prot_fac, "step_back", "terrified", t, prop=d.prop_main)
        if ent_vis:
            a = 1.0 - 0.65 * prog if beat == "entity_retreat" else min(1.0, 0.15 + prog * 2.0)
            _dc(
                ctx, cast.antagonist, ent_x, floor_y + 34, 1.08, -1, "stand_watch",
                _entity_emotion(cast.antagonist, ent_preset), t * 0.4, alpha=a, entity_preset=ent_preset, accessory=ent_acc,
            )
        if cast.spouse is not None and "spouse" in d.extras:
            _dc(ctx, cast.spouse, 520 - cam_x * 0.78, floor_y + 40, 0.98, 1, "step_back", "terrified", t)
        return True

    if beat == "descend_flashlight":
        if d.env_id == "basement_cellar":
            sx = 40 - cam_x * 0.6
            if prog < 0.7:
                s = prog / 0.7
                fx, fy = sx + 100 + 300 * s, floor_y - 600 + 600 * s
            else:
                s2 = (prog - 0.7) / 0.3
                fx, fy = sx + 400 + 110 * s2, floor_y
            _set_prot_state(fx, 1)
            _dc(ctx, P, fx, fy + 6, 0.96, 1, "walk", "uneasy", t, prop=d.prop_main or "flashlight")
        else:
            px = (280 + 190 * prog) - cam_x * 0.78
            eff_prop = d.prop_main or "flashlight"
            fac = compute_auto_facing(
                px, extras_entity_x, 1, "investigate_darkness", extras_entity_x is not None,
                has_flashlight=(eff_prop == "flashlight"),
                companion_on_left=comp_left,
            )
            px = _roadside_clamp_prot_x(d.env_id, px, cam_x, has_comp, fac)
            _set_prot_state(px, fac)
            _dc(
                ctx, P, px, floor_y + 46, 1.0, fac,
                "walk", "uneasy", t,
                look_offset=2.4 * math.sin(t * 1.6),
                prop=eff_prop,
            )
        return True

    if beat in ("captive_reveal", "captive_warning", "trap_locked"):
        vx = 670 - cam_x * 0.6
        if beat == "captive_reveal":
            reveal = max(0.0, min(1.0, (prog - 0.18) * 2.4))
        else:
            reveal = 1.0
        if reveal > 0:
            spot = cairo.RadialGradient(vx, floor_y - 120, 10, vx, floor_y - 120, 230)
            spot.add_color_stop_rgba(0.0, 1.0, 0.95, 0.75, 0.30 * reveal)
            spot.add_color_stop_rgba(1.0, 1.0, 0.95, 0.75, 0.0)
            ctx.set_source(spot)
            ctx.arc(vx, floor_y - 120, 230, 0, math.tau)
            ctx.fill()
        _dc(ctx, cast.victim, vx, floor_y + 8, 0.92, -1, "captive_floor", "terrified", t * 0.6,
                   look_offset=-2.0, alpha=0.20 + 0.80 * reveal)

        if beat == "captive_warning":
            # Ondas de sussurro saindo da boca da vítima
            mx, my = vx - 34, floor_y - 236
            for wi in range(3):
                ph = (t * 1.8 + wi * 0.33) % 1.0
                ctx.set_source_rgba(0.95, 0.92, 0.85, (1.0 - ph) * 0.55)
                ctx.set_line_width(3.0)
                ctx.arc(mx, my, 14 + ph * 60, 0.75 * math.pi, 1.25 * math.pi)
                ctx.stroke()

        if beat == "trap_locked":
            sx = 40 - cam_x * 0.6
            top_y = floor_y - 600
            closing = min(1.0, max(0.0, (prog - 0.32) / 0.26))
            threat = cast.spouse if cast.spouse is not None else cast.antagonist
            if closing < 1.0:
                _dc(ctx, threat, sx + 64, top_y + 4, 0.80, 1, "stand_watch",
                           "creepy_smile" if threat is cast.spouse else _entity_emotion(threat), t * 0.4)
            ctx.set_source_rgb(0.26 * dim, 0.17 * dim, 0.12 * dim)
            leaf_w = 150 * closing
            if leaf_w > 1:
                _rounded_rect(ctx, sx - 40, top_y - 300, leaf_w, 300, 4)
                ctx.fill()
            if closing >= 1.0:
                pulse = (t * 2.6) % 1.0
                ctx.set_source_rgba(0.95, 0.30, 0.30, (1.0 - pulse) * 0.65)
                ctx.set_line_width(4.0)
                for r_off in (0.0, 26.0):
                    ctx.arc(sx + 90, top_y - 150, 24 + pulse * 80 + r_off, -0.6 * math.pi, 0.6 * math.pi)
                    ctx.stroke()
            px = 470 - cam_x * 0.78
            fac_trap = 1 if comp_left else -1
            _set_prot_state(px, fac_trap)
            _dc(ctx, P, px, floor_y + 46, 1.0, fac_trap, "step_back", "terrified", t, prop="flashlight")
        elif beat == "captive_warning":
            px = 300 - cam_x * 0.78
            _set_prot_state(px, 1)
            _dc(ctx, P, px, floor_y + 46, 1.0, 1, "step_back", "terrified", t, prop="flashlight")
        else:
            walk = min(1.0, prog * 2.0)
            px = 230 + 110 * walk - cam_x * 0.78
            _set_prot_state(px, 1)
            _dc(ctx, P, px, floor_y + 46, 1.0, 1,
                       "walk" if walk < 0.98 else "hold_flashlight",
                       "uneasy" if prog < 0.45 else "terrified",
                       t if walk < 0.98 else t * 0.4, prop="flashlight")
        return True

    if beat == "recline_noise":
        _dc(ctx, P, anchor_x + 150, floor_y + 22, 1.0, 1, "recline_headache", "tense", t * 0.6)
        if cast.children:
            _draw_kids(ctx, cast, cam_x, floor_y, t, "play", x0=640, x1=1010)
        return True

    if beat == "kids_piano":
        _dc(ctx, P, anchor_x + 110, floor_y + 6, 1.0, 1, "recline_headache", "tense", t * 0.6)
        px = 880 - cam_x * 0.62
        if cast.children:
            ctx.set_source_rgb(0.20 * dim, 0.13 * dim, 0.10 * dim)
            _rounded_rect(ctx, px - 92, floor_y - 74, 76, 16, 5)
            ctx.rectangle(px - 62, floor_y - 58, 14, 58)
            ctx.fill()
            _dc(ctx, cast.children[0], px - 54, floor_y - 6, 1.0, 1, "play_piano", "calm", t)
            _draw_kids(ctx, cast, cam_x, floor_y, t, "play", x0=470, x1=760, skip=1)
        return True

    if beat == "kids_chaos":
        stopped = prog > 0.55
        _dc(ctx, P, 290 - cam_x * 0.78, floor_y + 46, 1.0, 1,
                   "point_argue" if not stopped else "hands_on_head", "angry" if not stopped else "tense", t)
        if cast.children:
            _draw_kids(ctx, cast, cam_x, floor_y, t, "freeze" if stopped else "play", x0=560, x1=1000)
        return True

    if beat == "family_packing":
        _draw_moving_boxes(ctx, 560 - cam_x * 0.7, floor_y, dim)
        _dc(ctx, P, 280 - cam_x * 0.78, floor_y + 46, 1.0, 1, "stand_watch", "uneasy", t * 0.6, look_offset=2.0)
        if cast.children:
            _draw_kids(ctx, cast, cam_x, floor_y, t, "pack", x0=500, x1=1000)
        return True

    if beat == "window_peek_outside":
        if d.env_id == "living_room_couch":
            wx = 735 - cam_x * 0.45
            px = wx - 115
        else:
            wx = 590 - cam_x * 0.45
            px = wx - 115
        if cast.children:
            _dc(ctx, cast.children[0], px - 210, floor_y + 50, 1.0, 1, "stand_watch", "uneasy", t)
        _dc(ctx, P, px, floor_y + 44, 1.0, 1, "peek_window", "uneasy" if prog < 0.35 else "shocked", t * 0.6)
        return True

    if beat == "arrival_at_door":
        dxc = 250 - cam_x * 0.6
        car_x = 1090 - cam_x * 0.72
        threat = cast.spouse if cast.spouse is not None else cast.antagonist
        walk = min(1.0, prog * 1.15)
        start_x, end_x = car_x - 380, dxc + 150
        fx = start_x + (end_x - start_x) * walk
        _dc(ctx, threat, fx, floor_y + 44, 0.98, -1,
                   "walk" if walk < 0.98 else "knock_door",
                   "calm" if threat is cast.spouse else _entity_emotion(threat), t)
        return True

    if beat == "gas_station_night_stop":
        _dc(ctx, P, 455 - cam_x * 0.72, floor_y + 42, 0.98, 1, "walk", "uneasy", t, prop="mug")
        _dc(ctx, cast.antagonist, 745 - cam_x * 0.65, floor_y + 22, 0.96, -1, "stand_watch", _entity_emotion(cast.antagonist), t * 0.4, look_offset=-3.0)
        return True

    if beat == "gas_station_check":
        _dc(ctx, P, 595 - cam_x * 0.68, floor_y + 42, 1.00, 1, "talk_gesture", "tense", t)
        _dc(ctx, cast.secondary, 895 - cam_x * 0.62, floor_y + 18, 0.96, -1, "talk_gesture", "uneasy", t * 0.8)
        return True

    if beat == "approach_abandoned_house":
        px = 710 - 280 * min(1.0, prog * 1.15) - cam_x * 0.72
        fac = 1 if (d.prop_main == "flashlight" and comp_left) else -1
        _set_prot_state(px, fac)
        _dc(ctx, P, px, floor_y + 68, 1.00, fac, "walk", "uneasy", t, prop=d.prop_main)
        return True

    if beat == "approach_ring_bell":
        dxp = 150 - cam_x * 0.60
        walk_p = min(1.0, prog * 1.6)
        px = (dxp + 370) - 135 * walk_p
        fac = 1 if (d.prop_main == "flashlight" and comp_left) else -1
        _set_prot_state(px, fac)
        _dc(ctx, P, px, floor_y + 22, 1.00, fac, "walk" if prog < 0.48 else "knock_door", "uneasy", t, prop=d.prop_main)
        return True

    if beat == "ring_bell_door_opens_reveal":
        dxp = 150 - cam_x * 0.60
        fac = 1 if (d.prop_main == "flashlight" and comp_left) else -1
        if prog < 0.30:
            px = dxp + 235
            _set_prot_state(px, fac)
            _dc(ctx, P, px, floor_y + 22, 1.00, fac, "knock_door", "uneasy", t, prop=d.prop_main)
        else:
            px = dxp + 265
            _set_prot_state(px, fac)
            _dc(ctx, P, px, floor_y + 22, 1.00, fac, "step_back", "terrified", t, prop=d.prop_main)
        return True

    if beat == "handover_and_flee_house":
        dxp = 150 - cam_x * 0.60
        if prog < 0.34:
            _dc(ctx, P, dxp + 225, floor_y + 22, 1.00, -1, "step_back", "terrified", t, prop="pizza_box" if prog < 0.18 else "")
        else:
            fp = (prog - 0.34) / 0.66
            _dc(ctx, P, dxp + 235 + 425 * fp, floor_y + 72, 1.00, 1, "rush_out", "terrified", t)
        return True

    if beat == "child_in_bed_tucked":
        bx = 520 - cam_x * 0.68
        kid = cast.children[0] if cast.children else P
        _dc(ctx, kid, bx + 275, floor_y - 78, 1.05, -1, "sit_couch", "uneasy", t, look_offset=-3.0)
        _draw_bed_blanket(ctx, bx, floor_y, dim)
        _draw_under_bed_monster(ctx, bx, floor_y, t, prog, mode="eyes")
        return True

    if beat == "under_bed_claw_reach":
        bx = 520 - cam_x * 0.68
        kid = cast.children[0] if cast.children else P
        _dc(ctx, kid, bx + 285, floor_y - 78, 1.05, -1, "sit_couch", "terrified", t, look_offset=-3.0)
        _draw_bed_blanket(ctx, bx, floor_y, dim)
        _draw_under_bed_monster(ctx, bx, floor_y, t, prog, mode="claw")
        return True

    if beat == "under_bed_whisper":
        bx = 520 - cam_x * 0.68
        kid = cast.children[0] if cast.children else P
        _dc(ctx, kid, bx + 275, floor_y - 78, 1.05, -1, "sit_couch", "tense", t * 0.8, look_offset=-3.0)
        _draw_bed_blanket(ctx, bx, floor_y, dim)
        _draw_under_bed_monster(ctx, bx, floor_y, t, prog, mode="whisper")
        return True

    if beat == "crib_scoop_to_bed":
        bx = 520 - cam_x * 0.68
        cx_crib = 310 - cam_x * 0.64
        kid = cast.children[0] if cast.children else P
        if prog < 0.48:
            wp = prog / 0.48
            _dc(ctx, kid, cx_crib + 90 + (bx - 125 - (cx_crib + 90)) * wp, floor_y + 38, 1.00, 1, "walk", "uneasy", t, prop="baby_bundle")
            _draw_under_bed_monster(ctx, bx, floor_y, t, prog, mode="eyes")
        else:
            _dc(ctx, kid, bx - 125, floor_y + 38, 1.00, 1, "crouch_hide", "tense", t * 0.6, prop="baby_bundle")
            _draw_under_bed_monster(ctx, bx, floor_y, t, (prog - 0.48) / 0.52, mode="climax")
        return True

    if beat == "under_bed_ominous_ending":
        bx = 520 - cam_x * 0.68
        kid = cast.children[0] if cast.children else P
        _dc(ctx, kid, bx - 135, floor_y + 40, 1.02, 1, "step_back", "terrified", t * 0.5, look_offset=3.0)
        _draw_under_bed_monster(ctx, bx, floor_y, t, prog, mode="climax")
        return True

    if beat == "doorstep_visitors":
        dxc = 250 - cam_x * 0.6
        _dc(ctx, P, dxc, floor_y + 6, 0.98, 1, "step_back", "shocked", t * 0.6)
        visitors = [
            (cast.doctor, "talk_gesture", "tense"),
            (cast.mother, "stand_watch", "uneasy"),
            (cast.sister, "stand_watch", "sad"),
        ]
        vx = dxc + 275
        for look, pose, em in visitors:
            if look is None:
                continue
            _dc(ctx, look, vx, floor_y + 82, 0.98, -1, pose, em, t * 0.8)
            vx += 165
        return True

    if beat == "muddy_boots_doorstep":
        dxc = 250 - cam_x * 0.6
        _dc(ctx, P, dxc - 25, floor_y + 12, 0.98, 1, "step_back", "shocked", t * 0.5, look_offset=3.0)
        return True

    if beat == "street_stalker_following":
        _dc(ctx, cast.antagonist, 160 + 210 * prog - cam_x * 0.74, floor_y + 42, 1.00, 1, "walk", "creepy_smile", t)
        _dc(ctx, P, 480 + 220 * prog - cam_x * 0.78, floor_y + 46, 1.02, 1, "walk", "terrified", t, look_offset=-3.0)
        return True

    if beat == "street_followed_then_rescued":
        if prog < 0.52:
            p1 = prog / 0.52
            _dc(
                ctx,
                cast.antagonist,
                x=140 + 140 * min(1.0, p1 * 1.5) - cam_x * 0.74,
                foot_y=floor_y + 42,
                scale=1.00,
                facing=1,
                pose="walk" if p1 < 0.68 else "stand_watch",
                emotion="creepy_smile",
                t=t,
            )
            _dc(
                ctx,
                P,
                x=420 + 130 * min(1.0, p1 * 1.5) - cam_x * 0.78,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=1 if p1 < 0.65 else -1,
                pose="walk" if p1 < 0.65 else "step_back",
                emotion="terrified",
                t=t,
                look_offset=-3.0 if p1 < 0.65 else 0.0,
            )
        else:
            p2 = (prog - 0.52) / 0.48
            helper = cast.ally_helper or cast.secondary
            _dc(
                ctx,
                cast.antagonist,
                x=(280 - 260 * p2) - cam_x * 0.74,
                foot_y=floor_y + 42,
                scale=1.00,
                facing=-1,
                pose="walk",
                emotion="angry",
                t=t,
            )
            _dc(
                ctx,
                P,
                x=550 - cam_x * 0.78,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=1,
                pose="talk_gesture",
                emotion="uneasy",
                t=t,
            )
            _dc(
                ctx,
                helper,
                x=(930 - 210 * min(1.0, p2 * 1.6)) - cam_x * 0.78,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=-1,
                pose="walk" if p2 < 0.6 else "talk_gesture",
                emotion="tense",
                t=t,
            )
        return True

    if beat == "safe_home_exhausted":
        _dc(
            ctx,
            P,
            x=anchor_x + 215,
            foot_y=floor_y + 24,
            scale=1.02,
            facing=1,
            pose="sit_couch",
            emotion="sad",
            t=t * 0.5,
        )
        return True

    if beat == "read_document":
        if d.env_id == "street_night_bus":
            px = 470 - cam_x * 0.78
        else:
            px = 480 - cam_x * 0.78
        px = _roadside_clamp_prot_x(d.env_id, px, cam_x, has_comp, 1)
        _set_prot_state(px, 1)
        _dc(ctx, P, px, floor_y + 46, 1.02, 1, "read_paper",
                   "uneasy" if prog < 0.55 else "tense", t * 0.5, prop=d.prop_main or "newspaper")
        return True

    if beat == "phone_message":
        px = _roadside_clamp_prot_x(d.env_id, 480 - cam_x * 0.78, cam_x, has_comp, 1)
        _set_prot_state(px, 1)
        _dc(ctx, P, px, floor_y + 46, 1.04, 1, "hold_phone", "uneasy", t, prop="phone")
        return True

    if beat == "spouse_dialogue":
        px = _roadside_clamp_prot_x(d.env_id, 345 - cam_x * 0.78, cam_x, has_comp, 1)
        other_x = max(735 - cam_x * 0.78, px + 180.0) if d.env_id == "roadside_car_night" else 735 - cam_x * 0.78
        _set_prot_state(px, 1)
        _dc(ctx, P, px, floor_y + 46, 1.02, 1, "talk_gesture", "uneasy", t)
        other = cast.spouse if cast.spouse is not None else cast.secondary
        _dc(ctx, other, other_x, floor_y + 46, 1.02, -1, "arms_crossed", "calm", t * 0.7)
        return True

    if beat == "search_look":
        if prog < 0.48:
            sub_p = prog / 0.48
            px = 290 + 250 * sub_p - cam_x * 0.78
            pose = "hold_flashlight" if d.prop_main == "flashlight" else "walk"
            facing = 1
            em = "uneasy"
        elif prog < 0.78:
            px = 540 - cam_x * 0.78
            pose = "hold_flashlight" if d.prop_main == "flashlight" else "search_look"
            facing = -1 if d.prop_main != "flashlight" else 1
            em = "tense"
        else:
            sub_p = (prog - 0.78) / 0.22
            px = 540 - 70 * sub_p - cam_x * 0.78
            pose = "step_back" if d.prop_main != "flashlight" else "hold_flashlight"
            facing = 1
            em = "uneasy" if d.prop_main == "flashlight" else "tense"
        eff_fac = compute_auto_facing(
            px, extras_entity_x, facing, beat, extras_entity_x is not None,
            has_flashlight=(d.prop_main == "flashlight"),
            companion_on_left=comp_left,
        )
        px = _roadside_clamp_prot_x(d.env_id, px, cam_x, has_comp, eff_fac)
        _set_prot_state(px, eff_fac)
        _dc(
            ctx, P, px, floor_y + 46, 1.02,
            eff_fac,
            pose, em, t, look_offset=3.2 * math.sin(t * 1.8), prop=d.prop_main,
        )
        return True

    return False


_EXTRA_FRIENDLY_BEATS = {
    "hear_strange_sound", "alone_disturbed_reflection", "search_look", "investigate_darkness",
    "read_document", "phone_message", "lingering_horror_ending", "panic_lock_door",
}
_EXTRAS_ENTITY_ALLOWED_BEATS: frozenset[str] = frozenset({"hear_strange_sound", "investigate_darkness"})


_COMPANION_SELF_HANDLED_BEATS: frozenset[str] = frozenset(
    {
        "tense_dialogue", "heated_confrontation", "stranger_confront_dialogue",
        "memory_flashback_friends", "spouse_dialogue", "doorstep_visitors",
    }
)


def _draw_scene_extras(
    ctx: cairo.Context,
    d: SceneDirective,
    cast: StoryCast,
    prog: float,
    t: float,
    cam_x: float,
    floor_y: float,
    prot_x: float | None = None,
    prot_facing: int = 1,
) -> None:
    """Coloca em cena o coadjuvante (`companion`), cônjuge/filhos citados e entidades sutis de fundo."""
    _dc = _facade_fn("_draw_char", _draw_char)
    if d.env_id in ("car_road_night", "car_driving_night"):
        return

    if "companion" in d.extras and d.action_beat not in _COMPANION_SELF_HANDLED_BEATS:
        if prot_x is None:
            if d.action_beat == "flee_escape":
                eff_prot_x = 680.0 - 460.0 * prog - cam_x * 0.75
                eff_prot_facing = -1
            elif d.action_beat in ("investigate_darkness", "walk_patrol"):
                eff_prot_x = 265.0 + 240.0 * min(1.0, prog / 0.58) - cam_x * 0.78
                eff_prot_facing = 1
            elif d.action_beat == "search_look":
                eff_prot_x = 290.0 + 250.0 * min(1.0, prog / 0.48) - cam_x * 0.78
                eff_prot_facing = 1
            elif d.action_beat == "monster_or_stalker_reveal":
                eff_prot_x = 355.0 - 65.0 * prog - cam_x * 0.80
                eff_prot_facing = 1
            else:
                eff_prot_x = 395.0 - cam_x * 0.74
                eff_prot_facing = 1
        else:
            eff_prot_x = float(prot_x)
            eff_prot_facing = 1 if prot_facing >= 0 else -1

        eff_prot_x = _roadside_clamp_prot_x(d.env_id, eff_prot_x, cam_x, has_companion=True, prot_facing=eff_prot_facing)
        comp_x = eff_prot_x - 130.0 * eff_prot_facing
        if d.env_id == "roadside_car_night" and comp_x < _roadside_min_x(cam_x):
            comp_x = max(_roadside_min_x(cam_x), eff_prot_x + 130.0)
        comp_facing = eff_prot_facing
        if d.action_beat == "flee_escape":
            comp_pose = "rush_out"
            comp_emotion = "terrified"
        elif d.action_beat in ("monster_or_stalker_reveal", "intruder_on_couch_reveal", "bed_intruder_reveal", "ring_bell_door_opens_reveal"):
            comp_pose = "step_back"
            comp_emotion = "terrified"
        elif d.action_beat in ("investigate_darkness", "search_look", "walk_patrol", "alone_routine", "descend_flashlight"):
            comp_pose = "walk"
            comp_emotion = "worried" if d.is_horror else "calm"
        else:
            comp_pose = "stand_watch"
            comp_emotion = "worried" if d.is_horror else "calm"
        _dc(ctx, cast.secondary, comp_x, floor_y + 42, 0.96, comp_facing, comp_pose, comp_emotion, t * 0.92)

    if d.action_beat not in _EXTRA_FRIENDLY_BEATS:
        return
    if "spouse" in d.extras and cast.spouse is not None:
        _dc(ctx, cast.spouse, 820 - cam_x * 0.74, floor_y + 36, 0.96, -1, "arms_crossed", "calm", t * 0.7)
    if "children" in d.extras and cast.children:
        _draw_kids(ctx, cast, cam_x, floor_y, t, "freeze", x0=640, x1=1010)
    if "cat" in d.extras:
        _draw_house_cat(ctx, 690 - cam_x * 0.76, floor_y + 42, t, dim=0.92)
    if "entity" in d.extras and d.action_beat in _EXTRAS_ENTITY_ALLOWED_BEATS:
        ent_preset = _effective_entity_preset(d, cast)
        ent_acc = _effective_entity_accessory(d, cast)
        _dc(
            ctx,
            cast.antagonist,
            865 - cam_x * 0.62,
            floor_y + 24,
            0.88,
            -1,
            "stand_watch",
            _entity_emotion(cast.antagonist, ent_preset),
            t * 0.35,
            alpha=0.50,
            entity_preset=ent_preset,
            accessory=ent_acc,
        )


# ==============================================================================
# 5. ELEMENTOS VISUAIS NARRATIVOS (CARTÕES DIEGÉTICOS & PLAYER DE VÍDEO NO CELULAR)
# ==============================================================================

def _draw_narrative_visual_cue(ctx: cairo.Context, cue: str, t: float, prog: float, cast: StoryCast | None = None) -> None:
    """Ícones/cartões visuais e Prova em Vídeo Picture-in-Picture que ilustram exatamente o assunto narrado!"""
    if not cue:
        return

    pop = min(1.0, prog * 3.2)
    float_y = math.sin(t * 3.0) * 7.0

    if cue == "video_proof_pip" and cast is not None:
        # TELA DE VÍDEO NO CELULAR MOSTRANDO A GRAVAÇÃO ONDE O VILÃO APARECE AO LADO DO PROTAGONISTA E DO AMIGO!
        vx, vy, vw, vh = 150.0, 215.0 + float_y * 0.4, 780.0, 490.0
        ctx.save()
        # Sombra externa + moldura de smartphone horizontal (player de vídeo)
        ctx.set_source_rgba(0, 0, 0, 0.62 * pop)
        _rounded_rect(ctx, vx - 14, vy - 10, vw + 28, vh + 36, 34)
        ctx.fill()
        ctx.set_source_rgba(0.08, 0.10, 0.15, 0.96 * pop)
        _rounded_rect(ctx, vx - 12, vy - 12, vw + 24, vh + 24, 30)
        ctx.fill()
        ctx.set_source_rgba(0.92, 0.20, 0.28, 0.92 * pop)
        ctx.set_line_width(4.5)
        _rounded_rect(ctx, vx - 12, vy - 12, vw + 24, vh + 24, 30)
        ctx.stroke()

        # Área interna do vídeo gravado no parque de trampolins!
        _rounded_rect(ctx, vx, vy, vw, vh, 20)
        ctx.clip()

        v_bg = cairo.LinearGradient(vx, vy, vx, vy + vh)
        v_bg.add_color_stop_rgb(0.0, 0.12, 0.08, 0.24)
        v_bg.add_color_stop_rgb(1.0, 0.20, 0.14, 0.36)
        ctx.set_source(v_bg)
        ctx.rectangle(vx, vy, vw, vh)
        ctx.fill()

        # Luzes neon e cama elástica lá no fundo da gravação
        ctx.set_source_rgb(0.18, 0.82, 0.96)
        _rounded_rect(ctx, vx + 90, vy + 45, 220, 10, 5)
        ctx.fill()
        ctx.set_source_rgb(0.95, 0.28, 0.68)
        _rounded_rect(ctx, vx + 470, vy + 45, 220, 10, 5)
        ctx.fill()
        ctx.set_source_rgb(0.94, 0.42, 0.16)
        _rounded_rect(ctx, vx + 60, vy + vh - 78, vw - 120, 78, 14)
        ctx.fill()
        ctx.set_source_rgb(0.07, 0.08, 0.12)
        _rounded_rect(ctx, vx + 85, vy + vh - 64, vw - 170, 56, 10)
        ctx.fill()

        v_floor = vy + vh - 22
        bounce_friend = abs(math.sin(t * 5.2)) * 22.0
        # 1) Protagonista no vídeo (esquerda)
        _draw_protagonist(
            ctx, cast.protagonist, x=vx + 205, foot_y=v_floor - bounce_friend * 0.7,
            scale=0.68, facing=1, pose="talk_gesture", emotion="happy", t=t,
        )
        # 2) Amigo Josh no vídeo (centro)
        _draw_protagonist(
            ctx, cast.secondary, x=vx + 390, foot_y=v_floor - bounce_friend,
            scale=0.68, facing=-1, pose="talk_gesture", emotion="happy", t=t + 0.8,
        )
        # 3) O ESTRANHO ALEX CLARAMENTE PRESENTE NA GRAVAÇÃO (direita, destacado por círculo vermelho!)
        _draw_protagonist(
            ctx, cast.antagonist, x=vx + 585, foot_y=v_floor,
            scale=0.70, facing=-1, pose="talk_gesture", emotion="creepy_smile", t=t * 0.6,
        )
        # Círculo vermelho pulsante de evidência destacando Alex no vídeo!
        if prog > 0.22:
            ring_a = 0.55 + 0.40 * abs(math.sin(t * 6.0))
            ctx.set_source_rgba(1.0, 0.18, 0.24, ring_a)
            ctx.set_line_width(5.0)
            ctx.arc(vx + 585, v_floor - 195, 86, 0, math.tau)
            ctx.stroke()

        # Scanlines leves + Barra de reprodução de vídeo + selo REC
        ctx.set_source_rgba(1, 1, 1, 0.04)
        for sy_v in range(int(vy), int(vy + vh), 10):
            ctx.rectangle(vx, sy_v, vw, 2)
        ctx.fill()

        ctx.set_source_rgba(0.04, 0.05, 0.08, 0.78)
        ctx.rectangle(vx, vy + vh - 46, vw, 46)
        ctx.fill()
        ctx.set_source_rgb(0.95, 0.22, 0.28)
        _rounded_rect(ctx, vx + 68, vy + vh - 27, (vw - 110) * prog, 8, 4)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.35)
        _rounded_rect(ctx, vx + 68, vy + vh - 27, vw - 110, 8, 4)
        ctx.stroke()
        # Ícone Play
        ctx.set_source_rgb(1, 1, 1)
        ctx.move_to(vx + 28, vy + vh - 33)
        ctx.line_to(vx + 28, vy + vh - 13)
        ctx.line_to(vx + 46, vy + vh - 23)
        ctx.close_path()
        ctx.fill()

        # Badge superior "VÍDEO NO CELULAR"
        ctx.set_source_rgba(0.06, 0.07, 0.11, 0.84)
        _rounded_rect(ctx, vx + 18, vy + 16, 255, 38, 19)
        ctx.fill()
        if int(t * 2.5) % 2 == 0:
            ctx.set_source_rgb(1.0, 0.20, 0.26)
            ctx.arc(vx + 40, vy + 35, 7, 0, math.tau)
            ctx.fill()
        ctx.set_source_rgb(0.96, 0.98, 1.0)
        ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(19)
        ctx.move_to(vx + 58, vy + 42)
        ctx.show_text("VÍDEO • 2 MESES ATRÁS")
        ctx.restore()
        return

    if cue == "dating_cards":
        # Cartão visual de app de relacionamento deslizando (swipe)
        cx, cy = 690 + prog * 45, 560 + float_y
        ctx.save()
        ctx.translate(cx, cy)
        ctx.rotate(0.08 * math.sin(t * 2.5))
        ctx.set_source_rgba(0.10, 0.12, 0.18, 0.92 * pop)
        _rounded_rect(ctx, -110, -145, 220, 290, 24)
        ctx.fill()
        ctx.set_source_rgba(0.96, 0.28, 0.48, 0.92 * pop)
        ctx.set_line_width(4)
        _rounded_rect(ctx, -110, -145, 220, 290, 24)
        ctx.stroke()
        # Silhueta avatar no cartão + botões X / Coração
        ctx.set_source_rgba(0.24, 0.30, 0.44, pop)
        _rounded_rect(ctx, -90, -125, 180, 175, 16)
        ctx.fill()
        ctx.set_source_rgba(0.95, 0.78, 0.68, pop)
        ctx.arc(0, -58, 32, 0, math.tau)
        _rounded_rect(ctx, -42, -18, 84, 62, 24)
        ctx.fill()
        ctx.set_source_rgba(0.95, 0.26, 0.36, pop)
        ctx.arc(-42, 96, 24, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgba(0.22, 0.84, 0.56, pop)
        ctx.arc(42, 96, 24, 0, math.tau)
        ctx.fill()
        ctx.restore()

    elif cue == "invoice_call":
        # Card flutuante de fatura / cobrança / dinheiro em destaque
        cx, cy = 680, 520 + float_y
        ctx.save()
        ctx.set_source_rgba(0.08, 0.12, 0.18, 0.92 * pop)
        _rounded_rect(ctx, cx - 145, cy - 82, 290, 164, 20)
        ctx.fill()
        ctx.set_source_rgba(0.96, 0.68, 0.18, 0.92 * pop)
        ctx.set_line_width(4)
        _rounded_rect(ctx, cx - 145, cy - 82, 290, 164, 20)
        ctx.stroke()
        ctx.set_source_rgba(0.22, 0.82, 0.52, pop)
        ctx.arc(cx - 88, cy, 34, 0, math.tau)
        ctx.fill()
        ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(38)
        ctx.set_source_rgba(0.06, 0.12, 0.08, pop)
        ctx.move_to(cx - 101, cy + 13)
        ctx.show_text("$")
        for li in range(3):
            ctx.set_source_rgba(0.86, 0.90, 0.96, (0.85 - li * 0.2) * pop)
            _rounded_rect(ctx, cx - 34, cy - 42 + li * 34, 148 - li * 24, 16, 6)
            ctx.fill()
        ctx.restore()

    elif cue == "chat_bubbles":
        # Dois balões de chamada/mensagem sincronizados (ex: fingindo leads nos 2 celulares!)
        for bi, (bx_b, by_b, col_b) in enumerate(((260, 540, (0.20, 0.68, 0.96)), (760, 500, (0.24, 0.84, 0.56)))):
            b_pop = max(0.0, min(1.0, (prog - bi * 0.18) * 3.0))
            if b_pop > 0.05:
                ctx.set_source_rgba(col_b[0], col_b[1], col_b[2], 0.90 * b_pop)
                _rounded_rect(ctx, bx_b - 85, by_b + float_y * (1 if bi == 0 else -1), 170, 74, 22)
                ctx.fill()
                ctx.set_source_rgba(1, 1, 1, 0.92 * b_pop)
                for dot_i in range(3):
                    ctx.arc(bx_b - 32 + dot_i * 32, by_b + 37 + float_y * (1 if bi == 0 else -1), 8, 0, math.tau)
                ctx.fill()

    elif cue == "heartbeat":
        # Vinheta vermelha pulsante sincronizada com batimento cardíaco nos clímax de terror!
        beat = max(0.0, math.sin(t * 5.2)) ** 4
        hb = cairo.RadialGradient(W * 0.5, H * 0.5, H * 0.25, W * 0.5, H * 0.5, H * 0.68)
        hb.add_color_stop_rgba(0.0, 0.65, 0.04, 0.08, 0.0)
        hb.add_color_stop_rgba(1.0, 0.68, 0.04, 0.08, 0.28 * beat)
        ctx.set_source(hb)
        ctx.rectangle(0, 0, W, H)
        ctx.fill()


# ==============================================================================
# 6. RENDERIZADOR PRINCIPAL DE CENA DIRIGIDA (JUNTA CENÁRIO + ATORES + CÂMERA)
# ==============================================================================

def _draw_protagonist(
    ctx: cairo.Context,
    look: CharacterLook,
    x: float,
    foot_y: float,
    scale: float,
    facing: int,
    pose: str,
    emotion: str,
    t: float,
    look_offset: float = 0.0,
    prop: str = "",
    entity_preset: str = "",
    accessory: str = "",
) -> None:
    _dc = _facade_fn("_draw_char", _draw_char)
    _dc(
        ctx, look, x, foot_y, scale, facing, pose, emotion, t,
        look_offset=look_offset, prop=prop, entity_preset=entity_preset, accessory=accessory,
    )


_CAM_TENSION_ZOOM_BEATS: frozenset[str] = frozenset(
    {
        "monster_or_stalker_reveal", "bed_intruder_reveal", "intruder_on_couch_reveal",
        "mirror_scare", "captive_reveal", "lingering_horror_ending",
        "hear_strange_sound", "investigate_darkness", "under_bed_eyes",
        "under_bed_claw", "under_bed_claw_reach", "under_bed_ominous_ending",
        "ring_bell_door_opens_reveal", "bus_driver_turns_climax", "window_peek_outside",
    }
)
_CAM_FLEE_SHAKE_BEATS: frozenset[str] = frozenset(
    {
        "flee_escape", "handover_and_flee_house", "car_followed_night",
        "trap_locked", "panic_lock_door",
    }
)
_CAM_IMPACT_SHAKE_BEATS: frozenset[str] = frozenset(
    {
        "monster_or_stalker_reveal", "bed_intruder_reveal", "intruder_on_couch_reveal",
        "mirror_scare", "captive_reveal", "ring_bell_door_opens_reveal",
        "under_bed_claw_reach", "under_bed_eyes", "under_bed_claw",
    }
)
_CAM_ENTITY_RIGHT_BEATS: frozenset[str] = frozenset(
    {
        "monster_or_stalker_reveal", "bed_intruder_reveal", "intruder_on_couch_reveal",
        "captive_reveal", "lingering_horror_ending", "hear_strange_sound",
        "investigate_darkness",
    }
)


def compute_camera_transform(
    directive: SceneDirective,
    prog: float,
    t: float,
    duration_sec: float = 5.0,
) -> dict[str, float]:
    """Calcula zoom Ken Burns e pan/drift cinematográfico liso e estável (sem shake/oscilação)."""
    p = max(0.0, min(1.0, float(prog)))
    smooth = p * p * (3.0 - 2.0 * p)
    long_boost = max(0.0, min(1.5, (float(duration_sec) - 5.0) / 4.5))
    long_k = min(1.0, long_boost)

    beat = directive.action_beat
    mode = directive.camera_mode
    entity_right = (
        ("entity" in directive.extras)
        or ("threat_present" in directive.extras)
        or (beat in _CAM_ENTITY_RIGHT_BEATS and directive.is_horror)
    )

    if beat in _CAM_TENSION_ZOOM_BEATS or mode == "push_in":
        zoom = 1.04 + (0.20 + 0.04 * long_k) * smooth
        cam_x = -22.0 + 52.0 * smooth
        cam_y = -12.0 * smooth
        tilt = 0.0
        pivot_y = H * 0.51
        pivot_x = W * (0.50 + 0.045 * smooth) if entity_right else W * 0.50
    elif mode == "medium_two":
        zoom = 1.08 + (0.09 + 0.03 * long_k) * smooth
        cam_x = 12.0 + 30.0 * smooth
        cam_y = -6.0 * smooth
        tilt = 0.0
        pivot_x = W * 0.50
        pivot_y = H * 0.52
    elif mode == "handheld_tense":
        zoom = 1.06 + (0.10 + 0.04 * long_k) * smooth
        cam_x = -20.0 + 55.0 * smooth
        cam_y = -8.0 * smooth
        tilt = 0.0
        pivot_x = W * 0.50
        pivot_y = H * 0.51
    elif mode == "over_shoulder":
        zoom = 1.04 + (0.10 + 0.04 * long_k) * smooth
        cam_x = -60.0 + 120.0 * smooth
        cam_y = -8.0 * smooth
        tilt = 0.0
        pivot_x = W * 0.50
        pivot_y = H * 0.51
    else:  # wide_pan
        zoom = 1.02 + (0.09 + 0.03 * long_k) * smooth
        cam_x = -52.0 + 104.0 * smooth
        cam_y = -6.0 * smooth
        tilt = 0.0
        pivot_x = W * 0.50
        pivot_y = H * 0.52

    shake_x = 0.0
    shake_y = 0.0
    shake_rot = 0.0

    # Overscan estático apenas para garantir que cam_y nunca exponha borda sem pulsar zoom
    if abs(cam_y) > 1e-6:
        req_zoom = 1.0
        if cam_y > 0.0 and pivot_y > 0.0:
            req_zoom = max(req_zoom, (pivot_y + cam_y) / pivot_y)
        elif cam_y < 0.0 and H > pivot_y:
            req_zoom = max(req_zoom, (H - pivot_y - cam_y) / (H - pivot_y))
        zoom = max(zoom, req_zoom + 0.002)

    return {
        "zoom": float(zoom),
        "cam_x": float(cam_x),
        "cam_y": float(cam_y),
        "tilt": float(tilt),
        "pivot_x": float(pivot_x),
        "pivot_y": float(pivot_y),
        "shake_x": float(shake_x),
        "shake_y": float(shake_y),
        "shake_rot": float(shake_rot),
    }


def render_directed_scene_frame(
    ctx: cairo.Context,
    directive: SceneDirective,
    cast: StoryCast,
    prog: float,
    t: float,
    particles: np.ndarray,
    duration_sec: float = 5.0,
) -> None:
    """Encena um frame 1080x1920 completo onde cenário, câmera e atuação contam exatamente o trecho narrado!"""
    _dp = _facade_fn("_draw_protagonist", _draw_protagonist)
    _rr = _facade_fn("_rounded_rect", _rounded_rect)
    floor_y = 1385.0
    dim = 0.84 if directive.is_horror else 1.0
    if directive.action_beat == "lights_on_empty" or "lights_on" in directive.extras:
        dim = 1.10

    # 1) Configuração dinâmica da Câmera 2.5D por cena (zoom de tensão, foco e shake em screen-space)
    cam = compute_camera_transform(directive, prog, t, duration_sec=duration_sec)
    zoom = cam["zoom"]
    cam_x = cam["cam_x"]
    cam_y = cam["cam_y"]
    tilt = cam["tilt"]
    pivot_x = cam["pivot_x"]
    pivot_y = cam["pivot_y"]
    shake_x = cam["shake_x"]
    shake_y = cam["shake_y"]
    shake_rot = cam["shake_rot"]

    ctx.save()
    ctx.translate(pivot_x + shake_x, pivot_y + cam_y + shake_y)
    ctx.scale(zoom, zoom)
    total_rot = tilt + shake_rot
    if total_rot != 0.0:
        ctx.rotate(total_rot)
    ctx.translate(-pivot_x, -pivot_y)

    # 2) Desenho do Cenário específico da cena
    anchor_x = 450.0
    if directive.env_id == "bedroom_night":
        _draw_env_bedroom(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "living_room_couch":
        anchor_x = _draw_env_living_room(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "bathroom_mirror":
        _draw_env_bathroom_mirror(ctx, cam_x, floor_y, t, prog, directive, cast, dim)
    elif directive.env_id == "dark_hallway_door":
        _draw_env_hallway(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "kitchen_dining":
        anchor_x = _draw_env_kitchen_dining(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "office_desk":
        anchor_x = _draw_env_office(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "cafe_restaurant":
        anchor_x = _draw_env_cafe_restaurant(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "car_road_night":
        _draw_env_car_or_bus(ctx, cam_x, floor_y, t, prog, directive, cast, dim)
    elif directive.env_id == "car_driving_night":
        _draw_env_car_driving_night(ctx, cam_x, floor_y, t, prog, directive, cast, dim)
    elif directive.env_id == "roadside_car_night":
        _draw_env_roadside_car_night(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "gas_station_night":
        _draw_env_gas_station_night(ctx, cam_x, floor_y, t, prog, directive, cast, dim)
    elif directive.env_id == "woods_basement":
        _draw_env_woods_or_basement(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "recreation_park":
        _draw_env_recreation_park(ctx, cam_x, floor_y, t, dim=1.0)
    elif directive.env_id == "basement_cellar":
        _draw_env_basement_cellar(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "house_exterior":
        _draw_env_house_exterior(ctx, cam_x, floor_y, t, prog, directive, cast, dim)
    else:
        _draw_env_street_night(ctx, cam_x, floor_y, t, prog, directive, dim)

    # 2b) Ajustes de luz/vista narrativos
    if directive.action_beat == "lights_on_empty" or "lights_on" in directive.extras:
        ctx.set_source_rgba(1.0, 0.88, 0.62, 0.12)
        ctx.rectangle(-200, -200, W + 400, H + 400)
        ctx.fill()
    if directive.action_beat == "window_peek_outside":
        if directive.env_id == "living_room_couch":
            _draw_window_view_car(ctx, 735 - cam_x * 0.45, 330, 290, 440, t)
        elif directive.env_id == "bedroom_night":
            _draw_window_view_car(ctx, 590 - cam_x * 0.45, 340, 360, 460, t)

    # 3) Encenação Dramática dos Personagens (100% fiel a quem está presente na cena!)
    beat = directive.action_beat
    ent_preset = _effective_entity_preset(directive, cast)
    ent_acc = _effective_entity_accessory(directive, cast)
    has_extras_entity = (
        "entity" in directive.extras
        and directive.env_id != "car_road_night"
        and beat in _EXTRAS_ENTITY_ALLOWED_BEATS
    )
    extras_entity_x = (865 - cam_x * 0.62) if has_extras_entity else None
    prot_state: dict[str, float | int | None] = {"x": None, "facing": 1}
    comp_left = _is_companion_on_left(directive)
    has_comp = "companion" in directive.extras
    is_roadside = directive.env_id == "roadside_car_night"

    if directive.env_id in ("car_road_night", "car_driving_night"):
        pass
    elif _render_horror_beat(
        ctx, directive, cast, prog, t, cam_x, floor_y, anchor_x, dim,
        extras_entity_x=extras_entity_x, prot_state=prot_state,
    ):
        pass
    elif directive.env_id == "bathroom_mirror" and beat in ("mirror_scare", "alone_routine"):
        prot_x = 615 - cam_x * 0.78
        prot_fac = 1 if prog < 0.55 else -1
        prot_state["x"] = prot_x
        prot_state["facing"] = prot_fac
        _dp(
            ctx,
            cast.protagonist,
            x=prot_x,
            foot_y=floor_y + 48,
            scale=1.02,
            facing=prot_fac,
            pose="brush_teeth" if prog < 0.55 else "step_back",
            emotion="terrified" if (beat == "mirror_scare" and prog > 0.42) else "calm",
            t=t,
            prop="toothbrush",
        )

    elif directive.env_id != "car_road_night":
        if beat == "stranger_approaches":
            # Protagonista esperando no ponto/local, e o estranho entra caminhando e cumprimenta!
            arr_p = min(1.0, prog * 1.45)
            prot_x = 310 - cam_x * 0.78
            ent_x = (960 - 275 * arr_p) - cam_x * 0.78
            prot_prop = "phone" if arr_p < 0.50 else ""
            prot_fac = compute_auto_facing(
                prot_x, ent_x, 1, beat, True,
                has_flashlight=(prot_prop == "flashlight"),
                companion_on_left=comp_left,
            )
            prot_x = _roadside_clamp_prot_x(directive.env_id, prot_x, cam_x, has_comp, prot_fac)
            if is_roadside:
                ent_x = max(ent_x, prot_x + 210.0)
            prot_state["x"] = prot_x
            prot_state["facing"] = prot_fac
            _dp(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=prot_fac,
                pose="hold_phone" if arr_p < 0.50 else "step_back",
                emotion="calm" if arr_p < 0.48 else "uneasy",
                t=t,
                prop=prot_prop,
            )
            _dp(
                ctx,
                cast.antagonist,
                x=ent_x,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=-1,
                pose="walk" if arr_p < 0.92 else "talk_gesture",
                emotion="creepy_smile" if directive.is_horror else "smirk",
                t=t,
                entity_preset=ent_preset,
                accessory=ent_acc,
            )

        elif beat == "stranger_confront_dialogue":
            # Conversa tensa cara a cara no MESMO local com o estranho irritado insistindo que conhece o protagonista!
            prot_x = 325 - cam_x * 0.78
            ent_x = 705 - cam_x * 0.78
            prot_fac = compute_auto_facing(
                prot_x, ent_x, 1, beat, True,
                has_flashlight=(directive.prop_main == "flashlight"),
                companion_on_left=comp_left,
            )
            prot_x = _roadside_clamp_prot_x(directive.env_id, prot_x, cam_x, has_comp, prot_fac)
            if is_roadside:
                ent_x = max(ent_x, prot_x + 210.0)
            prot_state["x"] = prot_x
            prot_state["facing"] = prot_fac
            _dp(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 46,
                scale=1.04,
                facing=prot_fac,
                pose="talk_gesture" if prog < 0.55 else "step_back",
                emotion="uneasy",
                t=t,
            )
            _dp(
                ctx,
                cast.antagonist,
                x=ent_x,
                foot_y=floor_y + 46,
                scale=1.04,
                facing=-1,
                pose="point_argue",
                emotion="angry",
                t=t * 1.1,
                entity_preset=ent_preset,
                accessory=ent_acc,
            )

        elif beat == "memory_flashback_friends":
            # Memória original (2 meses atrás): APENAS o protagonista e seu amigo verdadeiro se divertindo (SEM o vilão!)
            jump_a = abs(math.sin(t * 5.4)) * (38.0 if directive.env_id == "recreation_park" else 0.0)
            jump_b = abs(math.cos(t * 5.4)) * (42.0 if directive.env_id == "recreation_park" else 0.0)
            fb_px = _roadside_clamp_prot_x(directive.env_id, 355 - cam_x * 0.75, cam_x, False, 1)
            fb_sx = max(695 - cam_x * 0.75, fb_px + 200.0) if is_roadside else (695 - cam_x * 0.75)
            _dp(
                ctx,
                cast.protagonist,
                x=fb_px,
                foot_y=floor_y + 18 - jump_a,
                scale=1.00,
                facing=1,
                pose="talk_gesture",
                emotion="happy",
                t=t,
            )
            _dp(
                ctx,
                cast.secondary,
                x=fb_sx,
                foot_y=floor_y + 18 - jump_b,
                scale=1.00,
                facing=-1,
                pose="talk_gesture",
                emotion="happy",
                t=t + 0.7,
            )

        elif beat == "phone_video_evidence_shock":
            # De volta ao ponto de ônibus: o estranho mostra/envia o vídeo no celular e o protagonista congela ao ver a gravação!
            pv_px = _roadside_clamp_prot_x(directive.env_id, 335 - cam_x * 0.78, cam_x, has_comp, 1)
            pv_ex = max(735 - cam_x * 0.78, pv_px + 200.0) if is_roadside else (735 - cam_x * 0.78)
            _dp(
                ctx,
                cast.protagonist,
                x=pv_px,
                foot_y=floor_y + 52,
                scale=1.02,
                facing=1,
                pose="hold_phone",
                emotion="terrified",
                t=t,
                prop="phone",
            )
            _dp(
                ctx,
                cast.antagonist,
                x=pv_ex,
                foot_y=floor_y + 52,
                scale=1.02,
                facing=-1,
                pose="hold_phone",
                emotion="creepy_smile",
                t=t * 0.4,
                prop="phone",
            )

        elif beat == "alone_disturbed_reflection":
            # Protagonista SOZINHO em casa: evolui da observação inquieta para mãos na cabeça
            if prog < 0.36:
                r_pose = "hold_phone" if directive.prop_main == "phone" else "stand_watch"
                r_em = "uneasy"
                r_fac = 1
                r_prop = "phone" if directive.prop_main == "phone" else directive.prop_main
            elif prog < 0.68:
                r_pose = "search_look"
                r_em = "tense"
                r_fac = -1
                r_prop = directive.prop_main
            else:
                r_pose = "hands_on_head"
                r_em = "terrified"
                r_fac = -1
                r_prop = "" if directive.prop_main != "flashlight" else directive.prop_main
            prot_x = 465 - 25 * max(0.0, prog - 0.36) - cam_x * 0.78
            prot_fac = compute_auto_facing(
                prot_x, extras_entity_x, r_fac, beat, extras_entity_x is not None,
                has_flashlight=(r_prop == "flashlight"),
                companion_on_left=comp_left,
            )
            prot_x = _roadside_clamp_prot_x(directive.env_id, prot_x, cam_x, has_comp, prot_fac)
            prot_state["x"] = prot_x
            prot_state["facing"] = prot_fac
            _dp(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 48,
                scale=1.05,
                facing=prot_fac,
                pose=r_pose,
                emotion=r_em,
                t=t * 0.65,
                look_offset=2.4 * math.sin(t * 1.4),
                prop=r_prop,
            )

        elif beat == "intruder_on_couch_reveal":
            # O invasor bizarro sentado bem no sofá encarando, enquanto o protagonista entra e congela!
            ent_x = anchor_x + 255
            _dp(
                ctx,
                cast.antagonist,
                x=ent_x,
                foot_y=floor_y + 24,
                scale=1.00,
                facing=-1,
                pose="sit_couch",
                emotion=_entity_emotion(cast.antagonist, ent_preset),
                t=t * 0.35,
                look_offset=-2.0,
                entity_preset=ent_preset,
                accessory=ent_acc,
            )
            walk_in = min(1.0, prog * 2.4)
            px = 195 + 115 * walk_in - cam_x * 0.78
            prot_fac = compute_auto_facing(
                px, ent_x, 1, beat, True,
                has_flashlight=(directive.prop_main == "flashlight"),
                companion_on_left=comp_left,
            )
            prot_state["x"] = px
            prot_state["facing"] = prot_fac
            _dp(
                ctx,
                cast.protagonist,
                x=px,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=prot_fac,
                pose="walk" if walk_in < 0.95 else "hands_on_head",
                emotion="uneasy" if walk_in < 0.85 else "terrified",
                t=t,
                prop=directive.prop_main,
            )

        elif beat == "monster_or_stalker_reveal":
            ent_x = 785 - 80 * prog - cam_x * 0.74
            prot_x = 355 - 65 * prog - cam_x * 0.80
            prot_fac = compute_auto_facing(
                prot_x, ent_x, 1, beat, True,
                has_flashlight=(directive.prop_main == "flashlight"),
                companion_on_left=comp_left,
            )
            prot_x = _roadside_clamp_prot_x(directive.env_id, prot_x, cam_x, has_comp, prot_fac)
            if is_roadside:
                ent_x = max(ent_x, prot_x + 190.0)
            is_sil = bool(ent_preset) or cast.antagonist.hair_style == "silhouette"
            ent_pose = "stand_watch" if (prog < 0.40 and is_sil) else (
                "reach_claws" if is_sil else ("walk" if prog > 0.55 else "stand_watch")
            )
            ent_em = _entity_emotion(cast.antagonist, ent_preset)
            if not ent_preset and cast.antagonist.hair_style == "silhouette":
                ent_em = "hollow_red_eyes"
            _dp(
                ctx,
                cast.antagonist,
                x=ent_x,
                foot_y=floor_y + 34,
                scale=1.06 + 0.04 * prog,
                facing=-1 if ent_x >= prot_x else 1,
                pose=ent_pose,
                emotion=ent_em,
                t=t,
                entity_preset=ent_preset,
                accessory=ent_acc,
            )
            p_pose = "stand_watch" if prog < 0.28 else ("step_back" if prog < 0.76 else ("hold_flashlight" if directive.prop_main == "flashlight" else "hands_on_head"))
            prot_state["x"] = prot_x
            prot_state["facing"] = prot_fac
            _dp(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 48,
                scale=1.02,
                facing=prot_fac,
                pose=p_pose,
                emotion="shocked" if prog < 0.28 else "terrified",
                t=t,
                prop=directive.prop_main,
            )

        elif beat == "panic_lock_door":
            # Corre até a porta/quarto e coloca as mãos na cabeça em pânico enquanto a porta vibra!
            run_p = min(1.0, prog * 1.9)
            prot_x = 640 - 290 * run_p - cam_x * 0.78
            prot_fac = -1 if run_p < 0.95 else 1
            if directive.prop_main == "flashlight" and comp_left:
                prot_fac = 1
            prot_x = _roadside_clamp_prot_x(directive.env_id, prot_x, cam_x, has_comp, prot_fac)
            prot_state["x"] = prot_x
            prot_state["facing"] = prot_fac
            _dp(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=prot_fac,
                pose="rush_out" if run_p < 0.95 else ("step_back" if prog > 0.75 else "hands_on_head"),
                emotion="terrified",
                t=t,
                prop=directive.prop_main,
            )

        elif beat == "hear_strange_sound":
            # Fazendo rotina -> congela olhando para a porta -> recua em alerta!
            froze = prog > 0.34
            step_b = prog > 0.72
            prot_x = 540 - (45 * ((prog - 0.72) / 0.28) if step_b else 0.0) - cam_x * 0.78
            def_fac = 1 if not froze else -1
            prot_fac = compute_auto_facing(
                prot_x, extras_entity_x, def_fac, beat, extras_entity_x is not None,
                has_flashlight=(directive.prop_main == "flashlight"),
                companion_on_left=comp_left,
            )
            prot_x = _roadside_clamp_prot_x(directive.env_id, prot_x, cam_x, has_comp, prot_fac)
            prot_state["x"] = prot_x
            prot_state["facing"] = prot_fac
            _dp(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 44,
                scale=1.02,
                facing=prot_fac,
                pose="step_back" if step_b else ("hold_mug" if (directive.prop_main == "mug" and not froze) else ("hold_flashlight" if directive.prop_main == "flashlight" else "stand_watch")),
                emotion="calm" if not froze else ("tense" if step_b else "uneasy"),
                t=t if not froze else t * 0.45,
                look_offset=(3.0 * prot_fac) if froze else 0.0,
                prop=directive.prop_main,
            )

        elif beat == "investigate_darkness":
            walk_p = min(1.0, prog / 0.58)
            sweeping = prog >= 0.58
            prot_x = 265 + 240 * walk_p - cam_x * 0.78
            def_fac = 1 if prog < 0.82 else -1
            eff_prop = directive.prop_main or "flashlight"
            prot_fac = compute_auto_facing(
                prot_x, extras_entity_x, def_fac, beat, extras_entity_x is not None,
                has_flashlight=(eff_prop == "flashlight"),
                companion_on_left=comp_left,
            )
            prot_x = _roadside_clamp_prot_x(directive.env_id, prot_x, cam_x, has_comp, prot_fac)
            prot_state["x"] = prot_x
            prot_state["facing"] = prot_fac
            _dp(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 46,
                scale=1.00,
                facing=prot_fac,
                pose="hold_flashlight" if (sweeping or directive.prop_main == "flashlight") else "walk",
                emotion="uneasy" if not sweeping else "tense",
                t=t,
                look_offset=2.8 * math.sin(t * 2.0) if sweeping else 0.0,
                prop=eff_prop,
            )

        elif beat in ("dual_phones_scheme", "phone_dilemma"):
            p_pose = "dual_phones" if beat == "dual_phones_scheme" else "hold_phone"
            prot_x = _roadside_clamp_prot_x(directive.env_id, 495 - cam_x * 0.78, cam_x, has_comp, 1)
            prot_state["x"] = prot_x
            prot_state["facing"] = 1
            _dp(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 46,
                scale=1.05,
                facing=1,
                pose=p_pose,
                emotion="smirk" if beat == "dual_phones_scheme" else "uneasy",
                t=t,
                prop=directive.prop_main or "phone",
            )

        elif beat in ("tense_dialogue", "heated_confrontation"):
            is_fight = beat == "heated_confrontation"
            # Dois personagens atuando frente a frente (diálogo ou confronto!)
            prot_x = _roadside_clamp_prot_x(directive.env_id, 345 - cam_x * 0.78, cam_x, False, 1)
            other_x = max(735 - cam_x * 0.78, prot_x + 190.0) if is_roadside else (735 - cam_x * 0.78)
            prot_state["x"] = prot_x
            prot_state["facing"] = 1
            _dp(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=1,
                pose="point_argue" if is_fight else ("hold_mug" if directive.prop_main in ("mug", "wine_glass") else "talk_gesture"),
                emotion="angry" if is_fight else "uneasy",
                t=t,
                prop=directive.prop_main,
            )
            other = cast.antagonist if (directive.is_horror and is_fight) else cast.secondary
            _dp(
                ctx,
                other,
                x=other_x,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=-1,
                pose="step_back" if (directive.is_horror and is_fight) else "arms_crossed",
                emotion="angry" if is_fight else "tense",
                t=t * 0.7,
            )

        elif beat == "flee_escape":
            prot_x = _roadside_clamp_prot_x(directive.env_id, 680 - 460 * prog - cam_x * 0.75, cam_x, has_comp, -1)
            prot_fac = -1
            prot_state["x"] = prot_x
            prot_state["facing"] = prot_fac
            _dp(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 48,
                scale=1.00,
                facing=prot_fac,
                pose="rush_out",
                emotion="terrified" if directive.is_horror else "tense",
                t=t,
                prop=directive.prop_main or "bag",
            )
            if directive.is_horror and cast.has_visible_threat:
                flee_ent_x = 840 - 180 * prog - cam_x * 0.70
                if is_roadside:
                    flee_ent_x = max(flee_ent_x, prot_x + (250.0 if has_comp else 180.0))
                _dp(
                    ctx,
                    cast.antagonist,
                    x=flee_ent_x,
                    foot_y=floor_y + 38,
                    scale=0.98,
                    facing=-1,
                    pose="walk",
                    emotion=_entity_emotion(cast.antagonist, ent_preset),
                    t=t,
                    entity_preset=ent_preset,
                    accessory=ent_acc,
                )

        elif beat == "lingering_horror_ending":
            end_ent_visible = bool(
                cast.has_visible_threat
                and "threat_present" in directive.extras
                and "lights_on" not in directive.extras
            )
            end_ent_x = (790 - cam_x * 0.64) if end_ent_visible else None
            prot_x = 340 - 30 * max(0.0, prog - 0.5) - cam_x * 0.80
            def_fac = 1 if prog < 0.65 else -1
            prot_fac = compute_auto_facing(
                prot_x, end_ent_x, def_fac, beat, end_ent_visible,
                has_flashlight=(directive.prop_main == "flashlight"),
                companion_on_left=comp_left,
            )
            prot_x = _roadside_clamp_prot_x(directive.env_id, prot_x, cam_x, has_comp, prot_fac)
            if is_roadside and end_ent_x is not None:
                end_ent_x = max(end_ent_x, prot_x + 190.0)
            prot_state["x"] = prot_x
            prot_state["facing"] = prot_fac
            _dp(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 48,
                scale=1.02,
                facing=prot_fac,
                pose="stand_watch" if prog < 0.55 else "step_back",
                emotion="terrified",
                t=t * 0.5,
                look_offset=(3.0 if (end_ent_visible or prot_fac == 1) else -3.0),
                prop=directive.prop_main,
            )
            # Figura inquietante ao fundo SOMENTE se há ameaça presente ativa nesta cena final
            if end_ent_visible and end_ent_x is not None:
                _dp(
                    ctx,
                    cast.antagonist,
                    x=end_ent_x,
                    foot_y=floor_y + 32,
                    scale=1.00,
                    facing=-1,
                    pose="stand_watch",
                    emotion=_entity_emotion(cast.antagonist, ent_preset),
                    t=t * 0.3,
                    entity_preset=ent_preset,
                    accessory=ent_acc,
                )

        elif beat == "audience_judgment_ending":
            prot_x = _roadside_clamp_prot_x(directive.env_id, 535 - cam_x * 0.78, cam_x, has_comp, 1)
            prot_state["x"] = prot_x
            prot_state["facing"] = 1
            _dp(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 52,
                scale=1.08,
                facing=1,
                pose="shrug_judge",
                emotion="uneasy",
                t=t,
                prop=directive.prop_main,
            )

        else:  # alone_routine
            is_desk = directive.env_id == "office_desk"
            prot_x = (anchor_x + 190 if is_desk else 280 + 210 * min(1.0, prog * 1.5)) - cam_x * (0.0 if is_desk else 0.76)
            prot_x = _roadside_clamp_prot_x(directive.env_id, prot_x, cam_x, has_comp, 1)
            prot_state["x"] = prot_x
            prot_state["facing"] = 1
            _dp(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + (28 if is_desk else 45),
                scale=1.02,
                facing=1,
                pose="sit_desk" if is_desk else ("hold_mug" if directive.prop_main == "mug" else ("walk" if prog < 0.62 else "fold_clothes")),
                emotion="uneasy" if directive.is_horror else "calm",
                t=t,
                prop=directive.prop_main,
            )

    _draw_scene_extras(
        ctx, directive, cast, prog, t, cam_x, floor_y,
        prot_x=prot_state["x"],
        prot_facing=int(prot_state["facing"] or 1),
    )

    # Carro em primeiro plano na via pública (à frente dos personagens na calçada)
    if directive.env_id == "house_exterior" and _should_draw_house_car(directive, cast):
        car_on = (directive.action_beat == "arrival_at_door" and prog < 0.28) or directive.action_beat in (
            "approach_ring_bell",
            "ring_bell_door_opens_reveal",
            "handover_and_flee_house",
        )
        _draw_sedan(ctx, 1090 - cam_x * 0.72, floor_y + 190, scale=0.92, facing=-1, dim=dim, headlights=car_on)

    # 4) Camada 2.5D de Primeiro Plano (Over-The-Shoulder / Batente / Observador Oculto apenas em internos!)
    if directive.camera_mode == "over_shoulder" and directive.env_id in _INDOOR_WALL_ENVS:
        fg_x = 890 - cam_x * 1.35
        ctx.set_source_rgba(0.02, 0.03, 0.06, 0.92)
        _rr(ctx, fg_x + 70, -100, 260, H + 200, 24)
        ctx.fill()
        if directive.is_horror and cast.has_visible_threat:
            _dp(
                ctx,
                cast.antagonist,
                x=fg_x - 10,
                foot_y=1720,
                scale=1.52,
                facing=-1,
                pose="stand_watch",
                emotion=_entity_emotion(cast.antagonist, ent_preset),
                t=t * 0.35,
                look_offset=-3.0,
                entity_preset=ent_preset,
                accessory=ent_acc,
            )

    ctx.restore()

    # 5) Partículas atmosféricas APENAS em ambientes externos ou cenas de terror sobrenatural
    is_outdoor_particle_env = directive.env_id in (
        "street_night_bus", "forest_woods", "woods_basement", "house_exterior",
        "parking_garage", "car_road_night", "roadside_car_night", "gas_station_night", "recreation_park",
    )
    if directive.weather == "rain" and is_outdoor_particle_env:
        _draw_snow_or_dust(ctx, particles, t, cam_x, mode="rain")
    elif directive.env_id in ("street_night_bus", "forest_woods", "woods_basement", "parking_garage", "roadside_car_night"):
        _draw_snow_or_dust(ctx, particles, t, cam_x, mode="dust")
    _draw_narrative_visual_cue(ctx, directive.overlay_cue, t, prog, cast=cast)

    # Sutil assinatura de cor por vídeo
    tr, tg, tb = cast.palette_tint
    ctx.set_source_rgba(max(0.0, tr - 0.92), max(0.0, tg - 0.92), max(0.0, tb - 0.92), 0.06)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    _draw_vignette_and_grain(ctx, 0.56 if directive.is_horror else 0.42)


__all__ = [
    "_is_companion_on_left",
    "_roadside_min_x",
    "_roadside_clamp_prot_x",
    "_draw_wall_clock",
    "_draw_framed_art",
    "_draw_potted_plant",
    "_draw_window_with_night_sky",
    "_draw_interior_door",
    "_draw_base_room_shell",
    "_draw_env_bedroom",
    "_draw_env_living_room",
    "_draw_env_bathroom_mirror",
    "_draw_env_hallway",
    "_draw_env_kitchen_dining",
    "_draw_env_office",
    "_draw_env_cafe_restaurant",
    "_draw_env_street_night",
    "_draw_env_car_or_bus",
    "_draw_env_woods_or_basement",
    "_draw_env_recreation_park",
    "_draw_sedan",
    "_draw_env_car_driving_night",
    "_draw_env_roadside_car_night",
    "_draw_env_gas_station_night",
    "_draw_env_basement_cellar",
    "_draw_env_house_exterior",
    "_should_draw_house_car",
    "_draw_newsstand",
    "_draw_upright_piano",
    "_draw_moving_boxes",
    "_draw_house_cat",
    "_draw_window_view_car",
    "_draw_baby_crib",
    "_draw_under_bed_monster",
    "_draw_bed_blanket",
    "_draw_entity_deer_skull",
    "_draw_char",
    "_draw_kids",
    "_HORROR_BEATS",
    "_effective_entity_preset",
    "_effective_entity_accessory",
    "_entity_emotion",
    "_render_bed_scene",
    "_render_horror_beat",
    "_EXTRA_FRIENDLY_BEATS",
    "_EXTRAS_ENTITY_ALLOWED_BEATS",
    "_COMPANION_SELF_HANDLED_BEATS",
    "_draw_scene_extras",
    "_draw_narrative_visual_cue",
    "_draw_protagonist",
    "_CAM_TENSION_ZOOM_BEATS",
    "_CAM_FLEE_SHAKE_BEATS",
    "_CAM_IMPACT_SHAKE_BEATS",
    "_CAM_ENTITY_RIGHT_BEATS",
    "compute_camera_transform",
    "render_directed_scene_frame",
]
