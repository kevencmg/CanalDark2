"""Cenas 2.5D Dirigidas com Escala Realista (1m ≈ 220px) para Lendas Brasileiras (A Pisadeira) e Skinwalker.

Rigor de Escala e Proporção:
- Humano adulto em pé (`scale=0.80` -> `388px` = 1,76m | `scale=0.90` -> `436px`).
- Caminhonete / SUV 4x4 (`1,84m` alt x `4,75m` comp): `404px` de altura total, capô a `240px` (altura do peito),
  rodas aro off-road com `168px` de diâmetro (`r=84px`), comprimento de `980px`, motorista sentado proporcional na janela.
- Barraca de Camping (`1,45m` alt x `2,25m` larg): `318px` alt x `495px` larg (altura do ombro humano).
- Cama de Casal Rústica: `690px` de comprimento, colchão a `175px` do chão, cabeceira a `355px`, personagem deitado proporcional (`435px`).
- Criatura Skinwalker: `545px` de altura quando erguida em duas patas (~2,48m, visivelmente mais alta e esguia que um humano).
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


# ==============================================================================
# UTILITÁRIOS DE VEÍCULOS, ACAMPAMENTO E CRIATURAS EM ESCALA ARQUITETÔNICA REAL
# ==============================================================================

def _draw_pine_forest_parallax(
    ctx: cairo.Context,
    cam_x: float,
    ground_y: float,
    t: float,
    dawn: bool = False,
) -> None:
    """Floresta densa de coníferas em 3 camadas de profundidade + montanhas e lua/aurora."""
    sky = cairo.LinearGradient(0, 0, 0, ground_y)
    if dawn:
        sky.add_color_stop_rgb(0.0, 0.10, 0.16, 0.30)
        sky.add_color_stop_rgb(0.62, 0.38, 0.28, 0.34)
        sky.add_color_stop_rgb(1.0, 0.82, 0.54, 0.32)
    else:
        sky.add_color_stop_rgb(0.0, 0.02, 0.04, 0.09)
        sky.add_color_stop_rgb(0.65, 0.05, 0.09, 0.16)
        sky.add_color_stop_rgb(1.0, 0.08, 0.14, 0.20)
    ctx.set_source(sky)
    ctx.rectangle(-160, -100, W + 320, ground_y + 120)
    ctx.fill()

    # Lua cheia fria ou brilho solar baixo no horizonte
    orb_x = 810 - cam_x * 0.10
    orb_y = 290 if not dawn else ground_y - 190
    orb_col = (0.98, 0.76, 0.44) if dawn else (0.86, 0.92, 1.0)
    halo = cairo.RadialGradient(orb_x, orb_y, 18, orb_x, orb_y, 260)
    halo.add_color_stop_rgba(0.0, orb_col[0], orb_col[1], orb_col[2], 0.28)
    halo.add_color_stop_rgba(1.0, orb_col[0], orb_col[1], orb_col[2], 0.0)
    ctx.set_source(halo)
    ctx.arc(orb_x, orb_y, 260, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgba(orb_col[0], orb_col[1], orb_col[2], 0.90)
    ctx.arc(orb_x, orb_y, 52, 0, math.tau)
    ctx.fill()

    # Cadeia de montanhas ao longe
    ctx.set_source_rgb(*(0.16, 0.15, 0.20) if dawn else (0.04, 0.07, 0.12))
    ctx.move_to(-160, ground_y)
    for mx_p, my_p in ((-60, 420), (240, 560), (540, 390), (860, 530), (1220, 380)):
        ctx.line_to(mx_p - cam_x * 0.16, ground_y - my_p)
    ctx.line_to(W + 180, ground_y)
    ctx.close_path()
    ctx.fill()

    # 3 camadas de pinheiros altos (650px a 950px de altura — árvores reais perto de humanos de 388px!)
    layers = [
        (0.28, (0.06, 0.11, 0.15) if not dawn else (0.14, 0.17, 0.20), 680, 190, 7),
        (0.48, (0.04, 0.08, 0.11) if not dawn else (0.10, 0.13, 0.16), 820, 235, 6),
        (0.68, (0.03, 0.05, 0.08) if not dawn else (0.07, 0.09, 0.12), 960, 285, 5),
    ]
    for par, col, tree_h, span_x, count in layers:
        sway = math.sin(t * 1.1 + par * 4.0) * 6.0 * par
        for idx_t in range(-1, count + 1):
            tx = idx_t * span_x + (par * 90) - (cam_x * par) % span_x
            # Tronco proporcional
            ctx.set_source_rgb(col[0] * 0.85, col[1] * 0.75, col[2] * 0.75)
            ctx.rectangle(tx - 16, ground_y - tree_h * 0.45, 32, tree_h * 0.45)
            ctx.fill()
            # 4 saias cônicas de pinheiro sobrepostas
            ctx.set_source_rgb(*col)
            for tier in range(4):
                top_y = ground_y - tree_h + tier * (tree_h * 0.17)
                bot_y = top_y + tree_h * 0.28
                half_w = 55 + tier * 34
                ctx.move_to(tx + sway * (1.0 - tier * 0.2), top_y)
                ctx.line_to(tx - half_w, bot_y)
                ctx.line_to(tx + half_w, bot_y)
                ctx.close_path()
                ctx.fill()

    # Solo florestal / terra batida
    ctx.set_source_rgb(*(0.20, 0.16, 0.14) if dawn else (0.06, 0.08, 0.09))
    ctx.rectangle(-160, ground_y, W + 320, H - ground_y + 140)
    ctx.fill()


def _draw_true_scale_4x4_suv(
    ctx: cairo.Context,
    x: float,
    ground_y: float,
    facing: int = 1,
    scale: float = 1.0,
    headlights_on: bool = False,
    occupants: int = 0,
    scratches: bool = False,
    wheel_spin: float = 0.0,
    dim: float = 1.0,
) -> None:
    """SUV / Caminhonete 4x4 Cabine Dupla em escala real (404px alt x 960px comp vs humano 388px!).

    Coordenadas locais com facing=1 (frente voltada p/ direita +X):
    - Traseira em x = -480, para-choque dianteiro em x = +480 (comprimento total = 960px).
    - Pneus off-road r = 82px (diâmetro = 164px) em x = -285 e x = +295.
    - Capô em y = -248, teto + rack em y = -404.
    """
    ctx.save()
    ctx.translate(x, ground_y)
    ctx.scale(scale * facing, scale)

    # Sombra larga sob o chassi da caminhonete
    sh = cairo.RadialGradient(0, 0, 60, 0, 0, 510)
    sh.add_color_stop_rgba(0.0, 0, 0, 0, 0.62)
    sh.add_color_stop_rgba(1.0, 0, 0, 0, 0.0)
    ctx.save()
    ctx.scale(1.0, 0.14)
    ctx.set_source(sh)
    ctx.arc(0, 0, 510, 0, math.tau)
    ctx.fill()
    ctx.restore()

    # Feixe volumétrico potente dos faróis altos!
    if headlights_on:
        beam = cairo.LinearGradient(475, -205, 1180, -140)
        beam.add_color_stop_rgba(0.0, 1.0, 0.96, 0.80, 0.52)
        beam.add_color_stop_rgba(0.55, 0.95, 0.92, 0.76, 0.22)
        beam.add_color_stop_rgba(1.0, 0.95, 0.92, 0.76, 0.0)
        ctx.set_source(beam)
        ctx.move_to(475, -225)
        ctx.line_to(1220, -410)
        ctx.line_to(1220, 65)
        ctx.line_to(475, -175)
        ctx.close_path()
        ctx.fill()

    # Estribo lateral + longarina do chassi (y = -96)
    ctx.set_source_rgb(0.10 * dim, 0.11 * dim, 0.14 * dim)
    _rounded_rect(ctx, -430, -108, 860, 26, 8)
    ctx.fill()

    # Carroceria principal metálica (verde-oliva escuro / grafite de expedição)
    body_grad = cairo.LinearGradient(0, -395, 0, -95)
    body_grad.add_color_stop_rgb(0.0, 0.22 * dim, 0.29 * dim, 0.26 * dim)
    body_grad.add_color_stop_rgb(0.52, 0.17 * dim, 0.23 * dim, 0.21 * dim)
    body_grad.add_color_stop_rgb(1.0, 0.11 * dim, 0.15 * dim, 0.14 * dim)
    ctx.set_source(body_grad)

    ctx.new_path()
    ctx.move_to(-470, -102)
    ctx.line_to(-475, -255)   # traseira vertical da caçamba/SUV
    ctx.line_to(-435, -390)   # coluna traseira D
    ctx.line_to(115, -392)    # teto plano robusto
    ctx.line_to(235, -252)    # para-brisa inclinado realista
    ctx.line_to(465, -236)    # capô longo e alto (altura do peito de um adulto!)
    ctx.line_to(478, -110)    # grade frontal / para-choque
    ctx.close_path()
    ctx.fill()

    # Rack de teto off-road + barra de LED auxiliar (chega a y = -408)
    ctx.set_source_rgb(0.12 * dim, 0.13 * dim, 0.16 * dim)
    _rounded_rect(ctx, -405, -408, 490, 12, 5)
    for rx_p in (-370, -210, -50, 65):
        ctx.rectangle(rx_p, -398, 12, 10)
    ctx.fill()

    # Janelas da cabine (y = -372 até -254 -> 118px de altura!)
    ctx.set_source_rgb(0.07, 0.11, 0.17)
    # Vidro bagageiro traseiro
    _rounded_rect(ctx, -418, -370, 148, 114, 10)
    # Vidro porta traseira
    _rounded_rect(ctx, -252, -370, 158, 114, 10)
    ctx.fill()
    # Vidro porta do motorista/carona dianteiro (inclinado acompanhando coluna A)
    ctx.move_to(-76, -370)
    ctx.line_to(102, -370)
    ctx.line_to(206, -256)
    ctx.line_to(-76, -256)
    ctx.close_path()
    ctx.fill()

    # Silhuetas proporcionais do motorista e amigo sentados dentro da cabine!
    if occupants >= 1:
        # Motorista no banco dianteiro (cabeça proporcional de ~58px dentro da janela de 118px!)
        ctx.set_source_rgb(0.76 * dim, 0.60 * dim, 0.48 * dim)
        ctx.arc(42, -318, 27, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.18 * dim, 0.12 * dim, 0.09 * dim)
        ctx.arc(38, -326, 28, math.pi, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.24 * dim, 0.38 * dim, 0.56 * dim)
        _rounded_rect(ctx, 4, -290, 74, 36, 12)
        ctx.fill()
        # Brilho sutil do painel no rosto
        if headlights_on:
            ctx.set_source_rgba(0.35, 0.85, 1.0, 0.20)
            ctx.arc(72, -305, 42, 0, math.tau)
            ctx.fill()
    if occupants >= 2:
        # Amigo Lucas visível logo atrás/ao lado na cabine!
        ctx.set_source_rgb(0.72 * dim, 0.56 * dim, 0.45 * dim)
        ctx.arc(-155, -316, 26, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.68 * dim, 0.34 * dim, 0.18 * dim)
        _rounded_rect(ctx, -190, -288, 70, 34, 12)
        ctx.fill()

    # Reflexo diagonal nos vidros da cabine
    ctx.set_source_rgba(0.75, 0.88, 1.0, 0.12 * dim)
    ctx.move_to(-35, -368)
    ctx.line_to(15, -368)
    ctx.line_to(-20, -258)
    ctx.line_to(-65, -258)
    ctx.close_path()
    ctx.fill()

    # Divisórias das portas, maçanetas (em y = -234, altura exata da mão humana!) e retrovisor
    ctx.set_source_rgba(0.05, 0.07, 0.08, 0.65)
    ctx.set_line_width(3.5)
    ctx.move_to(-260, -372)
    ctx.line_to(-260, -112)
    ctx.move_to(-84, -372)
    ctx.line_to(-84, -112)
    ctx.move_to(212, -254)
    ctx.line_to(212, -112)
    ctx.stroke()

    ctx.set_source_rgb(0.12 * dim, 0.14 * dim, 0.16 * dim)
    _rounded_rect(ctx, -242, -236, 36, 10, 4)
    _rounded_rect(ctx, -64, -236, 38, 10, 4)
    _rounded_rect(ctx, 168, -278, 32, 26, 8)  # retrovisor lateral
    ctx.fill()

    # 4 Marcas profundas de garras rasgadas na porta metálica (Cena 6 ao amanhecer!)
    if scratches:
        ctx.save()
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for s_i in range(4):
            sx0 = -45 + s_i * 26
            # Sombra escura do rasgo fundo na lata
            ctx.set_source_rgb(0.06, 0.03, 0.04)
            ctx.set_line_width(7.0)
            ctx.move_to(sx0, -235)
            ctx.line_to(sx0 + 58, -135)
            ctx.stroke()
            # Brilho de metal vivo arranhado na borda
            ctx.set_source_rgba(0.82, 0.86, 0.90, 0.78)
            ctx.set_line_width(2.2)
            ctx.move_to(sx0 + 3, -235)
            ctx.line_to(sx0 + 61, -135)
            ctx.stroke()
        ctx.restore()

    # Para-lamas alargados off-road + para-choques robustos
    ctx.set_source_rgb(0.09 * dim, 0.10 * dim, 0.12 * dim)
    ctx.arc(-285, -82, 102, math.pi, math.tau)
    ctx.fill()
    ctx.arc(295, -82, 102, math.pi, math.tau)
    ctx.fill()
    _rounded_rect(ctx, -490, -138, 48, 46, 10)
    _rounded_rect(ctx, 448, -146, 46, 52, 10)
    ctx.fill()

    # Lanterna traseira vermelha + Farol dianteiro LED
    ctx.set_source_rgb(0.86, 0.16, 0.18)
    _rounded_rect(ctx, -478, -238, 18, 56, 5)
    ctx.fill()
    ctx.set_source_rgb(*(1.0, 0.96, 0.80) if headlights_on else (0.72 * dim, 0.78 * dim, 0.84 * dim))
    _rounded_rect(ctx, 456, -224, 24, 44, 6)
    ctx.fill()

    # Rodas Off-Road grandes (r = 82px -> 164px de diâmetro!) com cravos e raios girando!
    for wx in (-285, 295):
        ctx.save()
        ctx.translate(wx, -82)
        ctx.rotate(wheel_spin)
        ctx.set_source_rgb(0.07, 0.08, 0.10)
        ctx.arc(0, 0, 82, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.14, 0.15, 0.18)
        ctx.set_line_width(6)
        ctx.arc(0, 0, 64, 0, math.tau)
        ctx.stroke()
        ctx.set_source_rgb(0.52 * dim, 0.56 * dim, 0.62 * dim)
        ctx.arc(0, 0, 44, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.16, 0.18, 0.22)
        ctx.set_line_width(7)
        for sp_i in range(6):
            ang = sp_i * (math.tau / 6.0)
            ctx.move_to(0, 0)
            ctx.line_to(math.cos(ang) * 40, math.sin(ang) * 40)
        ctx.stroke()
        ctx.arc(0, 0, 12, 0, math.tau)
        ctx.fill()
        ctx.restore()

    ctx.restore()


def _draw_true_scale_tent_and_fire(
    ctx: cairo.Context,
    tent_x: float,
    fire_x: float,
    ground_y: float,
    t: float,
    fire_intensity: float = 1.0,
) -> None:
    """Barraca dome (315px alt x 485px larg — altura do ombro humano!) + fogueira realista com brasas."""
    # 1) Barraca Dome de expedição à direita
    tw, th = 485.0, 315.0
    ctx.save()
    # Sombra da barraca
    ctx.set_source_rgba(0, 0, 0, 0.48)
    _rounded_rect(ctx, tent_x - 15, ground_y - 10, tw + 30, 24, 10)
    ctx.fill()

    # Corpo curvo de lona laranja-queimado/cáqui iluminado por dentro
    t_grad = cairo.LinearGradient(tent_x, ground_y - th, tent_x + tw, ground_y)
    t_grad.add_color_stop_rgb(0.0, 0.58, 0.30, 0.14)
    t_grad.add_color_stop_rgb(0.6, 0.72, 0.38, 0.16)
    t_grad.add_color_stop_rgb(1.0, 0.34, 0.18, 0.10)
    ctx.set_source(t_grad)
    ctx.new_path()
    ctx.move_to(tent_x, ground_y)
    ctx.curve_to(tent_x + 35, ground_y - th * 1.18, tent_x + tw - 35, ground_y - th * 1.18, tent_x + tw, ground_y)
    ctx.close_path()
    ctx.fill()

    # Varetas cruzadas estruturais + entrada triangular entreaberta
    ctx.set_source_rgba(0.10, 0.08, 0.08, 0.78)
    ctx.set_line_width(6)
    ctx.move_to(tent_x + 12, ground_y)
    ctx.curve_to(tent_x + 120, ground_y - th * 1.05, tent_x + tw - 120, ground_y - th * 1.05, tent_x + tw - 12, ground_y)
    ctx.stroke()

    ctx.set_source_rgb(0.12, 0.09, 0.09)
    ctx.move_to(tent_x + 115, ground_y)
    ctx.line_to(tent_x + 205, ground_y - 215)
    ctx.line_to(tent_x + 295, ground_y)
    ctx.close_path()
    ctx.fill()

    # Cordas tensoras presas no solo
    ctx.set_source_rgba(0.75, 0.72, 0.62, 0.45)
    ctx.set_line_width(2.2)
    ctx.move_to(tent_x + 30, ground_y - 95)
    ctx.line_to(tent_x - 38, ground_y + 4)
    ctx.move_to(tent_x + tw - 30, ground_y - 95)
    ctx.line_to(tent_x + tw + 38, ground_y + 4)
    ctx.stroke()
    ctx.restore()

    # 2) Fogueira de acampamento em escala real com halo quente no chão e nos personagens
    if fire_intensity > 0.05:
        fg = cairo.RadialGradient(fire_x, ground_y - 45, 12, fire_x, ground_y - 45, 390 * fire_intensity)
        fg.add_color_stop_rgba(0.0, 1.0, 0.62, 0.18, 0.42 * fire_intensity)
        fg.add_color_stop_rgba(0.55, 0.92, 0.34, 0.08, 0.16 * fire_intensity)
        fg.add_color_stop_rgba(1.0, 0.92, 0.34, 0.08, 0.0)
        ctx.set_source(fg)
        ctx.arc(fire_x, ground_y - 45, 390 * fire_intensity, 0, math.tau)
        ctx.fill()

    # Pedras ao redor + lenha cruzada (145px larg)
    ctx.set_source_rgb(0.24, 0.14, 0.09)
    ctx.save()
    ctx.translate(fire_x, ground_y - 14)
    ctx.rotate(0.16)
    _rounded_rect(ctx, -68, -10, 136, 22, 8)
    ctx.rotate(-0.32)
    _rounded_rect(ctx, -68, -10, 136, 22, 8)
    ctx.fill()
    ctx.restore()

    ctx.set_source_rgb(0.22, 0.23, 0.26)
    for st_x in (-66, -34, 0, 34, 66):
        ctx.arc(fire_x + st_x, ground_y - 4, 16, 0, math.tau)
    ctx.fill()

    if fire_intensity > 0.05:
        fl_h = (92.0 + math.sin(t * 13.0) * 16.0) * fire_intensity
        sway_f = math.sin(t * 9.5) * 9.0
        # Chama externa laranja-avermelhada
        ctx.set_source_rgba(0.98, 0.38, 0.10, 0.90)
        ctx.move_to(fire_x - 44, ground_y - 14)
        ctx.curve_to(fire_x - 50, ground_y - fl_h * 0.65, fire_x + sway_f - 10, ground_y - fl_h, fire_x + sway_f, ground_y - fl_h - 18)
        ctx.curve_to(fire_x + sway_f + 14, ground_y - fl_h, fire_x + 50, ground_y - fl_h * 0.65, fire_x + 44, ground_y - 14)
        ctx.close_path()
        ctx.fill()
        # Núcleo amarelo-claro
        ctx.set_source_rgba(1.0, 0.86, 0.28, 0.94)
        ctx.move_to(fire_x - 24, ground_y - 14)
        ctx.curve_to(fire_x - 24, ground_y - fl_h * 0.45, fire_x + sway_f * 0.6, ground_y - fl_h * 0.72, fire_x + sway_f * 0.6, ground_y - fl_h * 0.78)
        ctx.curve_to(fire_x + sway_f * 0.6 + 12, ground_y - fl_h * 0.72, fire_x + 24, ground_y - fl_h * 0.45, fire_x + 24, ground_y - 14)
        ctx.close_path()
        ctx.fill()


def _draw_skinwalker_entity(
    ctx: cairo.Context,
    x: float,
    ground_y: float,
    scale: float = 1.0,
    facing: int = -1,
    mode: str = "standing",  # "standing", "mimic_scream", "gallop"
    t: float = 0.0,
    alpha: float = 1.0,
) -> None:
    """Criatura Skinwalker esguia e antinatural (~540px de altura = 2,45m, maior que humano de 388px!)."""
    ctx.save()
    ctx.translate(x, ground_y)
    ctx.scale(scale * facing, scale)

    is_gallop = mode == "gallop"
    cyc = math.sin(t * (11.5 if is_gallop else 2.2))
    bob = abs(cyc) * 24.0 if is_gallop else math.sin(t * 2.0) * 5.0

    pale_body = (0.58, 0.60, 0.62, alpha)
    dark_limb = (0.38, 0.40, 0.43, alpha)

    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    # Pernas articuladas invertidas (digitígradas, compridas e esguias)
    hip_y = -255.0 + bob if not is_gallop else -195.0 - bob * 0.5
    for leg_i, ph in enumerate((-cyc, cyc)):
        ctx.set_source_rgba(*(dark_limb if leg_i == 0 else pale_body))
        ctx.set_line_width(22 if leg_i == 1 else 19)
        ang1 = (ph * 0.65 if is_gallop else 0.18 + leg_i * 0.08)
        kx = math.sin(ang1) * 125
        ky = hip_y + math.cos(ang1) * 120
        ax = kx - 32
        ay = ky + 78
        ctx.move_to(0, hip_y)
        ctx.line_to(kx, ky)
        ctx.line_to(ax, ay)
        ctx.line_to(ax + 24, 0 if not is_gallop else min(0.0, ay + 55))
        ctx.stroke()

    # Tronco curvado, magro e comprido (costelas sutis)
    torso_lean = 0.58 if is_gallop else 0.22
    ctx.save()
    ctx.translate(0, hip_y)
    ctx.rotate(torso_lean)

    ctx.set_source_rgba(*pale_body)
    ctx.set_line_width(44)
    ctx.move_to(0, 0)
    ctx.curve_to(-18, -95, -8, -175, 22, -235)
    ctx.stroke()

    # Costelas escuras sutis marcando a magreza sobrenatural
    ctx.set_source_rgba(0.18, 0.20, 0.24, 0.55 * alpha)
    ctx.set_line_width(4)
    for ry in (-85, -115, -145, -175):
        ctx.move_to(-16, ry)
        ctx.line_to(16, ry + 6)
    ctx.stroke()

    # Braços anormalmente longos terminando em garras escuras quase tocando os joelhos!
    for arm_i, a_ph in enumerate((cyc, -cyc)):
        ctx.set_source_rgba(*(dark_limb if arm_i == 0 else pale_body))
        ctx.set_line_width(18)
        sh_x, sh_y = 18, -220
        if is_gallop:
            el_x = sh_x + 65 + a_ph * 55
            el_y = sh_y + 95
            hd_x = el_x + 55 + a_ph * 45
            hd_y = el_y + 95
        else:
            twitch = math.sin(t * 7.0 + arm_i) * 8.0
            el_x = sh_x + 28 + arm_i * 12
            el_y = sh_y + 115
            hd_x = el_x + 24 + twitch
            hd_y = el_y + 125
        ctx.move_to(sh_x, sh_y)
        ctx.line_to(el_x, el_y)
        ctx.line_to(hd_x, hd_y)
        ctx.stroke()
        # Garras compridas
        ctx.set_source_rgba(0.08, 0.08, 0.10, alpha)
        ctx.set_line_width(4.5)
        for cl_o in (-8, 0, 8):
            ctx.move_to(hd_x, hd_y)
            ctx.line_to(hd_x + 16, hd_y + 24 + cl_o)
        ctx.stroke()

    # Crânio/Cabeça alongada pálida + Galhadas retorcidas + Mandíbula aberta imitando voz humana!
    hx, hy = 38, -275
    # Galhadas escuras no topo
    ctx.set_source_rgba(0.10, 0.09, 0.11, alpha)
    ctx.set_line_width(8)
    ctx.move_to(hx - 8, hy - 22)
    ctx.curve_to(hx - 48, hy - 85, hx - 35, hy - 135, hx - 12, hy - 165)
    ctx.move_to(hx - 34, hy - 95)
    ctx.line_to(hx - 68, hy - 128)
    ctx.move_to(hx + 8, hy - 24)
    ctx.curve_to(hx + 22, hy - 88, hx + 48, hy - 132, hx + 34, hy - 168)
    ctx.move_to(hx + 28, hy - 102)
    ctx.line_to(hx + 66, hy - 130)
    ctx.stroke()

    # Crânio pálido alongado
    ctx.set_source_rgba(0.76, 0.78, 0.80, alpha)
    _rounded_rect(ctx, hx - 28, hy - 34, 78, 52, 22)
    ctx.fill()
    # Mandíbula deslocada quando imita o grito do amigo!
    jaw_drop = 18.0 + abs(math.sin(t * 9.0)) * 10.0 if mode == "mimic_scream" else 6.0
    ctx.set_source_rgba(0.06, 0.05, 0.08, alpha)
    _rounded_rect(ctx, hx + 6, hy + 4, 38, jaw_drop, 8)
    ctx.fill()

    # Olhos pálidos brilhantes encarando!
    ctx.set_source_rgba(0.98, 0.95, 0.62, alpha)
    ctx.arc(hx + 16, hy - 12, 6.2, 0, math.tau)
    ctx.arc(hx + 36, hy - 12, 6.2, 0, math.tau)
    ctx.fill()

    # Ondas sonoras distorcidas saindo da boca quando imita a voz humana!
    if mode == "mimic_scream":
        pulse = (t * 2.2) % 1.0
        ctx.set_source_rgba(0.92, 0.24, 0.30, (1.0 - pulse) * 0.72 * alpha)
        ctx.set_line_width(4.0)
        ctx.arc(hx + 48, hy + 10, 28 + pulse * 110, -0.45 * math.pi, 0.45 * math.pi)
        ctx.stroke()

    ctx.restore()
    ctx.restore()


# ==============================================================================
# VÍDEO 1: LENDA BRASILEIRA — A PISADEIRA (6 PLANOS 100% COERENTES)
# ==============================================================================

def _draw_pisadeira_crone(
    ctx: cairo.Context,
    x: float,
    y: float,
    scale: float = 1.0,
    facing: int = -1,
    t: float = 0.0,
    alpha: float = 1.0,
) -> None:
    """Figura folclórica da Pisadeira: velha magra corcunda, manto negro, cabelos brancos desgrenhados, unhas compridas e olhos amarelos."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale * facing, scale)

    # Manto sombrio corcunda
    ctx.set_source_rgba(0.05, 0.05, 0.08, alpha)
    ctx.new_path()
    ctx.move_to(-85, 0)
    ctx.curve_to(-95, -135, -35, -235, 35, -215)
    ctx.line_to(65, 0)
    ctx.close_path()
    ctx.fill()

    # Cabelos brancos/grisalhos compridos e arrepiados caindo pelos ombros
    ctx.set_source_rgba(0.76, 0.78, 0.84, 0.90 * alpha)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(8)
    for hi, ang_h in enumerate((-0.6, -0.3, 0.0, 0.3)):
        ctx.move_to(12, -215)
        ctx.curve_to(-38 + hi * 12, -175, -58 + hi * 16, -110, -45 + hi * 18 + math.sin(t * 3 + hi) * 5, -55)
    ctx.stroke()

    # Rosto magro cinzento inclinado p/ baixo + queixo pontudo
    ctx.set_source_rgba(0.48, 0.50, 0.54, alpha)
    _rounded_rect(ctx, 2, -238, 66, 68, 26)
    ctx.fill()

    # Olhos esbugalhados amarelados + sorriso rouco assustador
    ctx.set_source_rgba(1.0, 0.90, 0.35, alpha)
    ctx.arc(28, -206, 6.5, 0, math.tau)
    ctx.arc(50, -206, 6.5, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgba(0.08, 0.05, 0.06, alpha)
    ctx.arc(30, -205, 2.5, 0, math.tau)
    ctx.arc(52, -205, 2.5, 0, math.tau)
    ctx.fill()
    ctx.set_line_width(3.8)
    ctx.arc(40, -186, 14, 0.12 * math.pi, 0.88 * math.pi)
    ctx.stroke()

    # Braços ossudos estendidos para baixo com garras compridas amareladas!
    ctx.set_source_rgba(0.42, 0.44, 0.48, alpha)
    ctx.set_line_width(15)
    ctx.move_to(18, -155)
    ctx.line_to(58, -82)
    ctx.line_to(46, -18)
    ctx.stroke()
    ctx.set_source_rgba(0.86, 0.80, 0.48, alpha)
    ctx.set_line_width(3.8)
    for ci in (-9, 0, 9):
        ctx.move_to(46, -18)
        ctx.line_to(54 + ci * 0.6, 8 + abs(ci) * 0.4)
    ctx.stroke()

    ctx.restore()


def shot_pisadeira_01_roof_watch(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 1: Casarão colonial do interior à noite com telhado de barro — e a Pisadeira agachada em cima das telhas escutando (100% visível abaixo do card inicial)!"""
    zoom = 1.0 + 0.12 * prog
    cam_x = -35.0 + 70.0 * prog
    ground_y = 1535.0

    ctx.save()
    ctx.translate(W * 0.52, H * 0.58)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.52, -H * 0.58)

    # Céu estrelado do interior mineiro + lua cheia enorme
    sky = cairo.LinearGradient(0, 0, 0, ground_y)
    sky.add_color_stop_rgb(0.0, 0.03, 0.05, 0.12)
    sky.add_color_stop_rgb(1.0, 0.08, 0.13, 0.24)
    ctx.set_source(sky)
    ctx.rectangle(-120, -100, W + 240, H + 200)
    ctx.fill()

    mx, my = 830 - cam_x * 0.12, 625
    halo = cairo.RadialGradient(mx, my, 25, mx, my, 230)
    halo.add_color_stop_rgba(0.0, 0.92, 0.95, 1.0, 0.32)
    halo.add_color_stop_rgba(1.0, 0.92, 0.95, 1.0, 0.0)
    ctx.set_source(halo)
    ctx.arc(mx, my, 230, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.94, 0.96, 1.0)
    ctx.arc(mx, my, 56, 0, math.tau)
    ctx.fill()

    # Serras mineiras suaves ao fundo
    ctx.set_source_rgb(0.05, 0.08, 0.13)
    ctx.arc(240 - cam_x * 0.20, ground_y + 210, 560, math.pi, math.tau)
    ctx.arc(880 - cam_x * 0.20, ground_y + 250, 620, math.pi, math.tau)
    ctx.fill()

    # Casarão da roça (alvenaria caiada, porta de madeira de 410px e janelas coloniais azuis!)
    hx = 115 - cam_x * 0.58
    hw = 860
    wall_top = 1020
    ctx.set_source_rgb(0.76, 0.75, 0.72)
    _rounded_rect(ctx, hx, wall_top, hw, ground_y - wall_top, 6)
    ctx.fill()
    # Barrado inferior ocre/azul colonial
    ctx.set_source_rgb(0.16, 0.34, 0.54)
    ctx.rectangle(hx, ground_y - 90, hw, 90)
    ctx.fill()

    # Porta colonial dupla no centro-esquerda (405px de altura)
    ctx.set_source_rgb(0.18, 0.36, 0.58)
    _rounded_rect(ctx, hx + 115, ground_y - 405, 170, 405, 10)
    ctx.fill()
    ctx.set_source_rgb(0.24, 0.16, 0.11)
    _rounded_rect(ctx, hx + 127, ground_y - 393, 146, 393, 6)
    ctx.fill()

    # 2 Janelas coloniais (a janela do quarto começa acesa e apaga em prog > 0.58 quando ele vai dormir!)
    bed_light_on = prog < 0.58
    for wi, wx_o in enumerate((385, 635)):
        wx = hx + wx_o
        wy = 1105
        ctx.set_source_rgb(0.16, 0.36, 0.58)
        _rounded_rect(ctx, wx - 10, wy - 10, 155, 205, 8)
        ctx.fill()
        if wi == 0 and bed_light_on:
            ctx.set_source_rgb(0.98, 0.80, 0.42)
        else:
            ctx.set_source_rgb(0.06, 0.09, 0.15)
        _rounded_rect(ctx, wx, wy, 135, 185, 4)
        ctx.fill()
        ctx.set_source_rgb(0.16, 0.36, 0.58)
        ctx.rectangle(wx + 64, wy, 8, 185)
        ctx.rectangle(wx, wy + 88, 135, 8)
        ctx.fill()

    # Telhado colonial de barro detalhado com fileiras curvas de telhas!
    roof_peak_y = 805
    ctx.set_source_rgb(0.46, 0.22, 0.14)
    ctx.move_to(hx - 48, wall_top + 12)
    ctx.line_to(hx + 120, roof_peak_y)
    ctx.line_to(hx + hw - 120, roof_peak_y)
    ctx.line_to(hx + hw + 48, wall_top + 12)
    ctx.close_path()
    ctx.fill()

    # Ondas das telhas de barro
    ctx.set_source_rgba(0.26, 0.11, 0.07, 0.65)
    ctx.set_line_width(3)
    for tx_r in range(int(hx - 20), int(hx + hw + 20), 34):
        ctx.move_to(tx_r, wall_top + 10)
        ctx.line_to(hx + 120 + (tx_r - hx) * 0.72, roof_peak_y + 6)
    ctx.stroke()

    # A PISADEIRA AGACHADA NO ALTO DO TELHADO ESCUTANDO QUEM DORME LÁ EMBAIXO (totalmente visível abaixo do card!)
    _draw_pisadeira_crone(
        ctx,
        x=hx + 455 + prog * 35,
        y=roof_peak_y + 28,
        scale=0.86,
        facing=1,
        t=t,
    )

    # Terreiro escuro na frente da casa
    ctx.set_source_rgb(0.07, 0.08, 0.11)
    ctx.rectangle(-120, ground_y, W + 240, H - ground_y + 120)
    ctx.fill()

    ctx.restore()
    _draw_snow_or_dust(ctx, particles, t, cam_x, mode="dust")
    _draw_vignette_and_grain(ctx, 0.56)


def _draw_rustic_bedroom_base(ctx: cairo.Context, cam_x: float, floor_y: float, clock_str: str = "03:00", lamp_on: bool = False) -> float:
    """Quarto rústico do interior com vigas de madeira aparentes no teto, janela colonial e cama em escala real."""
    L = 1.05 if lamp_on else 0.72
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.08 * L, 0.10 * L, 0.16 * L)
    wall.add_color_stop_rgb(1.0, 0.14 * L, 0.16 * L, 0.24 * L)
    ctx.set_source(wall)
    ctx.rectangle(-100, -80, W + 200, floor_y + 80)
    ctx.fill()

    # Forro e vigas grossas de madeira do telhado no topo (y = 0 .. 260)
    ctx.set_source_rgb(0.14 * L, 0.09 * L, 0.07 * L)
    ctx.rectangle(-100, 0, W + 200, 230)
    ctx.fill()
    ctx.set_source_rgb(0.20 * L, 0.13 * L, 0.09 * L)
    for bx_v in range(-60, W + 120, 175):
        px_v = bx_v - (cam_x * 0.45) % 175
        ctx.rectangle(px_v, 0, 28, 255)
    ctx.rectangle(-100, 230, W + 200, 26)
    ctx.fill()

    # Janela colonial azul à esquerda deixando entrar feixe frio de luar
    wx = 85 - cam_x * 0.48
    wy, ww, wh = 420, 240, 350
    ctx.set_source_rgb(0.04, 0.07, 0.15)
    _rounded_rect(ctx, wx, wy, ww, wh, 6)
    ctx.fill()
    ctx.set_source_rgba(0.90, 0.95, 1.0, 0.85)
    ctx.arc(wx + 170, wy + 85, 26, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.14 * L, 0.28 * L, 0.46 * L)
    ctx.set_line_width(12)
    _rounded_rect(ctx, wx, wy, ww, wh, 6)
    ctx.stroke()
    ctx.rectangle(wx + ww * 0.5 - 5, wy, 10, wh)
    ctx.rectangle(wx, wy + wh * 0.5 - 4, ww, 8)
    ctx.fill()

    # Raio diagonal de luar sobre a cama
    m_spill = cairo.LinearGradient(wx + 120, wy + 180, wx + 680, floor_y)
    m_spill.add_color_stop_rgba(0.0, 0.58, 0.76, 1.0, 0.18)
    m_spill.add_color_stop_rgba(1.0, 0.58, 0.76, 1.0, 0.0)
    ctx.set_source(m_spill)
    ctx.move_to(wx + ww, wy + 40)
    ctx.line_to(wx + 760, floor_y - 120)
    ctx.line_to(wx + 420, floor_y)
    ctx.line_to(wx, wy + wh)
    ctx.close_path()
    ctx.fill()

    # Piso de tábuas corridas escuras
    ctx.set_source_rgb(0.13 * L, 0.09 * L, 0.07 * L)
    ctx.rectangle(-100, floor_y, W + 200, H - floor_y + 100)
    ctx.fill()

    # Criado-mudo + abajur + despertador marcando 03:00!
    nx = 175 - cam_x * 0.65
    ctx.set_source_rgb(0.22 * L, 0.14 * L, 0.10 * L)
    _rounded_rect(ctx, nx, floor_y - 185, 135, 185, 8)
    ctx.fill()
    if lamp_on:
        lg = cairo.RadialGradient(nx + 48, floor_y - 255, 12, nx + 48, floor_y - 255, 360)
        lg.add_color_stop_rgba(0.0, 1.0, 0.80, 0.42, 0.44)
        lg.add_color_stop_rgba(1.0, 1.0, 0.80, 0.42, 0.0)
        ctx.set_source(lg)
        ctx.arc(nx + 48, floor_y - 255, 360, 0, math.tau)
        ctx.fill()
    ctx.set_source_rgb(*(0.96, 0.84, 0.55) if lamp_on else (0.35, 0.34, 0.38))
    ctx.move_to(nx + 20, floor_y - 220)
    ctx.line_to(nx + 76, floor_y - 220)
    ctx.line_to(nx + 64, floor_y - 272)
    ctx.line_to(nx + 32, floor_y - 272)
    ctx.close_path()
    ctx.fill()

    ctx.set_source_rgb(0.05, 0.06, 0.09)
    _rounded_rect(ctx, nx + 76, floor_y - 214, 54, 28, 5)
    ctx.fill()
    ctx.set_source_rgb(1.0, 0.22, 0.26)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(15)
    ctx.move_to(nx + 83, floor_y - 195)
    ctx.show_text(clock_str)

    # Cama de madeira torneada em escala real (660px comp, cabeceira à direita em x = bed_x + 610)
    bed_x = 340 - cam_x * 0.68
    ctx.set_source_rgb(0.24 * L, 0.15 * L, 0.10 * L)
    _rounded_rect(ctx, bed_x + 595, floor_y - 365, 52, 365, 12)  # cabeceira alta
    _rounded_rect(ctx, bed_x, floor_y - 225, 38, 225, 10)        # peseira
    _rounded_rect(ctx, bed_x, floor_y - 135, 635, 62, 8)         # estrado lateral
    ctx.fill()
    # Colchão branco
    ctx.set_source_rgb(0.82 * L, 0.84 * L, 0.90 * L)
    _rounded_rect(ctx, bed_x + 28, floor_y - 188, 575, 58, 12)
    ctx.fill()
    # Travesseiro fofo na cabeceira direita
    ctx.set_source_rgb(0.90 * L, 0.92 * L, 0.96 * L)
    _rounded_rect(ctx, bed_x + 485, floor_y - 226, 108, 44, 18)
    ctx.fill()
    return bed_x


def _draw_paralyzed_sleeper_on_bed(
    ctx: cairo.Context,
    bed_x: float,
    floor_y: float,
    t: float,
    eye_dart: float = 0.0,
    finger_lift: float = 0.0,
) -> None:
    """Desenha o protagonista deitado de barriga para cima (440px comp — escala 100% real na cama de 640px!)."""
    # Cabeça apoiada no travesseiro olhando para o teto / movendo só os olhos!
    hx, hy = bed_x + 528, floor_y - 236
    ctx.save()
    ctx.set_source_rgb(0.88, 0.72, 0.60)
    _rounded_rect(ctx, hx - 36, hy - 32, 74, 62, 28)
    ctx.fill()
    # Cabelo escuro no travesseiro
    ctx.set_source_rgb(0.14, 0.10, 0.08)
    ctx.arc(hx + 12, hy - 4, 34, -0.45 * math.pi, 0.55 * math.pi)
    ctx.fill()

    # Olhos arregalados de paralisia do sono mexendo freneticamente!
    for ex_o in (-10, 8):
        ctx.set_source_rgb(0.98, 0.98, 1.0)
        ctx.arc(hx + ex_o, hy - 14, 7.2, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.08, 0.09, 0.13)
        ctx.arc(hx + ex_o + eye_dart, hy - 15, 3.0, 0, math.tau)
        ctx.fill()

    # Gota de suor frio escorrendo na testa
    ctx.set_source_rgba(0.55, 0.86, 1.0, 0.88)
    ctx.arc(hx + 18, hy - 8 + (t * 12) % 10, 3.8, 0, math.tau)
    ctx.fill()
    ctx.restore()

    # Corpo coberto pelo edredom azul-escuro (pés sob o lençol à esquerda, peito à direita)
    q_grad = cairo.LinearGradient(bed_x + 65, floor_y - 225, bed_x + 485, floor_y - 165)
    q_grad.add_color_stop_rgb(0.0, 0.14, 0.26, 0.42)
    q_grad.add_color_stop_rgb(1.0, 0.20, 0.36, 0.56)
    ctx.set_source(q_grad)
    ctx.new_path()
    ctx.move_to(bed_x + 62, floor_y - 178)
    ctx.curve_to(bed_x + 95, floor_y - 228, bed_x + 140, floor_y - 196, bed_x + 240, floor_y - 206)
    ctx.curve_to(bed_x + 345, floor_y - 216, bed_x + 425, floor_y - 232, bed_x + 492, floor_y - 208)
    ctx.line_to(bed_x + 492, floor_y - 152)
    ctx.line_to(bed_x + 62, floor_y - 152)
    ctx.close_path()
    ctx.fill()

    # Mão para fora da borda do cobertor (imóvel ou mexendo a ponta do dedo na Cena 5!)
    hand_x, hand_y = bed_x + 365, floor_y - 166
    ctx.set_source_rgb(0.88, 0.72, 0.60)
    _rounded_rect(ctx, hand_x - 16, hand_y - 10, 32, 18, 8)
    ctx.fill()
    if finger_lift > 0.02:
        ctx.save()
        ctx.translate(hand_x - 12, hand_y - 4)
        ctx.rotate(-0.85 * finger_lift)
        _rounded_rect(ctx, -18, -5, 20, 9, 4)
        ctx.fill()
        ctx.restore()


def shot_pisadeira_02_paralyzed(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 2: 03:00 da manhã — acordado na cama completamente paralisado, movendo apenas os olhos em pânico!"""
    zoom = 1.06 + 0.16 * prog
    cam_x = 40.0 * prog
    floor_y = 1420.0

    ctx.save()
    ctx.translate(W * 0.56, H * 0.62)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.56, -H * 0.62)

    bed_x = _draw_rustic_bedroom_base(ctx, cam_x, floor_y, clock_str="03:00", lamp_on=False)
    dart = math.sin(t * 5.2) * 3.2
    _draw_paralyzed_sleeper_on_bed(ctx, bed_x, floor_y, t, eye_dart=dart)

    ctx.restore()
    _draw_snow_or_dust(ctx, particles, t, cam_x, mode="dust")
    _draw_vignette_and_grain(ctx, 0.60)


def shot_pisadeira_03_ceiling_rafters(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 3: Contra-plongée (visão de quem está deitado olhando pro forro de madeira!) — tábuas estalando, poeira caindo e garras/olhos da Pisadeira surgindo na fresta!"""
    shake_y = math.sin(t * 32.0) * 4.5 if (0.25 < prog < 0.34 or 0.58 < prog < 0.68) else 0.0
    zoom = 1.02 + 0.18 * prog

    ctx.save()
    ctx.translate(W * 0.5, H * 0.45 + shake_y)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.5, -H * 0.45)

    # Fundo negro do vão do telhado acima do forro
    ctx.set_source_rgb(0.02, 0.02, 0.04)
    ctx.rectangle(-100, -100, W + 200, H + 200)
    ctx.fill()

    # Tábuas de madeira do forro em perspectiva (com uma fresta central se abrindo onde ela espreita!)
    gap_open = 24.0 + 95.0 * min(1.0, max(0.0, (prog - 0.15) * 1.4))
    mid_y = 820.0

    for idx_b, by in enumerate(range(-60, int(mid_y - 120), 115)):
        ctx.set_source_rgb(0.15 + (idx_b % 2) * 0.02, 0.10, 0.08)
        ctx.rectangle(-80, by, W + 160, 108)
        ctx.fill()
    for idx_b, by in enumerate(range(int(mid_y + gap_open), H + 120, 115)):
        ctx.set_source_rgb(0.14 + (idx_b % 2) * 0.02, 0.09, 0.07)
        ctx.rectangle(-80, by, W + 160, 108)
        ctx.fill()

    # Vigas grossas cruzando verticalmente
    ctx.set_source_rgb(0.09, 0.06, 0.05)
    for vx in (140, 520, 900):
        ctx.rectangle(vx, -100, 56, H + 200)
    ctx.fill()

    # Olhos amarelos brilhantes + dedos compridos com garras saindo pela fresta do forro!
    if prog > 0.22:
        rev = min(1.0, (prog - 0.22) * 2.2)
        # Dois olhos amarelos fixos no escuro da fresta
        ctx.set_source_rgba(1.0, 0.90, 0.35, rev)
        ctx.arc(345, mid_y + gap_open * 0.45, 9.5, 0, math.tau)
        ctx.arc(395, mid_y + gap_open * 0.45, 9.5, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgba(0.05, 0.04, 0.06, rev)
        ctx.arc(345, mid_y + gap_open * 0.45, 3.5, 0, math.tau)
        ctx.arc(395, mid_y + gap_open * 0.45, 3.5, 0, math.tau)
        ctx.fill()

        # Garras cinzentas agarrando a borda da tábua
        ctx.set_source_rgba(0.45, 0.47, 0.52, rev)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_width(12)
        for fx_c in (640, 672, 704, 736):
            ctx.move_to(fx_c, mid_y + gap_open - 18)
            ctx.line_to(fx_c - 6, mid_y + gap_open + 34 * rev)
        ctx.stroke()
        ctx.set_source_rgba(0.88, 0.82, 0.48, rev)
        ctx.set_line_width(4.5)
        for fx_c in (640, 672, 704, 736):
            ctx.move_to(fx_c - 6, mid_y + gap_open + 34 * rev)
            ctx.line_to(fx_c - 10, mid_y + gap_open + 54 * rev)
        ctx.stroke()

    # Poeira fina caindo das tábuas a cada passo pesado no telhado!
    ctx.set_source_rgba(0.78, 0.74, 0.68, 0.45)
    for di in range(18):
        dx = 180 + (di * 47) % 720
        dy = mid_y + ((t * 210 + di * 53) % 680)
        ctx.new_sub_path()
        ctx.arc(dx, dy, 3.2, 0, math.tau)
    ctx.fill()

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.68)


def shot_pisadeira_04_chest_crush(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 4 (Clímax): A Pisadeira agachada diretamente sobre o peito do protagonista na cama tirando seu ar!"""
    zoom = 1.14 + 0.14 * prog
    floor_y = 1420.0

    ctx.save()
    ctx.translate(W * 0.60, H * 0.62)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.60, -H * 0.62)

    bed_x = _draw_rustic_bedroom_base(ctx, 35.0, floor_y, clock_str="03:03", lamp_on=False)
    _draw_paralyzed_sleeper_on_bed(ctx, bed_x, floor_y, t, eye_dart=-2.5)

    # Névoa pesada sombria comprimindo o peito
    crush_glow = cairo.RadialGradient(bed_x + 410, floor_y - 250, 20, bed_x + 410, floor_y - 250, 280)
    crush_glow.add_color_stop_rgba(0.0, 0.02, 0.02, 0.05, 0.72)
    crush_glow.add_color_stop_rgba(1.0, 0.02, 0.02, 0.05, 0.0)
    ctx.set_source(crush_glow)
    ctx.arc(bed_x + 410, floor_y - 250, 280, 0, math.tau)
    ctx.fill()

    # A Pisadeira agachada bem em cima do peito dele encarando o rosto dele!
    _draw_pisadeira_crone(
        ctx,
        x=bed_x + 385,
        y=floor_y - 198 + math.sin(t * 4.5) * 4.0,
        scale=1.02,
        facing=1,
        t=t,
    )

    ctx.restore()

    # Pulso vermelho de sufocamento / falta de ar
    beat = max(0.0, math.sin(t * 6.0)) ** 4
    hb = cairo.RadialGradient(W * 0.5, H * 0.5, H * 0.22, W * 0.5, H * 0.5, H * 0.68)
    hb.add_color_stop_rgba(0.0, 0.65, 0.04, 0.08, 0.0)
    hb.add_color_stop_rgba(1.0, 0.68, 0.04, 0.08, 0.34 * beat)
    ctx.set_source(hb)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()
    _draw_vignette_and_grain(ctx, 0.66)


def shot_pisadeira_05_finger_smoke(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 5: Ele mexe a ponta do dedo (prog < 0.44) -> a Pisadeira se desfaz em espiral de fumaça negra pro teto e ele se senta ofegante!"""
    floor_y = 1420.0
    bed_x = _draw_rustic_bedroom_base(ctx, 20.0, floor_y, clock_str="03:04", lamp_on=False)

    if prog < 0.44:
        lift = min(1.0, prog / 0.38)
        _draw_paralyzed_sleeper_on_bed(ctx, bed_x, floor_y, t, eye_dart=-1.5, finger_lift=lift)
        _draw_pisadeira_crone(
            ctx,
            x=bed_x + 385,
            y=floor_y - 198,
            scale=1.02,
            facing=1,
            t=t,
            alpha=max(0.15, 1.0 - lift * 0.65),
        )
    else:
        # Quebrou a paralisia! Ele se senta ofegante na cama enquanto a fumaça escura foge pelo forro!
        escape_p = (prog - 0.44) / 0.56
        # Cobertor empurrado p/ as pernas
        ctx.set_source_rgb(0.16, 0.30, 0.48)
        _rounded_rect(ctx, bed_x + 55, floor_y - 205, 290, 56, 18)
        ctx.fill()

        _draw_stylized_rig(
            ctx,
            x=bed_x + 380,
            foot_y=floor_y + 18,
            scale=0.90,
            facing=-1,
            coat_rgb=(0.24, 0.38, 0.56),
            pants_rgb=(0.14, 0.16, 0.22),
            hair_rgb=(0.14, 0.10, 0.08),
            hair_style="short",
            pose="sit_bench",
            emotion="terrified",
            t=t,
        )

        # Rastro espiral de fumaça negra subindo até as vigas do telhado!
        for sm_i in range(9):
            sp = min(1.0, max(0.0, escape_p * 1.3 - sm_i * 0.08))
            sx = bed_x + 360 - sp * 140 + math.sin(sp * 8.0 + sm_i) * 45
            sy = (floor_y - 260) - sp * 980
            rad_s = (68 - sm_i * 4) * (1.0 - sp * 0.45)
            ctx.set_source_rgba(0.04, 0.04, 0.07, max(0.0, (1.0 - escape_p) * 0.72))
            ctx.new_sub_path()
            ctx.arc(sx, sy, max(6.0, rad_s), 0, math.tau)
            ctx.fill()

    _draw_vignette_and_grain(ctx, 0.56)


def shot_pisadeira_06_aftermath(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 6: Sentado na beira da cama com o abajur aceso olhando assustado para o forro de madeira lá em cima!"""
    zoom = 1.0 + 0.10 * prog
    floor_y = 1420.0

    ctx.save()
    ctx.translate(W * 0.5, H * 0.52)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.5, -H * 0.52)

    bed_x = _draw_rustic_bedroom_base(ctx, 0.0, floor_y, clock_str="03:05", lamp_on=True)

    # Protagonista sentado na beirada da cama (pés no chão, abajur aceso ao lado) olhando pro teto!
    _draw_stylized_rig(
        ctx,
        x=bed_x + 210,
        foot_y=floor_y + 22,
        scale=0.90,
        facing=-1,
        coat_rgb=(0.24, 0.38, 0.56),
        pants_rgb=(0.14, 0.16, 0.22),
        hair_rgb=(0.14, 0.10, 0.08),
        hair_style="short",
        pose="sit_bench",
        emotion="uneasy",
        t=t * 0.5,
        look_offset=2.0,
    )

    ctx.restore()
    _draw_snow_or_dust(ctx, particles, t, 0.0, mode="dust")
    _draw_vignette_and_grain(ctx, 0.48)


# ==============================================================================
# VÍDEO 2: HISTÓRIA DE SKINWALKER — A VOZ NA FLORESTA (6 PLANOS EM ESCALA REAL)
# ==============================================================================

def shot_skinwalker_01_camp_setup(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 1: Acampamento isolado com Caminhonete 4x4 (404px), Barraca (315px), Fogueira e os 2 amigos (388px) em escala 100% coerente!"""
    cam_x = -45.0 + 90.0 * prog
    ground_y = 1435.0

    _draw_pine_forest_parallax(ctx, cam_x, ground_y, t, dawn=False)

    # Caminhonete 4x4 estacionada à esquerda (metade dianteira enquadrada em escala real!)
    _draw_true_scale_4x4_suv(
        ctx,
        x=-65 - cam_x * 0.65,
        ground_y=ground_y + 12,
        facing=1,
        scale=0.98,
        headlights_on=False,
        dim=0.88,
    )

    # Barraca à direita + Fogueira acesa no centro
    _draw_true_scale_tent_and_fire(
        ctx,
        tent_x=735 - cam_x * 0.66,
        fire_x=535 - cam_x * 0.72,
        ground_y=ground_y + 10,
        t=t,
        fire_intensity=1.0,
    )

    # Protagonista (jaqueta azul-petróleo, scale=0.80 -> 388px) e amigo Lucas (jaqueta âmbar, scale=0.80 -> 388px)
    _draw_stylized_rig(
        ctx,
        x=375 - cam_x * 0.74,
        foot_y=ground_y + 28,
        scale=0.80,
        facing=1,
        coat_rgb=(0.20, 0.38, 0.56),
        pants_rgb=(0.12, 0.15, 0.20),
        hair_rgb=(0.16, 0.11, 0.08),
        hair_style="short",
        pose="hold_mug",
        emotion="happy",
        t=t,
        prop="mug",
    )
    _draw_stylized_rig(
        ctx,
        x=690 - cam_x * 0.74,
        foot_y=ground_y + 28,
        scale=0.80,
        facing=-1,
        coat_rgb=(0.72, 0.36, 0.16),
        pants_rgb=(0.15, 0.15, 0.18),
        hair_rgb=(0.26, 0.17, 0.10),
        hair_style="beanie",
        pose="talk_gesture",
        emotion="happy",
        t=t + 0.6,
    )

    _draw_snow_or_dust(ctx, particles, t, cam_x, mode="dust")
    _draw_vignette_and_grain(ctx, 0.48)


def shot_skinwalker_02_mimic_voice_camp(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 2: A voz do Lucas grita 'Me ajuda!' lá do fundo escuro da mata... mas o verdadeiro Lucas está bem ali ao lado do protagonista!"""
    zoom = 1.05 + 0.14 * prog
    cam_x = 35.0 * prog
    ground_y = 1435.0

    ctx.save()
    ctx.translate(W * 0.54, H * 0.58)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.54, -H * 0.58)

    _draw_pine_forest_parallax(ctx, cam_x, ground_y, t, dawn=False)

    # Ondas sonoras vermelhas/pálidas ecoando lá do fundo escuro dos pinheiros (x = 920)!
    pulse = (t * 1.9) % 1.0
    ctx.set_source_rgba(0.92, 0.24, 0.30, (1.0 - pulse) * 0.68)
    ctx.set_line_width(4.5)
    for r_o in (0, 42):
        ctx.arc(930 - cam_x * 0.50, ground_y - 285, 45 + pulse * 170 + r_o, 0.68 * math.pi, 1.32 * math.pi)
        ctx.stroke()

    _draw_true_scale_4x4_suv(
        ctx, x=-95 - cam_x * 0.65, ground_y=ground_y + 12, facing=1, scale=0.98, headlights_on=False, dim=0.72,
    )
    _draw_true_scale_tent_and_fire(
        ctx, tent_x=760 - cam_x * 0.66, fire_x=520 - cam_x * 0.72, ground_y=ground_y + 10, t=t, fire_intensity=0.55,
    )

    # OS DOIS AMIGOS JUNTOS LADO A LADO PERTO DO FOGO OLHANDO PÁLIDOS UM PRO OUTRO E PRA MATA!
    _draw_stylized_rig(
        ctx,
        x=390 - cam_x * 0.74,
        foot_y=ground_y + 28,
        scale=0.82,
        facing=1,
        coat_rgb=(0.20, 0.38, 0.56),
        pants_rgb=(0.12, 0.15, 0.20),
        hair_rgb=(0.16, 0.11, 0.08),
        hair_style="short",
        pose="step_back",
        emotion="terrified",
        t=t,
        look_offset=2.5,
    )
    _draw_stylized_rig(
        ctx,
        x=635 - cam_x * 0.74,
        foot_y=ground_y + 28,
        scale=0.82,
        facing=-1 if prog < 0.55 else 1,
        coat_rgb=(0.72, 0.36, 0.16),
        pants_rgb=(0.15, 0.15, 0.18),
        hair_rgb=(0.26, 0.17, 0.10),
        hair_style="beanie",
        pose="hands_on_head",
        emotion="terrified",
        t=t,
    )

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.58)


