"""24 Planos Cinematográficos 2.5D sob medida com Escala Realista (1m ≈ 220px) para o Lote de 4 Vídeos:
1. Terror (Skinwalker): 'Meu cachorro chorava pedindo pra entrar... até eu ver ele tremendo atrás de mim!' (sw_dog_01..06)
2. Terror (Reddit 1y38yhj): 'A Boneca do Vestido Amarelo' (doll_01..06)
3. Relatos (Reddit 1xz9tu3): 'O vendedor prendeu o cartão da minha prima para forçar um encontro!' (rel_card_01..06)
4. Relatos (Reddit 1y6nkga): 'Bebê chorando no único restaurante só para adultos do resort' (rel_resort_01..06)

Rigor de Escala e Coerência Espacial (1m ≈ 220px):
- Adultos: `scale=0.79..0.85` (~375px a 405px = 1,70m a 1,84m), sempre apoiados no plano do piso (`floor_y`).
- Pastor-Alemão (Thor): `142px` na cernelha (`0,65m`), cabeça a `180px` (altura do joelho/coxa humana), comp `225px`.
- Caminhonete 4x4: `scale=0.92` (`372px` alt x `883px` comp), estacionada proporcionalmente ao lado da varanda.
- Portas residenciais: `495px` alt (`2,20m`), maçaneta a `230px` do chão (altura exata da cintura/mão).
- Balcão de joalheria: `210px` alt (`0,95m`, altura da cintura), vitrines e terminal de cartão proporcionais.
- Mesas de restaurante: `172px` alt (`0,78m`), cadeiras com assento a `95px` (`0,43m`), cadeirão de bebê `235px` alt e bebê de 6 meses proporcional (`112px`).
- Boneca de porcelana amarela: `96px` alt (`0,44m`), sentada naturalmente na cadeira de balanço (`assento 96px`, `encosto 255px`).
"""

from __future__ import annotations

import math
import cairo
import numpy as np

from src.flat25d_animator import (
    H,
    W,
    _draw_snow_or_dust,
    _draw_stylized_rig,
    _draw_vignette_and_grain,
    _rounded_rect,
)
from src.legends_skinwalker_shots import (
    _draw_pine_forest_parallax,
    _draw_skinwalker_entity,
    _draw_true_scale_4x4_suv,
)


# ==============================================================================
# BLOCO 1: TERROR SKINWALKER — PASTOR-ALEMÃO (THOR) NA VARANDA DO SÍTIO
# ==============================================================================

def _draw_german_shepherd(
    ctx: cairo.Context,
    x: float,
    ground_y: float,
    facing: int = 1,
    scale: float = 1.0,
    mode: str = "alert",  # "alert", "cower", "growl"
    t: float = 0.0,
    dim: float = 1.0,
) -> None:
    """Pastor-Alemão em escala real (~180px topo das orelhas = 0,82m, altura da coxa/joelho de um adulto!)."""
    ctx.save()
    ctx.translate(x, ground_y)
    ctx.scale(scale * facing, scale)

    tremble = math.sin(t * 34.0) * 2.4 if mode == "cower" else 0.0
    crouch = 26.0 if mode == "cower" else (8.0 if mode == "growl" else 0.0)

    # Sombra no chão
    sh = cairo.RadialGradient(0, 0, 10, 0, 0, 125)
    sh.add_color_stop_rgba(0.0, 0, 0, 0, 0.50)
    sh.add_color_stop_rgba(1.0, 0, 0, 0, 0.0)
    ctx.save()
    ctx.scale(1.0, 0.20)
    ctx.set_source(sh)
    ctx.arc(0, 0, 125, 0, math.tau)
    ctx.fill()
    ctx.restore()

    tan = (0.72 * dim, 0.48 * dim, 0.25 * dim)
    dark_tan = (0.56 * dim, 0.36 * dim, 0.18 * dim)
    saddle = (0.14 * dim, 0.13 * dim, 0.15 * dim)

    ctx.translate(tremble, 0)

    # Cauda felpuda (baixa entre as pernas quando apavorado, firme quando alerta)
    ctx.save()
    ctx.translate(-88, -96 + crouch)
    tail_ang = 0.65 if mode == "cower" else (-0.25 + math.sin(t * 3.5) * 0.10)
    ctx.rotate(tail_ang)
    ctx.set_source_rgb(*saddle)
    _rounded_rect(ctx, -68, -10, 72, 22, 10)
    ctx.fill()
    ctx.restore()

    # Patas traseiras e dianteiras apoiadas no solo (y = 0)
    leg_top = -95 + crouch
    leg_h = 95 - crouch
    for lx, col in ((-74, dark_tan), (-52, tan), (44, dark_tan), (66, tan)):
        ctx.set_source_rgb(*col)
        _rounded_rect(ctx, lx - 9, leg_top, 18, leg_h, 8)
        _rounded_rect(ctx, lx - 7, -12, 24, 12, 5)
        ctx.fill()

    # Tronco musculoso + manto preto dorsal típico de pastor-alemão
    ctx.set_source_rgb(*tan)
    _rounded_rect(ctx, -92, -138 + crouch, 178, 66, 30)
    ctx.fill()
    ctx.set_source_rgb(*saddle)
    _rounded_rect(ctx, -84, -140 + crouch, 146, 38, 18)
    ctx.fill()

    # Pescoço + Cabeça expressiva + Orelhas pontudas
    head_x = 80
    head_y = -152 + crouch * 1.15
    ctx.set_source_rgb(*tan)
    ctx.move_to(48, -128 + crouch)
    ctx.line_to(88, head_y - 10)
    ctx.line_to(96, -98 + crouch)
    ctx.line_to(44, -92 + crouch)
    ctx.close_path()
    ctx.fill()

    # Orelhas (abaixadas para trás no modo "cower", eretas no modo "alert"/"growl")
    ctx.set_source_rgb(*saddle)
    if mode == "cower":
        ctx.move_to(head_x - 10, head_y - 12)
        ctx.line_to(head_x - 42, head_y - 4)
        ctx.line_to(head_x - 16, head_y + 6)
        ctx.close_path()
        ctx.fill()
    else:
        for ex_o in (-10, 8):
            ctx.move_to(head_x + ex_o, head_y - 8)
            ctx.line_to(head_x + ex_o + 6, head_y - 42)
            ctx.line_to(head_x + ex_o + 20, head_y - 8)
            ctx.close_path()
            ctx.fill()

    # Crânio e focinho escuro
    ctx.set_source_rgb(*tan)
    _rounded_rect(ctx, head_x - 18, head_y - 18, 52, 40, 16)
    ctx.fill()
    ctx.set_source_rgb(*saddle)
    _rounded_rect(ctx, head_x + 16, head_y - 8, 42, 26, 10)
    ctx.fill()
    # Trufa nasal preta
    ctx.set_source_rgb(0.05, 0.05, 0.07)
    ctx.arc(head_x + 55, head_y - 1, 5.5, 0, math.tau)
    ctx.fill()

    # Olho vivo (arregalado quando com medo!)
    if mode == "cower":
        ctx.set_source_rgb(0.98, 0.98, 1.0)
        ctx.arc(head_x + 14, head_y - 5, 6.2, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.08, 0.08, 0.10)
        ctx.arc(head_x + 15.5, head_y - 5, 3.0, 0, math.tau)
        ctx.fill()
    else:
        ctx.set_source_rgb(0.95, 0.78, 0.30)
        ctx.arc(head_x + 14, head_y - 5, 4.8, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.07, 0.07, 0.09)
        ctx.arc(head_x + 15, head_y - 5, 2.5, 0, math.tau)
        ctx.fill()

    # Coleira vermelha
    ctx.set_source_rgb(0.78 * dim, 0.16 * dim, 0.18 * dim)
    _rounded_rect(ctx, 56, -124 + crouch, 34, 10, 4)
    ctx.fill()

    ctx.restore()


def _draw_ranch_exterior_porch(
    ctx: cairo.Context,
    cam_x: float,
    ground_y: float,
    t: float,
    dawn: bool = False,
    porch_light_on: bool = True,
    claw_marks_on_door: bool = False,
    tracks_in_dirt: bool = False,
    inside_silhouettes: bool = False,
) -> float:
    """Fachada lateral/frontal da cabana de madeira do sítio à direita + pátio de terra p/ caminhonete à esquerda."""
    _draw_pine_forest_parallax(ctx, cam_x, ground_y, t, dawn=dawn)

    dim = 1.05 if dawn else 0.78
    px = 675 - cam_x * 0.65  # início do deque da varanda à direita
    deck_y = ground_y - 48

    # Degraus de madeira subindo para a varanda
    ctx.set_source_rgb(0.24 * dim, 0.16 * dim, 0.11 * dim)
    _rounded_rect(ctx, px - 52, ground_y - 24, 62, 24, 4)
    _rounded_rect(ctx, px - 26, ground_y - 48, 42, 26, 4)
    _rounded_rect(ctx, px, deck_y, 490, 48, 4)
    ctx.fill()

    # Parede de toras de madeira da cabana (540px de altura = pé-direito real!)
    cab_h = 545
    cab_top = deck_y - cab_h
    ctx.set_source_rgb(0.26 * dim, 0.17 * dim, 0.12 * dim)
    ctx.rectangle(px + 28, cab_top, 460, cab_h)
    ctx.fill()
    ctx.set_source_rgba(0.12 * dim, 0.07 * dim, 0.05 * dim, 0.55)
    ctx.set_line_width(3)
    for ly in range(int(cab_top + 36), int(deck_y), 38):
        ctx.move_to(px + 28, ly)
        ctx.line_to(px + 488, ly)
    ctx.stroke()

    # Telhado inclinado da varanda + coluna de madeira sustentando o beiral
    ctx.set_source_rgb(0.16 * dim, 0.12 * dim, 0.11 * dim)
    ctx.move_to(px - 28, cab_top + 28)
    ctx.line_to(px + 60, cab_top - 68)
    ctx.line_to(px + 500, cab_top - 68)
    ctx.line_to(px + 500, cab_top + 28)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.22 * dim, 0.14 * dim, 0.10 * dim)
    ctx.rectangle(px + 4, cab_top + 24, 20, cab_h - 24)
    ctx.fill()

    # Porta de entrada da cabana (475px alt x 185px larg, maçaneta a 225px do deque!)
    dx = px + 68
    dy = deck_y - 475
    ctx.set_source_rgb(0.18 * dim, 0.11 * dim, 0.08 * dim)
    _rounded_rect(ctx, dx - 6, dy - 6, 197, 481, 5)
    ctx.fill()
    ctx.set_source_rgb(0.32 * dim, 0.20 * dim, 0.13 * dim)
    _rounded_rect(ctx, dx, dy, 185, 475, 4)
    ctx.fill()
    ctx.set_source_rgb(0.84 * dim, 0.74 * dim, 0.44 * dim)
    ctx.arc(dx + 158, deck_y - 225, 8.5, 0, math.tau)
    ctx.fill()

    if claw_marks_on_door:
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for ci in range(4):
            cx0 = dx + 26 + ci * 22
            ctx.set_source_rgb(0.07, 0.03, 0.03)
            ctx.set_line_width(5.5)
            ctx.move_to(cx0, deck_y - 365)
            ctx.curve_to(cx0 + 16, deck_y - 300, cx0 + 28, deck_y - 255, cx0 + 42, deck_y - 205)
            ctx.stroke()
            ctx.set_source_rgba(0.85, 0.68, 0.48, 0.72)
            ctx.set_line_width(1.8)
            ctx.move_to(cx0 + 2, deck_y - 365)
            ctx.curve_to(cx0 + 18, deck_y - 300, cx0 + 30, deck_y - 255, cx0 + 44, deck_y - 205)
            ctx.stroke()

    # Janela da sala ao lado da porta (px + 285)
    wx, wy, ww, wh = px + 282, deck_y - 415, 155, 215
    ctx.set_source_rgb(0.16 * dim, 0.10 * dim, 0.08 * dim)
    _rounded_rect(ctx, wx - 8, wy - 8, ww + 16, wh + 16, 6)
    ctx.fill()
    if porch_light_on and not inside_silhouettes:
        ctx.set_source_rgb(0.88, 0.68, 0.36)
    else:
        ctx.set_source_rgb(0.08, 0.12, 0.18)
    _rounded_rect(ctx, wx, wy, ww, wh, 4)
    ctx.fill()

    if inside_silhouettes:
        # Silhueta discreta do dono espiando pela fresta no escuro!
        ctx.save()
        _rounded_rect(ctx, wx, wy, ww, wh, 4)
        ctx.clip()
        ctx.set_source_rgb(0.14, 0.19, 0.28)
        ctx.arc(wx + 58, wy + 125, 28, 0, math.tau)
        _rounded_rect(ctx, wx + 26, wy + 152, 64, 80, 18)
        ctx.fill()
        ctx.set_source_rgb(0.95, 0.96, 1.0)
        ctx.arc(wx + 48, wy + 122, 3.8, 0, math.tau)
        ctx.arc(wx + 64, wy + 122, 3.8, 0, math.tau)
        ctx.fill()
        ctx.restore()

    ctx.set_source_rgb(0.16 * dim, 0.10 * dim, 0.08 * dim)
    ctx.rectangle(wx + ww * 0.5 - 4, wy, 8, wh)
    ctx.rectangle(wx, wy + wh * 0.5 - 4, ww, 8)
    ctx.fill()

    # Arandela amarela na varanda
    lx, ly_l = dx - 22, dy + 55
    if porch_light_on:
        lg = cairo.RadialGradient(lx, ly_l, 10, lx, ly_l + 60, 310)
        lg.add_color_stop_rgba(0.0, 1.0, 0.78, 0.36, 0.42)
        lg.add_color_stop_rgba(1.0, 1.0, 0.78, 0.36, 0.0)
        ctx.set_source(lg)
        ctx.arc(lx, ly_l + 40, 310, 0, math.tau)
        ctx.fill()
    ctx.set_source_rgb(*(1.0, 0.88, 0.52) if porch_light_on else (0.35, 0.38, 0.42))
    ctx.arc(lx, ly_l, 13, 0, math.tau)
    ctx.fill()

    # Pegadas grandes com garras na terra ao amanhecer (Cena 6)
    if tracks_in_dirt:
        ctx.set_source_rgba(0.06, 0.04, 0.04, 0.72)
        for tx_p, ty_p in ((610, ground_y + 34), (495, ground_y + 52), (370, ground_y + 38), (245, ground_y + 58), (120, ground_y + 42)):
            ctx.save()
            ctx.translate(tx_p, ty_p)
            ctx.scale(1.0, 0.45)
            ctx.arc(0, 0, 22, 0, math.tau)
            ctx.fill()
            for cl_x in (-16, 0, 16):
                ctx.move_to(cl_x, -18)
                ctx.line_to(cl_x - 8, -42)
                ctx.line_to(cl_x + 5, -20)
                ctx.fill()
            ctx.restore()

    return deck_y


