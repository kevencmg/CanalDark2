"""Motor Cinematográfico 2.5D em PyCairo (Flat Design Vetorial + Planta Arquitetônica Unificada + Transições de Tempo).

Destaques desta arquitetura:
- Continuidade Espacial 100% Real: Fachada ampla de prédio comercial de tijolos de 2 andares (com toldo nevado,
  letreiro néon 24H, porta dupla de vidro à esquerda e 3 vitrines panorâmicas mostrando o mesmo salão interno).
  Todas as cenas internas (Shots 2, 3 e 5) usam exatamente a MESMA planta baixa (parede de azulejos com faixa
  azul-petróleo, relógio de parede, luminárias pendentes, bancada central e a mesma porta dupla de vidro 24H!).
- Transições de Tempo Cinematográficas: Relógio vetorial girando os ponteiros, pílulas de passagem de tempo,
  tratamento de Flashback com Letterbox + Flash de memória e Whip-Pan cinético entre planos contínuos.
- Sem lip-sync: atuação corporal articulada silenciosa acompanhando a narração off-screen.
"""

from __future__ import annotations

import json
import math
import subprocess
from dataclasses import asdict
from pathlib import Path
import cairo
import numpy as np

from src.config import VIDEO_FPS, VIDEO_HEIGHT, VIDEO_WIDTH
from src.story_adapter import AdaptedScript


W = VIDEO_WIDTH   # 1080 nativo
H = VIDEO_HEIGHT  # 1920 nativo


def _rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = max(0.0, min(r, w * 0.5, h * 0.5))
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi * 0.5, 0.0)
    ctx.arc(x + w - r, y + h - r, r, 0.0, math.pi * 0.5)
    ctx.arc(x + r, y + h - r, r, math.pi * 0.5, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, math.pi * 1.5)
    ctx.close_path()


def _capsule_limb(ctx: cairo.Context, length: float, w0: float, w1: float, rgb: tuple[float, float, float]) -> None:
    grad = cairo.LinearGradient(-w0 * 0.5, 0, w0 * 0.5, 0)
    grad.add_color_stop_rgb(0.0, rgb[0] * 0.80, rgb[1] * 0.80, rgb[2] * 0.80)
    grad.add_color_stop_rgb(0.55, rgb[0], rgb[1], rgb[2])
    grad.add_color_stop_rgb(1.0, min(1.0, rgb[0] * 1.08), min(1.0, rgb[1] * 1.08), min(1.0, rgb[2] * 1.08))
    ctx.set_source(grad)

    ctx.new_path()
    ctx.arc(0, 0, w0 * 0.5, math.pi, 0.0)
    ctx.line_to(w1 * 0.5, length)
    ctx.arc(0, length, w1 * 0.5, 0.0, math.pi)
    ctx.close_path()
    ctx.fill()