def shot_skinwalker_03_flashlight_reveal(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 3: O feixe da lanterna corta a floresta e revela o Skinwalker alto e esguio (545px vs 388px humanos!) repetindo o grito atrás de um pinheiro!"""
    zoom = 1.02 + 0.18 * prog
    cam_x = 60.0 * prog
    ground_y = 1440.0

    ctx.save()
    ctx.translate(W * 0.62, H * 0.54)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.62, -H * 0.54)

    _draw_pine_forest_parallax(ctx, cam_x + 120, ground_y, t, dawn=False)

    # O Skinwalker erguido em duas patas (~540px de altura!) entre os pinheiros à direita!
    rev_a = min(1.0, max(0.18, (prog - 0.12) * 2.2))
    _draw_skinwalker_entity(
        ctx,
        x=785 - cam_x * 0.68,
        ground_y=ground_y + 16,
        scale=0.98,
        facing=-1,
        mode="mimic_scream",
        t=t,
        alpha=rev_a,
    )

    # Tronco grosso de pinheiro gigante em primeiro plano à direita (indo até o topo da tela com galhos!)
    tx_fg = 865 - cam_x * 0.72
    ctx.set_source_rgb(0.04, 0.05, 0.07)
    ctx.rectangle(tx_fg, -140, 76, ground_y + 180)
    ctx.move_to(tx_fg, 380)
    ctx.line_to(tx_fg - 155, 490)
    ctx.line_to(tx_fg, 445)
    ctx.close_path()
    ctx.fill()

    # Protagonista à esquerda apontando a lanterna direto na criatura (feixe volumétrico ilumina o Skinwalker!)
    _draw_stylized_rig(
        ctx,
        x=235 - cam_x * 0.76,
        foot_y=ground_y + 34,
        scale=0.82,
        facing=1,
        coat_rgb=(0.20, 0.38, 0.56),
        pants_rgb=(0.12, 0.15, 0.20),
        hair_rgb=(0.16, 0.11, 0.08),
        hair_style="short",
        pose="hold_flashlight",
        emotion="terrified",
        t=t * 0.5,
        prop="flashlight",
    )

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.64)


def shot_skinwalker_04_sprint_to_suv(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 4: Os dois largam a barraca, correm desesperados para a Caminhonete 4x4 (em escala real!) e acendem os faróis altos enquanto a criatura avança!"""
    cam_x = 120.0 - 160.0 * prog
    ground_y = 1435.0

    _draw_pine_forest_parallax(ctx, cam_x, ground_y, t, dawn=False)
    _draw_true_scale_tent_and_fire(
        ctx, tent_x=860 - cam_x * 0.66, fire_x=680 - cam_x * 0.72, ground_y=ground_y + 10, t=t, fire_intensity=0.35,
    )

    boarded = prog > 0.62
    # Caminhonete 4x4 pronta para arrancar (acende os faróis e mostra os 2 lá dentro após prog > 0.62!)
    _draw_true_scale_4x4_suv(
        ctx,
        x=245 - cam_x * 0.68,
        ground_y=ground_y + 16,
        facing=-1,
        scale=0.98,
        headlights_on=boarded,
        occupants=2 if boarded else 0,
        wheel_spin=-t * 9.0 if boarded else 0.0,
        dim=0.95,
    )

    if not boarded:
        run_p = prog / 0.62
        # Protagonista e Lucas correndo lado a lado até a porta da caminhonete (388px vs SUV 404px — proporção perfeita!)
        _draw_stylized_rig(
            ctx,
            x=(690 - 340 * run_p) - cam_x * 0.72,
            foot_y=ground_y + 28,
            scale=0.80,
            facing=-1,
            coat_rgb=(0.20, 0.38, 0.56),
            pants_rgb=(0.12, 0.15, 0.20),
            hair_rgb=(0.16, 0.11, 0.08),
            hair_style="short",
            pose="rush_out",
            emotion="terrified",
            t=t,
        )
        _draw_stylized_rig(
            ctx,
            x=(785 - 365 * run_p) - cam_x * 0.72,
            foot_y=ground_y + 24,
            scale=0.80,
            facing=-1,
            coat_rgb=(0.72, 0.36, 0.16),
            pants_rgb=(0.15, 0.15, 0.18),
            hair_rgb=(0.26, 0.17, 0.10),
            hair_style="beanie",
            pose="rush_out",
            emotion="terrified",
            t=t + 0.3,
        )

    # O Skinwalker saindo rápido da mata pela direita atrás deles!
    _draw_skinwalker_entity(
        ctx,
        x=(1060 - 280 * prog) - cam_x * 0.70,
        ground_y=ground_y + 18,
        scale=0.98,
        facing=-1,
        mode="gallop",
        t=t,
    )

    _draw_vignette_and_grain(ctx, 0.60)


def shot_skinwalker_05_highway_chase_90kmh(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 5 (Clímax de Velocidade): A Caminhonete 4x4 rasgando a estrada a 90 km/h (rodas/árvores em alta velocidade) e o Skinwalker galopando LADO A LADO com a janela!"""
    shake_x = math.sin(t * 26.0) * 4.5
    shake_y = math.cos(t * 31.0) * 3.0
    road_y = 1445.0

    ctx.save()
    ctx.translate(shake_x, shake_y)

    # Floresta passando em alta velocidade em paralaxe (t * 980!)
    _draw_pine_forest_parallax(ctx, t * 980.0, road_y - 45, t, dawn=False)

    # Cerca rural passando em alta velocidade
    ctx.set_source_rgb(0.14, 0.11, 0.09)
    for fx_r in range(-120, W + 240, 140):
        px_r = fx_r - (t * 1150.0) % 140
        ctx.rectangle(px_r, road_y - 115, 12, 75)
    ctx.rectangle(-120, road_y - 96, W + 240, 6)
    ctx.rectangle(-120, road_y - 68, W + 240, 6)
    ctx.fill()

    # Estrada de terra/asfalto escuro + faixas de velocidade passando rápido
    ctx.set_source_rgb(0.08, 0.08, 0.10)
    ctx.rectangle(-120, road_y - 45, W + 240, H - road_y + 150)
    ctx.fill()
    ctx.set_source_rgba(0.76, 0.68, 0.42, 0.35)
    for sx_l in range(-180, W + 260, 220):
        px_l = sx_l - (t * 1450.0) % 220
        _rounded_rect(ctx, px_l, road_y + 95, 115, 10, 4)
    ctx.fill()

    # O SKINWALKER GALOPANDO A 90 KM/H NA BEIRA DA ESTRADA LADO A LADO COM A JANELA DA CAMINHONETE!
    chase_x = 310 + 185 * min(1.0, prog * 1.35) + math.sin(t * 6.0) * 18.0
    _draw_skinwalker_entity(
        ctx,
        x=chase_x,
        ground_y=road_y - 12,
        scale=0.95,
        facing=1,
        mode="gallop",
        t=t,
    )

    # Caminhonete 4x4 acelerando para a direita (+X) com os 2 amigos apavorados lá dentro e faróis acesos!
    _draw_true_scale_4x4_suv(
        ctx,
        x=515,
        ground_y=road_y + 38,
        facing=1,
        scale=0.96,
        headlights_on=True,
        occupants=2,
        wheel_spin=t * 24.0,
        dim=0.96,
    )

    # Linhas cinéticas sutis de vento/velocidade
    ctx.set_source_rgba(0.82, 0.90, 1.0, 0.14)
    for ly_s in (380, 740, 1180, 1560):
        sx_w = (( -t * 1800.0 + ly_s * 3) % (W + 400)) - 200
        _rounded_rect(ctx, sx_w, ly_s, 240, 4, 2)
        ctx.fill()

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.58)


def shot_skinwalker_06_dawn_claw_marks(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Cena 6: Amanhecer na rodovia — os dois amigos (388px) examinam chocados as 4 marcas fundas de garras na porta da Caminhonete 4x4 (404px)!"""
    zoom = 1.04 + 0.16 * prog
    road_y = 1435.0

    ctx.save()
    ctx.translate(W * 0.52, H * 0.58)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.52, -H * 0.58)

    _draw_pine_forest_parallax(ctx, 0.0, road_y - 25, t, dawn=True)

    # Acostamento de rodovia iluminado ao amanhecer + poste de estrada
    ctx.set_source_rgb(0.14, 0.15, 0.18)
    ctx.rectangle(-120, road_y - 25, W + 240, H - road_y + 140)
    ctx.fill()
    ctx.set_source_rgb(0.88, 0.72, 0.24)
    ctx.rectangle(-120, road_y + 12, W + 240, 8)
    ctx.fill()

    # Caminhonete 4x4 parada exibindo nitidamente os rasgos fundos de garras na porta dianteira!
    _draw_true_scale_4x4_suv(
        ctx,
        x=375,
        ground_y=road_y + 8,
        facing=1,
        scale=1.00,
        headlights_on=False,
        occupants=0,
        scratches=True,
        dim=1.05,
    )

    # Os 2 amigos em pé ao lado da porta arranhada (cabeças em y ~ road_y - 380, lado a lado com o teto em road_y - 396!)
    _draw_stylized_rig(
        ctx,
        x=785,
        foot_y=road_y + 34,
        scale=0.82,
        facing=-1,
        coat_rgb=(0.20, 0.38, 0.56),
        pants_rgb=(0.12, 0.15, 0.20),
        hair_rgb=(0.16, 0.11, 0.08),
        hair_style="short",
        pose="step_back",
        emotion="terrified",
        t=t * 0.4,
    )
    _draw_stylized_rig(
        ctx,
        x=925,
        foot_y=road_y + 28,
        scale=0.80,
        facing=-1,
        coat_rgb=(0.72, 0.36, 0.16),
        pants_rgb=(0.15, 0.15, 0.18),
        hair_rgb=(0.26, 0.17, 0.10),
        hair_style="beanie",
        pose="hands_on_head",
        emotion="shocked",
        t=t * 0.4,
    )

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.42)


LEGENDS_SKINWALKER_DISPATCH = {
    # Lenda Brasileira: A Pisadeira
    "pisadeira_01_roof": shot_pisadeira_01_roof_watch,
    "pisadeira_02_paralyzed": shot_pisadeira_02_paralyzed,
    "pisadeira_03_rafters": shot_pisadeira_03_ceiling_rafters,
    "pisadeira_04_crush": shot_pisadeira_04_chest_crush,
    "pisadeira_05_smoke": shot_pisadeira_05_finger_smoke,
    "pisadeira_06_aftermath": shot_pisadeira_06_aftermath,
    # História de Skinwalker: A Voz na Floresta
    "skinwalker_01_camp": shot_skinwalker_01_camp_setup,
    "skinwalker_02_mimic": shot_skinwalker_02_mimic_voice_camp,
    "skinwalker_03_reveal": shot_skinwalker_03_flashlight_reveal,
    "skinwalker_04_sprint": shot_skinwalker_04_sprint_to_suv,
    "skinwalker_05_chase": shot_skinwalker_05_highway_chase_90kmh,
    "skinwalker_06_claws": shot_skinwalker_06_dawn_claw_marks,
}