def _draw_ranch_interior_foyer(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    t: float,
    prog: float,
    dim: float = 0.72,
    door_scratching: bool = False,
    curtain_peek: float = 0.0,
    skinwalker_outside_window: bool = False,
) -> None:
    """Interior coerente da sala/entrada do sítio: porta de madeira à esquerda, janela da varanda ao centro, sofá e tapete à direita."""
    # Parede rústica escura + lambril de madeira
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.08 * dim, 0.10 * dim, 0.15 * dim)
    wall.add_color_stop_rgb(1.0, 0.14 * dim, 0.16 * dim, 0.22 * dim)
    ctx.set_source(wall)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    ctx.set_source_rgb(0.20 * dim, 0.13 * dim, 0.10 * dim)
    ctx.rectangle(-120, floor_y - 245, W + 240, 245)
    ctx.fill()

    # Piso de tábuas corridas + tapete de sisal/lã à direita
    ctx.set_source_rgb(0.15 * dim, 0.10 * dim, 0.08 * dim)
    ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
    ctx.fill()
    ctx.set_source_rgba(0.38 * dim, 0.22 * dim, 0.18 * dim, 0.88)
    _rounded_rect(ctx, 455 - cam_x * 0.68, floor_y + 16, 540, 52, 22)
    ctx.fill()

    # Porta frontal trancada à esquerda (x = 95, alt = 515px -> escala 100% real!)
    dx = 95 - cam_x * 0.58
    dy = floor_y - 515
    vib = math.sin(t * 44.0) * 4.0 if door_scratching else 0.0
    ctx.set_source_rgb(0.15 * dim, 0.10 * dim, 0.08 * dim)
    _rounded_rect(ctx, dx - 10, dy - 10, 236, 525, 6)
    ctx.fill()
    ctx.set_source_rgb(0.28 * dim, 0.18 * dim, 0.12 * dim)
    _rounded_rect(ctx, dx + vib, dy, 216, 515, 4)
    ctx.fill()
    ctx.set_source_rgba(0.14 * dim, 0.08 * dim, 0.06 * dim, 0.65)
    ctx.set_line_width(3)
    _rounded_rect(ctx, dx + 22 + vib, dy + 28, 172, 200, 4)
    _rounded_rect(ctx, dx + 22 + vib, dy + 262, 172, 215, 4)
    ctx.stroke()
    # Maçaneta e fechadura na altura da mão (floor_y - 238)
    ctx.set_source_rgb(0.84 * dim, 0.74 * dim, 0.44 * dim)
    ctx.arc(dx + 188 + vib, floor_y - 238, 9, 0, math.tau)
    ctx.fill()

    if door_scratching:
        pulse = (t * 2.8) % 1.0
        ctx.set_source_rgba(0.96, 0.36, 0.30, (1.0 - pulse) * 0.62)
        ctx.set_line_width(4.0)
        for r_o in (0.0, 28.0):
            ctx.arc(dx + 120, floor_y - 195, 30 + pulse * 95 + r_o, -0.6 * math.pi, 0.6 * math.pi)
            ctx.stroke()

    # Janela da varanda ao centro (x = 405..675, y = floor_y - 475 .. floor_y - 195)
    wx, wy, ww, wh = 405 - cam_x * 0.56, floor_y - 475, 270, 280
    ctx.set_source_rgb(0.15 * dim, 0.10 * dim, 0.08 * dim)
    _rounded_rect(ctx, wx - 10, wy - 10, ww + 20, wh + 20, 8)
    ctx.fill()

    ctx.save()
    _rounded_rect(ctx, wx, wy, ww, wh, 5)
    ctx.clip()
    # Noite lá fora na varanda iluminada pela arandela âmbar
    w_bg = cairo.LinearGradient(wx, wy, wx, wy + wh)
    w_bg.add_color_stop_rgb(0.0, 0.05, 0.08, 0.14)
    w_bg.add_color_stop_rgb(1.0, 0.24, 0.18, 0.12)
    ctx.set_source(w_bg)
    ctx.rectangle(wx, wy, ww, wh)
    ctx.fill()

    if skinwalker_outside_window:
        # O Skinwalker alto e pálido curvado bem no centro do vidro imitando o latido!
        _draw_skinwalker_entity(
            ctx,
            x=wx + ww * 0.72,
            ground_y=floor_y + 135,
            scale=0.84,
            facing=-1,
            mode="mimic_scream",
            t=t,
        )
        # Ondas acústicas distorcidas saindo da bocarra lá fora!
        p_w = (t * 3.2) % 1.0
        ctx.set_source_rgba(1.0, 0.30, 0.28, (1.0 - p_w) * 0.68)
        ctx.set_line_width(3.6)
        ctx.arc(wx + ww * 0.50, wy + 150, 24 + p_w * 85, 0.55 * math.pi, 1.45 * math.pi)
        ctx.stroke()

    ctx.restore()

    # Esquadria da janela + cortinas (abertas amplamente quando espiando!)
    ctx.set_source_rgb(0.16 * dim, 0.11 * dim, 0.09 * dim)
    ctx.rectangle(wx + ww * 0.5 - 4, wy, 8, wh)
    ctx.rectangle(wx, wy + wh * 0.52 - 4, ww, 8)
    ctx.fill()

    open_px = 42 + curtain_peek * 155.0
    curt_w = max(32.0, ww * 0.5 - open_px * 0.5)
    ctx.set_source_rgb(0.28 * dim, 0.24 * dim, 0.32 * dim)
    _rounded_rect(ctx, wx - 8, wy - 6, curt_w, wh + 18, 8)
    _rounded_rect(ctx, wx + ww + 8 - curt_w, wy - 6, curt_w, wh + 18, 8)
    ctx.fill()

    # Relógio de parede marcando 03:12 + ponta do sofá à direita
    cx_c, cy_c = 765 - cam_x * 0.52, floor_y - 455
    ctx.set_source_rgb(0.88 * dim, 0.88 * dim, 0.92 * dim)
    ctx.arc(cx_c, cy_c, 34, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.14, 0.15, 0.18)
    ctx.set_line_width(3.0)
    ctx.move_to(cx_c, cy_c)
    ctx.line_to(cx_c + 18, cy_c)
    ctx.move_to(cx_c, cy_c)
    ctx.line_to(cx_c + 8, cy_c - 22)
    ctx.stroke()

    sx_s = 790 - cam_x * 0.68
    ctx.set_source_rgb(0.28 * dim, 0.22 * dim, 0.20 * dim)
    _rounded_rect(ctx, sx_s, floor_y - 205, 330, 175, 22)
    ctx.fill()


def shot_sw_dog_01_ranch_evening(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 1: Fim de tarde/início da noite no sítio — caminhonete 4x4 estacionada à esquerda, protagonista e pastor-alemão Thor na varanda."""
    cam_x = -25.0 + 50.0 * prog
    ground_y = 1415.0
    deck_y = _draw_ranch_exterior_porch(ctx, cam_x, ground_y, t, dawn=False, porch_light_on=True)

    # Caminhonete 4x4 em escala real (scale=0.86 -> 347px alt x 825px comp) estacionada no pátio à esquerda!
    _draw_true_scale_4x4_suv(
        ctx,
        x=250 - cam_x * 0.65,
        ground_y=ground_y + 14,
        facing=1,
        scale=0.86,
        headlights_on=False,
        occupants=0,
        dim=0.88,
    )

    # Protagonista (scale=0.82 -> 388px alt) em pé na varanda com caneca quente + Thor vigiando ao lado!
    _draw_stylized_rig(
        ctx,
        x=785 - cam_x * 0.65,
        foot_y=deck_y + 10,
        scale=0.82,
        facing=-1,
        coat_rgb=(0.56, 0.22, 0.18),
        pants_rgb=(0.14, 0.18, 0.26),
        hair_rgb=(0.18, 0.12, 0.09),
        hair_style="short",
        pose="hold_mug",
        emotion="calm",
        t=t,
        prop="mug",
    )
    _draw_german_shepherd(
        ctx,
        x=610 - cam_x * 0.65,
        ground_y=ground_y + 16,
        facing=-1,
        scale=0.95,
        mode="alert",
        t=t,
        dim=0.95,
    )
    _draw_vignette_and_grain(ctx, 0.46)


def shot_sw_dog_02_door_scratching(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 2: 03:12 da madrugada — porta da frente tremendo com unhas arranhando e ondas sonoras de choro; dono vem abrir."""
    cam_x = 30.0 - 45.0 * prog
    floor_y = 1385.0
    _draw_ranch_interior_foyer(ctx, cam_x, floor_y, t, prog, dim=0.72, door_scratching=True, curtain_peek=0.0)

    px = 680 - 290 * min(1.0, prog * 1.25) - cam_x * 0.68
    _draw_stylized_rig(
        ctx,
        x=px,
        foot_y=floor_y + 22,
        scale=0.84,
        facing=-1,
        coat_rgb=(0.56, 0.22, 0.18),
        pants_rgb=(0.14, 0.18, 0.26),
        hair_rgb=(0.18, 0.12, 0.09),
        hair_style="short",
        pose="walk",
        emotion="uneasy",
        t=t,
    )
    _draw_vignette_and_grain(ctx, 0.54)


def shot_sw_dog_03_real_dog_behind(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 3: Prestes a tocar na maçaneta, o dono olha para baixo/trás e vê o VERDADEIRO Thor encolhido no tapete tremendo!"""
    zoom = 1.0 + 0.12 * prog
    floor_y = 1385.0
    ctx.save()
    ctx.translate(W * 0.48, H * 0.64)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.48, -H * 0.64)

    _draw_ranch_interior_foyer(ctx, 0.0, floor_y, t, prog, dim=0.74, door_scratching=True, curtain_peek=0.0)

    # Thor verdadeiro encolhido e tremendo no tapete atrás das pernas do dono, encarando a porta fechada!
    _draw_german_shepherd(
        ctx,
        x=585,
        ground_y=floor_y + 28,
        facing=-1,
        scale=0.98,
        mode="cower",
        t=t,
        dim=0.92,
    )

    # Protagonista estanca diante da porta e vira o rosto em choque para o cão atrás dele!
    turned = prog > 0.28
    _draw_stylized_rig(
        ctx,
        x=365,
        foot_y=floor_y + 24,
        scale=0.84,
        facing=-1 if not turned else 1,
        coat_rgb=(0.56, 0.22, 0.18),
        pants_rgb=(0.14, 0.18, 0.26),
        hair_rgb=(0.18, 0.12, 0.09),
        hair_style="short",
        pose="step_back" if turned else "walk",
        emotion="terrified" if turned else "uneasy",
        t=t * 0.5,
    )

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.56)


def shot_sw_dog_04_window_mimic(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 4: Pela fresta da cortina da janela da varanda, o Skinwalker de 2,45m aparece curvado lá fora imitando o latido!"""
    zoom = 1.02 + 0.16 * prog
    floor_y = 1385.0
    ctx.save()
    ctx.translate(W * 0.52, H * 0.55)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.52, -H * 0.55)

    _draw_ranch_interior_foyer(
        ctx,
        0.0,
        floor_y,
        t,
        prog,
        dim=0.68,
        door_scratching=False,
        curtain_peek=min(1.0, 0.45 + prog * 0.75),
        skinwalker_outside_window=True,
    )

    # Protagonista recua horrorizado da janela com o Thor eriçado junto às pernas dele!
    _draw_german_shepherd(
        ctx,
        x=455,
        ground_y=floor_y + 30,
        facing=1,
        scale=0.96,
        mode="cower",
        t=t,
        dim=0.88,
    )
    _draw_stylized_rig(
        ctx,
        x=325 - 35 * prog,
        foot_y=floor_y + 26,
        scale=0.84,
        facing=1,
        coat_rgb=(0.56, 0.22, 0.18),
        pants_rgb=(0.14, 0.18, 0.26),
        hair_rgb=(0.18, 0.12, 0.09),
        hair_style="short",
        pose="hands_on_head",
        emotion="terrified",
        t=t * 0.5,
    )

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.60)