def _draw_stylized_rig(
    ctx: cairo.Context,
    x: float,
    foot_y: float,
    scale: float = 1.0,
    facing: int = 1,
    coat_rgb: tuple[float, float, float] = (0.18, 0.52, 0.42),
    pants_rgb: tuple[float, float, float] = (0.12, 0.14, 0.20),
    hair_rgb: tuple[float, float, float] = (0.16, 0.11, 0.09),
    skin_rgb: tuple[float, float, float] = (0.94, 0.78, 0.68),
    hair_style: str = "long",
    pose: str = "walk",
    emotion: str = "calm",
    t: float = 0.0,
    look_offset: float = 0.0,
    prop: str = "",
    outfit_style: str = "jacket",
    glasses: bool = False,
    is_female: bool = False,
    entity_preset: str = "",
) -> None:
    """Personagem Cut-Out 2.5D rico em detalhes, silhueta feminina/masculina clara, poses dramáticas e objetos."""
    ctx.save()
    ctx.translate(x, foot_y)
    ctx.scale(scale * facing, scale)

    preset = str(entity_preset or "").strip().lower()
    is_shadow = hair_style == "silhouette" or preset in ("shadow", "white_glow", "ghost_pale", "silhouette_red_eyes")
    fem_visual = (is_female or hair_style in ("long", "ponytail", "bun")) and not is_shadow
    if preset == "white_glow":
        coat_rgb = (0.90, 0.94, 0.98)
        pants_rgb = (0.82, 0.88, 0.95)
        skin_rgb = (0.96, 0.98, 1.0)
        hair_rgb = (0.92, 0.95, 1.0)
        if emotion not in ("faceless", "creepy_smile", "hollow_red_eyes"):
            emotion = "hollow_dark_eyes"
    elif preset == "ghost_pale":
        coat_rgb = (0.76, 0.84, 0.92)
        pants_rgb = (0.66, 0.76, 0.86)
        skin_rgb = (0.88, 0.93, 0.98)
        hair_rgb = (0.72, 0.80, 0.90)
        if emotion not in ("faceless", "creepy_smile", "hollow_red_eyes"):
            emotion = "hollow_dark_eyes"
    elif preset == "silhouette_red_eyes":
        coat_rgb = (0.04, 0.05, 0.08)
        pants_rgb = (0.03, 0.04, 0.07)
        skin_rgb = (0.06, 0.07, 0.11)
        hair_rgb = (0.02, 0.03, 0.05)
        emotion = "hollow_red_eyes"
    elif is_shadow:
        coat_rgb = (0.04, 0.05, 0.08)
        pants_rgb = (0.03, 0.04, 0.07)
        skin_rgb = (0.06, 0.07, 0.11)
        hair_rgb = (0.02, 0.03, 0.05)

    # Sombra suave projetada no chão (mais larga quando sentado ou no chão)
    sh_rad = 108 if pose in ("sit_bench", "sit_couch", "sit_desk", "recline_headache", "play_piano", "captive_floor") else 88
    sh_grad = cairo.RadialGradient(0, 0, 8, 0, 0, sh_rad)
    sh_grad.add_color_stop_rgba(0.0, 0, 0, 0, 0.46)
    sh_grad.add_color_stop_rgba(1.0, 0, 0, 0, 0.0)
    ctx.save()
    ctx.scale(1.0, 0.22)
    ctx.set_source(sh_grad)
    ctx.arc(0, 0, sh_rad, 0, math.tau)
    ctx.fill()
    ctx.restore()

    # Aura por preset para entidades de terror
    if preset == "white_glow":
        aura = cairo.RadialGradient(0, -210, 16, 0, -210, 235)
        aura.add_color_stop_rgba(0.0, 0.96, 0.98, 1.0, 0.52)
        aura.add_color_stop_rgba(0.45, 0.84, 0.93, 1.0, 0.24)
        aura.add_color_stop_rgba(1.0, 0.80, 0.90, 1.0, 0.0)
        ctx.set_source(aura)
        ctx.arc(0, -210, 235, 0, math.tau)
        ctx.fill()
    elif preset == "ghost_pale":
        aura = cairo.RadialGradient(0, -210, 18, 0, -210, 200)
        aura.add_color_stop_rgba(0.0, 0.72, 0.86, 1.0, 0.34)
        aura.add_color_stop_rgba(1.0, 0.72, 0.86, 1.0, 0.0)
        ctx.set_source(aura)
        ctx.arc(0, -210, 200, 0, math.tau)
        ctx.fill()
    elif preset == "silhouette_red_eyes":
        aura = cairo.RadialGradient(0, -210, 18, 0, -210, 165)
        aura.add_color_stop_rgba(0.0, 0.55, 0.04, 0.08, 0.30)
        aura.add_color_stop_rgba(1.0, 0.02, 0.02, 0.05, 0.0)
        ctx.set_source(aura)
        ctx.arc(0, -210, 165, 0, math.tau)
        ctx.fill()
    elif is_shadow:
        aura = cairo.RadialGradient(0, -210, 20, 0, -210, 155)
        aura.add_color_stop_rgba(0.0, 0.02, 0.02, 0.05, 0.42)
        aura.add_color_stop_rgba(1.0, 0.02, 0.02, 0.05, 0.0)
        ctx.set_source(aura)
        ctx.arc(0, -210, 155, 0, math.tau)
        ctx.fill()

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

    thigh_len = 104.0
    shin_len = 104.0

    # Pernas articuladas com calçado detalhado e sola clara
    for idx_leg, phase in enumerate((-stride, stride)):
        col = tuple(c * (0.78 if idx_leg == 0 else 1.0) for c in pants_rgb)
        if pose == "captive_floor":
            hip_ang = 1.48 + (0.08 if idx_leg == 1 else 0.0)
            knee_ang = 2.15
        elif is_sitting:
            hip_ang = 1.32 + (0.06 if idx_leg == 1 else 0.0)
            knee_ang = 1.32
        elif pose == "crouch_hide":
            hip_ang = 0.72 + (0.08 if idx_leg == 1 else -0.05)
            knee_ang = 1.18
        else:
            hip_ang = phase * (0.54 if pose in ("rush_out", "kids_play") else (0.26 if pose == "search_look" else 0.36))
            if pose in ("step_back", "hands_on_head") and idx_leg == 0:
                hip_ang = -0.28
            knee_ang = max(0.0, -phase * (0.34 if pose == "search_look" else 0.48)) if is_walking else 0.05

        ctx.save()
        ctx.translate(tremble_x + (-8 if idx_leg == 0 else 8), hip_y)
        ctx.rotate(-hip_ang)
        _capsule_limb(ctx, thigh_len, 34, 27, col)
        ctx.translate(0, thigh_len)
        ctx.rotate(knee_ang)
        _capsule_limb(ctx, shin_len, 26, 20, col)
        ctx.translate(0, shin_len)
        # Tênis / sapato com sola contrastante
        shoe_col = (0.15, 0.16, 0.21) if not is_shadow else tuple(c * 0.85 for c in pants_rgb)
        ctx.set_source_rgb(*shoe_col)
        _rounded_rect(ctx, -12, -9, 42, 18, 8)
        ctx.fill()
        if not is_shadow:
            ctx.set_source_rgba(0.86, 0.89, 0.94, 0.85)
            _rounded_rect(ctx, -12, 5, 42, 5, 2.5)
            ctx.fill()
        ctx.restore()

    # Tronco e braço de trás
    ctx.save()
    ctx.translate(tremble_x, hip_y)
    ctx.rotate(torso_lean)
    shoulder_y = -152.0

    # Coreografia do braço traseiro
    back_sh_ang = stride * 0.35
    back_el_ang = -0.35
    if pose == "carry_basket":
        back_sh_ang, back_el_ang = -0.45, -0.85
    elif pose in ("fold_clothes", "sit_desk"):
        back_sh_ang, back_el_ang = -0.42 + math.sin(t * 3.8) * 0.14, -0.78
    elif pose == "step_back":
        back_sh_ang, back_el_ang = -0.58, -0.98
    elif pose == "hands_on_head":
        back_sh_ang, back_el_ang = -2.25 + math.sin(t * 9.0) * 0.06, -1.15
    elif pose == "arms_crossed":
        back_sh_ang, back_el_ang = -0.36, -1.32
    elif pose in ("talk_gesture", "talk_hand"):
        back_sh_ang, back_el_ang = -0.28 + math.sin(t * 3.1) * 0.18, -0.72
    elif pose == "point_argue":
        back_sh_ang, back_el_ang = 0.22, -0.45
    elif pose == "shrug_judge":
        back_sh_ang, back_el_ang = -0.52 + math.sin(t * 2.4) * 0.10, -1.12
    elif pose == "dual_phones" or prop == "dual_phones":
        back_sh_ang, back_el_ang = -0.62 + math.sin(t * 3.5) * 0.08, -0.95
    elif pose == "reach_claws":
        back_sh_ang, back_el_ang = -1.25 + math.sin(t * 4.2) * 0.12, -0.28
    elif pose == "captive_floor":
        back_sh_ang, back_el_ang = -0.66, -0.68
    elif pose == "recline_headache":
        back_sh_ang, back_el_ang = 0.18, -0.55
    elif pose == "peek_window":
        back_sh_ang, back_el_ang = -0.95, -0.62
    elif pose == "play_piano":
        back_sh_ang, back_el_ang = -0.62 + math.sin(t * 8.5) * 0.10, -0.82
    elif pose == "read_paper" or prop in ("newspaper", "letter"):
        back_sh_ang, back_el_ang = -0.64, -0.95
    elif pose == "kids_play":
        back_sh_ang, back_el_ang = -1.75 + math.sin(t * 7.4) * 0.35, -0.55
    elif pose == "search_look":
        back_sh_ang, back_el_ang = stride * 0.25, -0.32
    elif pose == "pack_items":
        back_sh_ang, back_el_ang = -0.48 + math.sin(t * 4.6) * 0.22, -0.76
    if prop == "pizza_box":
        back_sh_ang, back_el_ang = -0.50, -0.92
    elif prop == "baby_bundle":
        back_sh_ang, back_el_ang = -0.55, -1.05

    ctx.save()
    ctx.translate(-16, shoulder_y)
    ctx.rotate(back_sh_ang)
    _capsule_limb(ctx, 78, 26, 21, tuple(c * 0.78 for c in coat_rgb))
    ctx.translate(0, 78)
    ctx.rotate(back_el_ang)
    _capsule_limb(ctx, 72, 20, 16, tuple(c * 0.78 for c in coat_rgb))
    ctx.translate(0, 72)
    if pose == "dual_phones" or prop == "dual_phones":
        ctx.save()
        ctx.rotate(-(torso_lean + back_sh_ang + back_el_ang) - 0.32)
        ctx.set_source_rgb(0.08, 0.10, 0.14)
        _rounded_rect(ctx, -4, -28, 18, 32, 4)
        ctx.fill()
        ctx.set_source_rgb(0.28, 0.85, 1.0)
        _rounded_rect(ctx, -2, -25, 14, 26, 3)
        ctx.fill()
        ctx.restore()
    ctx.set_source_rgb(*(c * 0.88 for c in skin_rgb))
    ctx.arc(0, 0, 11, 0, math.tau)
    ctx.fill()
    ctx.restore()

    # Cabelo longo atrás das costas (antes do tronco/cabeça para profundidade real)
    if (hair_style in ("long", "curly") or (fem_visual and hair_style == "bob")) and not is_shadow:
        ctx.save()
        ctx.translate(4, shoulder_y - 20)
        ctx.set_source_rgb(*(c * 0.82 for c in hair_rgb))
        if hair_style == "long":
            _rounded_rect(ctx, -54, -90, 74, 134, 30)
        elif hair_style == "bob":
            _rounded_rect(ctx, -48, -84, 66, 78, 26)
        else:
            ctx.arc(-14, -56, 50, 0, math.tau)
        ctx.fill()
        ctx.restore()

    # Tronco com detalhes de alfaiataria / moletom / cardigã feminino / jaleco médico
    torso_w = 80 if fem_visual else 88
    t_grad = cairo.LinearGradient(-48, shoulder_y, 52, 0)
    t_grad.add_color_stop_rgb(0.0, coat_rgb[0] * 0.75, coat_rgb[1] * 0.75, coat_rgb[2] * 0.75)
    t_grad.add_color_stop_rgb(0.55, coat_rgb[0], coat_rgb[1], coat_rgb[2])
    t_grad.add_color_stop_rgb(1.0, min(1.0, coat_rgb[0] * 1.12), min(1.0, coat_rgb[1] * 1.12), min(1.0, coat_rgb[2] * 1.12))
    ctx.set_source(t_grad)
    _rounded_rect(ctx, -torso_w * 0.5, shoulder_y - 14, torso_w, 174, 34)
    ctx.fill()
    if outfit_style == "white_dress" and not is_shadow:
        # Vestido branco longo e fluido cobrindo da cintura até próximo aos tornozelos
        sway_d = math.sin(t * 2.0) * 4.0
        d_grad = cairo.LinearGradient(0, -18, 0, 172)
        d_grad.add_color_stop_rgb(0.0, min(1.0, coat_rgb[0]), min(1.0, coat_rgb[1]), min(1.0, coat_rgb[2]))
        d_grad.add_color_stop_rgb(1.0, coat_rgb[0] * 0.80, coat_rgb[1] * 0.82, coat_rgb[2] * 0.86)
        ctx.set_source(d_grad)
        ctx.move_to(-torso_w * 0.44, -22)
        ctx.line_to(torso_w * 0.44, -22)
        ctx.line_to(58 + sway_d, 172)
        ctx.line_to(-58 + sway_d * 0.6, 172)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgba(0.68, 0.72, 0.78, 0.38)
        ctx.set_line_width(2.0)
        ctx.move_to(-18, -10)
        ctx.line_to(-28 + sway_d * 0.6, 170)
        ctx.move_to(14, -10)
        ctx.line_to(24 + sway_d * 0.8, 170)
        ctx.stroke()
    elif fem_visual and outfit_style in ("sweater", "cardigan", "dress_casual"):
        # Barra acinturada/alongada elegante (túnica/cardigã feminino)
        ctx.set_source(t_grad)
        _rounded_rect(ctx, -torso_w * 0.54, -36, torso_w * 1.08, 48, 18)
        ctx.fill()

    if not is_shadow:
        # Camiseta interna / gola e linha de zíper, cardigã ou gravata conforme estilo
        ctx.set_source_rgba(0.95, 0.96, 0.99, 0.26 if fem_visual else 0.22)
        _rounded_rect(ctx, -20, shoulder_y - 14, 44, 32 if fem_visual else 30, 14)
        ctx.fill()
        if outfit_style == "doctor_coat":
            # Jaleco branco aberto sobre roupa interna + estetoscópio sutil
            ctx.set_source_rgba(0.18, 0.36, 0.56, 0.90)
            _rounded_rect(ctx, -12, shoulder_y - 8, 28, 158, 8)
            ctx.fill()
            ctx.set_source_rgba(0.22, 0.26, 0.32, 0.85)
            ctx.set_line_width(3.0)
            ctx.arc(2, shoulder_y + 18, 20, 0.1 * math.pi, 0.9 * math.pi)
            ctx.stroke()
        elif outfit_style == "formal":
            # Gravata / lapela executiva
            ctx.set_source_rgba(0.82, 0.22, 0.26, 0.85)
            ctx.move_to(4, shoulder_y + 8)
            ctx.line_to(11, shoulder_y + 68)
            ctx.line_to(4, shoulder_y + 82)
            ctx.line_to(-3, shoulder_y + 68)
            ctx.close_path()
            ctx.fill()
        elif outfit_style == "hoodie":
            # Cordões do capuz + bolso canguru
            ctx.set_source_rgba(0.92, 0.94, 0.98, 0.55)
            ctx.set_line_width(2.6)
            ctx.move_to(-6, shoulder_y + 6)
            ctx.line_to(-6, shoulder_y + 42)
            ctx.move_to(12, shoulder_y + 6)
            ctx.line_to(12, shoulder_y + 42)
            ctx.stroke()
            ctx.set_source_rgba(0, 0, 0, 0.14)
            _rounded_rect(ctx, -26, shoulder_y + 92, 58, 44, 12)
            ctx.fill()
        else:
            # Costura frontal de jaqueta + bolso lateral
            ctx.set_source_rgba(0, 0, 0, 0.22)
            ctx.set_line_width(2.5)
            ctx.move_to(6, shoulder_y + 10)
            ctx.line_to(6, shoulder_y + 154)
            ctx.stroke()

    # Cabeça expressiva
    head_tilt = (
        -0.08
        if emotion in ("terrified", "shocked")
        else (0.06 if emotion == "angry" else 0.04 * math.sin(t * 1.6))
    )
    ctx.save()
    ctx.translate(4, shoulder_y - 20)
    ctx.rotate(head_tilt)

    # Pescoço
    ctx.set_source_rgb(*(c * 0.86 for c in skin_rgb))
    _rounded_rect(ctx, -13, -24, 26, 32, 10)
    ctx.fill()

    # Rabo de cavalo ou Coque feminino atrás da cabeça
    if hair_style == "ponytail" and not is_shadow:
        ctx.save()
        ctx.translate(-36, -68)
        ctx.rotate(-0.18 + math.sin(t * 3.6) * 0.08)
        ctx.set_source_rgb(*hair_rgb)
        _rounded_rect(ctx, -24, -8, 32, 78, 15)
        ctx.fill()
        ctx.restore()
    elif hair_style == "bun" and not is_shadow:
        ctx.set_source_rgb(*hair_rgb)
        ctx.arc(-34, -82, 20, 0, math.tau)
        ctx.fill()

    # Rosto com volume suave + orelha
    ctx.set_source_rgb(*(c * 0.90 for c in skin_rgb))
    ctx.arc(-34, -50, 10, 0, math.tau)
    ctx.fill()

    h_grad = cairo.LinearGradient(-38, -95, 42, -15)
    h_grad.add_color_stop_rgb(0.0, skin_rgb[0] * 0.88, skin_rgb[1] * 0.88, skin_rgb[2] * 0.88)
    h_grad.add_color_stop_rgb(0.65, skin_rgb[0], skin_rgb[1], skin_rgb[2])
    h_grad.add_color_stop_rgb(1.0, min(1.0, skin_rgb[0] * 1.05), min(1.0, skin_rgb[1] * 1.05), min(1.0, skin_rgb[2] * 1.05))
    ctx.set_source(h_grad)
    _rounded_rect(ctx, -37, -98, 76, 86, 37)
    ctx.fill()

    # Cabelo / Boné / Touca no topo
    ctx.set_source_rgb(*hair_rgb)
    if hair_style == "cap" and not is_shadow:
        ctx.arc(0, -72, 41, math.pi * 0.95, math.pi * 2.05)
        ctx.fill()
        ctx.set_source_rgb(*(min(1.0, c * 1.15) for c in coat_rgb))
        _rounded_rect(ctx, -40, -102, 78, 32, 16)
        _rounded_rect(ctx, 10, -78, 48, 10, 5)
        ctx.fill()
    elif hair_style == "beanie" and not is_shadow:
        ctx.set_source_rgb(*(c * 0.85 for c in coat_rgb))
        _rounded_rect(ctx, -41, -106, 82, 38, 18)
        ctx.fill()
        ctx.set_source_rgb(*(min(1.0, c * 1.08) for c in coat_rgb))
        _rounded_rect(ctx, -43, -78, 86, 14, 6)
        ctx.fill()
    elif hair_style == "curly" and not is_shadow:
        for cx_h, cy_h, cr_h in ((-24, -84, 20), (0, -94, 23), (24, -86, 19), (-34, -64, 17)):
            ctx.arc(cx_h, cy_h, cr_h, 0, math.tau)
        ctx.fill()
    elif hair_style == "bob" and not is_shadow:
        ctx.arc(0, -68, 41, math.pi * 0.92, math.pi * 2.06)
        ctx.fill()
        _rounded_rect(ctx, -43, -84, 30, 72 if fem_visual else 64, 14)
        if fem_visual:
            # Franja lateral suave feminina + mecha contornando o rosto
            ctx.move_to(-18, -98)
            ctx.curve_to(8, -98, 28, -86, 36, -68)
            ctx.line_to(36, -84)
            ctx.close_path()
        ctx.fill()
    elif hair_style != "bald_beard":
        ctx.new_path()
        ctx.arc(0, -68, 41, math.pi * 0.92, math.pi * 2.06)
        ctx.close_path()
        ctx.fill()
        if hair_style == "long":
            _rounded_rect(ctx, -43, -86, 28, 78, 14)
            ctx.fill()
        if fem_visual and hair_style in ("long", "ponytail", "bun"):
            # Franja feminina delicada na testa + brinco discreto na orelha
            ctx.move_to(-22, -98)
            ctx.curve_to(6, -96, 26, -86, 35, -70)
            ctx.line_to(35, -86)
            ctx.close_path()
            ctx.fill()
            ctx.set_source_rgba(0.95, 0.84, 0.52, 0.85)
            ctx.arc(-33, -40, 3.2, 0, math.tau)
            ctx.fill()

    if hair_style == "bald_beard" and not is_shadow:
        ctx.set_source_rgba(hair_rgb[0], hair_rgb[1], hair_rgb[2], 0.78)
        _rounded_rect(ctx, -18, -36, 54, 24, 11)
        ctx.fill()

    # Sombra discreta do nariz
    if not is_shadow and emotion != "faceless":
        ctx.set_source_rgba(0, 0, 0, 0.11)
        _rounded_rect(ctx, 13 + look_offset * 0.4, -52, 6, 13, 3)
        ctx.fill()

    # Olhos expressivos + direção do olhar
    blinking = (t % 3.7) > 3.56 and emotion not in ("shadow_eyes", "hollow_red_eyes", "hollow_dark_eyes", "terrified", "shocked")
    eye_y = -54.0
    if emotion == "asleep":
        blinking = True
    for ex in (4.0 + look_offset, 24.0 + look_offset):
        if emotion == "faceless":
            continue
        if emotion == "shadow_eyes":
            ctx.set_source_rgba(0.90, 0.95, 1.0, 0.92)
            ctx.arc(ex, eye_y, 4.8, 0, math.tau)
            ctx.fill()
        elif emotion == "hollow_red_eyes":
            ctx.set_source_rgba(1.0, 0.24, 0.28, 0.95)
            ctx.arc(ex, eye_y, 5.2, 0, math.tau)
            ctx.fill()
        elif emotion == "hollow_dark_eyes":
            ctx.set_source_rgba(0.06, 0.08, 0.12, 0.92)
            ctx.arc(ex, eye_y, 5.0, 0, math.tau)
            ctx.fill()
        elif blinking:
            ctx.set_source_rgb(0.12, 0.13, 0.17)
            ctx.set_line_width(3.2)
            ctx.move_to(ex - 5, eye_y)
            ctx.line_to(ex + 5, eye_y)
            ctx.stroke()
        elif emotion in ("terrified", "shocked", "uneasy", "tense"):
            r_sclera = 7.4 if emotion in ("terrified", "shocked") else 5.8
            ctx.set_source_rgb(0.98, 0.98, 1.0)
            ctx.arc(ex, eye_y, r_sclera, 0, math.tau)
            ctx.fill()
            ctx.set_source_rgb(0.09, 0.10, 0.14)
            pupil_r = 2.6 if emotion == "terrified" else 3.3
            ctx.arc(ex + (1.2 if look_offset >= 0 else -1.2), eye_y, pupil_r, 0, math.tau)
            ctx.fill()
        else:
            ctx.set_source_rgb(0.97, 0.98, 1.0)
            ctx.arc(ex, eye_y, 5.2, 0, math.tau)
            ctx.fill()
            ctx.set_source_rgb(0.12, 0.13, 0.17)
            ctx.arc(ex + 1.0, eye_y, 3.4, 0, math.tau)
            ctx.fill()
        # Cílios femininos sutis nas pontas externas para leitura visual imediata
        if fem_visual and not blinking:
            ctx.set_source_rgb(0.10, 0.09, 0.13)
            ctx.set_line_width(2.2)
            ctx.move_to(ex - 5.0, eye_y - 3.5)
            ctx.line_to(ex - 8.2, eye_y - 6.2)
            ctx.stroke()

    # Óculos opcionais (dá personalidade única aos elencos de relatos/escritório)
    if glasses and not is_shadow:
        ctx.set_source_rgba(0.12, 0.14, 0.20, 0.88)
        ctx.set_line_width(2.6)
        _rounded_rect(ctx, -4 + look_offset, eye_y - 8, 16, 15, 4)
        _rounded_rect(ctx, 16 + look_offset, eye_y - 8, 16, 15, 4)
        ctx.move_to(12 + look_offset, eye_y - 1)
        ctx.line_to(16 + look_offset, eye_y - 1)
        ctx.stroke()

    # Sobrancelhas + Boca expressiva (atuação muda rica)
    if not is_shadow and emotion != "faceless":
        ctx.set_source_rgb(*hair_rgb)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_width(4.0)
        by = eye_y - 12.5
        if emotion in ("terrified", "shocked", "sad"):
            ctx.move_to(-2 + look_offset, by + 3)
            ctx.line_to(9 + look_offset, by - 3)
            ctx.move_to(19 + look_offset, by - 3)
            ctx.line_to(30 + look_offset, by + 3)
            ctx.stroke()
        elif emotion in ("angry", "creepy_smile"):
            ctx.move_to(-2 + look_offset, by - 3)
            ctx.line_to(10 + look_offset, by + 3)
            ctx.move_to(18 + look_offset, by + 3)
            ctx.line_to(30 + look_offset, by - 3)
            ctx.stroke()
        elif emotion in ("uneasy", "tense"):
            ctx.move_to(-1 + look_offset, by + 1.5)
            ctx.line_to(9 + look_offset, by - 2)
            ctx.move_to(19 + look_offset, by - 2)
            ctx.line_to(29 + look_offset, by + 1.5)
            ctx.stroke()
        else:
            ctx.move_to(-1 + look_offset, by)
            ctx.line_to(9 + look_offset, by - 1)
            ctx.move_to(19 + look_offset, by - 1)
            ctx.line_to(29 + look_offset, by)
            ctx.stroke()

        # Boca contextual (sem lip-sync de fala, mas com reação emocional clara!)
        mx_m = 14 + look_offset
        my_m = -31.0
        if emotion in ("terrified", "shocked"):
            ctx.set_source_rgba(0.18, 0.08, 0.10, 0.90)
            _rounded_rect(ctx, mx_m - 6, my_m - 5, 13, 12, 6)
            ctx.fill()
            # Gota de suor frio na têmpora
            ctx.set_source_rgba(0.55, 0.85, 1.0, 0.82)
            ctx.arc(-22, -62 + (t * 14) % 10, 3.6, 0, math.tau)
            ctx.fill()
        elif emotion in ("smirk", "happy"):
            ctx.set_source_rgba(0.16, 0.11, 0.13, 0.85)
            ctx.set_line_width(3.0)
            ctx.arc(mx_m - 1, my_m - 3, 9, 0.15 * math.pi, 0.78 * math.pi)
            ctx.stroke()
        elif emotion == "creepy_smile":
            ctx.set_source_rgba(0.12, 0.06, 0.08, 0.92)
            ctx.set_line_width(3.6)
            ctx.arc(mx_m, my_m - 5, 12, 0.08 * math.pi, 0.92 * math.pi)
            ctx.stroke()
        elif emotion == "angry":
            ctx.set_source_rgba(0.18, 0.09, 0.11, 0.88)
            ctx.set_line_width(3.2)
            ctx.arc(mx_m, my_m + 6, 9, 1.15 * math.pi, 1.85 * math.pi)
            ctx.stroke()
        else:
            ctx.set_source_rgba(0.20, 0.13, 0.14, 0.72)
            ctx.set_line_width(2.8)
            ctx.move_to(mx_m - 5, my_m)
            ctx.line_to(mx_m + 6, my_m)
            ctx.stroke()
    elif emotion == "creepy_smile":
        # Sorriso pálido assustador na silhueta sombria!
        ctx.set_source_rgba(0.90, 0.94, 1.0, 0.85)
        ctx.set_line_width(3.2)
        ctx.arc(14 + look_offset, -34, 11, 0.10 * math.pi, 0.90 * math.pi)
        ctx.stroke()

    if emotion == "hair_over_face" and not is_shadow:
        # Cabelo comprido caindo sobre a maior parte do rosto com um único olho pálido entrevisto
        ctx.set_source_rgb(*(c * 0.92 for c in hair_rgb))
        for sx_h, w_h, h_h in ((-34, 24, 72), (-14, 20, 76), (3, 12, 74), (24, 13, 72)):
            _rounded_rect(ctx, sx_h, -88, w_h, h_h, 6)
        ctx.fill()
        ctx.set_source_rgba(0.92, 0.95, 1.0, 0.90)
        ctx.arc(18 + look_offset * 0.4, -52, 4.2, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.06, 0.07, 0.10)
        ctx.arc(19 + look_offset * 0.4, -52, 1.8, 0, math.tau)
        ctx.fill()

    ctx.restore()  # fim cabeça

    # Coreografia do Braço da Frente + Objetos Narrativos na Mão!
    front_sh_ang = -stride * 0.38
    front_el_ang = -0.30
    if pose == "carry_basket":
        front_sh_ang, front_el_ang = -0.42, -0.88
    elif pose in ("fold_clothes", "sit_desk"):
        front_sh_ang = -0.46 + math.cos(t * 3.6) * 0.15
        front_el_ang = -0.84 + math.sin(t * 7.0) * 0.12
    elif pose == "step_back":
        front_sh_ang, front_el_ang = -0.72, -1.12
    elif pose == "hands_on_head":
        front_sh_ang, front_el_ang = -2.15 + math.cos(t * 9.0) * 0.06, -1.18
    elif pose == "rush_out":
        front_sh_ang, front_el_ang = -0.55, -0.95
    elif pose in ("sit_bench", "sit_couch"):
        front_sh_ang, front_el_ang = -0.20, -0.64
    elif pose in ("talk_gesture", "talk_hand"):
        front_sh_ang = -0.55 + math.sin(t * 4.2) * 0.24
        front_el_ang = -0.88 + math.cos(t * 4.2) * 0.18
    elif pose == "point_argue":
        front_sh_ang = -1.18 + math.sin(t * 5.5) * 0.08
        front_el_ang = -0.18
    elif pose == "arms_crossed":
        front_sh_ang, front_el_ang = -0.48, -1.42
    elif pose in ("hold_phone", "dual_phones") or prop in ("phone", "dual_phones"):
        front_sh_ang, front_el_ang = -0.68, -1.16
    elif pose == "hold_flashlight" or prop == "flashlight":
        front_sh_ang = -0.76 + math.sin(t * 1.9) * 0.14
        front_el_ang = -0.42
    elif pose == "hold_mug" or prop in ("mug", "wine_glass"):
        front_sh_ang = -0.52 + math.sin(t * 1.8) * 0.06
        front_el_ang = -1.04
    elif pose == "brush_teeth" or prop == "toothbrush":
        front_sh_ang = -1.15
        front_el_ang = -1.32 + math.sin(t * 14.0) * 0.14
    elif pose == "knock_door":
        front_sh_ang = -1.12
        front_el_ang = -0.68 + abs(math.sin(t * 11.0)) * 0.34
    elif pose == "shrug_judge":
        front_sh_ang = -0.48 - math.sin(t * 2.4) * 0.10
        front_el_ang = -1.16
    elif pose == "reach_claws":
        front_sh_ang = -1.42 + math.cos(t * 4.2) * 0.12
        front_el_ang = -0.22
    elif pose == "captive_floor":
        front_sh_ang = -0.72 + math.sin(t * 6.0) * 0.04
        front_el_ang = -0.74
    elif pose == "recline_headache":
        front_sh_ang = -2.18
        front_el_ang = -1.35
    elif pose == "peek_window":
        front_sh_ang = -1.12
        front_el_ang = -0.68
    elif pose == "play_piano":
        front_sh_ang = -0.68 + math.cos(t * 8.5) * 0.12
        front_el_ang = -0.78 + math.sin(t * 11.0) * 0.08
    elif pose == "read_paper" or prop in ("newspaper", "letter"):
        front_sh_ang = -0.66
        front_el_ang = -1.04
    elif pose == "kids_play":
        front_sh_ang = -1.65 - math.sin(t * 7.4) * 0.35
        front_el_ang = -0.62
    elif pose == "search_look":
        front_sh_ang = -0.36 + math.sin(t * 2.2) * 0.07
        front_el_ang = -1.18
    elif pose == "pack_items":
        front_sh_ang = -0.42 + abs(math.sin(t * 5.0)) * 0.28
        front_el_ang = -0.68
    if prop == "pizza_box":
        front_sh_ang, front_el_ang = -0.56, -0.96
    elif prop == "baby_bundle":
        front_sh_ang, front_el_ang = -0.60, -1.10

    ctx.save()
    ctx.translate(14, shoulder_y + 2)
    ctx.rotate(front_sh_ang)
    _capsule_limb(ctx, 78, 27, 21, coat_rgb)
    ctx.translate(0, 78)
    ctx.rotate(front_el_ang)
    _capsule_limb(ctx, 74, 21, 16, coat_rgb)
    ctx.translate(0, 74)

    # Renderização de Objetos de Cena (Props) alinhados à gravidade real!
    upright_ang = -(torso_lean + front_sh_ang + front_el_ang)
    if pose == "carry_basket" or prop == "basket":
        ctx.save()
        ctx.rotate(upright_ang)
        ctx.set_source_rgb(0.86, 0.88, 0.92)
        _rounded_rect(ctx, -24, -18, 84, 52, 12)
        ctx.fill()
        ctx.set_source_rgb(0.16, 0.68, 0.44)
        _rounded_rect(ctx, -14, -30, 62, 20, 10)
        ctx.fill()
        ctx.restore()
    elif (pose == "rush_out" and prop == "bag") or prop == "bag":
        ctx.save()
        ctx.rotate(upright_ang + math.sin(t * 7.0) * 0.08)
        ctx.set_source_rgb(0.22, 0.25, 0.34)
        _rounded_rect(ctx, -26, 4, 56, 62, 14)
        ctx.fill()
        ctx.set_source_rgba(0.14, 0.16, 0.22, 0.9)
        ctx.set_line_width(4.0)
        ctx.arc(2, 6, 14, math.pi, math.tau)
        ctx.stroke()
        ctx.restore()
    elif prop in ("phone", "dual_phones") or pose in ("hold_phone", "dual_phones"):
        # Smartphone erguido e inclinado naturalmente para os olhos do personagem
        ctx.save()
        ctx.rotate(upright_ang - 0.34)
        p_glow = cairo.RadialGradient(6, -18, 4, 6, -18, 76)
        p_glow.add_color_stop_rgba(0.0, 0.35, 0.85, 1.0, 0.38)
        p_glow.add_color_stop_rgba(1.0, 0.35, 0.85, 1.0, 0.0)
        ctx.set_source(p_glow)
        ctx.arc(6, -18, 76, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.07, 0.09, 0.13)
        _rounded_rect(ctx, -2, -32, 20, 36, 5)
        ctx.fill()
        ctx.set_source_rgb(0.32, 0.86, 1.0)
        _rounded_rect(ctx, 0.5, -29, 15, 30, 3)
        ctx.fill()
        ctx.restore()
    elif prop == "flashlight" or pose == "hold_flashlight":
        # Lanterna tática apontada horizontalmente p/ frente com varredura suave!
        ctx.save()
        ctx.rotate(upright_ang + math.sin(t * 1.9) * 0.10)
        ctx.set_source_rgb(0.22, 0.24, 0.28)
        _rounded_rect(ctx, -8, -8, 38, 16, 5)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.95, 0.72)
        ctx.arc(30, 0, 7, 0, math.tau)
        ctx.fill()
        beam = cairo.LinearGradient(30, 0, 440, 0)
        beam.add_color_stop_rgba(0.0, 1.0, 0.95, 0.74, 0.44)
        beam.add_color_stop_rgba(1.0, 1.0, 0.95, 0.74, 0.0)
        ctx.set_source(beam)
        ctx.move_to(30, -6)
        ctx.line_to(440, -125)
        ctx.line_to(440, 125)
        ctx.line_to(30, 6)
        ctx.close_path()
        ctx.fill()
        ctx.restore()
    elif prop == "mug" or pose == "hold_mug":
        # Caneca 100% vertical respeitando a gravidade!
        ctx.save()
        ctx.rotate(upright_ang)
        ctx.set_source_rgb(0.94, 0.91, 0.86)
        _rounded_rect(ctx, -4, -20, 28, 32, 6)
        ctx.fill()
        ctx.set_source_rgba(0.94, 0.91, 0.86, 0.95)
        ctx.set_line_width(3.5)
        ctx.arc(-4, -4, 8, 0.5 * math.pi, 1.5 * math.pi)
        ctx.stroke()
        ctx.set_source_rgba(0.95, 0.96, 1.0, 0.38)
        ctx.set_line_width(2.5)
        ctx.move_to(9, -24)
        ctx.line_to(9 + math.sin(t * 3.0) * 4, -42)
        ctx.stroke()
        ctx.restore()
    elif prop == "wine_glass":
        # Taça de vinho 100% vertical com líquido nivelado horizontalmente!
        ctx.save()
        ctx.rotate(upright_ang)
        ctx.set_source_rgba(0.88, 0.94, 1.0, 0.68)
        _rounded_rect(ctx, -2, -38, 22, 24, 9)
        ctx.fill()
        ctx.set_source_rgba(0.68, 0.10, 0.18, 0.92)
        _rounded_rect(ctx, 0.5, -27, 17, 12, 5)
        ctx.fill()
        ctx.set_source_rgba(0.88, 0.94, 1.0, 0.78)
        ctx.rectangle(7.5, -14, 3, 18)
        ctx.rectangle(1, 3, 16, 3)
        ctx.fill()
        ctx.restore()
    elif prop == "toothbrush" or pose == "brush_teeth":
        ctx.save()
        ctx.rotate(upright_ang - 0.15)
        ctx.set_source_rgb(0.20, 0.78, 0.92)
        _rounded_rect(ctx, -18, -4, 34, 6, 3)
        ctx.fill()
        ctx.set_source_rgb(0.96, 0.98, 1.0)
        _rounded_rect(ctx, -18, -9, 10, 6, 2)
        ctx.fill()
        ctx.restore()
    elif prop == "crowbar":
        ctx.save()
        ctx.rotate(upright_ang + 0.35)
        ctx.set_source_rgb(0.82, 0.18, 0.20)
        _rounded_rect(ctx, -4, -12, 10, 88, 4)
        _rounded_rect(ctx, -4, 68, 24, 10, 4)
        ctx.fill()
        ctx.restore()
    elif prop in ("newspaper", "letter") or pose == "read_paper":
        ctx.save()
        ctx.rotate(upright_ang - 0.18)
        pw_doc, ph_doc = (54, 66) if prop == "newspaper" else (38, 48)
        ctx.set_source_rgb(0.92, 0.90, 0.84)
        _rounded_rect(ctx, -6, -ph_doc * 0.65, pw_doc, ph_doc, 4)
        ctx.fill()
        ctx.set_source_rgba(0.18, 0.20, 0.24, 0.65)
        for ln_i in range(4):
            _rounded_rect(ctx, 2, -ph_doc * 0.50 + ln_i * 12, pw_doc - 16, 4, 2)
        ctx.fill()
        if prop == "newspaper":
            ctx.set_source_rgba(0.78, 0.16, 0.20, 0.82)
            _rounded_rect(ctx, 2, -ph_doc * 0.56, pw_doc - 16, 6, 2)
            ctx.fill()
        ctx.restore()
    elif pose == "captive_floor":
        # Algemas / amarras nos pulsos da vítima aprisionada
        ctx.save()
        ctx.rotate(upright_ang)
        ctx.set_source_rgb(0.52, 0.56, 0.62)
        _rounded_rect(ctx, -14, -8, 28, 12, 5)
        ctx.fill()
        ctx.restore()
    elif prop == "pizza_box":
        # Caixa de papelão de entrega de pizza nivelada nas mãos + vapor quente sutil
        ctx.save()
        ctx.rotate(upright_ang)
        ctx.set_source_rgb(0.76, 0.58, 0.36)
        _rounded_rect(ctx, -10, -10, 82, 18, 4)
        ctx.fill()
        ctx.set_source_rgb(0.84, 0.22, 0.20)
        _rounded_rect(ctx, 18, -10, 26, 6, 2)
        ctx.fill()
        ctx.set_source_rgba(0.95, 0.96, 1.0, 0.30)
        ctx.set_line_width(2.0)
        ctx.move_to(26, -15)
        ctx.line_to(26 + math.sin(t * 2.8) * 4, -30)
        ctx.stroke()
        ctx.restore()
    elif prop == "baby_bundle":
        # Embrulho suave de bebê no cobertor
        ctx.save()
        ctx.rotate(upright_ang)
        ctx.set_source_rgb(0.78, 0.86, 0.94)
        _rounded_rect(ctx, -12, -16, 54, 30, 14)
        ctx.fill()
        ctx.set_source_rgb(0.92, 0.78, 0.68)
        ctx.arc(32, -4, 9, 0, math.tau)
        ctx.fill()
        ctx.restore()

    ctx.set_source_rgb(*skin_rgb)
    ctx.arc(0, 0, 11.5, 0, math.tau)
    ctx.fill()
    ctx.restore()

    ctx.restore()
    ctx.restore()