def shot_sw_dog_05_prowl_by_truck(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 5: Luzes da casa apagadas; lá fora no pátio, o Skinwalker (530px!) caminha em 1º plano na frente da caminhonete 4x4 espiando os vidros!"""
    cam_x = 40.0 - 80.0 * prog
    ground_y = 1415.0
    _draw_ranch_exterior_porch(
        ctx,
        cam_x,
        ground_y,
        t,
        dawn=False,
        porch_light_on=False,
        inside_silhouettes=True,
    )

    # Caminhonete 4x4 estacionada (sem ninguém dentro -> zero erro de sobreposição!)
    _draw_true_scale_4x4_suv(
        ctx,
        x=265 - cam_x * 0.65,
        ground_y=ground_y + 12,
        facing=1,
        scale=0.86,
        headlights_on=False,
        occupants=0,
        dim=0.72,
    )

    # Skinwalker alto e esguio (535px = claramente mais alto que a caminhonete de 347px!) andando NA FRENTE da picape!
    sw_x = 650 - 285 * prog - cam_x * 0.68
    _draw_skinwalker_entity(
        ctx,
        x=sw_x,
        ground_y=ground_y + 38,
        scale=0.98,
        facing=-1 if prog < 0.72 else 1,
        mode="standing",
        t=t * 1.4,
    )

    _draw_vignette_and_grain(ctx, 0.60)


def shot_sw_dog_06_dawn_tracks(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 6: Amanhecer (06:20) — dono e Thor examinam as marcas fundas de garras na porta de madeira e as pegadas até a picape!"""
    zoom = 1.0 + 0.12 * prog
    ground_y = 1415.0
    ctx.save()
    ctx.translate(W * 0.56, H * 0.58)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.56, -H * 0.58)

    deck_y = _draw_ranch_exterior_porch(
        ctx,
        0.0,
        ground_y,
        t,
        dawn=True,
        porch_light_on=False,
        claw_marks_on_door=True,
        tracks_in_dirt=True,
    )

    _draw_true_scale_4x4_suv(
        ctx,
        x=220,
        ground_y=ground_y + 12,
        facing=1,
        scale=0.84,
        headlights_on=False,
        occupants=0,
        dim=1.02,
    )

    _draw_german_shepherd(
        ctx,
        x=590,
        ground_y=ground_y + 18,
        facing=-1,
        scale=0.95,
        mode="alert",
        t=t * 0.5,
        dim=1.0,
    )
    _draw_stylized_rig(
        ctx,
        x=935,
        foot_y=deck_y + 12,
        scale=0.82,
        facing=-1,
        coat_rgb=(0.56, 0.22, 0.18),
        pants_rgb=(0.14, 0.18, 0.26),
        hair_rgb=(0.18, 0.12, 0.09),
        hair_style="short",
        pose="hands_on_head",
        emotion="shocked",
        t=t * 0.4,
    )

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.40)


# ==============================================================================
# BLOCO 2: TERROR DO REDDIT (1y38yhj) — A BONECA DO VESTIDO AMARELO
# ==============================================================================

def _draw_yellow_dress_doll(
    ctx: cairo.Context,
    x: float,
    foot_y: float,
    scale: float = 1.0,
    facing: int = 1,
    humanized: float = 0.0,  # 0.0 = porcelana branca pura; 0.7 = feições humanas da Aliya!
    sitting: bool = True,
    t: float = 0.0,
) -> None:
    """Boneca antiga de porcelana com vestido amarelo-vivo (~96px alt = 44cm realistas!)."""
    ctx.save()
    ctx.translate(x, foot_y)
    ctx.scale(scale * facing, scale)

    # Interpolação sutil entre porcelana marfim (0.96, 0.95, 0.92) e pele humana da Aliya (0.86, 0.69, 0.57)
    porc = (
        0.96 * (1.0 - humanized) + 0.86 * humanized,
        0.95 * (1.0 - humanized) + 0.69 * humanized,
        0.92 * (1.0 - humanized) + 0.57 * humanized,
    )

    # Sapatinhos e pernas de porcelana
    if sitting:
        ctx.set_source_rgb(*porc)
        _rounded_rect(ctx, 4, -22, 24, 9, 4)
        _rounded_rect(ctx, 8, -12, 24, 9, 4)
        ctx.fill()
    else:
        ctx.set_source_rgb(*porc)
        _rounded_rect(ctx, -10, -28, 8, 26, 4)
        _rounded_rect(ctx, 4, -28, 8, 26, 4)
        ctx.fill()

    # Vestido amarelo-canário rodado de época (destaque cromático imediato no escuro!)
    d_grad = cairo.LinearGradient(0, -68, 0, -18)
    d_grad.add_color_stop_rgb(0.0, 0.98, 0.82, 0.16)
    d_grad.add_color_stop_rgb(1.0, 0.84, 0.64, 0.08)
    ctx.set_source(d_grad)
    ctx.move_to(-14, -66)
    ctx.line_to(16, -66)
    ctx.line_to(28, -20)
    ctx.line_to(-24, -20)
    ctx.close_path()
    ctx.fill()

    # Braços de porcelana + etiqueta branca pendurada no pulso!
    ctx.set_source_rgb(*porc)
    _rounded_rect(ctx, -6, -62, 24, 9, 4)
    ctx.fill()
    ctx.set_source_rgb(0.95, 0.92, 0.82)
    _rounded_rect(ctx, 14, -52, 14, 20, 2)
    ctx.fill()

    # Cabeça de porcelana + cabelo escuro cacheado
    ctx.set_source_rgb(0.14, 0.10, 0.09)
    ctx.arc(-2, -84, 21, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(*porc)
    _rounded_rect(ctx, -17, -100, 36, 36, 16)
    ctx.fill()

    # Olhos amarelados estranhos + sorriso vermelho pintado/rachado
    ctx.set_source_rgb(0.92, 0.86, 0.28)
    ctx.arc(-2, -85, 3.6, 0, math.tau)
    ctx.arc(10, -85, 3.6, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.08, 0.08, 0.10)
    ctx.arc(-1.5, -85, 1.6, 0, math.tau)
    ctx.arc(10.5, -85, 1.6, 0, math.tau)
    ctx.fill()

    ctx.set_source_rgb(0.78, 0.12, 0.16)
    ctx.set_line_width(2.4)
    ctx.arc(4, -76, 7.5, 0.12 * math.pi, 0.88 * math.pi)
    ctx.stroke()

    ctx.restore()


def _draw_grandma_basement(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, dim: float = 0.78) -> None:
    """Porão empoeirado da avó com escada de madeira à esquerda, prateleiras antigas e caixas."""
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.07 * dim, 0.08 * dim, 0.11 * dim)
    wall.add_color_stop_rgb(1.0, 0.13 * dim, 0.14 * dim, 0.18 * dim)
    ctx.set_source(wall)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Piso de cimento queimado escuro
    ctx.set_source_rgb(0.10 * dim, 0.11 * dim, 0.13 * dim)
    ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
    ctx.fill()

    # Escada de madeira do porão descendo pela esquerda
    sx = 40 - cam_x * 0.52
    ctx.set_source_rgb(0.22 * dim, 0.15 * dim, 0.10 * dim)
    ctx.move_to(sx, floor_y - 540)
    ctx.line_to(sx + 290, floor_y)
    ctx.line_to(sx + 235, floor_y)
    ctx.line_to(sx - 30, floor_y - 500)
    ctx.close_path()
    ctx.fill()
    for st_i in range(9):
        st_x = sx + st_i * 31
        st_y = floor_y - 510 + st_i * 58
        _rounded_rect(ctx, st_x - 16, st_y, 68, 12, 3)
    ctx.fill()

    # Estante metálica/madeira ao fundo com caixas velhas e potes
    rx = 690 - cam_x * 0.55
    ctx.set_source_rgb(0.18 * dim, 0.16 * dim, 0.15 * dim)
    _rounded_rect(ctx, rx, floor_y - 470, 290, 470, 6)
    ctx.fill()
    for sy_r in (floor_y - 360, floor_y - 230, floor_y - 105):
        ctx.set_source_rgb(0.28 * dim, 0.22 * dim, 0.17 * dim)
        ctx.rectangle(rx + 10, sy_r, 270, 10)
        ctx.fill()
        ctx.set_source_rgb(0.46 * dim, 0.35 * dim, 0.24 * dim)
        _rounded_rect(ctx, rx + 26, sy_r - 68, 98, 68, 5)
        _rounded_rect(ctx, rx + 152, sy_r - 58, 86, 58, 5)
        ctx.fill()

    # Lâmpada pendente amarelada balançando no teto
    sway = math.sin(t * 1.6) * 14.0
    lx, ly = 520 + sway - cam_x * 0.50, 380
    ctx.set_source_rgb(0.15, 0.15, 0.18)
    ctx.set_line_width(3)
    ctx.move_to(520 - cam_x * 0.50, 0)
    ctx.line_to(lx, ly)
    ctx.stroke()
    lg = cairo.RadialGradient(lx, ly + 12, 8, lx, ly + 120, 460)
    lg.add_color_stop_rgba(0.0, 1.0, 0.84, 0.48, 0.34 * dim)
    lg.add_color_stop_rgba(1.0, 1.0, 0.84, 0.48, 0.0)
    ctx.set_source(lg)
    ctx.arc(lx, ly + 100, 460, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(1.0, 0.92, 0.62)
    ctx.arc(lx, ly + 10, 12, 0, math.tau)
    ctx.fill()


def _draw_aliya_bedroom(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    t: float,
    morning: bool = False,
    faded_photos: bool = False,
    clock_str: str = "01:40",
    rock_angle: float = 0.0,
    doll_in_chair: bool = False,
    show_mirror_dresser: bool = False,
) -> tuple[float, float]:
    """Quarto consistente da Aliya: cadeira de balanço à esquerda, cama de solteiro/casal ou cômoda com espelho à direita."""
    dim = 0.96 if morning else 0.72
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    if morning:
        wall.add_color_stop_rgb(0.0, 0.18, 0.21, 0.29)
        wall.add_color_stop_rgb(1.0, 0.25, 0.28, 0.38)
    else:
        wall.add_color_stop_rgb(0.0, 0.06, 0.08, 0.14)
        wall.add_color_stop_rgb(1.0, 0.11, 0.14, 0.22)
    ctx.set_source(wall)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Rodapé e piso de madeira
    ctx.set_source_rgb(0.16 * dim, 0.11 * dim, 0.10 * dim)
    ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
    ctx.fill()
    ctx.set_source_rgb(0.24 * dim, 0.26 * dim, 0.34 * dim)
    ctx.rectangle(-120, floor_y - 16, W + 240, 16)
    ctx.fill()

    # Janela com luar ou manhã pálida ao centro-esquerda
    wx, wy, ww, wh = 120 - cam_x * 0.45, floor_y - 680, 235, 310
    ctx.set_source_rgb(0.18 * dim, 0.21 * dim, 0.28 * dim)
    _rounded_rect(ctx, wx - 10, wy - 10, ww + 20, wh + 20, 8)
    ctx.fill()
    ctx.set_source_rgb(*(0.52, 0.62, 0.76) if morning else (0.05, 0.08, 0.16))
    _rounded_rect(ctx, wx, wy, ww, wh, 4)
    ctx.fill()
    ctx.set_source_rgb(0.18 * dim, 0.21 * dim, 0.28 * dim)
    ctx.rectangle(wx + ww * 0.5 - 4, wy, 8, wh)
    ctx.rectangle(wx, wy + wh * 0.5 - 4, ww, 8)
    ctx.fill()

    # Porta-retratos na parede (com rostos apagados quando faded_photos=True!)
    for pi, px_f in enumerate((415 - cam_x * 0.50, 545 - cam_x * 0.50)):
        py_f = floor_y - 590 + pi * 24
        ctx.set_source_rgb(0.28 * dim, 0.20 * dim, 0.15 * dim)
        _rounded_rect(ctx, px_f, py_f, 96, 118, 6)
        ctx.fill()
        ctx.set_source_rgb(0.22 * dim, 0.26 * dim, 0.34 * dim)
        _rounded_rect(ctx, px_f + 8, py_f + 8, 80, 102, 3)
        ctx.fill()
        # Silhueta de retrato (apagada em estática cinza na Cena 3!)
        ctx.set_source_rgba(0.75, 0.76, 0.80, 0.18 if faded_photos else 0.78)
        ctx.arc(px_f + 48, py_f + 46, 16, 0, math.tau)
        _rounded_rect(ctx, px_f + 24, py_f + 66, 48, 34, 12)
        ctx.fill()

    # Cadeira de Balanço de madeira em escala real (assento a 96px, pés conectados direto ao arco!)
    rc_x = 185 - cam_x * 0.66
    ctx.save()
    ctx.translate(rc_x, floor_y + 6)
    ctx.rotate(rock_angle)
    ctx.set_source_rgb(0.32 * dim, 0.20 * dim, 0.13 * dim)
    ctx.set_line_width(10)
    # Arco inferior de balanço conectado aos pés da cadeira e apoiado no chão (y = 0)
    ctx.arc(0, -104, 104, 0.28 * math.pi, 0.72 * math.pi)
    ctx.stroke()
    # Pernas conectando assento (-96) ao arco (-18), assento e encosto ripado
    ctx.set_line_width(9)
    ctx.move_to(-38, -22)
    ctx.line_to(-30, -96)
    ctx.move_to(38, -22)
    ctx.line_to(30, -96)
    ctx.move_to(-46, -96)
    ctx.line_to(-58, -252)
    ctx.stroke()
    _rounded_rect(ctx, -48, -104, 104, 14, 6)
    ctx.fill()
    _rounded_rect(ctx, -44, -155, 88, 10, 5)
    ctx.fill()

    if doll_in_chair:
        _draw_yellow_dress_doll(ctx, x=6, foot_y=-100, scale=1.02, facing=1, humanized=0.0, sitting=True, t=t)
    ctx.restore()

    bed_x = 535 - cam_x * 0.68
    if not show_mirror_dresser:
        # Criado-mudo c/ relógio digital + Cama proporcional (colchão a 145px, cabeceira a 295px)
        nx = bed_x - 122
        ctx.set_source_rgb(0.24 * dim, 0.16 * dim, 0.12 * dim)
        _rounded_rect(ctx, nx, floor_y - 148, 106, 148, 8)
        ctx.fill()
        ctx.set_source_rgb(0.06, 0.07, 0.10)
        _rounded_rect(ctx, nx + 24, floor_y - 178, 58, 28, 5)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.26, 0.30)
        ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(15)
        ctx.move_to(nx + 31, floor_y - 159)
        ctx.show_text(clock_str)

        # Cama da Aliya
        ctx.set_source_rgb(0.26 * dim, 0.17 * dim, 0.13 * dim)
        _rounded_rect(ctx, bed_x + 335, floor_y - 295, 165, 295, 10)  # cabeceira à direita
        ctx.fill()
        ctx.set_source_rgb(0.88 * dim, 0.90 * dim, 0.95 * dim)
        _rounded_rect(ctx, bed_x + 355, floor_y - 205, 118, 48, 16)   # travesseiro
        ctx.fill()
        ctx.set_source_rgb(0.38 * dim, 0.22 * dim, 0.34 * dim)
        _rounded_rect(ctx, bed_x, floor_y - 168, 485, 120, 16)        # colchão/colcha
        ctx.fill()
        ctx.set_source_rgb(0.22 * dim, 0.14 * dim, 0.10 * dim)
        _rounded_rect(ctx, bed_x - 6, floor_y - 56, 498, 56, 6)
        ctx.fill()

    return rc_x, bed_x