def _draw_vignette_and_grain(ctx: cairo.Context, strength: float = 0.52) -> None:
    rad = cairo.RadialGradient(W * 0.5, H * 0.48, H * 0.24, W * 0.5, H * 0.5, H * 0.68)
    rad.add_color_stop_rgba(0.0, 0, 0, 0, 0.0)
    rad.add_color_stop_rgba(1.0, 0.02, 0.02, 0.04, strength)
    ctx.set_source(rad)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()


def _draw_snow_or_dust(ctx: cairo.Context, particles: np.ndarray, t: float, cam_x: float, mode: str = "snow") -> None:
    if mode == "rain":
        # Chuva forte inclinada (~12.5°): traços finos e alongados com profundidade sem poluir a legenda
        ctx.save()
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        tilt_rad = math.radians(12.5)
        sin_t = math.sin(tilt_rad)
        cos_t = math.cos(tilt_rad)
        for idx_p, (px, py, sz, spd, depth) in enumerate(particles):
            layer_d = max(0.38, min(1.55, float(depth)))
            fall_speed = (680.0 + float(spd) * 7.2) * layer_d
            wind_dx = fall_speed * (sin_t / cos_t)
            x = (float(px) - cam_x * layer_d - t * wind_dx) % (W + 120.0) - 60.0
            y = (float(py) + t * fall_speed) % (H + 90.0) - 45.0
            drop_len = (15.0 + float(sz) * 2.2) * (0.72 + 0.36 * layer_d)
            drop_len = max(14.0, min(32.0, drop_len))
            alpha = 0.14 + 0.24 * min(1.0, layer_d * 0.65)
            if y > H * 0.68:
                alpha *= 0.65
            ctx.set_source_rgba(0.68, 0.84, 0.98, alpha)
            ctx.set_line_width(1.05 + 0.55 * min(1.0, layer_d * 0.7))
            ctx.move_to(x, y)
            ctx.line_to(x - drop_len * sin_t, y + drop_len * cos_t)
            ctx.stroke()
            # Segunda sub-gota defasada para densidade realista de chuva forte
            if idx_p % 2 == 0:
                x2 = (x + 190.0) % (W + 120.0) - 60.0
                y2 = (y + H * 0.47) % (H + 90.0) - 45.0
                len2 = drop_len * 0.82
                ctx.set_source_rgba(0.64, 0.80, 0.96, alpha * 0.78)
                ctx.move_to(x2, y2)
                ctx.line_to(x2 - len2 * sin_t, y2 + len2 * cos_t)
                ctx.stroke()
        ctx.restore()
        return

    for px, py, sz, spd, depth in particles:
        x = (px - cam_x * depth + math.sin(t * 1.2 + py) * 18 * depth) % W
        y = (py + t * spd * depth) % H
        alpha = 0.18 + 0.32 * min(1.0, depth * 0.6)
        if mode == "snow":
            ctx.set_source_rgba(0.90, 0.95, 1.0, alpha)
        else:
            ctx.set_source_rgba(0.85, 0.88, 0.95, alpha * 0.45)
        ctx.arc(x, y, sz * depth, 0, math.tau)
        ctx.fill()


def _draw_washing_machine(ctx: cairo.Context, x: float, y: float, w: float, h: float, t: float, spinning: bool = True, dim: float = 1.0) -> None:
    grad = cairo.LinearGradient(x, y, x + w, y)
    grad.add_color_stop_rgb(0.0, 0.74 * dim, 0.78 * dim, 0.84 * dim)
    grad.add_color_stop_rgb(0.7, 0.84 * dim, 0.88 * dim, 0.93 * dim)
    grad.add_color_stop_rgb(1.0, 0.65 * dim, 0.70 * dim, 0.77 * dim)
    ctx.set_source(grad)
    _rounded_rect(ctx, x, y, w, h, 16)
    ctx.fill()

    # Painel de moedas/botões industrial
    ctx.set_source_rgb(0.50 * dim, 0.56 * dim, 0.64 * dim)
    _rounded_rect(ctx, x + 10, y + 12, w - 20, 34, 8)
    ctx.fill()
    ctx.set_source_rgb(0.22 * dim, 0.86 * dim, 0.62 * dim)
    ctx.arc(x + w - 26, y + 29, 4.5, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.88 * dim, 0.42 * dim, 0.36 * dim)
    ctx.arc(x + w - 42, y + 29, 4.5, 0, math.tau)
    ctx.fill()

    cx, cy = x + w * 0.5, y + h * 0.58
    r = w * 0.31
    ctx.set_source_rgb(0.36 * dim, 0.41 * dim, 0.50 * dim)
    ctx.arc(cx, cy, r + 9, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.09 * dim, 0.12 * dim, 0.18 * dim)
    ctx.arc(cx, cy, r, 0, math.tau)
    ctx.fill()

    if spinning:
        ctx.save()
        ctx.arc(cx, cy, r - 4, 0, math.tau)
        ctx.clip()
        ctx.translate(cx, cy)
        ctx.rotate(t * 3.5)
        ctx.set_source_rgb(0.16 * dim, 0.66 * dim, 0.44 * dim)
        ctx.arc(13, 8, r * 0.55, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.32 * dim, 0.48 * dim, 0.78 * dim)
        ctx.arc(-13, -10, r * 0.48, 0, math.tau)
        ctx.fill()
        ctx.restore()

    ctx.set_source_rgba(1, 1, 1, 0.13 * dim)
    ctx.arc(cx - r * 0.22, cy - r * 0.22, r * 0.45, 0, math.tau)
    ctx.fill()


# ==============================================================================
# ARQUITETURA UNIFICADA DA LAVANDERIA 24H (MESMA PLANTA EM TODAS AS CENAS!)
# ==============================================================================

def _draw_glass_24h_door(ctx: cairo.Context, x: float, y: float, w: float, h: float, dim: float = 1.0, show_exterior_snow: bool = True) -> None:
    """A MESMA porta dupla de vidro com esquadria azul-marinho e selo néon '24H' vista de fora e de dentro!"""
    # Vista da rua nevada lá fora através do vidro da porta
    ctx.set_source_rgb(0.04, 0.06, 0.12)
    _rounded_rect(ctx, x, y, w, h, 8)
    ctx.fill()

    if show_exterior_snow:
        # Calçada nevada e brilho de poste lá fora
        ctx.set_source_rgba(0.75, 0.85, 0.96, 0.16)
        ctx.rectangle(x + 8, y + h * 0.72, w - 16, h * 0.26)
        ctx.fill()
        glow = cairo.RadialGradient(x + w * 0.5, y + h * 0.28, 10, x + w * 0.5, y + h * 0.28, w * 0.6)
        glow.add_color_stop_rgba(0.0, 0.22, 0.78, 0.92, 0.22)
        glow.add_color_stop_rgba(1.0, 0.22, 0.78, 0.92, 0.0)
        ctx.set_source(glow)
        ctx.rectangle(x, y, w, h)
        ctx.fill()

    # Esquadria dupla de alumínio azul-petróleo escuro
    frame_col = (0.12 * dim, 0.20 * dim, 0.30 * dim)
    ctx.set_source_rgb(*frame_col)
    ctx.set_line_width(14)
    _rounded_rect(ctx, x + 7, y + 7, w - 14, h - 14, 6)
    ctx.stroke()
    # Divisória central das duas folhas de vidro
    ctx.rectangle(x + w * 0.5 - 6, y, 12, h)
    ctx.fill()

    # Barra anti-pânico / puxador horizontal prateado nas duas folhas
    ctx.set_source_rgb(0.66 * dim, 0.72 * dim, 0.78 * dim)
    _rounded_rect(ctx, x + 18, y + h * 0.53, w * 0.5 - 30, 12, 5)
    _rounded_rect(ctx, x + w * 0.5 + 12, y + h * 0.53, w * 0.5 - 30, 12, 5)
    ctx.fill()

    # Selo circular luminoso ciano '24H' no vidro superior!
    cx, cy = x + w * 0.5, y + h * 0.24
    ctx.set_source_rgba(0.10, 0.82, 0.92, 0.88 * min(1.0, dim + 0.25))
    ctx.arc(cx, cy, 34, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.04, 0.10, 0.16)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(24)
    ext = ctx.text_extents("24H")
    ctx.move_to(cx - ext.width * 0.5 - ext.x_bearing, cy - ext.height * 0.5 - ext.y_bearing)
    ctx.show_text("24H")