def shot_doll_01_basement_box(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 1: Aliya no porão da avó diante da caixa 'COISAS DA SUSIE' segurando/vendo a boneca de vestido amarelo."""
    zoom = 1.0 + 0.12 * prog
    floor_y = 1390.0
    ctx.save()
    ctx.translate(W * 0.50, H * 0.62)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.50, -H * 0.62)

    _draw_grandma_basement(ctx, 0.0, floor_y, t, dim=0.84)

    # Caixa de papelão proporcional no chão escrita 'COISAS DA SUSIE' + boneca de vestido amarelo dentro!
    bx = 468
    ctx.set_source_rgb(0.56, 0.42, 0.26)
    _rounded_rect(ctx, bx, floor_y - 118, 224, 124, 6)
    ctx.fill()
    ctx.set_source_rgb(0.46, 0.34, 0.20)
    ctx.move_to(bx, floor_y - 118)
    ctx.line_to(bx - 38, floor_y - 148)
    ctx.line_to(bx + 45, floor_y - 118)
    ctx.move_to(bx + 224, floor_y - 118)
    ctx.line_to(bx + 262, floor_y - 146)
    ctx.line_to(bx + 178, floor_y - 118)
    ctx.fill()

    ctx.set_source_rgba(0.12, 0.10, 0.10, 0.88)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(19)
    ctx.move_to(bx + 24, floor_y - 52)
    ctx.show_text("COISAS DA SUSIE")

    # Boneca de vestido amarelo brilhando no topo da caixa aberta!
    _draw_yellow_dress_doll(ctx, x=bx + 112, foot_y=floor_y - 98, scale=1.12, facing=-1, humanized=0.0, sitting=True, t=t)

    # Aliya (scale=0.82 -> 388px) agachada/inclinada examinando a boneca
    _draw_stylized_rig(
        ctx,
        x=335,
        foot_y=floor_y + 18,
        scale=0.82,
        facing=1,
        coat_rgb=(0.58, 0.20, 0.28),
        pants_rgb=(0.14, 0.16, 0.22),
        hair_rgb=(0.14, 0.10, 0.09),
        skin_rgb=(0.86, 0.69, 0.57),
        hair_style="curly",
        pose="crouch_hide",
        emotion="uneasy",
        t=t,
    )

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.52)


def shot_doll_02_bedroom_rocking_chair(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 2: Aliya dormindo na cama enquanto a boneca de vestido amarelo balança na cadeira aos pés da cama."""
    floor_y = 1385.0
    rock = math.sin(t * 2.1) * 0.06
    _, bed_x = _draw_aliya_bedroom(
        ctx, 0.0, floor_y, t, morning=False, clock_str="01:40", rock_angle=rock, doll_in_chair=True
    )

    # Aliya deitada na cama em escala coerente (cabeça no travesseiro à direita, corpo sob a colcha)
    ctx.save()
    ctx.translate(bed_x + 382, floor_y - 212)
    ctx.set_source_rgb(0.14, 0.10, 0.09)
    ctx.arc(10, -8, 34, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.86, 0.69, 0.57)
    _rounded_rect(ctx, -28, -32, 58, 52, 24)
    ctx.fill()
    # Olhos fechados em sono inquieto
    ctx.set_source_rgb(0.18, 0.12, 0.12)
    ctx.set_line_width(3)
    ctx.move_to(-14, -8)
    ctx.line_to(-4, -8)
    ctx.move_to(4, -8)
    ctx.line_to(14, -8)
    ctx.stroke()
    ctx.restore()

    # Volume da Aliya sob o cobertor
    ctx.set_source_rgb(0.34, 0.19, 0.30)
    _rounded_rect(ctx, bed_x + 70, floor_y - 196, 285, 52, 24)
    ctx.fill()

    # Notas musicais fantasmagóricas do assobio do pesadelo flutuando pelo quarto!
    for ni in range(3):
        ny = floor_y - 290 - ((t * 38 + ni * 70) % 190)
        nx = 320 + ni * 145 + math.sin(t * 2.4 + ni) * 18
        ctx.set_source_rgba(0.95, 0.84, 0.30, 0.52)
        ctx.arc(nx, ny, 8, 0, math.tau)
        ctx.fill()
        ctx.set_line_width(3)
        ctx.move_to(nx + 7, ny)
        ctx.line_to(nx + 7, ny - 28)
        ctx.line_to(nx + 22, ny - 22)
        ctx.stroke()

    _draw_vignette_and_grain(ctx, 0.55)


def shot_doll_03_closer_to_bed(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 3: Manhã — fotos dos amigos apagadas na parede, cadeira vazia e a boneca agora de pé num banquinho colada na cama com rosto quase humano!"""
    zoom = 1.0 + 0.14 * prog
    floor_y = 1385.0
    ctx.save()
    ctx.translate(W * 0.56, H * 0.62)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.56, -H * 0.62)

    _, bed_x = _draw_aliya_bedroom(
        ctx, 0.0, floor_y, t, morning=True, faded_photos=True, clock_str="07:15", rock_angle=0.0, doll_in_chair=False
    )

    # Banquinho baixo entre a cadeira e o criado-mudo (sem cobrir o relógio!) + boneca com feições humanas!
    st_x = bed_x - 188
    ctx.set_source_rgb(0.30, 0.20, 0.14)
    _rounded_rect(ctx, st_x - 36, floor_y - 82, 76, 14, 5)
    ctx.rectangle(st_x - 28, floor_y - 68, 10, 68)
    ctx.rectangle(st_x + 20, floor_y - 68, 10, 68)
    ctx.fill()

    _draw_yellow_dress_doll(
        ctx, x=st_x + 2, foot_y=floor_y - 80, scale=1.12, facing=1, humanized=0.68, sitting=False, t=t
    )

    # Aliya recua ao lado da cama com as mãos na cabeça ao ver a boneca colada nela!
    _draw_stylized_rig(
        ctx,
        x=bed_x + 215,
        foot_y=floor_y + 24,
        scale=0.82,
        facing=-1,
        coat_rgb=(0.58, 0.20, 0.28),
        pants_rgb=(0.14, 0.16, 0.22),
        hair_rgb=(0.14, 0.10, 0.09),
        skin_rgb=(0.86, 0.69, 0.57),
        hair_style="curly",
        pose="hands_on_head",
        emotion="terrified",
        t=t * 0.6,
    )

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.46)


def shot_doll_04_basement_letter(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 4: De volta ao porão escuro com lanterna, Aliya lê a carta antiga da Susie ('A boneca está virando eu... ela ainda tem fome')."""
    floor_y = 1390.0
    _draw_grandma_basement(ctx, 0.0, floor_y, t, dim=0.45)

    # Aliya segurando a lanterna horizontalmente p/ frente sobre a caixa aberta da Susie
    _draw_stylized_rig(
        ctx,
        x=310,
        foot_y=floor_y + 22,
        scale=0.82,
        facing=1,
        coat_rgb=(0.58, 0.20, 0.28),
        pants_rgb=(0.14, 0.16, 0.22),
        hair_rgb=(0.14, 0.10, 0.09),
        skin_rgb=(0.86, 0.69, 0.57),
        hair_style="curly",
        pose="hold_flashlight",
        emotion="terrified",
        t=t,
        prop="flashlight",
    )

    # Caixa aberta no chão iluminada pelo facho da lanterna
    ctx.set_source_rgb(0.52, 0.38, 0.24)
    _rounded_rect(ctx, 590, floor_y - 108, 175, 114, 6)
    ctx.fill()

    # Carta manuscrita antiga em destaque diegético no topo-centro da tela!
    appear = min(1.0, prog * 2.2)
    ctx.save()
    ctx.translate(540, 560)
    ctx.scale(0.92 + 0.08 * appear, 0.92 + 0.08 * appear)
    ctx.set_source_rgba(0, 0, 0, 0.55 * appear)
    _rounded_rect(ctx, -340, -145, 680, 290, 14)
    ctx.fill()
    ctx.set_source_rgba(0.93, 0.87, 0.72, 0.96 * appear)
    _rounded_rect(ctx, -330, -155, 660, 280, 10)
    ctx.fill()

    ctx.set_source_rgba(0.24, 0.12, 0.10, 0.94 * appear)
    ctx.select_font_face("Georgia", cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(29)
    ctx.move_to(-285, -72)
    ctx.show_text("Carta de Susie:")
    ctx.set_font_size(27)
    ctx.move_to(-285, -12)
    ctx.show_text("\"A boneca está virando eu...")
    ctx.set_source_rgba(0.72, 0.08, 0.12, 0.96 * appear)
    ctx.move_to(-285, 48)
    ctx.show_text("...e ela ainda está com fome.\"")
    ctx.restore()

    _draw_vignette_and_grain(ctx, 0.58)


def shot_doll_05_empty_chair_3am(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 5: 03:33 da madrugada — Aliya acorda sentada na cama sussurrando a melodia e vê a cadeira de balanço balançando VAZIA!"""
    zoom = 1.0 + 0.15 * prog
    floor_y = 1385.0
    ctx.save()
    ctx.translate(W * 0.34, H * 0.64)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.34, -H * 0.64)

    rock = math.sin(t * 3.2) * 0.09
    _, bed_x = _draw_aliya_bedroom(
        ctx, 0.0, floor_y, t, morning=False, clock_str="03:33", rock_angle=rock, doll_in_chair=False
    )

    # Aliya sentada ereta na cama (pernas clipadas/cobertas dentro do colchão!) olhando em pânico para a cadeira vazia!
    ctx.save()
    ctx.rectangle(0, 0, W, floor_y - 145)
    ctx.clip()
    _draw_stylized_rig(
        ctx,
        x=bed_x + 255,
        foot_y=floor_y - 68,
        scale=0.80,
        facing=-1,
        coat_rgb=(0.58, 0.20, 0.28),
        pants_rgb=(0.38, 0.22, 0.34),
        hair_rgb=(0.14, 0.10, 0.09),
        skin_rgb=(0.86, 0.69, 0.57),
        hair_style="curly",
        pose="sit_couch",
        emotion="terrified",
        t=t * 0.5,
    )
    ctx.restore()
    ctx.set_source_rgb(0.34, 0.19, 0.31)
    _rounded_rect(ctx, bed_x + 30, floor_y - 175, 275, 62, 22)
    ctx.fill()

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.58)


def shot_doll_06_mirror_smile_twist(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 6 (Clímax): Aliya paralisada sem sorrir diante da cômoda, enquanto o REFLEXO dela no espelho abre um sorriso sinistro!"""
    zoom = 1.02 + 0.16 * prog
    floor_y = 1385.0
    ctx.save()
    ctx.translate(W * 0.62, H * 0.56)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.62, -H * 0.56)

    _draw_aliya_bedroom(
        ctx, 0.0, floor_y, t, morning=False, clock_str="03:34", rock_angle=0.0, doll_in_chair=False, show_mirror_dresser=True
    )

    # Cômoda de madeira na altura real da cintura (225px) + grande espelho oval/retangular emoldurado acima!
    dx = 545
    dw = 385
    ctx.set_source_rgb(0.24, 0.15, 0.11)
    _rounded_rect(ctx, dx, floor_y - 225, dw, 225, 10)
    ctx.fill()
    ctx.set_source_rgba(0.14, 0.08, 0.06, 0.7)
    for dr_y in (floor_y - 195, floor_y - 120):
        _rounded_rect(ctx, dx + 22, dr_y, dw - 44, 58, 6)
    ctx.fill()

    # Moldura e vidro do espelho da cômoda (y = floor_y - 650 .. floor_y - 225)
    mx, my, mw, mh = dx + 38, floor_y - 655, 308, 430
    ctx.set_source_rgb(0.32, 0.22, 0.14)
    _rounded_rect(ctx, mx - 14, my - 14, mw + 28, mh + 28, 18)
    ctx.fill()

    ctx.save()
    _rounded_rect(ctx, mx, my, mw, mh, 12)
    ctx.clip()
    m_bg = cairo.LinearGradient(mx, my, mx, my + mh)
    m_bg.add_color_stop_rgb(0.0, 0.08, 0.10, 0.18)
    m_bg.add_color_stop_rgb(1.0, 0.18, 0.16, 0.20)
    ctx.set_source(m_bg)
    ctx.rectangle(mx, my, mw, mh)
    ctx.fill()

    # O REFLEXO da Aliya dentro do espelho vestindo tom amarelado sutil e abrindo um SORRISO SINISTRO!
    smile_on = prog > 0.22
    _draw_stylized_rig(
        ctx,
        x=mx + mw * 0.54,
        foot_y=floor_y + 18,
        scale=0.82,
        facing=-1,
        coat_rgb=(0.76, 0.62, 0.18) if smile_on else (0.58, 0.20, 0.28),
        pants_rgb=(0.14, 0.16, 0.22),
        hair_rgb=(0.14, 0.10, 0.09),
        skin_rgb=(0.92, 0.86, 0.78),
        hair_style="curly",
        pose="stand_watch",
        emotion="creepy_smile" if smile_on else "calm",
        t=t * 0.3,
    )
    # Brilho diagonal no vidro do espelho
    ctx.set_source_rgba(1, 1, 1, 0.10)
    ctx.move_to(mx + 35, my)
    ctx.line_to(mx + 105, my)
    ctx.line_to(mx + 10, my + mh)
    ctx.line_to(mx - 45, my + mh)
    ctx.close_path()
    ctx.fill()
    ctx.restore()

    # A VERDADEIRA Aliya em 1º plano à esquerda olhando para o espelho, PARALISADA e SEM SORRIR!
    _draw_stylized_rig(
        ctx,
        x=355,
        foot_y=floor_y + 28,
        scale=0.83,
        facing=1,
        coat_rgb=(0.58, 0.20, 0.28),
        pants_rgb=(0.14, 0.16, 0.22),
        hair_rgb=(0.14, 0.10, 0.09),
        skin_rgb=(0.86, 0.69, 0.57),
        hair_style="curly",
        pose="step_back",
        emotion="terrified",
        t=t * 0.3,
    )

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.58)


# ==============================================================================
# BLOCO 3: RELATOS DO REDDIT (1xz9tu3) — JOALHERIA & CARTÃO DE CRÉDITO RETIDO
# ==============================================================================

def _draw_jewelry_store_env(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    t: float,
    card_on_counter: bool = False,
) -> float:
    """Interior iluminado e elegante de joalheria de shopping (vitrines na cintura = 212px de altura!)."""
    # Parede creme/champanhe sofisticada de shopping
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.18, 0.19, 0.25)
    wall.add_color_stop_rgb(1.0, 0.26, 0.27, 0.35)
    ctx.set_source(wall)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Letreiro luminoso elegante no alto com diamantes vetoriais (sem depender de glifos emoji!)
    lx_s = 355 - cam_x * 0.45
    ctx.set_source_rgba(0.96, 0.82, 0.42, 0.92)
    for dx_star in (lx_s - 26, lx_s + 372):
        ctx.move_to(dx_star, 374)
        ctx.line_to(dx_star + 10, 386)
        ctx.line_to(dx_star, 398)
        ctx.line_to(dx_star - 10, 386)
        ctx.close_path()
        ctx.fill()
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(27)
    ctx.move_to(lx_s, 395)
    ctx.show_text("JOALHERIA  •  SHOPPING")

    # 3 Nichos iluminados na parede com bustos de veludo e colares de ouro!
    for ni in range(3):
        nx = 135 + ni * 295 - cam_x * 0.50
        ny = floor_y - 555
        glow = cairo.RadialGradient(nx + 95, ny + 90, 12, nx + 95, ny + 110, 165)
        glow.add_color_stop_rgba(0.0, 1.0, 0.88, 0.52, 0.28)
        glow.add_color_stop_rgba(1.0, 1.0, 0.88, 0.52, 0.0)
        ctx.set_source(glow)
        ctx.arc(nx + 95, ny + 110, 165, 0, math.tau)
        ctx.fill()

        ctx.set_source_rgb(0.13, 0.15, 0.22)
        _rounded_rect(ctx, nx, ny, 190, 235, 14)
        ctx.fill()
        ctx.set_source_rgba(0.94, 0.78, 0.36, 0.65)
        ctx.set_line_width(2.5)
        _rounded_rect(ctx, nx, ny, 190, 235, 14)
        ctx.stroke()

        # Busto expositor + colar dourado brilhante
        ctx.set_source_rgb(0.24, 0.14, 0.22)
        ctx.move_to(nx + 62, ny + 195)
        ctx.line_to(nx + 76, ny + 115)
        ctx.line_to(nx + 114, ny + 115)
        ctx.line_to(nx + 128, ny + 195)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.84, 0.26)
        ctx.set_line_width(3.5)
        ctx.arc(nx + 95, ny + 126, 20, 0.12 * math.pi, 0.88 * math.pi)
        ctx.stroke()

    # Piso de porcelanato claro polido do shopping
    f_grad = cairo.LinearGradient(0, floor_y, 0, H)
    f_grad.add_color_stop_rgb(0.0, 0.22, 0.24, 0.30)
    f_grad.add_color_stop_rgb(1.0, 0.14, 0.15, 0.20)
    ctx.set_source(f_grad)
    ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
    ctx.fill()

    return 515 - cam_x * 0.68