def _draw_unified_laundromat_interior(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    t: float,
    light_level: float,
    particles: np.ndarray,
    spinning_mask: tuple[bool, ...] = (True, True, False, True, False, False),
) -> None:
    """Desenha exatamente o MESMO salão da lavanderia (Shots 2, 3 e 5) com continuidade espacial absoluta!"""
    L = light_level

    # 1) Parede Superior Cinza-Azulada (y = 0 .. 940)
    wall = cairo.LinearGradient(0, 0, 0, 940)
    wall.add_color_stop_rgb(0.0, 0.11 * L, 0.16 * L, 0.22 * L)
    wall.add_color_stop_rgb(1.0, 0.17 * L, 0.24 * L, 0.31 * L)
    ctx.set_source(wall)
    ctx.rectangle(0, 0, W, floor_y)
    ctx.fill()

    # 2) Revestimento inferior de Azulejos Claros + Faixa Azul-Petróleo (y = 940 .. floor_y)
    tile_top = 935
    ctx.set_source_rgb(0.46 * L, 0.54 * L, 0.60 * L)
    ctx.rectangle(0, tile_top, W, floor_y - tile_top)
    ctx.fill()
    # Grade sutil de azulejos retangulares
    ctx.set_source_rgba(0.30 * L, 0.37 * L, 0.43 * L, 0.45)
    ctx.set_line_width(2)
    offset_tile = (-cam_x * 0.55) % 68
    for tx in np.arange(offset_tile - 68, W + 68, 68):
        ctx.move_to(float(tx), tile_top)
        ctx.line_to(float(tx), floor_y)
    for ty in range(tile_top + 36, int(floor_y), 36):
        ctx.move_to(0, ty)
        ctx.line_to(W, ty)
    ctx.stroke()
    # Faixa decorativa azul-petróleo da lavanderia
    ctx.set_source_rgb(0.12 * L, 0.52 * L, 0.62 * L)
    ctx.rectangle(0, tile_top - 14, W, 16)
    ctx.fill()

    # 3) Tubulação industrial aparente e calhas fluorescentes suspensas no teto
    ctx.set_source_rgb(0.22 * L, 0.28 * L, 0.35 * L)
    ctx.rectangle(0, 320, W, 16)
    ctx.fill()
    for fixture_world_x in (320, 880, 1420):
        fx = fixture_world_x - cam_x * 0.45
        # Hastes de suspensão
        ctx.set_source_rgb(0.28 * L, 0.33 * L, 0.40 * L)
        ctx.rectangle(fx - 120, 0, 6, 195)
        ctx.rectangle(fx + 114, 0, 6, 195)
        ctx.fill()
        # Halo luminoso
        glow = cairo.RadialGradient(fx, 205, 15, fx, 420, 520)
        glow.add_color_stop_rgba(0.0, 0.80, 0.96, 1.0, 0.26 * L)
        glow.add_color_stop_rgba(1.0, 0.80, 0.96, 1.0, 0.0)
        ctx.set_source(glow)
        ctx.rectangle(0, 0, W, 1050)
        ctx.fill()
        # Calha e tubo LED
        ctx.set_source_rgb(0.42 * L, 0.48 * L, 0.55 * L)
        _rounded_rect(ctx, fx - 165, 184, 330, 16, 5)
        ctx.fill()
        ctx.set_source_rgb(min(1.0, 0.92 * L + 0.08), min(1.0, 0.98 * L + 0.05), 1.0)
        _rounded_rect(ctx, fx - 152, 198, 304, 13, 6)
        ctx.fill()

    # 4) Esquerda do Salão (world_x = 45..315): A MESMA Porta Dupla de Vidro '24H' + Vitrine Lateral p/ Rua Nevada!
    door_screen_x = 55 - cam_x * 0.55
    _draw_glass_24h_door(ctx, door_screen_x, 545, 255, floor_y - 545, dim=L, show_exterior_snow=True)

    # Quadro de regras/preços + Relógio redondo de parede na alvenaria acima das máquinas!
    board_x = 420 - cam_x * 0.55
    ctx.set_source_rgb(0.20 * L, 0.27 * L, 0.34 * L)
    _rounded_rect(ctx, board_x, 535, 165, 220, 10)
    ctx.fill()
    ctx.set_source_rgb(0.82 * L, 0.88 * L, 0.92 * L)
    _rounded_rect(ctx, board_x + 14, 552, 137, 42, 6)
    ctx.fill()
    for line_i in range(4):
        ctx.set_source_rgba(0.70 * L, 0.78 * L, 0.84 * L, 0.65)
        _rounded_rect(ctx, board_x + 18, 612 + line_i * 30, 115, 12, 4)
        ctx.fill()

    # Relógio redondo da lavanderia na parede
    clk_x, clk_y = 720 - cam_x * 0.55, 595
    ctx.set_source_rgb(0.18 * L, 0.23 * L, 0.30 * L)
    ctx.arc(clk_x, clk_y, 52, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.88 * L, 0.91 * L, 0.95 * L)
    ctx.arc(clk_x, clk_y, 43, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.12, 0.15, 0.20)
    ctx.set_line_width(4)
    ctx.move_to(clk_x, clk_y)
    ctx.line_to(clk_x + 18, clk_y - 12)
    ctx.move_to(clk_x, clk_y)
    ctx.line_to(clk_x - 6, clk_y - 30)
    ctx.stroke()

    # Dispenser de sabão em pó na parede direita
    disp_x = 1245 - cam_x * 0.55
    ctx.set_source_rgb(0.16 * L, 0.44 * L, 0.58 * L)
    _rounded_rect(ctx, disp_x, 560, 120, 185, 12)
    ctx.fill()
    ctx.set_source_rgb(0.85 * L, 0.90 * L, 0.95 * L)
    _rounded_rect(ctx, disp_x + 18, 582, 84, 72, 6)
    ctx.fill()

    # 5) Fileira Contínua das 6 Máquinas Industriais encostadas na parede de azulejos!
    for m_i in range(6):
        mx = 355 + m_i * 212 - cam_x * 0.58
        spin = spinning_mask[m_i % len(spinning_mask)]
        _draw_washing_machine(ctx, mx, floor_y - 375, 194, 375, t + m_i * 0.8, spinning=spin, dim=L)

    # 6) Piso de ladrilho vinílico comercial com reflexo suave das máquinas
    floor_grad = cairo.LinearGradient(0, floor_y, 0, H)
    floor_grad.add_color_stop_rgb(0.0, 0.13 * L, 0.17 * L, 0.22 * L)
    floor_grad.add_color_stop_rgb(1.0, 0.07 * L, 0.09 * L, 0.13 * L)
    ctx.set_source(floor_grad)
    ctx.rectangle(0, floor_y, W, H - floor_y)
    ctx.fill()
    # Rodapé escuro + tapete da porta 24H
    ctx.set_source_rgb(0.22 * L, 0.28 * L, 0.35 * L)
    ctx.rectangle(0, floor_y, W, 10)
    ctx.fill()
    ctx.set_source_rgb(0.16 * L, 0.18 * L, 0.22 * L)
    _rounded_rect(ctx, door_screen_x + 10, floor_y + 14, 235, 22, 6)
    ctx.fill()


# ==============================================================================
# TRANSIÇÕES DE TEMPO, RELÓGIO GIRANDO, FLASHBACK & WHIP-PAN
# ==============================================================================