def _draw_jewelry_counter_foreground(
    ctx: cairo.Context,
    counter_x: float,
    floor_y: float,
    card_on_counter: bool = False,
) -> None:
    """Balcão-vitrine de vidro + caixa registradora desenhado na frente das pernas do vendedor (oclusão real!)."""
    cw, ch = 465.0, 212.0
    cy = floor_y - ch

    # Base de madeira nobre escura apoiada firmemente no chão (cobrindo os pés de quem está atrás!)
    ctx.set_source_rgb(0.18, 0.14, 0.16)
    _rounded_rect(ctx, counter_x, cy + 82, cw, ch - 68, 8)
    ctx.fill()
    ctx.set_source_rgb(0.86, 0.72, 0.36)
    ctx.rectangle(counter_x, cy + 80, cw, 5)
    ctx.fill()

    # Vitrine superior transparente expondo colares internos
    ctx.set_source_rgba(0.62, 0.84, 0.96, 0.26)
    _rounded_rect(ctx, counter_x, cy, cw, 82, 6)
    ctx.fill()
    ctx.set_source_rgba(0.88, 0.94, 1.0, 0.65)
    ctx.set_line_width(3)
    _rounded_rect(ctx, counter_x, cy, cw, 82, 6)
    ctx.stroke()

    for j_i in range(3):
        jx = counter_x + 55 + j_i * 110
        ctx.set_source_rgb(0.28, 0.16, 0.24)
        _rounded_rect(ctx, jx, cy + 42, 64, 30, 6)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.84, 0.28)
        ctx.set_line_width(2.8)
        ctx.arc(jx + 32, cy + 50, 16, 0.1 * math.pi, 0.9 * math.pi)
        ctx.stroke()

    # Terminal de caixa + maquininha de cartão sobre o tampo de vidro
    ctx.set_source_rgb(0.10, 0.12, 0.16)
    _rounded_rect(ctx, counter_x + 315, cy - 68, 92, 68, 8)
    ctx.fill()
    ctx.set_source_rgb(0.24, 0.68, 0.92)
    _rounded_rect(ctx, counter_x + 323, cy - 60, 76, 46, 4)
    ctx.fill()
    # Maquininha de cartão
    ctx.set_source_rgb(0.14, 0.16, 0.20)
    _rounded_rect(ctx, counter_x + 165, cy - 26, 44, 26, 5)
    ctx.fill()

    if card_on_counter:
        # Cartão de crédito azul/dourado jogado sobre o vidro do balcão!
        ctx.set_source_rgb(0.16, 0.48, 0.88)
        _rounded_rect(ctx, counter_x + 95, cy - 14, 48, 12, 3)
        ctx.fill()
        ctx.set_source_rgb(0.98, 0.82, 0.26)
        ctx.rectangle(counter_x + 102, cy - 11, 10, 6)
        ctx.fill()


def _draw_narrator_and_cousin(
    ctx: cairo.Context,
    nx: float,
    cx_pos: float,
    floor_y: float,
    t: float,
    n_pose: str = "stand_watch",
    n_emo: str = "calm",
    c_pose: str = "talk_gesture",
    c_emo: str = "calm",
    c_prop: str = "",
    facing: int = 1,
) -> None:
    """As duas primas consistentes em todas as 6 cenas da joalheria."""
    # Narradora (jaqueta verde-petróleo, rabo de cavalo)
    _draw_stylized_rig(
        ctx,
        x=nx,
        foot_y=floor_y + 24,
        scale=0.80,
        facing=facing,
        coat_rgb=(0.16, 0.56, 0.58),
        pants_rgb=(0.14, 0.16, 0.24),
        hair_rgb=(0.24, 0.15, 0.10),
        skin_rgb=(0.90, 0.74, 0.62),
        hair_style="ponytail",
        pose=n_pose,
        emotion=n_emo,
        t=t * 0.85,
    )
    # Prima (blazer coral-rosado elegante, cabelos longos escuros)
    _draw_stylized_rig(
        ctx,
        x=cx_pos,
        foot_y=floor_y + 28,
        scale=0.82,
        facing=facing,
        coat_rgb=(0.84, 0.28, 0.38),
        pants_rgb=(0.12, 0.14, 0.20),
        hair_rgb=(0.12, 0.09, 0.09),
        skin_rgb=(0.92, 0.76, 0.65),
        hair_style="long",
        pose=c_pose,
        emotion=c_emo,
        t=t,
        prop=c_prop,
    )


def _draw_jewelry_clerk(
    ctx: cairo.Context,
    x: float,
    floor_y: float,
    t: float,
    pose: str = "talk_gesture",
    emotion: str = "smirk",
    facing: int = -1,
) -> None:
    """Vendedor sem-noção de terno azul-marinho posicionado atrás do balcão."""
    _draw_stylized_rig(
        ctx,
        x=x,
        foot_y=floor_y + 2,
        scale=0.85,
        facing=facing,
        coat_rgb=(0.16, 0.20, 0.30),
        pants_rgb=(0.11, 0.13, 0.19),
        hair_rgb=(0.14, 0.12, 0.11),
        skin_rgb=(0.88, 0.72, 0.60),
        hair_style="short",
        outfit_style="formal",
        pose=pose,
        emotion=emotion,
        t=t,
    )


def shot_rel_card_01_jewelry_browse(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 1: Narradora e prima entram olhando a vitrine da joalheria; vendedor já se aproxima dando em cima e leva corte educado."""
    cam_x = -25.0 + 45.0 * prog
    floor_y = 1385.0
    counter_x = _draw_jewelry_store_env(ctx, cam_x, floor_y, t)

    _draw_jewelry_clerk(ctx, counter_x + 210, floor_y, t, pose="talk_gesture", emotion="smirk", facing=-1)
    _draw_jewelry_counter_foreground(ctx, counter_x, floor_y)

    walk_in = min(1.0, prog * 1.6)
    _draw_narrator_and_cousin(
        ctx,
        nx=145 + 65 * walk_in - cam_x * 0.68,
        cx_pos=305 + 75 * walk_in - cam_x * 0.68,
        floor_y=floor_y,
        t=t,
        n_pose="walk" if walk_in < 0.95 else "stand_watch",
        n_emo="calm",
        c_pose="walk" if walk_in < 0.95 else "talk_gesture",
        c_emo="uneasy",
    )
    _draw_vignette_and_grain(ctx, 0.36)


def shot_rel_card_02_hand_card_register(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 2: No caixa, a prima entrega o cartão de crédito azul/dourado e o vendedor estica a mão tentando tocar a mão dela!"""
    zoom = 1.02 + 0.12 * prog
    floor_y = 1385.0
    ctx.save()
    ctx.translate(W * 0.54, H * 0.58)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.54, -H * 0.58)

    counter_x = _draw_jewelry_store_env(ctx, 20.0, floor_y, t)
    _draw_jewelry_clerk(ctx, counter_x + 175, floor_y, t, pose="point_argue", emotion="creepy_smile", facing=-1)
    _draw_jewelry_counter_foreground(ctx, counter_x, floor_y)

    _draw_narrator_and_cousin(
        ctx,
        nx=215,
        cx_pos=395,
        floor_y=floor_y,
        t=t,
        n_pose="arms_crossed",
        n_emo="uneasy",
        c_pose="point_argue",
        c_emo="uneasy",
    )

    # Cartão de crédito azul/dourado bem no encontro das mãos sobre o balcão!
    card_x = 528 + 18 * prog
    card_y = floor_y - 252
    ctx.set_source_rgb(0.16, 0.52, 0.92)
    _rounded_rect(ctx, card_x, card_y, 52, 32, 5)
    ctx.fill()
    ctx.set_source_rgb(0.98, 0.82, 0.24)
    _rounded_rect(ctx, card_x + 7, card_y + 10, 12, 9, 2)
    ctx.fill()

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.38)