def _draw_time_transitions_and_fx(
    ctx: cairo.Context,
    lf: int,
    n_frames: int,
    scene_t: float,
    shot_cfg: dict,
) -> None:
    """Renderiza transições visuais ricas (Relógio girando, Badge de Tempo, Flashback Letterbox, Whip Streaks)."""
    is_flashback = bool(shot_cfg.get("flashback"))
    time_label = str(shot_cfg.get("time_label", "")).strip()
    clock_spin = bool(shot_cfg.get("clock_spin"))
    trans_in = str(shot_cfg.get("transition_in", "fade"))

    # 1) Tratamento de Flashback (Barras Letterbox + Scanlines sutis + Flash Frio na entrada!)
    if is_flashback:
        # Tinge levemente de azul-memória frio
        ctx.set_source_rgba(0.10, 0.20, 0.35, 0.12)
        ctx.rectangle(0, 0, W, H)
        ctx.fill()
        # Linhas sutis de memória
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.025)
        for sy in range(130, H - 130, 14):
            ctx.rectangle(0, sy, W, 2)
        ctx.fill()
        # Barras widescreen de cinema (115px topo e base)
        ctx.set_source_rgb(0.02, 0.02, 0.04)
        ctx.rectangle(0, 0, W, 118)
        ctx.rectangle(0, H - 118, W, 118)
        ctx.fill()
        # Flash branco-azulado de entrada e saída da memória!
        if lf < 8:
            ctx.set_source_rgba(0.82, 0.94, 1.0, ((8 - lf) / 8.0) * 0.78)
            ctx.rectangle(0, 0, W, H)
            ctx.fill()
        elif n_frames - 1 - lf < 5:
            ctx.set_source_rgba(0.82, 0.94, 1.0, ((5 - (n_frames - 1 - lf)) / 5.0) * 0.65)
            ctx.rectangle(0, 0, W, H)
            ctx.fill()

    # 2) Relógio Minimalista Girando os Ponteiros nas grandes passagens de tempo ("DUAS SEMANAS DEPOIS")!
    if clock_spin and scene_t < 0.92:
        p = scene_t / 0.92
        veil_alpha = math.sin(min(1.0, p) * math.pi) * 0.58
        ctx.set_source_rgba(0.02, 0.03, 0.06, veil_alpha)
        ctx.rectangle(0, 0, W, H)
        ctx.fill()

        # Relógio vetorial centralizado no terço médio-superior
        cx, cy = W * 0.5, 520.0
        scale_c = 0.85 + 0.15 * math.sin(p * math.pi)
        alpha_c = min(1.0, (1.0 - p) * 3.2) if p > 0.68 else min(1.0, p * 4.5)

        ctx.save()
        ctx.translate(cx, cy)
        ctx.scale(scale_c, scale_c)
        ctx.set_source_rgba(0.08, 0.10, 0.16, 0.92 * alpha_c)
        ctx.arc(0, 0, 96, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgba(0.86, 0.18, 0.26, 0.95 * alpha_c)
        ctx.set_line_width(6)
        ctx.arc(0, 0, 96, 0, math.tau)
        ctx.stroke()

        # Marcações das 12 horas
        ctx.set_source_rgba(0.85, 0.88, 0.95, 0.75 * alpha_c)
        ctx.set_line_width(3)
        for h_i in range(12):
            ang = h_i * (math.tau / 12.0)
            ctx.move_to(math.cos(ang) * 74, math.sin(ang) * 74)
            ctx.line_to(math.cos(ang) * 84, math.sin(ang) * 84)
        ctx.stroke()

        # Ponteiros girando rápido com desaceleração suave!
        ease_p = 1.0 - (1.0 - p) ** 2.6
        min_ang = -math.pi * 0.5 + ease_p * math.tau * 3.6
        hr_ang = -math.pi * 0.2 + ease_p * math.tau * 0.55
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_source_rgba(0.96, 0.98, 1.0, alpha_c)
        ctx.set_line_width(6)
        ctx.move_to(0, 0)
        ctx.line_to(math.cos(hr_ang) * 48, math.sin(hr_ang) * 48)
        ctx.stroke()
        ctx.set_source_rgba(0.92, 0.22, 0.30, alpha_c)
        ctx.set_line_width(4.5)
        ctx.move_to(0, 0)
        ctx.line_to(math.cos(min_ang) * 68, math.sin(min_ang) * 68)
        ctx.stroke()
        ctx.arc(0, 0, 6, 0, math.tau)
        ctx.fill()
        ctx.restore()

    # 3) Pílula Cinematográfica de Tempo (ex: "DUAS SEMANAS DEPOIS • 23:40")
    if time_label and 0.08 <= scene_t <= 2.65:
        tp = (scene_t - 0.08) / 2.57
        if tp < 0.14:
            a_lbl = tp / 0.14
            slide_y = -22.0 * (1.0 - a_lbl)
        elif tp > 0.84:
            a_lbl = (1.0 - tp) / 0.16
            slide_y = -14.0 * (1.0 - a_lbl)
        else:
            a_lbl = 1.0
            slide_y = 0.0

        ctx.save()
        ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(30)
        ext = ctx.text_extents(time_label)
        pw = ext.width + 92
        ph = 60
        px = (W - pw) * 0.5
        py = (145 if is_flashback else 210) + slide_y

        # Fundo vidro escuro + borda carmesim
        ctx.set_source_rgba(0.06, 0.07, 0.11, 0.88 * a_lbl)
        _rounded_rect(ctx, px, py, pw, ph, 30)
        ctx.fill()
        ctx.set_source_rgba(0.86, 0.18, 0.26, 0.90 * a_lbl)
        ctx.set_line_width(3)
        _rounded_rect(ctx, px, py, pw, ph, 30)
        ctx.stroke()

        # Mini ícone de relógio dentro da pílula
        icx, icy = px + 34, py + ph * 0.5
        ctx.set_line_width(2.8)
        ctx.arc(icx, icy, 13, 0, math.tau)
        ctx.stroke()
        ctx.move_to(icx, icy)
        ctx.line_to(icx, icy - 8)
        ctx.move_to(icx, icy)
        ctx.line_to(icx + 6, icy + 2)
        ctx.stroke()

        ctx.set_source_rgba(0.96, 0.97, 1.0, a_lbl)
        ctx.move_to(px + 60, py + ph * 0.5 - ext.height * 0.5 - ext.y_bearing)
        ctx.show_text(time_label)
        ctx.restore()

    # 4) Linhas cinéticas de Whip-Pan ou Fade curto nas pontas do plano
    if trans_in == "whip" and lf < 6:
        wp = (6 - lf) / 6.0
        ctx.set_source_rgba(0.75, 0.88, 1.0, 0.18 * wp)
        for wy_line in (360, 680, 980, 1320, 1580):
            _rounded_rect(ctx, 40, wy_line, 420 * wp, 8, 4)
            ctx.fill()
    elif not is_flashback and lf < 4:
        ctx.set_source_rgba(0.02, 0.02, 0.04, (4 - lf) / 4.8)
        ctx.rectangle(0, 0, W, H)
        ctx.fill()

    if not is_flashback and (n_frames - 1 - lf) < 3:
        ctx.set_source_rgba(0.02, 0.02, 0.04, (3 - (n_frames - 1 - lf)) / 4.2)
        ctx.rectangle(0, 0, W, H)
        ctx.fill()


# ==============================================================================
# OS 6 PLANOS DIRIGIDOS COM ARQUITETURA 100% CONSISTENTE
# ==============================================================================

def _render_shot_street_to_laundromat(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Shot 1: Fachada AMPLA e RICA de prédio comercial de tijolos de 2 andares em esquina nevada (porta 24H à esq + 3 vitrines panorâmicas mostrando o mesmo interior!)."""
    cam_x = -120.0 + 210.0 * prog
    zoom = 1.0 + 0.12 * prog

    ctx.save()
    ctx.translate(W * 0.5, H * 0.52)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.5, -H * 0.52)

    # Céu noturno de inverno
    sky = cairo.LinearGradient(0, 0, 0, H)
    sky.add_color_stop_rgb(0.0, 0.04, 0.06, 0.11)
    sky.add_color_stop_rgb(0.7, 0.08, 0.12, 0.21)
    ctx.set_source(sky)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    # Prédios distantes na rua lateral (Z=0.25)
    for bx, bw, bh in ((-130, 210, 820), (1120, 260, 760)):
        px = bx - cam_x * 0.25
        ctx.set_source_rgb(0.06, 0.08, 0.15)
        _rounded_rect(ctx, px, 1365 - bh, bw, bh, 8)
        ctx.fill()

    # --- GRANDE PRÉDIO COMERCIAL DE ESQUINA EM TIJOLOS ESCUROS (1240px de largura -> imponente!) ---
    bx = -40 - cam_x * 0.58
    bw = 1240
    floor_y = 1365
    b_top = 150

    # Alvenaria de tijolos aparentes noturnos
    ctx.set_source_rgb(0.15, 0.12, 0.14)
    _rounded_rect(ctx, bx, b_top, bw, floor_y - b_top, 10)
    ctx.fill()
    # Fiadas sutis de tijolinhos aparentes p/ riqueza de textura vetorial!
    ctx.set_source_rgba(0.09, 0.07, 0.09, 0.48)
    for row_y in range(b_top + 28, floor_y - 540, 28):
        ctx.rectangle(bx + 15, row_y, bw - 30, 3)
    ctx.fill()

    # Cornija de pedra no topo + neve acumulada
    ctx.set_source_rgb(0.22, 0.24, 0.30)
    _rounded_rect(ctx, bx - 14, b_top - 12, bw + 28, 34, 8)
    ctx.fill()
    ctx.set_source_rgb(0.84, 0.90, 0.97)
    _rounded_rect(ctx, bx - 10, b_top - 18, bw + 20, 12, 6)
    ctx.fill()

    # 2º Andar do prédio (4 janelas clássicas com peitoril nevado — mostra a escala real do edifício!)
    for w_idx in range(4):
        uwx = bx + 85 + w_idx * 285
        uwy = 260
        ctx.set_source_rgb(0.07, 0.09, 0.15)
        _rounded_rect(ctx, uwx, uwy, 175, 255, 10)
        ctx.fill()
        if w_idx == 2:
            ctx.set_source_rgba(0.95, 0.80, 0.48, 0.25)
            _rounded_rect(ctx, uwx + 10, uwy + 10, 155, 235, 6)
            ctx.fill()
        # Divisória da janela + neve no parapeito
        ctx.set_source_rgb(0.18, 0.21, 0.28)
        ctx.rectangle(uwx + 83, uwy, 8, 255)
        ctx.rectangle(uwx, uwy + 130, 175, 8)
        ctx.fill()
        ctx.set_source_rgb(0.82, 0.88, 0.96)
        _rounded_rect(ctx, uwx - 10, uwy + 250, 195, 16, 6)
        ctx.fill()

    # Tubulação externa lateral soltando vapor quente da lavanderia na noite fria!
    vent_x = bx + bw - 65
    ctx.set_source_rgb(0.28, 0.32, 0.38)
    ctx.rectangle(vent_x, 560, 26, 380)
    ctx.fill()
    for puff_i in range(3):
        py_puff = 535 - ((t * 38 + puff_i * 45) % 130)
        pa = max(0.0, 0.22 - (535 - py_puff) * 0.0016)
        ctx.set_source_rgba(0.82, 0.90, 0.96, pa)
        ctx.arc(vent_x + 13 + math.sin(t * 2 + puff_i) * 14, py_puff, 24 + puff_i * 8, 0, math.tau)
        ctx.fill()

    # Letreiro Comercial Luminoso Largo acima do Térreo (Ícone de tambor + luz néon ciano/branca)
    sign_y = 605
    ctx.set_source_rgb(0.08, 0.16, 0.24)
    _rounded_rect(ctx, bx + 40, sign_y, bw - 80, 92, 14)
    ctx.fill()
    ctx.set_source_rgb(0.16, 0.78, 0.90)
    ctx.set_line_width(5)
    _rounded_rect(ctx, bx + 46, sign_y + 6, bw - 92, 80, 11)
    ctx.stroke()
    # Emblema luminoso de máquina/bolhas + "LAVANDERIA • 24H"
    ctx.arc(bx + 115, sign_y + 46, 26, 0, math.tau)
    ctx.stroke()
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(40)
    ctx.set_source_rgb(0.90, 0.98, 1.0)
    ctx.move_to(bx + 165, sign_y + 61)
    ctx.show_text("LAVANDERIA  •  24 HORAS")

    # --- TÉRREO DA FACHADA: PORTA DUPLA '24H' À ESQUERDA + 3 GRANDES VITRINES PANORÂMICAS À DIREITA! ---
    # 1) Porta dupla de vidro 24H à esquerda (IDÊNTICA à vista por dentro nos Shots 2 e 5!)
    door_x = bx + 55
    _draw_glass_24h_door(ctx, door_x, 815, 235, floor_y - 815, dim=1.0, show_exterior_snow=False)

    # 2) As 3 Grandes Vitrines Panorâmicas mostrando o EXATO MESMO SALÃO lá dentro!
    win_x = bx + 320
    win_w = 830
    win_y = 815
    win_h = floor_y - 815

    ctx.save()
    _rounded_rect(ctx, win_x, win_y, win_w, win_h, 10)
    ctx.clip()
    # Parede interna + azulejos + faixa azul-petróleo lá dentro!
    ctx.set_source_rgb(0.24, 0.34, 0.42)
    ctx.rectangle(win_x, win_y, win_w, 225)
    ctx.fill()
    ctx.set_source_rgb(0.62, 0.72, 0.78)
    ctx.rectangle(win_x, win_y + 225, win_w, win_h - 225)
    ctx.fill()
    ctx.set_source_rgb(0.14, 0.58, 0.68)
    ctx.rectangle(win_x, win_y + 218, win_w, 12)
    ctx.fill()
    # Luminárias fluorescentes acesas no teto lá dentro
    ctx.set_source_rgb(0.95, 1.0, 1.0)
    _rounded_rect(ctx, win_x + 90, win_y + 26, 240, 12, 6)
    _rounded_rect(ctx, win_x + 480, win_y + 26, 240, 12, 6)
    ctx.fill()
    # Relógio redondo na parede lá dentro!
    ctx.set_source_rgb(0.90, 0.94, 0.98)
    ctx.arc(win_x + 410, win_y + 115, 28, 0, math.tau)
    ctx.fill()
    # Fileira das 5 máquinas industriais girando lá no fundo!
    for m_i in range(5):
        _draw_washing_machine(ctx, win_x + 28 + m_i * 160, floor_y - 295, 145, 290, t + m_i, spinning=(m_i in (0, 1, 3)))
    # A bancada de dobrar roupas no meio do salão vista através da vitrine!
    ctx.set_source_rgb(0.82, 0.86, 0.90)
    _rounded_rect(ctx, win_x + 190, floor_y - 135, 310, 18, 6)
    ctx.fill()
    ctx.restore()

    # Esquadrias metálicas dividindo as 3 vitrines panorâmicas + neve acumulada no peitoril
    ctx.set_source_rgb(0.12, 0.20, 0.30)
    ctx.set_line_width(12)
    _rounded_rect(ctx, win_x, win_y, win_w, win_h, 10)
    ctx.stroke()
    ctx.rectangle(win_x + win_w / 3.0 - 6, win_y, 12, win_h)
    ctx.rectangle(win_x + 2.0 * win_w / 3.0 - 6, win_y, 12, win_h)
    ctx.fill()
    ctx.set_source_rgb(0.84, 0.90, 0.97)
    _rounded_rect(ctx, win_x - 6, floor_y - 16, win_w + 12, 14, 5)
    ctx.fill()

    # Toldo comercial listrado (azul-marinho e ciano) sobre toda a fachada com neve no topo!
    awn_y = 720
    awn_w = bw - 60
    n_stripes = 12
    sw_stripe = awn_w / n_stripes
    for s_i in range(n_stripes):
        sx = bx + 30 + s_i * sw_stripe
        ctx.set_source_rgb(*(0.11, 0.36, 0.50) if s_i % 2 == 0 else (0.18, 0.56, 0.70))
        ctx.move_to(sx, awn_y)
        ctx.line_to(sx + sw_stripe + 1, awn_y)
        ctx.line_to(sx + sw_stripe + 6, awn_y + 88)
        ctx.line_to(sx - 5, awn_y + 88)
        ctx.close_path()
        ctx.fill()
        # Borda ondulada clássica do toldo
        ctx.arc(sx + sw_stripe * 0.5, awn_y + 88, sw_stripe * 0.52, 0, math.pi)
        ctx.fill()
    # Camada de neve branca no topo do toldo
    ctx.set_source_rgb(0.88, 0.93, 0.98)
    _rounded_rect(ctx, bx + 28, awn_y - 8, awn_w + 4, 16, 8)
    ctx.fill()

    # Luz quente/ciano da vitrine derramando na calçada nevada
    spill = cairo.LinearGradient(win_x, floor_y, win_x, floor_y + 230)
    spill.add_color_stop_rgba(0.0, 0.65, 0.92, 1.0, 0.32)
    spill.add_color_stop_rgba(1.0, 0.65, 0.92, 1.0, 0.0)
    ctx.set_source(spill)
    ctx.move_to(door_x, floor_y)
    ctx.line_to(win_x + win_w, floor_y)
    ctx.line_to(win_x + win_w + 140, floor_y + 230)
    ctx.line_to(door_x - 100, floor_y + 230)
    ctx.close_path()
    ctx.fill()

    # Calçada escura com meio-fio nevado
    ctx.set_source_rgb(0.09, 0.12, 0.18)
    ctx.rectangle(-250, floor_y, W + 500, H - floor_y + 250)
    ctx.fill()
    ctx.set_source_rgb(0.75, 0.82, 0.90)
    ctx.rectangle(-250, floor_y, W + 500, 10)
    ctx.fill()

    # Protagonista chegando pela calçada rumo à porta dupla 24H carregando o cesto com o suéter verde!
    hero_x = 760 - 440 * prog - cam_x * 0.72
    _draw_stylized_rig(
        ctx,
        x=hero_x,
        foot_y=floor_y + 52,
        scale=0.90,
        facing=-1,
        coat_rgb=(0.24, 0.34, 0.52),
        pants_rgb=(0.12, 0.15, 0.22),
        hair_style="long",
        pose="carry_basket",
        emotion="calm",
        t=t,
    )

    # Poste de rua em primeiro plano passando na frente da lente (Z=1.6)
    fg_pole_x = 960 - cam_x * 1.65
    ctx.set_source_rgba(0.03, 0.04, 0.08, 0.92)
    _rounded_rect(ctx, fg_pole_x, -120, 70, H + 240, 20)
    ctx.fill()

    ctx.restore()
    _draw_snow_or_dust(ctx, particles, t, cam_x, mode="snow")
    _draw_vignette_and_grain(ctx, 0.48)


def _render_shot_laundromat_interior_first_meet(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Shot 2: Salão unificado da lavanderia (porta 24H à esq, azulejos, relógio, máquinas girando e o homem sentado no banco observando)."""
    # Whip-pan suave na entrada se aplicável + travelling lento
    whip_dx = 160.0 * ((1.0 - min(1.0, prog * 6.0)) ** 3)
    cam_x = 40.0 + 130.0 * prog - whip_dx
    floor_y = 1365

    _draw_unified_laundromat_interior(ctx, cam_x, floor_y, t, light_level=1.0, particles=particles)

    # Banco metálico de espera à direita onde o homem mais velho está sentado observando!
    bench_x = 820 - cam_x * 0.78
    ctx.set_source_rgb(0.32, 0.38, 0.46)
    _rounded_rect(ctx, bench_x, floor_y - 92, 230, 18, 7)
    ctx.rectangle(bench_x + 24, floor_y - 74, 14, 86)
    ctx.rectangle(bench_x + 192, floor_y - 74, 14, 86)
    ctx.fill()

    _draw_stylized_rig(
        ctx,
        x=bench_x + 115,
        foot_y=floor_y + 22,
        scale=0.95,
        facing=-1,
        coat_rgb=(0.30, 0.32, 0.36),
        pants_rgb=(0.14, 0.15, 0.18),
        hair_rgb=(0.52, 0.54, 0.58),
        hair_style="short",
        pose="sit_bench",
        emotion="smirk",
        t=t,
        look_offset=2.0,
    )

    # Protagonista de suéter verde cuidando das roupas junto às máquinas e à bancada
    _draw_stylized_rig(
        ctx,
        x=430 - cam_x * 0.85,
        foot_y=floor_y + 44,
        scale=0.96,
        facing=1,
        coat_rgb=(0.16, 0.58, 0.40),
        pants_rgb=(0.14, 0.17, 0.25),
        hair_style="long",
        pose="fold_clothes",
        emotion="calm",
        t=t,
    )

    # Mesa comprida de dobrar roupas no mesmo lugar do salão!
    tx = 350 - cam_x * 0.90
    ty = 1190
    ctx.set_source_rgb(0.80, 0.84, 0.89)
    _rounded_rect(ctx, tx, ty, 350, 22, 8)
    ctx.fill()
    ctx.set_source_rgb(0.46, 0.52, 0.60)
    ctx.rectangle(tx + 24, ty + 22, 16, 200)
    ctx.rectangle(tx + 310, ty + 22, 16, 200)
    ctx.fill()

    _draw_snow_or_dust(ctx, particles, t, cam_x, mode="dust")
    _draw_vignette_and_grain(ctx, 0.44)


def _render_shot_green_sweater_table(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Shot 3 (Duas semanas depois): EXATAMENTE O MESMO SALÃO e A MESMA MESA, com câmera mais próxima no suéter verde!"""
    zoom = 1.08 + 0.18 * prog
    cam_x = 180.0 + 45.0 * prog
    floor_y = 1365

    ctx.save()
    ctx.translate(W * 0.5, H * 0.58)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.5, -H * 0.58)

    _draw_unified_laundromat_interior(
        ctx,
        cam_x,
        floor_y,
        t,
        light_level=0.80,
        particles=particles,
        spinning_mask=(False, True, False, False, False, False),
    )

    # Homem caminhando silenciosamente da direita até encostar atrás dela na mesa!
    approach = min(1.0, prog * 1.45)
    stalker_x = 940 - 250 * approach - cam_x * 0.72
    _draw_stylized_rig(
        ctx,
        x=stalker_x,
        foot_y=floor_y + 34,
        scale=1.00,
        facing=-1,
        coat_rgb=(0.24, 0.26, 0.30),
        pants_rgb=(0.11, 0.12, 0.15),
        hair_rgb=(0.48, 0.50, 0.54),
        hair_style="short",
        pose="walk" if approach < 0.98 else "stand_watch",
        emotion="smirk",
        t=t,
        look_offset=3.0,
    )

    # Protagonista diante da mesa
    _draw_stylized_rig(
        ctx,
        x=515 - cam_x * 0.80,
        foot_y=floor_y + 44,
        scale=0.98,
        facing=1,
        coat_rgb=(0.26, 0.34, 0.48),
        pants_rgb=(0.12, 0.15, 0.22),
        hair_style="long",
        pose="fold_clothes" if prog < 0.45 else "stand_watch",
        emotion="calm" if prog < 0.42 else "uneasy",
        t=t if prog < 0.45 else 0.2,
    )

    # A MESMA bancada de dobrar roupas + Pilha com o SUÉTER VERDE no topo!
    tx = 420 - cam_x * 0.85
    ty = 1185
    ctx.set_source_rgb(0.78, 0.82, 0.87)
    _rounded_rect(ctx, tx, ty, 370, 24, 9)
    ctx.fill()
    ctx.set_source_rgb(0.45, 0.50, 0.58)
    ctx.rectangle(tx + 26, ty + 24, 17, 215)
    ctx.rectangle(tx + 327, ty + 24, 17, 215)
    ctx.fill()

    ctx.set_source_rgb(0.85, 0.87, 0.92)
    _rounded_rect(ctx, tx + 105, ty - 25, 160, 25, 8)
    ctx.fill()
    ctx.set_source_rgb(0.32, 0.44, 0.64)
    _rounded_rect(ctx, tx + 100, ty - 50, 170, 25, 8)
    ctx.fill()
    sw_grad = cairo.LinearGradient(tx + 95, ty - 86, tx + 275, ty - 50)
    sw_grad.add_color_stop_rgb(0.0, 0.12, 0.56, 0.36)
    sw_grad.add_color_stop_rgb(1.0, 0.20, 0.76, 0.48)
    ctx.set_source(sw_grad)
    _rounded_rect(ctx, tx + 98, ty - 84, 174, 35, 11)
    ctx.fill()

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.55)


def _render_shot_stalking_flashback_parallax(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Shot 4 (Flashback): Ela andando de suéter verde pela rua enquanto a silhueta escura a observa em 1º plano 2.5D!"""
    cam_x = -150.0 + 300.0 * prog

    sky = cairo.LinearGradient(0, 0, 0, H)
    sky.add_color_stop_rgb(0.0, 0.07, 0.10, 0.17)
    sky.add_color_stop_rgb(1.0, 0.16, 0.22, 0.31)
    ctx.set_source(sky)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    floor_y = 1320
    for i in range(6):
        bx = -120 + i * 240 - cam_x * 0.40
        bh = 560 + (i % 3) * 120
        ctx.set_source_rgb(0.11, 0.15, 0.23)
        _rounded_rect(ctx, bx, floor_y - bh, 198, bh, 12)
        ctx.fill()
        for wy in range(int(floor_y - bh + 48), int(floor_y - 90), 74):
            for wx_off in (32, 92, 142):
                if (i + wy + wx_off) % 3 != 0:
                    ctx.set_source_rgba(0.95, 0.82, 0.55, 0.35)
                    _rounded_rect(ctx, bx + wx_off, wy, 24, 34, 5)
                    ctx.fill()

    for lx_base in (220, 680):
        lx = lx_base - cam_x * 0.52
        ctx.set_source_rgb(0.24, 0.29, 0.38)
        ctx.rectangle(lx - 5, floor_y - 390, 10, 390)
        _rounded_rect(ctx, lx - 6, floor_y - 398, 68, 14, 6)
        ctx.fill()
        cone = cairo.LinearGradient(lx + 28, floor_y - 384, lx + 28, floor_y)
        cone.add_color_stop_rgba(0.0, 0.95, 0.85, 0.62, 0.22)
        cone.add_color_stop_rgba(1.0, 0.95, 0.85, 0.62, 0.0)
        ctx.set_source(cone)
        ctx.move_to(lx + 28, floor_y - 384)
        ctx.line_to(lx - 90, floor_y)
        ctx.line_to(lx + 150, floor_y)
        ctx.close_path()
        ctx.fill()

    ctx.set_source_rgb(0.09, 0.12, 0.18)
    ctx.rectangle(0, floor_y, W, H - floor_y)
    ctx.fill()
    ctx.set_source_rgb(0.20, 0.25, 0.34)
    ctx.rectangle(0, floor_y, W, 10)
    ctx.fill()

    _draw_stylized_rig(
        ctx,
        x=370 + prog * 150 - cam_x * 0.55,
        foot_y=floor_y + 24,
        scale=0.86,
        facing=1,
        coat_rgb=(0.17, 0.68, 0.44),
        pants_rgb=(0.12, 0.15, 0.22),
        hair_style="long",
        pose="walk",
        emotion="calm",
        t=t,
    )

    fg_x = 760 - cam_x * 1.25
    ctx.set_source_rgb(0.03, 0.04, 0.07)
    _rounded_rect(ctx, fg_x + 95, -50, 290, H + 100, 30)
    ctx.fill()

    _draw_stylized_rig(
        ctx,
        x=fg_x,
        foot_y=1690,
        scale=1.55,
        facing=-1,
        hair_style="silhouette",
        pose="stand_watch",
        emotion="shadow_eyes",
        t=t,
        look_offset=-3.0,
    )

    _draw_snow_or_dust(ctx, particles, t, cam_x, mode="snow")
    _draw_vignette_and_grain(ctx, 0.60)


def _render_shot_flicker_panic_escape(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Shot 5: EXATAMENTE O MESMO SALÃO (câmera acompanha ela correndo da bancada para a MESMA porta dupla de vidro '24H' à esquerda!)."""
    flicker = 0.52 if (0.24 < prog < 0.30 or 0.56 < prog < 0.61) else 0.82
    # A câmera faz pan para a esquerda (cam_x diminui de 160 -> -20) enquadrando a porta dupla 24H da entrada!
    cam_x = 160.0 - 180.0 * prog
    floor_y = 1365

    _draw_unified_laundromat_interior(
        ctx,
        cam_x,
        floor_y,
        t,
        light_level=flicker,
        particles=particles,
        spinning_mask=(False, False, False, False, False, False),
    )

    # A mesma mesa de dobrar roupas agora vazia (pois ela jogou tudo na bolsa!)
    tx = 420 - cam_x * 0.85
    ty = 1185
    ctx.set_source_rgb(0.76 * flicker, 0.80 * flicker, 0.85 * flicker)
    _rounded_rect(ctx, tx, ty, 350, 22, 8)
    ctx.fill()
    ctx.set_source_rgb(0.45 * flicker, 0.50 * flicker, 0.58 * flicker)
    ctx.rectangle(tx + 24, ty + 22, 16, 205)
    ctx.rectangle(tx + 310, ty + 22, 16, 205)
    ctx.fill()

    # O homem parado junto à mesa observando ela fugir com um sorriso perturbador
    _draw_stylized_rig(
        ctx,
        x=780 - cam_x * 0.75,
        foot_y=floor_y + 38,
        scale=1.00,
        facing=-1,
        coat_rgb=(0.24 * flicker, 0.26 * flicker, 0.30 * flicker),
        pants_rgb=(0.10, 0.11, 0.14),
        hair_rgb=(0.48, 0.50, 0.54),
        hair_style="short",
        pose="stand_watch",
        emotion="smirk",
        t=t,
    )

    # Protagonista recua da mesa e corre direto para a porta dupla de vidro '24H' à esquerda!
    if prog < 0.32:
        hx = 510 - 50 * (prog / 0.32) - cam_x * 0.80
        _draw_stylized_rig(
            ctx,
            x=hx,
            foot_y=floor_y + 46,
            scale=0.98,
            facing=1,
            coat_rgb=(0.26 * flicker, 0.34 * flicker, 0.48 * flicker),
            pants_rgb=(0.12, 0.15, 0.22),
            hair_style="long",
            pose="step_back",
            emotion="terrified",
            t=t,
        )
    else:
        escape_p = (prog - 0.32) / 0.68
        hx = (460 - 310 * escape_p) - cam_x * 0.62
        _draw_stylized_rig(
            ctx,
            x=hx,
            foot_y=floor_y + 46,
            scale=0.98,
            facing=-1,
            coat_rgb=(0.26 * flicker, 0.34 * flicker, 0.48 * flicker),
            pants_rgb=(0.12, 0.15, 0.22),
            hair_style="long",
            pose="rush_out",
            emotion="terrified",
            t=t,
        )

    _draw_vignette_and_grain(ctx, 0.60)


def _render_shot_apartment_window_crane_down(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Shot 6: Grua 2.5D pela fachada detalhada do prédio residencial até a esquina nevada com a silhueta sob o poste!"""
    smooth_p = prog * prog * (3.0 - 2.0 * prog)
    cam_y = 1040.0 * smooth_p

    sky = cairo.LinearGradient(0, -cam_y, 0, 3100 - cam_y)
    sky.add_color_stop_rgb(0.0, 0.03, 0.04, 0.09)
    sky.add_color_stop_rgb(1.0, 0.08, 0.11, 0.19)
    ctx.set_source(sky)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    bg_y = -cam_y * 0.45
    ctx.set_source_rgb(0.06, 0.08, 0.14)
    _rounded_rect(ctx, -40, 320 + bg_y, 320, 2400, 12)
    _rounded_rect(ctx, 820, 440 + bg_y, 320, 2300, 12)
    ctx.fill()

    wy = -cam_y
    ctx.set_source_rgb(0.12, 0.14, 0.20)
    _rounded_rect(ctx, 155, 80 + wy, 770, 2310, 14)
    ctx.fill()

    # Linhas horizontais de andares e cornijas de pedra na fachada residencial
    ctx.set_source_rgba(0.18, 0.22, 0.30, 0.55)
    for ledge_y in (460 + wy, 1080 + wy, 1760 + wy):
        _rounded_rect(ctx, 145, ledge_y, 790, 16, 6)
    ctx.fill()

    # Janelas apagadas com peitoril nevado nos outros apartamentos
    for other_wy in (590 + wy, 1220 + wy):
        for other_wx in (215, 705):
            ctx.set_source_rgb(0.06, 0.08, 0.14)
            _rounded_rect(ctx, other_wx, other_wy, 140, 240, 8)
            ctx.fill()
            ctx.set_source_rgb(0.78, 0.85, 0.94)
            _rounded_rect(ctx, other_wx - 8, other_wy + 236, 156, 12, 5)
            ctx.fill()

    # Janela central iluminada da protagonista
    win_x, win_y, win_w, win_h = 395, 560 + wy, 290, 390
    w_glow = cairo.RadialGradient(540, win_y + 195, 30, 540, win_y + 195, 340)
    w_glow.add_color_stop_rgba(0.0, 1.0, 0.84, 0.52, 0.35)
    w_glow.add_color_stop_rgba(1.0, 1.0, 0.84, 0.52, 0.0)
    ctx.set_source(w_glow)
    ctx.rectangle(155, win_y - 160, 770, 720)
    ctx.fill()

    ctx.set_source_rgb(0.96, 0.82, 0.54)
    _rounded_rect(ctx, win_x, win_y, win_w, win_h, 12)
    ctx.fill()

    ctx.save()
    _rounded_rect(ctx, win_x, win_y, win_w, win_h, 12)
    ctx.clip()
    _draw_stylized_rig(
        ctx,
        x=540,
        foot_y=win_y + 520,
        scale=0.84,
        facing=-1,
        coat_rgb=(0.20, 0.26, 0.38),
        hair_style="long",
        pose="stand_watch",
        emotion="terrified",
        t=t,
    )
    ctx.set_source_rgba(0.12, 0.15, 0.22, 0.32)
    for by_line in range(int(win_y + 25), int(win_y + win_h), 36):
        ctx.rectangle(win_x, by_line, win_w, 5)
    ctx.fill()
    ctx.set_source_rgb(0.18, 0.22, 0.30)
    ctx.rectangle(win_x + win_w * 0.5 - 5, win_y, 10, win_h)
    ctx.rectangle(win_x, win_y + win_h * 0.52, win_w, 10)
    ctx.fill()
    ctx.restore()
    ctx.set_source_rgb(0.82, 0.88, 0.96)
    _rounded_rect(ctx, win_x - 10, win_y + win_h - 4, win_w + 20, 14, 5)
    ctx.fill()

    # Marquise e porta do hall residencial no térreo
    ctx.set_source_rgb(0.18, 0.22, 0.30)
    _rounded_rect(ctx, 415, 1995 + wy, 250, 26, 8)
    ctx.fill()
    ctx.set_source_rgb(0.06, 0.08, 0.13)
    _rounded_rect(ctx, 450, 2021 + wy, 180, 369, 8)
    ctx.fill()

    # Rua lá embaixo
    street_y = 2390 + wy
    ctx.set_source_rgb(0.07, 0.09, 0.14)
    ctx.rectangle(0, street_y, W, 900)
    ctx.fill()
    ctx.set_source_rgb(0.75, 0.82, 0.90)
    ctx.rectangle(0, street_y, W, 10)
    ctx.fill()

    # Poste alto realista + cone vermelho/âmbar + silhueta imóvel olhando pra cima!
    lamp_x = 785
    ctx.set_source_rgb(0.24, 0.28, 0.36)
    ctx.rectangle(lamp_x - 7, street_y - 680, 14, 690)
    _rounded_rect(ctx, lamp_x - 135, street_y - 690, 150, 20, 9)
    ctx.fill()

    cone = cairo.LinearGradient(lamp_x - 85, street_y - 670, lamp_x - 85, street_y + 45)
    cone.add_color_stop_rgba(0.0, 0.90, 0.28, 0.34, 0.38)
    cone.add_color_stop_rgba(1.0, 0.90, 0.28, 0.34, 0.0)
    ctx.set_source(cone)
    ctx.move_to(lamp_x - 85, street_y - 670)
    ctx.line_to(lamp_x - 320, street_y + 45)
    ctx.line_to(lamp_x + 150, street_y + 45)
    ctx.close_path()
    ctx.fill()

    _draw_stylized_rig(
        ctx,
        x=lamp_x - 85,
        foot_y=street_y + 38,
        scale=0.88,
        facing=-1,
        hair_style="silhouette",
        pose="stand_watch",
        emotion="shadow_eyes",
        t=t,
        look_offset=-2.0,
    )

    _draw_snow_or_dust(ctx, particles, t, cam_y * 0.2, mode="snow")
    _draw_vignette_and_grain(ctx, 0.60)


SHOT_DISPATCH = {
    "street_to_laundromat": _render_shot_street_to_laundromat,
    "laundromat_first_meet": _render_shot_laundromat_interior_first_meet,
    "green_sweater_table": _render_shot_green_sweater_table,
    "stalking_parallax": _render_shot_stalking_flashback_parallax,
    "flicker_panic_escape": _render_shot_flicker_panic_escape,
    "window_crane_down": _render_shot_apartment_window_crane_down,
}

FALLBACK_SEQUENCE = [
    "street_to_laundromat",
    "laundromat_first_meet",
    "green_sweater_table",
    "stalking_parallax",
    "flicker_panic_escape",
    "window_crane_down",
]


def _auto_enrich_shot_cfg(
    narration: str,
    scene_idx: int,
    channel_key: str,
    base_cfg: dict,
    action_beat: str = "",
    env_changed: bool = False,
) -> dict:
    """Enriquece automaticamente passagens de tempo e flashbacks com total coerência narrativa."""
    cfg = dict(base_cfg)
    low = narration.lower()
    if action_beat == "memory_flashback_friends":
        cfg.setdefault("flashback", True)
        cfg.setdefault("time_label", "FLASHBACK  •  2 MESES ATRÁS")
        return cfg

    if "time_label" not in cfg:
        if "duas semanas depois" in low:
            cfg["time_label"] = "DUAS SEMANAS DEPOIS"
            cfg.setdefault("clock_spin", True)
        elif "por mais 8 meses" in low or "em alguns meses" in low:
            cfg["time_label"] = "MESES DEPOIS"
            cfg.setdefault("clock_spin", True)
        elif "mesma semana" in low or "alguns dias depois" in low:
            cfg["time_label"] = "ALGUNS DIAS DEPOIS"
        elif "dia seguinte" in low or "amanhecer" in low or "naquela manhã" in low:
            cfg["time_label"] = "PELA MANHÃ  •  06:00"
        elif "voltei pra casa" in low or "voltei para casa" in low:
            cfg["time_label"] = "MAIS TARDE  •  EM CASA"
        elif "4 da manhã" in low or "quatro da manhã" in low or "madrugada" in low:
            cfg["time_label"] = "DE MADRUGADA  •  04:00"
            if scene_idx > 1:
                cfg.setdefault("clock_spin", True)
        elif "século" in low or "reza a lenda" in low or "ex-noiva" in low or "ex noiva" in low:
            cfg["time_label"] = "MEMÓRIA  •  PASSADO"
            cfg.setdefault("flashback", True)
        elif "sétimo andar" in low and scene_idx >= 5:
            cfg["time_label"] = "DESCIDA  •  7º ANDAR"
    if (scene_idx in (2, 4, 5) or env_changed) and "transition_in" not in cfg and not cfg.get("clock_spin") and not cfg.get("flashback"):
        cfg["transition_in"] = "whip"
    return cfg


def save_directives_25d_manifest(
    directives: list,
    work_dir: Path,
    story_id: str,
    channel_key: str,
) -> Path:
    """Persiste as diretivas 2.5D geradas (`directives_25d.json`) na pasta do vídeo para auditoria."""
    work_dir.mkdir(parents=True, exist_ok=True)
    out_path = work_dir / "directives_25d.json"
    payload = {
        "story_id": story_id,
        "channel_key": channel_key,
        "directives": [asdict(d) for d in directives],
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def render_flat25d_slideshow(
    script: AdaptedScript,
    scene_durations: list[float],
    audio_path: Path,
    out_slideshow_mp4: Path,
    ffmpeg_bin: str,
    channel_key: str = "terror",
) -> Path:
    """Renderiza cenas 2.5D dirigidas em 1080x1920 nativo onde cada cena encena seu trecho da história."""
    from src.flat25d_channels import EXTRA_SHOT_DISPATCH
    from src.story_director import (
        build_story_cast,
        plan_story_directives,
        render_directed_scene_frame,
    )

    all_shots = {**SHOT_DISPATCH, **EXTRA_SHOT_DISPATCH}
    story_cast = build_story_cast(script, channel_key)
    directives = plan_story_directives(script, channel_key)
    save_directives_25d_manifest(
        directives,
        out_slideshow_mp4.parent,
        story_id=script.story_id,
        channel_key=channel_key,
    )

    seed_val = sum(ord(c) * (i + 1) for i, c in enumerate(script.story_id or "42")) % 100_000
    rng = np.random.default_rng(seed_val)
    particles = np.column_stack(
        [
            rng.uniform(0, W, 55),
            rng.uniform(0, H, 55),
            rng.uniform(2.2, 5.2, 55),
            rng.uniform(38.0, 92.0, 55),
            rng.uniform(0.45, 1.55, 55),
        ]
    )

    cmd = [
        ffmpeg_bin,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgra",
        "-s",
        f"{W}x{H}",
        "-r",
        str(VIDEO_FPS),
        "-i",
        "-",
        "-vf",
        "format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-an",
        str(out_slideshow_mp4),
    ]

    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surface)

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None

    global_t = 0.0
    dt = 1.0 / VIDEO_FPS
    prev_env_id = ""

    for s_idx, (scene, dur, directive) in enumerate(zip(script.scenes, scene_durations, directives), start=1):
        n_frames = max(12, int(round(dur * VIDEO_FPS)))
        raw_cfg = scene.shot_config if isinstance(scene.shot_config, dict) else {}
        env_changed = bool(prev_env_id and directive.env_id != prev_env_id)
        shot_cfg = _auto_enrich_shot_cfg(
            scene.narration,
            s_idx,
            channel_key,
            raw_cfg,
            action_beat=directive.action_beat,
            env_changed=env_changed,
        )
        explicit_shot = shot_cfg.get("shot") if shot_cfg.get("shot") in all_shots else None

        if explicit_shot:
            shot_fn = all_shots[explicit_shot]
            print(f"  -> Renderizando Shot Curado 2.5D {s_idx}/{len(script.scenes)} [{explicit_shot}] ({dur:.1f}s)...")
            for lf in range(n_frames):
                prog = lf / max(1, n_frames - 1)
                scene_t = lf * dt
                shot_fn(ctx, prog, global_t, particles)
                _draw_time_transitions_and_fx(ctx, lf, n_frames, scene_t, shot_cfg)
                surface.flush()
                proc.stdin.write(surface.get_data())
                global_t += dt
        else:
            label_info = f"{directive.env_id} | {directive.action_beat} | {directive.camera_mode}"
            print(f"  -> Dirigindo Cena 2.5D {s_idx}/{len(script.scenes)} [{label_info}] ({dur:.1f}s)...")
            for lf in range(n_frames):
                prog = lf / max(1, n_frames - 1)
                scene_t = lf * dt
                render_directed_scene_frame(ctx, directive, story_cast, prog, global_t, particles, duration_sec=dur)
                _draw_time_transitions_and_fx(ctx, lf, n_frames, scene_t, shot_cfg)
                surface.flush()
                proc.stdin.write(surface.get_data())
                global_t += dt
        prev_env_id = directive.env_id

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"Erro no pipe Cairo -> FFmpeg (exit code {ret})")

    return out_slideshow_mp4