def shot_rel_card_03_snatch_blackmail(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 3: O vendedor puxa o cartão pra trás fora do alcance dela com sorriso cínico exigindo um encontro!"""
    floor_y = 1385.0
    counter_x = _draw_jewelry_store_env(ctx, 25.0, floor_y, t)

    # Vendedor recuando o corpo e erguendo o cartão longe da mão dela!
    clerk_x = counter_x + 215 + 35 * min(1.0, prog * 1.8)
    _draw_jewelry_clerk(ctx, clerk_x, floor_y, t, pose="step_back", emotion="smirk", facing=-1)

    # Cartão retido na mão erguida do vendedor + balão visual de chantagem (Cartão <-> Coração)!
    ctx.set_source_rgb(0.16, 0.52, 0.92)
    _rounded_rect(ctx, clerk_x - 75, floor_y - 315, 50, 30, 5)
    ctx.fill()
    ctx.set_source_rgb(0.98, 0.82, 0.24)
    _rounded_rect(ctx, clerk_x - 68, floor_y - 306, 11, 8, 2)
    ctx.fill()

    # Balão diegético da condição absurda do vendedor
    bx_b, by_b = clerk_x - 140, floor_y - 540
    ctx.set_source_rgba(0.12, 0.14, 0.22, 0.92)
    _rounded_rect(ctx, bx_b, by_b, 215, 72, 16)
    ctx.fill()
    ctx.set_source_rgb(0.96, 0.34, 0.46)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(22)
    ctx.move_to(bx_b + 20, by_b + 44)
    ctx.show_text("SÓ SE SAIR COMIGO!")

    _draw_jewelry_counter_foreground(ctx, counter_x, floor_y)

    _draw_narrator_and_cousin(
        ctx,
        nx=210,
        cx_pos=390,
        floor_y=floor_y,
        t=t,
        n_pose="hands_on_head",
        n_emo="shocked",
        c_pose="point_argue",
        c_emo="angry",
    )
    _draw_vignette_and_grain(ctx, 0.38)


def shot_rel_card_04_delusional_brag(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 4: A prima diz NÃO e exige o cartão, mas o sem-noção fica gesticulando e planejando o jantar imaginário!"""
    floor_y = 1385.0
    counter_x = _draw_jewelry_store_env(ctx, 20.0, floor_y, t)

    _draw_jewelry_clerk(ctx, counter_x + 215, floor_y, t, pose="talk_gesture", emotion="smirk", facing=-1)
    _draw_jewelry_counter_foreground(ctx, counter_x, floor_y)

    _draw_narrator_and_cousin(
        ctx,
        nx=205,
        cx_pos=385,
        floor_y=floor_y,
        t=t,
        n_pose="arms_crossed",
        n_emo="angry",
        c_pose="point_argue",
        c_emo="angry",
    )

    # Balão de fala firme "NÃO! MEU CARTÃO!" da prima vs nuvem delirante do vendedor
    ctx.set_source_rgba(0.86, 0.20, 0.26, 0.94)
    _rounded_rect(ctx, 285, floor_y - 525, 225, 62, 14)
    ctx.fill()
    ctx.set_source_rgb(1, 1, 1)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(21)
    ctx.move_to(303, floor_y - 486)
    ctx.show_text("NÃO! DEVOLVE AGORA!")

    _draw_vignette_and_grain(ctx, 0.38)


def shot_rel_card_05_police_speakerphone(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 5: A prima saca o celular, liga p/ a Polícia denunciando roubo de cartão no VIVA-VOZ e o vendedor gela na hora!"""
    zoom = 1.0 + 0.14 * prog
    floor_y = 1385.0
    ctx.save()
    ctx.translate(W * 0.52, H * 0.54)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.52, -H * 0.54)

    counter_x = _draw_jewelry_store_env(ctx, 20.0, floor_y, t)

    # Vendedor entra em pânico imediato com as mãos na cabeça suando frio!
    _draw_jewelry_clerk(ctx, counter_x + 215, floor_y, t, pose="hands_on_head", emotion="terrified", facing=-1)
    _draw_jewelry_counter_foreground(ctx, counter_x, floor_y)

    _draw_narrator_and_cousin(
        ctx,
        nx=205,
        cx_pos=395,
        floor_y=floor_y,
        t=t,
        n_pose="arms_crossed",
        n_emo="smirk",
        c_pose="hold_phone",
        c_emo="angry",
        c_prop="phone",
    )

    # Ondas sonoras do VIVA-VOZ saindo do celular em direção ao vendedor!
    p_ring = (t * 2.8) % 1.0
    ctx.set_source_rgba(0.28, 0.88, 1.0, (1.0 - p_ring) * 0.75)
    ctx.set_line_width(4.0)
    for r_o in (0.0, 26.0):
        ctx.arc(485, floor_y - 265, 28 + p_ring * 95 + r_o, -0.45 * math.pi, 0.45 * math.pi)
        ctx.stroke()

    # Card HUD de chamada policial em Viva-Voz no topo-centro!
    ctx.set_source_rgba(0.08, 0.11, 0.18, 0.95)
    _rounded_rect(ctx, 290, 480, 500, 128, 22)
    ctx.fill()
    ctx.set_source_rgb(0.96, 0.24, 0.30)
    ctx.set_line_width(4)
    _rounded_rect(ctx, 290, 480, 500, 128, 22)
    ctx.stroke()
    ctx.arc(352, 544, 28, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(1, 1, 1)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(25)
    ctx.move_to(402, 535)
    ctx.show_text("EMERGÊNCIA 190 • POLÍCIA")
    ctx.set_source_rgb(0.32, 0.92, 0.62)
    # Ícone vetorial limpo de alto-falante (sem tofu de glifo!)
    ctx.move_to(402, 562)
    ctx.line_to(410, 562)
    ctx.line_to(418, 555)
    ctx.line_to(418, 575)
    ctx.line_to(410, 568)
    ctx.line_to(402, 568)
    ctx.close_path()
    ctx.fill()
    ctx.set_font_size(20)
    ctx.move_to(428, 572)
    ctx.show_text("VIVA-VOZ ATIVO  •  00:08")

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.38)


def shot_rel_card_06_panic_drop_walkout(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 6: Vendedor pálido joga o cartão no balcão; gerente anota a queixa e as duas saem com a sacola de cabeça erguida!"""
    floor_y = 1385.0
    counter_x = _draw_jewelry_store_env(ctx, 15.0, floor_y, t, card_on_counter=True)

    # Vendedor encolhido ao fundo levando bronca do gerente!
    _draw_jewelry_clerk(ctx, counter_x + 295, floor_y, t * 0.5, pose="step_back", emotion="terrified", facing=-1)
    # Gerente da loja (terno cinza, barba grisalha) repreendendo o vendedor atrás do balcão
    _draw_stylized_rig(
        ctx,
        x=counter_x + 135,
        foot_y=floor_y + 2,
        scale=0.85,
        facing=1,
        coat_rgb=(0.30, 0.32, 0.38),
        pants_rgb=(0.14, 0.15, 0.18),
        hair_rgb=(0.52, 0.54, 0.58),
        skin_rgb=(0.86, 0.70, 0.58),
        hair_style="bald_beard",
        outfit_style="formal",
        pose="point_argue",
        emotion="angry",
        t=t,
    )

    _draw_jewelry_counter_foreground(ctx, counter_x, floor_y, card_on_counter=(prog < 0.45))

    # As duas primas pegando a sacola e saindo vitoriosas à esquerda!
    out_x = 95 * prog
    _draw_narrator_and_cousin(
        ctx,
        nx=215 - out_x,
        cx_pos=385 - out_x,
        floor_y=floor_y,
        t=t,
        n_pose="walk" if prog > 0.35 else "shrug_judge",
        n_emo="smirk",
        c_pose="walk" if prog > 0.35 else "stand_watch",
        c_emo="smirk",
        c_prop="bag",
        facing=-1 if prog > 0.45 else 1,
    )
    _draw_vignette_and_grain(ctx, 0.36)


# ==============================================================================
# BLOCO 4: RELATOS DO REDDIT (1y6nkga) — BEBÊ CHORANDO NO RESTAURANTE +16 DO RESORT
# ==============================================================================

def _draw_resort_adults_restaurant_env(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    t: float,
    show_entry_sign: bool = True,
) -> None:
    """Terraço tropical de luxo do Resort às 19h: piscina turquesa iluminada, coqueiros, luzes pendentes e placa +16."""
    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    sky.add_color_stop_rgb(0.0, 0.06, 0.10, 0.22)
    sky.add_color_stop_rgb(0.62, 0.14, 0.20, 0.36)
    sky.add_color_stop_rgb(1.0, 0.28, 0.22, 0.34)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Coqueiros tropicais ao fundo em paralaxe
    for p_x in (140, 520, 930):
        px = p_x - cam_x * 0.28
        ctx.set_source_rgb(0.10, 0.12, 0.20)
        ctx.set_line_width(18)
        ctx.move_to(px, floor_y - 180)
        ctx.curve_to(px + 20, floor_y - 420, px - 15, floor_y - 580, px + 24, floor_y - 740)
        ctx.stroke()
        for f_ang in (-2.4, -1.8, -1.1, -0.5, 0.2, 0.8):
            ctx.save()
            ctx.translate(px + 24, floor_y - 740)
            ctx.rotate(f_ang + math.sin(t * 1.4 + p_x) * 0.03)
            _rounded_rect(ctx, 0, -8, 128, 16, 8)
            ctx.fill()
            ctx.restore()

    # Piscina turquesa iluminada do resort logo atrás do guarda-corpo de vidro
    pool_y = floor_y - 185
    p_grad = cairo.LinearGradient(0, pool_y, 0, floor_y)
    p_grad.add_color_stop_rgb(0.0, 0.08, 0.56, 0.68)
    p_grad.add_color_stop_rgb(1.0, 0.05, 0.34, 0.48)
    ctx.set_source(p_grad)
    ctx.rectangle(-120, pool_y, W + 240, 185)
    ctx.fill()

    # Guarda-corpo elegante do terraço do restaurante
    ctx.set_source_rgba(0.85, 0.92, 0.98, 0.22)
    ctx.rectangle(-120, floor_y - 215, W + 240, 215)
    ctx.fill()
    ctx.set_source_rgb(0.24, 0.26, 0.34)
    ctx.rectangle(-120, floor_y - 222, W + 240, 10)
    ctx.fill()

    # Varal de luzes quentes (bistrô tropical) no alto
    ctx.set_source_rgba(0.12, 0.14, 0.20, 0.85)
    ctx.set_line_width(2.5)
    ctx.move_to(-60, 385)
    ctx.curve_to(340, 445, 740, 445, W + 60, 385)
    ctx.stroke()
    for bi in range(8):
        bx_l = 45 + bi * 142 - (cam_x * 0.35) % 142
        by_l = 415 + math.sin(bi * 0.8) * 16
        ctx.set_source_rgba(1.0, 0.84, 0.42, 0.28)
        ctx.arc(bx_l, by_l, 34, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.92, 0.65)
        ctx.arc(bx_l, by_l, 7, 0, math.tau)
        ctx.fill()

    # Deque de madeira nobre do restaurante
    ctx.set_source_rgb(0.19, 0.13, 0.11)
    ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
    ctx.fill()

    # Totem iluminado da regra do restaurante: EXCLUSIVO ADULTOS (+16 APÓS 18:30) bem visível e sem sobreposição!
    if show_entry_sign:
        sx = 342 - cam_x * 0.58
        ctx.set_source_rgb(0.12, 0.14, 0.20)
        ctx.rectangle(sx + 108, floor_y - 310, 12, 310)
        _rounded_rect(ctx, sx + 74, floor_y - 10, 80, 12, 5)
        _rounded_rect(ctx, sx, floor_y - 435, 228, 132, 12)
        ctx.fill()
        ctx.set_source_rgb(0.94, 0.76, 0.34)
        ctx.set_line_width(3)
        _rounded_rect(ctx, sx, floor_y - 435, 228, 132, 12)
        ctx.stroke()
        ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(19)
        ctx.move_to(sx + 18, floor_y - 392)
        ctx.show_text("SÓ ADULTOS (+16)")
        ctx.set_source_rgb(0.88, 0.92, 0.98)
        ctx.set_font_size(16)
        ctx.move_to(sx + 24, floor_y - 358)
        ctx.show_text("EXCLUSIVO APÓS")
        ctx.set_source_rgb(0.98, 0.56, 0.36)
        ctx.set_font_size(20)
        ctx.move_to(sx + 68, floor_y - 324)
        ctx.show_text("18:30h")


def _draw_resort_dining_table(
    ctx: cairo.Context,
    tx: float,
    floor_y: float,
    width: float = 235.0,
    wine_glasses: int = 1,
    t: float = 0.0,
) -> None:
    """Mesa de jantar em escala real (altura 172px = 0,78m) com toalha branca, luminária de mesa e taças verticais."""
    ty = floor_y - 172
    # Perna central e base
    ctx.set_source_rgb(0.12, 0.13, 0.16)
    ctx.rectangle(tx + width * 0.5 - 9, ty + 20, 18, 152)
    _rounded_rect(ctx, tx + width * 0.5 - 48, floor_y - 10, 96, 12, 5)
    ctx.fill()

    # Tampo e toalha branca elegante
    ctx.set_source_rgb(0.93, 0.94, 0.97)
    _rounded_rect(ctx, tx, ty, width, 28, 8)
    _rounded_rect(ctx, tx + 6, ty + 14, width - 12, 34, 6)
    ctx.fill()

    # Pequeno abajur dourado de mesa no centro
    lx = tx + width * 0.5
    ctx.set_source_rgb(0.86, 0.70, 0.32)
    ctx.rectangle(lx - 3, ty - 28, 6, 28)
    _rounded_rect(ctx, lx - 16, ty - 48, 32, 22, 6)
    ctx.fill()

    # Taças de vinho verticais sobre a mesa
    positions = [tx + 42] if wine_glasses == 1 else [tx + 40, tx + width - 58]
    for gx in positions:
        ctx.set_source_rgba(0.88, 0.94, 1.0, 0.78)
        _rounded_rect(ctx, gx, ty - 38, 18, 20, 7)
        ctx.rectangle(gx + 7.5, ty - 18, 3, 18)
        ctx.fill()
        ctx.set_source_rgba(0.68, 0.10, 0.18, 0.92)
        _rounded_rect(ctx, gx + 2, ty - 28, 14, 10, 4)
        ctx.fill()


def _draw_dining_chair(ctx: cairo.Context, cx_ch: float, floor_y: float, facing: int = 1) -> None:
    """Cadeira de restaurante proporcional (assento a 94px, encosto a 215px)."""
    ctx.save()
    ctx.translate(cx_ch, floor_y)
    ctx.scale(facing, 1.0)
    ctx.set_source_rgb(0.24, 0.16, 0.12)
    _rounded_rect(ctx, -38, -215, 12, 215, 4)  # encosto + pé traseiro
    _rounded_rect(ctx, 22, -94, 10, 94, 4)     # pé dianteiro
    _rounded_rect(ctx, -38, -98, 72, 14, 5)    # assento
    ctx.fill()
    ctx.restore()


def _draw_baby_in_highchair(
    ctx: cairo.Context,
    x: float,
    floor_y: float,
    t: float,
    crying: bool = True,
    empty_chair: bool = False,
) -> None:
    """Cadeirão infantil de restaurante (232px alt) + bebê de 6 meses proporcional (112px) chorando aos berros!"""
    # Estrutura do cadeirão de madeira clara
    ctx.set_source_rgb(0.68, 0.50, 0.32)
    ctx.set_line_width(8)
    ctx.move_to(x - 32, floor_y)
    ctx.line_to(x - 20, floor_y - 232)
    ctx.move_to(x + 32, floor_y)
    ctx.line_to(x + 20, floor_y - 165)
    ctx.stroke()
    _rounded_rect(ctx, x - 26, floor_y - 152, 54, 12, 4)  # assento alto
    _rounded_rect(ctx, x - 14, floor_y - 182, 48, 10, 4)  # bandeja infantil
    ctx.fill()

    if empty_chair:
        return

    # Bebê de 6 meses sentado no cadeirão
    by = floor_y - 154
    wob = math.sin(t * 16.0) * 2.5 if crying else 0.0
    # Macacãozinho azul-bebê
    ctx.set_source_rgb(0.46, 0.76, 0.96)
    _rounded_rect(ctx, x - 18 + wob, by - 52, 36, 48, 14)
    ctx.fill()
    # Bracinhos erguidos agitando no choro!
    arm_up = abs(math.sin(t * 12.0)) * 12.0 if crying else 0.0
    ctx.set_source_rgb(0.95, 0.78, 0.68)
    _rounded_rect(ctx, x - 28 + wob, by - 54 - arm_up, 12, 24, 6)
    _rounded_rect(ctx, x + 16 + wob, by - 54 - arm_up, 12, 24, 6)
    ctx.fill()
    # Cabecinha redonda proporcional de bebê (r = 21px vs r = 38px de adulto!)
    ctx.set_source_rgb(0.96, 0.74, 0.66) if crying else ctx.set_source_rgb(0.94, 0.78, 0.68)
    ctx.arc(x + wob, by - 72, 22, 0, math.tau)
    ctx.fill()
    # Topetinho de cabelo
    ctx.set_source_rgb(0.32, 0.20, 0.12)
    ctx.arc(x + wob, by - 92, 7, 0, math.tau)
    ctx.fill()

    if crying:
        # Olhinhos apertados + boca aberta no berreiro + lágrimas + ondas vermelhas de choro!
        ctx.set_source_rgb(0.22, 0.12, 0.12)
        ctx.set_line_width(2.5)
        ctx.move_to(x - 10 + wob, by - 76)
        ctx.line_to(x - 3 + wob, by - 73)
        ctx.move_to(x + 10 + wob, by - 76)
        ctx.line_to(x + 3 + wob, by - 73)
        ctx.stroke()
        ctx.set_source_rgb(0.55, 0.10, 0.14)
        _rounded_rect(ctx, x - 7 + wob, by - 68, 14, 12, 6)
        ctx.fill()
        # Lágrimas azuis saltando
        ctx.set_source_rgba(0.45, 0.84, 1.0, 0.88)
        ctx.arc(x - 16, by - 70 + (t * 25) % 14, 3.5, 0, math.tau)
        ctx.arc(x + 16, by - 70 + (t * 25 + 6) % 14, 3.5, 0, math.tau)
        ctx.fill()
        # Ondas sonoras fortes do choro invadindo o restaurante!
        pw = (t * 3.0) % 1.0
        ctx.set_source_rgba(1.0, 0.34, 0.34, (1.0 - pw) * 0.68)
        ctx.set_line_width(3.8)
        for ro in (0.0, 26.0):
            ctx.arc(x, by - 82, 28 + pw * 105 + ro, -0.85 * math.pi, -0.15 * math.pi)
            ctx.stroke()


def _draw_protagonist_resort(
    ctx: cairo.Context,
    x: float,
    foot_y: float,
    t: float,
    pose: str = "sit_bench",
    emotion: str = "calm",
    facing: int = 1,
    prop: str = "",
) -> None:
    _draw_stylized_rig(
        ctx,
        x=x,
        foot_y=foot_y,
        scale=0.83,
        facing=facing,
        coat_rgb=(0.20, 0.48, 0.74),
        pants_rgb=(0.86, 0.84, 0.78),
        hair_rgb=(0.18, 0.12, 0.09),
        skin_rgb=(0.90, 0.74, 0.62),
        hair_style="short",
        pose=pose,
        emotion=emotion,
        t=t,
        prop=prop,
    )


def shot_rel_resort_01_adults_only_entry(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 1: Protagonista chega tranquilo às 19h passando pelo totem 'SÓ ADULTOS (+16 APÓS 18:30)' e senta na mesa."""
    cam_x = -20.0 + 40.0 * prog
    floor_y = 1390.0
    _draw_resort_adults_restaurant_env(ctx, cam_x, floor_y, t, show_entry_sign=True)

    _draw_dining_chair(ctx, 155 - cam_x * 0.65, floor_y, facing=1)
    _draw_resort_dining_table(ctx, 195 - cam_x * 0.65, floor_y, width=195, wine_glasses=1, t=t)

    if prog < 0.62:
        wx = 610 - 410 * (prog / 0.62) - cam_x * 0.65
        _draw_protagonist_resort(ctx, wx, floor_y + 20, t, pose="walk", emotion="happy", facing=-1)
    else:
        _draw_protagonist_resort(ctx, 158 - cam_x * 0.65, floor_y + 12, t, pose="sit_bench", emotion="calm", facing=1)

    _draw_vignette_and_grain(ctx, 0.36)


def shot_rel_resort_02_crying_baby_table(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 2: Plano das duas mesas lado a lado — protagonista chocado à esquerda enquanto o bebê no cadeirão berra junto ao casal e à sogra!"""
    floor_y = 1390.0
    _draw_resort_adults_restaurant_env(ctx, 15.0, floor_y, t, show_entry_sign=True)

    # Mesa 1 (Esquerda): Protagonista tentando jantar
    _draw_dining_chair(ctx, 115, floor_y, facing=1)
    _draw_protagonist_resort(ctx, 118, floor_y + 12, t, pose="sit_bench", emotion="shocked", facing=1)
    _draw_resort_dining_table(ctx, 155, floor_y, width=185, wine_glasses=1, t=t)

    # Mesa 2 (Direita): Casal + Sogra + Bebê de 6 meses berrando no cadeirão!
    _draw_dining_chair(ctx, 685, floor_y, facing=1)
    _draw_stylized_rig(
        ctx, x=688, foot_y=floor_y + 12, scale=0.82, facing=1,
        coat_rgb=(0.22, 0.58, 0.42), pants_rgb=(0.16, 0.18, 0.24), hair_rgb=(0.20, 0.14, 0.10),
        hair_style="short", pose="sit_bench", emotion="tense", t=t,
    )  # Pai
    _draw_stylized_rig(
        ctx, x=835, foot_y=floor_y + 18, scale=0.79, facing=-1,
        coat_rgb=(0.56, 0.30, 0.66), pants_rgb=(0.18, 0.18, 0.24), hair_rgb=(0.58, 0.60, 0.64),
        hair_style="bob", glasses=True, pose="stand_watch", emotion="tense", t=t * 0.6,
    )  # Sogra
    _draw_dining_chair(ctx, 975, floor_y, facing=-1)
    _draw_stylized_rig(
        ctx, x=972, foot_y=floor_y + 12, scale=0.80, facing=-1,
        coat_rgb=(0.88, 0.68, 0.22), pants_rgb=(0.20, 0.22, 0.30), hair_rgb=(0.34, 0.20, 0.12),
        hair_style="long", pose="sit_bench", emotion="uneasy", t=t,
    )  # Mãe

    _draw_resort_dining_table(ctx, 720, floor_y, width=215, wine_glasses=2, t=t)
    _draw_baby_in_highchair(ctx, x=605, floor_y=floor_y + 10, t=t, crying=True)

    _draw_vignette_and_grain(ctx, 0.38)


def shot_rel_resort_03_four_times_headache(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 3: 45 minutos e 4 crises de choro — pai anda pra lá e pra cá com o bebê chorando no colo; protagonista exausto."""
    floor_y = 1390.0
    _draw_resort_adults_restaurant_env(ctx, 15.0, floor_y, t, show_entry_sign=False)

    # Protagonista de pé/inclinado junto à sua mesa com as mãos na cabeça de dor de cabeça!
    _draw_dining_chair(ctx, 125, floor_y, facing=1)
    _draw_resort_dining_table(ctx, 165, floor_y, width=185, wine_glasses=1, t=t)
    _draw_protagonist_resort(ctx, 125, floor_y + 22, t * 0.6, pose="hands_on_head", emotion="angry", facing=1)

    # Mesa da família com cadeirão vazio enquanto o Pai volta trazendo o bebê que volta a chorar!
    _draw_baby_in_highchair(ctx, x=585, floor_y=floor_y + 10, t=t, crying=False, empty_chair=True)
    _draw_resort_dining_table(ctx, 715, floor_y, width=215, wine_glasses=2, t=t)
    _draw_dining_chair(ctx, 968, floor_y, facing=-1)
    _draw_stylized_rig(
        ctx, x=965, foot_y=floor_y + 12, scale=0.80, facing=-1,
        coat_rgb=(0.88, 0.68, 0.22), pants_rgb=(0.20, 0.22, 0.30), hair_rgb=(0.34, 0.20, 0.12),
        hair_style="long", pose="sit_bench", emotion="tense", t=t,
    )

    dad_x = 820 - 155 * math.sin(prog * math.pi)
    _draw_stylized_rig(
        ctx, x=dad_x, foot_y=floor_y + 24, scale=0.83, facing=-1,
        coat_rgb=(0.22, 0.58, 0.42), pants_rgb=(0.16, 0.18, 0.24), hair_rgb=(0.20, 0.14, 0.10),
        hair_style="short", pose="fold_clothes", emotion="uneasy", t=t,
    )
    # Bebê no colo do pai voltando a abrir o berreiro!
    ctx.set_source_rgb(0.46, 0.76, 0.96)
    _rounded_rect(ctx, dad_x - 54, floor_y - 252, 34, 42, 14)
    ctx.fill()
    ctx.set_source_rgb(0.96, 0.74, 0.66)
    ctx.arc(dad_x - 38, floor_y - 270, 20, 0, math.tau)
    ctx.fill()
    pw = (t * 3.2) % 1.0
    ctx.set_source_rgba(1.0, 0.34, 0.34, (1.0 - pw) * 0.70)
    ctx.set_line_width(3.6)
    ctx.arc(dad_x - 38, floor_y - 280, 24 + pw * 85, 0.9 * math.pi, 1.9 * math.pi)
    ctx.stroke()

    # Contador visual claro das 4 crises de choro!
    ctx.set_source_rgba(0.10, 0.13, 0.22, 0.92)
    _rounded_rect(ctx, 370, 490, 340, 74, 18)
    ctx.fill()
    ctx.set_source_rgb(1.0, 0.42, 0.36)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(25)
    ctx.move_to(398, 536)
    ctx.show_text("4x CHORO EM 45 MIN!")

    _draw_vignette_and_grain(ctx, 0.38)


def shot_rel_resort_04_ask_waitress(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 4: Protagonista conversa educadamente com a garçonete apontando para a placa +16 Só Adultos."""
    zoom = 1.02 + 0.10 * prog
    floor_y = 1390.0
    ctx.save()
    ctx.translate(W * 0.38, H * 0.58)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.38, -H * 0.58)

    _draw_resort_adults_restaurant_env(ctx, 0.0, floor_y, t, show_entry_sign=True)

    _draw_dining_chair(ctx, 155, floor_y, facing=1)
    _draw_protagonist_resort(ctx, 158, floor_y + 12, t, pose="sit_bench", emotion="calm", facing=1)
    _draw_resort_dining_table(ctx, 195, floor_y, width=190, wine_glasses=1, t=t)

    # Garçonete do resort (camisa social clara, avental preto, rabo de cavalo) sem cobrir o totem!
    wx = 605
    _draw_stylized_rig(
        ctx,
        x=wx,
        foot_y=floor_y + 24,
        scale=0.81,
        facing=-1,
        coat_rgb=(0.90, 0.92, 0.96),
        pants_rgb=(0.10, 0.11, 0.14),
        hair_rgb=(0.16, 0.11, 0.09),
        skin_rgb=(0.88, 0.72, 0.60),
        hair_style="ponytail",
        pose="talk_gesture",
        emotion="calm",
        t=t * 0.7,
    )
    # Avental preto na cintura da garçonete
    ctx.set_source_rgb(0.09, 0.10, 0.13)
    _rounded_rect(ctx, wx - 28, floor_y - 175, 54, 78, 6)
    ctx.fill()

    # Bebê ainda chorando na mesa da direita ao fundo!
    _draw_resort_dining_table(ctx, 795, floor_y, width=195, wine_glasses=2, t=t)
    _draw_baby_in_highchair(ctx, x=725, floor_y=floor_y + 8, t=t, crying=True)

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.36)


def shot_rel_resort_05_family_escorted_out(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 5: Garçonete orienta a saída; o casal e a sogra saem irritados levando o bebê e olhando torto para o protagonista!"""
    floor_y = 1390.0
    _draw_resort_adults_restaurant_env(ctx, 15.0, floor_y, t, show_entry_sign=True)

    _draw_dining_chair(ctx, 120, floor_y, facing=1)
    _draw_protagonist_resort(ctx, 123, floor_y + 12, t * 0.5, pose="sit_bench", emotion="calm", facing=1)
    _draw_resort_dining_table(ctx, 160, floor_y, width=185, wine_glasses=1, t=t)

    # Garçonete indicando educadamente a saída ao lado do totem sem cobri-lo
    _draw_stylized_rig(
        ctx,
        x=598,
        foot_y=floor_y + 22,
        scale=0.81,
        facing=1,
        coat_rgb=(0.90, 0.92, 0.96),
        pants_rgb=(0.10, 0.11, 0.14),
        hair_rgb=(0.16, 0.11, 0.09),
        skin_rgb=(0.88, 0.72, 0.60),
        hair_style="ponytail",
        pose="talk_gesture",
        emotion="calm",
        t=t * 0.6,
    )

    # Cadeirão vazio + família saindo p/ a direita olhando pra trás irritada!
    _draw_baby_in_highchair(ctx, x=685, floor_y=floor_y + 8, t=t, crying=False, empty_chair=True)
    shift = 155.0 * prog
    # Pai carregando o bebê no colo
    _draw_stylized_rig(
        ctx, x=745 + shift, foot_y=floor_y + 24, scale=0.83, facing=1,
        coat_rgb=(0.22, 0.58, 0.42), pants_rgb=(0.16, 0.18, 0.24), hair_rgb=(0.20, 0.14, 0.10),
        hair_style="short", pose="walk", emotion="angry", t=t, look_offset=-4.5,
    )
    ctx.set_source_rgb(0.46, 0.76, 0.96)
    _rounded_rect(ctx, 765 + shift, floor_y - 250, 32, 40, 12)
    ctx.fill()
    ctx.set_source_rgb(0.94, 0.78, 0.68)
    ctx.arc(782 + shift, floor_y - 266, 19, 0, math.tau)
    ctx.fill()

    # Sogra e Mãe saindo logo atrás fuzilando com o olhar!
    _draw_stylized_rig(
        ctx, x=865 + shift, foot_y=floor_y + 22, scale=0.79, facing=1,
        coat_rgb=(0.56, 0.30, 0.66), pants_rgb=(0.18, 0.18, 0.24), hair_rgb=(0.58, 0.60, 0.64),
        hair_style="bob", glasses=True, pose="walk", emotion="angry", t=t, look_offset=-4.5,
    )
    _draw_stylized_rig(
        ctx, x=975 + shift, foot_y=floor_y + 24, scale=0.80, facing=1,
        coat_rgb=(0.88, 0.68, 0.22), pants_rgb=(0.20, 0.22, 0.30), hair_rgb=(0.34, 0.20, 0.12),
        hair_style="long", pose="walk", emotion="angry", t=t, look_offset=-4.5,
    )

    _draw_vignette_and_grain(ctx, 0.36)


def shot_rel_resort_06_peaceful_toast_judge(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 6: Silêncio restaurado no restaurante +16! Protagonista segura sua taça nivelada e pergunta ao público: fui o babaca?"""
    zoom = 1.0 + 0.12 * prog
    floor_y = 1390.0
    ctx.save()
    ctx.translate(W * 0.50, H * 0.58)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.50, -H * 0.58)

    _draw_resort_adults_restaurant_env(ctx, 0.0, floor_y, t, show_entry_sign=True)

    _draw_dining_chair(ctx, 225, floor_y, facing=1)
    _draw_resort_dining_table(ctx, 265, floor_y, width=210, wine_glasses=1, t=t)

    # Protagonista de pé ao lado da mesa com taça de vinho 100% vertical perguntando ao público!
    _draw_protagonist_resort(
        ctx, 645, floor_y + 26, t, pose="shrug_judge", emotion="smirk", facing=-1, prop="wine_glass"
    )

    # Badges de votação da audiência ("BABACA?" vs "CERTÍSSIMO!") flutuando no alto
    bob_q = math.sin(t * 2.6) * 6.0
    ctx.set_source_rgba(0.86, 0.24, 0.28, 0.90)
    _rounded_rect(ctx, 145, 520 + bob_q, 245, 62, 16)
    ctx.fill()
    ctx.set_source_rgba(0.18, 0.68, 0.46, 0.90)
    _rounded_rect(ctx, 690, 520 - bob_q, 255, 62, 16)
    ctx.fill()

    ctx.set_source_rgb(1, 1, 1)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(23)
    ctx.move_to(185, 559 + bob_q)
    ctx.show_text("FOI BABACA?")
    ctx.move_to(728, 559 - bob_q)
    ctx.show_text("FEZ O CERTO!")

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.36)


CURATED_BATCH_DISPATCH = {
    # Vídeo 1 (Terror Skinwalker — Cachorro na Varanda)
    "sw_dog_01_ranch_evening": shot_sw_dog_01_ranch_evening,
    "sw_dog_02_door_scratching": shot_sw_dog_02_door_scratching,
    "sw_dog_03_real_dog_behind": shot_sw_dog_03_real_dog_behind,
    "sw_dog_04_window_mimic": shot_sw_dog_04_window_mimic,
    "sw_dog_05_prowl_by_truck": shot_sw_dog_05_prowl_by_truck,
    "sw_dog_06_dawn_tracks": shot_sw_dog_06_dawn_tracks,
    # Vídeo 2 (Terror Reddit — A Boneca do Vestido Amarelo)
    "doll_01_basement_box": shot_doll_01_basement_box,
    "doll_02_bedroom_rocking_chair": shot_doll_02_bedroom_rocking_chair,
    "doll_03_closer_to_bed": shot_doll_03_closer_to_bed,
    "doll_04_basement_letter": shot_doll_04_basement_letter,
    "doll_05_empty_chair_3am": shot_doll_05_empty_chair_3am,
    "doll_06_mirror_smile_twist": shot_doll_06_mirror_smile_twist,
    # Vídeo 3 (Relatos Reddit — Vendedor da Joalheria & Cartão Retido)
    "rel_card_01_jewelry_browse": shot_rel_card_01_jewelry_browse,
    "rel_card_02_hand_card_register": shot_rel_card_02_hand_card_register,
    "rel_card_03_snatch_blackmail": shot_rel_card_03_snatch_blackmail,
    "rel_card_04_delusional_brag": shot_rel_card_04_delusional_brag,
    "rel_card_05_police_speakerphone": shot_rel_card_05_police_speakerphone,
    "rel_card_06_panic_drop_walkout": shot_rel_card_06_panic_drop_walkout,
    # Vídeo 4 (Relatos Reddit — Bebê Chorando no Restaurante Só p/ Adultos)
    "rel_resort_01_adults_only_entry": shot_rel_resort_01_adults_only_entry,
    "rel_resort_02_crying_baby_table": shot_rel_resort_02_crying_baby_table,
    "rel_resort_03_four_times_headache": shot_rel_resort_03_four_times_headache,
    "rel_resort_04_ask_waitress": shot_rel_resort_04_ask_waitress,
    "rel_resort_05_family_escorted_out": shot_rel_resort_05_family_escorted_out,
    "rel_resort_06_peaceful_toast_judge": shot_rel_resort_06_peaceful_toast_judge,
}
