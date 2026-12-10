"""Cenários Arquitetônicos Unificados e Planos Dirigidos em PyCairo 2.5D para Relatos, Lendas BR e Apocalipse."""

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
# CANAL 1: RELATOS EM BLOCOS — PLANTA UNIFICADA DO APARTAMENTO GAMER (GTA 6 / PS5)
# ==============================================================================

def _draw_ps5_unit(ctx: cairo.Context, x: float, y: float, scale: float = 1.0) -> None:
    """Desenha console vertical branco estilo PS5 com fenda preta central e LED azul."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale, scale)
    # Abas brancas curvas laterais
    ctx.set_source_rgb(0.92, 0.94, 0.98)
    _rounded_rect(ctx, -26, -110, 52, 110, 8)
    ctx.fill()
    # Núcleo preto brilhante + fita LED azul
    ctx.set_source_rgb(0.08, 0.09, 0.13)
    _rounded_rect(ctx, -13, -106, 26, 106, 6)
    ctx.fill()
    ctx.set_source_rgb(0.20, 0.62, 1.0)
    ctx.rectangle(-10, -100, 3, 65)
    ctx.rectangle(7, -100, 3, 65)
    ctx.fill()
    # Base circular preta
    ctx.set_source_rgb(0.12, 0.14, 0.18)
    _rounded_rect(ctx, -30, -6, 60, 10, 4)
    ctx.fill()
    ctx.restore()


def _draw_unified_gamer_room(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    t: float,
    show_ps5_on_rack: bool = True,
    tv_mode: str = "sunset_logo",  # "sunset_logo", "trophies_unlocked", "off"
    for_sale_sign: bool = False,
) -> None:
    """Mesma sala gamer moderna em todas as cenas do apartamento do amigo!"""
    # Parede grafite moderna
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.10, 0.12, 0.18)
    wall.add_color_stop_rgb(1.0, 0.16, 0.19, 0.27)
    ctx.set_source(wall)
    ctx.rectangle(0, 0, W, floor_y)
    ctx.fill()

    # Porta de entrada do apartamento à esquerda (world_x = 45..295)
    dx = 55 - cam_x * 0.55
    ctx.set_source_rgb(0.22, 0.17, 0.14)
    _rounded_rect(ctx, dx, 540, 235, floor_y - 540, 8)
    ctx.fill()
    ctx.set_source_rgb(0.28, 0.22, 0.18)
    _rounded_rect(ctx, dx + 16, 558, 203, floor_y - 565, 5)
    ctx.fill()
    ctx.set_source_rgb(0.82, 0.76, 0.58)
    _rounded_rect(ctx, dx + 185, 960, 22, 10, 4)
    ctx.fill()

    # Painel ripado de madeira no centro c/ backlight LED roxo/azul!
    panel_x = 345 - cam_x * 0.58
    panel_w = 560
    led_glow = cairo.RadialGradient(panel_x + panel_w * 0.5, 860, 40, panel_x + panel_w * 0.5, 860, 420)
    led_glow.add_color_stop_rgba(0.0, 0.38, 0.28, 0.95, 0.36)
    led_glow.add_color_stop_rgba(1.0, 0.38, 0.28, 0.95, 0.0)
    ctx.set_source(led_glow)
    ctx.rectangle(panel_x - 120, 440, panel_w + 240, 760)
    ctx.fill()

    ctx.set_source_rgb(0.24, 0.17, 0.13)
    _rounded_rect(ctx, panel_x, 520, panel_w, 610, 12)
    ctx.fill()
    ctx.set_source_rgba(0.14, 0.09, 0.07, 0.65)
    for slat_x in range(int(panel_x + 18), int(panel_x + panel_w - 12), 26):
        ctx.rectangle(slat_x, 525, 10, 600)
    ctx.fill()

    # TV 4K grande no painel ripado!
    tv_x, tv_y, tv_w, tv_h = panel_x + 55, 620, 450, 265
    ctx.set_source_rgb(0.05, 0.06, 0.09)
    _rounded_rect(ctx, tv_x - 10, tv_y - 10, tv_w + 20, tv_h + 20, 12)
    ctx.fill()

    if tv_mode == "sunset_logo":
        tg = cairo.LinearGradient(tv_x, tv_y, tv_x, tv_y + tv_h)
        tg.add_color_stop_rgb(0.0, 0.28, 0.12, 0.48)
        tg.add_color_stop_rgb(0.55, 0.92, 0.32, 0.56)
        tg.add_color_stop_rgb(1.0, 0.98, 0.72, 0.28)
        ctx.set_source(tg)
        _rounded_rect(ctx, tv_x, tv_y, tv_w, tv_h, 8)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.92, 0.58)
        ctx.arc(tv_x + tv_w * 0.5, tv_y + 155, 58, math.pi, math.tau)
        ctx.fill()
        # Silhuetas de coqueiros estilo Vice City
        ctx.set_source_rgb(0.08, 0.05, 0.14)
        ctx.rectangle(tv_x, tv_y + 205, tv_w, 60)
        ctx.fill()
    elif tv_mode == "trophies_unlocked":
        ctx.set_source_rgb(0.09, 0.13, 0.22)
        _rounded_rect(ctx, tv_x, tv_y, tv_w, tv_h, 8)
        ctx.fill()
        # 2 Pop-ups grandes de Troféu Dourado conquistados na conta!
        for t_i in range(2):
            py_t = tv_y + 42 + t_i * 98
            ctx.set_source_rgb(0.16, 0.22, 0.34)
            _rounded_rect(ctx, tv_x + 38, py_t, 374, 74, 14)
            ctx.fill()
            ctx.set_source_rgb(0.98, 0.78, 0.18)
            ctx.arc(tv_x + 82, py_t + 37, 22, 0, math.tau)
            ctx.fill()
            ctx.set_source_rgb(0.88, 0.92, 0.98)
            _rounded_rect(ctx, tv_x + 122, py_t + 20, 210, 14, 6)
            ctx.fill()
            ctx.set_source_rgba(0.65, 0.74, 0.86, 0.75)
            _rounded_rect(ctx, tv_x + 122, py_t + 44, 140, 11, 5)
            ctx.fill()
    else:
        ctx.set_source_rgb(0.08, 0.10, 0.14)
        _rounded_rect(ctx, tv_x, tv_y, tv_w, tv_h, 8)
        ctx.fill()

    # Estante gamer à direita (jogos coloridos)
    sh_x = 955 - cam_x * 0.58
    ctx.set_source_rgb(0.18, 0.21, 0.29)
    _rounded_rect(ctx, sh_x, 560, 190, floor_y - 560, 10)
    ctx.fill()
    for sy in (680, 820, 960, 1100):
        ctx.set_source_rgb(0.12, 0.14, 0.20)
        ctx.rectangle(sh_x + 12, sy, 166, 12)
        ctx.fill()
        for bx_i in range(5):
            col = (0.22, 0.58, 0.92) if bx_i % 2 == 0 else (0.92, 0.34, 0.42)
            ctx.set_source_rgb(*col)
            _rounded_rect(ctx, sh_x + 22 + bx_i * 28, sy - 58, 20, 58, 4)
            ctx.fill()

    # Rack de madeira + PS5 branco em cima!
    rack_x = panel_x + 20
    rack_y = 1140
    ctx.set_source_rgb(0.28, 0.20, 0.15)
    _rounded_rect(ctx, rack_x, rack_y, 520, 155, 12)
    ctx.fill()
    ctx.set_source_rgb(0.18, 0.13, 0.10)
    _rounded_rect(ctx, rack_x + 20, rack_y + 22, 230, 110, 8)
    _rounded_rect(ctx, rack_x + 270, rack_y + 22, 230, 110, 8)
    ctx.fill()
    ctx.rectangle(rack_x + 40, rack_y + 155, 18, floor_y - (rack_y + 155))
    ctx.rectangle(rack_x + 462, rack_y + 155, 18, floor_y - (rack_y + 155))
    ctx.fill()

    if show_ps5_on_rack:
        _draw_ps5_unit(ctx, rack_x + 445, rack_y, scale=1.08)
        if for_sale_sign:
            # Plaquinha amarela/laranja "VENDE-SE" ao lado do PS5!
            ctx.set_source_rgb(0.96, 0.42, 0.18)
            _rounded_rect(ctx, rack_x + 260, rack_y - 68, 145, 52, 10)
            ctx.fill()
            ctx.set_source_rgb(1, 1, 1)
            ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(22)
            ctx.move_to(rack_x + 280, rack_y - 34)
            ctx.show_text("VENDE-SE")

    # Piso de madeira escura + tapete geométrico
    ctx.set_source_rgb(0.14, 0.12, 0.15)
    ctx.rectangle(0, floor_y, W, H - floor_y)
    ctx.fill()
    ctx.set_source_rgb(0.22, 0.28, 0.42)
    _rounded_rect(ctx, panel_x - 40, floor_y + 28, 660, 48, 22)
    ctx.fill()


def shot_relatos_buy_console(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    zoom = 1.0 + 0.12 * prog
    cam_x = -20.0 + 60.0 * prog
    floor_y = 1365
    ctx.save()
    ctx.translate(W * 0.5, H * 0.55)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.5, -H * 0.55)

    _draw_unified_gamer_room(ctx, cam_x, floor_y, t, show_ps5_on_rack=True, tv_mode="sunset_logo")

    # Amigo de jaqueta vermelha entrando empolgado com a caixinha neon do GTA 6!
    hx = 260 + 210 * min(1.0, prog * 1.4) - cam_x * 0.75
    _draw_stylized_rig(
        ctx,
        x=hx,
        foot_y=floor_y + 42,
        scale=0.98,
        facing=1,
        coat_rgb=(0.86, 0.22, 0.26),
        pants_rgb=(0.14, 0.18, 0.28),
        hair_rgb=(0.12, 0.12, 0.15),
        hair_style="short",
        pose="walk" if prog < 0.7 else "fold_clothes",
        emotion="smirk",
        t=t,
    )
    # Caixinha brilhante do jogo na mão dele!
    ctx.set_source_rgb(0.95, 0.32, 0.62)
    _rounded_rect(ctx, hx + 48, floor_y - 255, 56, 72, 8)
    ctx.fill()
    ctx.set_source_rgb(1.0, 0.85, 0.35)
    ctx.arc(hx + 76, floor_y - 215, 16, 0, math.tau)
    ctx.fill()

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.38)


def shot_relatos_lend_warning(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    cam_x = -40.0 + 50.0 * prog
    floor_y = 1365
    # PS5 saiu do rack porque está sendo entregue na porta!
    _draw_unified_gamer_room(ctx, cam_x, floor_y, t, show_ps5_on_rack=False, tv_mode="off")

    # Colega de boné verde na porta recebendo o PS5
    _draw_stylized_rig(
        ctx,
        x=245 - cam_x * 0.75,
        foot_y=floor_y + 45,
        scale=0.98,
        facing=1,
        coat_rgb=(0.24, 0.62, 0.44),
        pants_rgb=(0.16, 0.18, 0.24),
        hair_rgb=(0.16, 0.48, 0.32),
        hair_style="short",
        pose="fold_clothes",
        emotion="smirk",
        t=t,
    )
    # Dono de jaqueta vermelha entregando o PS5 com olhar sério de aviso
    _draw_stylized_rig(
        ctx,
        x=565 - cam_x * 0.78,
        foot_y=floor_y + 45,
        scale=0.98,
        facing=-1,
        coat_rgb=(0.86, 0.22, 0.26),
        pants_rgb=(0.14, 0.18, 0.28),
        hair_rgb=(0.12, 0.12, 0.15),
        hair_style="short",
        pose="fold_clothes",
        emotion="uneasy",
        t=t * 0.5,
    )
    _draw_ps5_unit(ctx, 395 - cam_x * 0.76, floor_y - 180, scale=0.95)
    _draw_vignette_and_grain(ctx, 0.38)


def shot_relatos_night_couch_trophy(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Sala escura do colega de madrugada: brilho néon da TV + 2 troféus dourados saltando no ar!"""
    cam_x = -35.0 + 70.0 * prog
    floor_y = 1380
    ctx.set_source_rgb(0.06, 0.07, 0.13)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    # Brilho néon rosa/azul projetado pela TV no escuro
    tv_glow = cairo.RadialGradient(220, 960, 40, 420, 960, 680)
    tv_glow.add_color_stop_rgba(0.0, 0.25, 0.72, 1.0, 0.38)
    tv_glow.add_color_stop_rgba(0.55, 0.88, 0.24, 0.68, 0.18)
    tv_glow.add_color_stop_rgba(1.0, 0, 0, 0, 0.0)
    ctx.set_source(tv_glow)
    ctx.rectangle(0, 260, W, 1180)
    ctx.fill()

    ctx.set_source_rgb(0.09, 0.10, 0.16)
    ctx.rectangle(0, floor_y, W, H - floor_y)
    ctx.fill()

    # TV lateral à esquerda + PS5 emprestado ligado
    ctx.set_source_rgb(0.14, 0.16, 0.22)
    _rounded_rect(ctx, 75 - cam_x * 0.6, 1150, 240, 230, 10)
    ctx.fill()
    _draw_ps5_unit(ctx, 245 - cam_x * 0.6, 1150, scale=0.92)
    ctx.set_source_rgb(0.22, 0.82, 1.0)
    _rounded_rect(ctx, 95 - cam_x * 0.6, 760, 36, 365, 10)
    ctx.fill()

    # Sofá largo à direita onde o colega joga
    sx = 560 - cam_x * 0.75
    ctx.set_source_rgb(0.38, 0.16, 0.24)
    _rounded_rect(ctx, sx, floor_y - 195, 360, 195, 28)
    _rounded_rect(ctx, sx + 275, floor_y - 310, 85, 310, 26)
    ctx.fill()

    _draw_stylized_rig(
        ctx,
        x=sx + 135,
        foot_y=floor_y + 24,
        scale=0.98,
        facing=-1,
        coat_rgb=(0.24, 0.62, 0.44),
        pants_rgb=(0.14, 0.16, 0.22),
        hair_rgb=(0.16, 0.48, 0.32),
        hair_style="short",
        pose="sit_bench",
        emotion="smirk",
        t=t,
    )

    # 2 Troféus Dourados Brilhantes subindo na tela (pop-up de conquista!)
    for idx_tr, base_y in enumerate((620, 760)):
        pop_p = max(0.0, min(1.0, (prog - idx_tr * 0.25) * 2.4))
        if pop_p > 0.02:
            ty = base_y - 25 * pop_p + math.sin(t * 3 + idx_tr) * 6
            tx = 310 + idx_tr * 60
            ctx.set_source_rgba(0.14, 0.20, 0.32, 0.92 * pop_p)
            _rounded_rect(ctx, tx, ty, 330, 82, 18)
            ctx.fill()
            ctx.set_source_rgba(1.0, 0.80, 0.18, pop_p)
            ctx.arc(tx + 48, ty + 41, 24, 0, math.tau)
            ctx.fill()
            ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(24)
            ctx.set_source_rgba(1, 1, 1, pop_p)
            ctx.move_to(tx + 88, ty + 49)
            ctx.show_text(f"TROFÉU #{idx_tr + 1} !")

    _draw_vignette_and_grain(ctx, 0.50)


def shot_relatos_shock_tv(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    zoom = 1.04 + 0.16 * prog
    cam_x = 30.0 * prog
    floor_y = 1365
    ctx.save()
    ctx.translate(W * 0.5, H * 0.54)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.5, -H * 0.54)

    _draw_unified_gamer_room(ctx, cam_x, floor_y, t, show_ps5_on_rack=True, tv_mode="trophies_unlocked")

    _draw_stylized_rig(
        ctx,
        x=360 - cam_x * 0.78,
        foot_y=floor_y + 46,
        scale=1.02,
        facing=1,
        coat_rgb=(0.86, 0.22, 0.26),
        pants_rgb=(0.14, 0.18, 0.28),
        hair_rgb=(0.12, 0.12, 0.15),
        hair_style="short",
        pose="step_back",
        emotion="terrified",
        t=t,
    )
    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.42)


def shot_relatos_argue_sell(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    cam_x = -20.0 + 45.0 * prog
    floor_y = 1365
    _draw_unified_gamer_room(ctx, cam_x, floor_y, t, show_ps5_on_rack=True, tv_mode="trophies_unlocked", for_sale_sign=True)

    # Narrador (moletom azul) tentando aconselhar com calma
    _draw_stylized_rig(
        ctx,
        x=315 - cam_x * 0.78,
        foot_y=floor_y + 48,
        scale=1.0,
        facing=1,
        coat_rgb=(0.20, 0.48, 0.86),
        pants_rgb=(0.14, 0.16, 0.22),
        hair_rgb=(0.22, 0.15, 0.11),
        hair_style="short",
        pose="fold_clothes",
        emotion="uneasy",
        t=t,
    )
    # Amigo de jaqueta vermelha irritado ao lado da placa "VENDE-SE"
    _draw_stylized_rig(
        ctx,
        x=735 - cam_x * 0.78,
        foot_y=floor_y + 48,
        scale=1.0,
        facing=-1,
        coat_rgb=(0.86, 0.22, 0.26),
        pants_rgb=(0.14, 0.18, 0.28),
        hair_rgb=(0.12, 0.12, 0.15),
        hair_style="short",
        pose="stand_watch",
        emotion="terrified",
        t=t * 0.4,
    )
    _draw_vignette_and_grain(ctx, 0.40)


def shot_relatos_turn_back_trophy(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    zoom = 1.02 + 0.12 * prog
    cam_x = 25.0 * prog
    floor_y = 1365
    ctx.save()
    ctx.translate(W * 0.5, H * 0.56)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.5, -H * 0.56)

    _draw_unified_gamer_room(ctx, cam_x, floor_y, t, show_ps5_on_rack=True, tv_mode="off", for_sale_sign=True)

    # Amigo ofendido virando as costas para a direita!
    _draw_stylized_rig(
        ctx,
        x=770 + 60 * prog - cam_x * 0.75,
        foot_y=floor_y + 42,
        scale=0.96,
        facing=1,
        coat_rgb=(0.86, 0.22, 0.26),
        pants_rgb=(0.14, 0.18, 0.28),
        hair_rgb=(0.12, 0.12, 0.15),
        hair_style="short",
        pose="walk" if prog < 0.55 else "stand_watch",
        emotion="uneasy",
        t=t,
    )
    # Narrador em destaque olhando perplexo
    _draw_stylized_rig(
        ctx,
        x=360 - cam_x * 0.85,
        foot_y=floor_y + 54,
        scale=1.05,
        facing=1,
        coat_rgb=(0.20, 0.48, 0.86),
        pants_rgb=(0.14, 0.16, 0.22),
        hair_rgb=(0.22, 0.15, 0.11),
        hair_style="short",
        pose="step_back",
        emotion="uneasy",
        t=t * 0.5,
    )
    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.42)


# ==============================================================================
# CANAL 3: LENDAS EM BLOCOS BR — ESTRADA RURAL MINEIRA & CAMINHÃO UNIFICADO (CORPO-SECO)
# ==============================================================================

def _draw_brazilian_truck(
    ctx: cairo.Context,
    x: float,
    road_y: float,
    scale: float = 1.0,
    flat_front_tire: bool = False,
    headlights_on: bool = True,
    scratches_on_door: bool = False,
    t: float = 0.0,
) -> None:
    """O MESMO caminhão vermelho/cinza detalhado em todas as cenas da estrada mineira!"""
    ctx.save()
    ctx.translate(x, road_y)
    ctx.scale(scale, scale)

    # Baú de carga cinza-metálico com faixas refletivas
    ctx.set_source_rgb(0.32, 0.36, 0.42)
    _rounded_rect(ctx, -460, -340, 380, 250, 12)
    ctx.fill()
    ctx.set_source_rgb(0.86, 0.22, 0.22)
    ctx.rectangle(-450, -112, 360, 10)
    ctx.fill()

    # Cabine vermelha brasileira clássica
    cab_grad = cairo.LinearGradient(-85, -280, 145, -90)
    cab_grad.add_color_stop_rgb(0.0, 0.62, 0.14, 0.16)
    cab_grad.add_color_stop_rgb(1.0, 0.84, 0.20, 0.22)
    ctx.set_source(cab_grad)
    _rounded_rect(ctx, -85, -275, 225, 185, 22)
    ctx.fill()

    # Janela da cabine
    ctx.set_source_rgb(0.10, 0.15, 0.22)
    _rounded_rect(ctx, 10, -252, 108, 78, 12)
    ctx.fill()

    # Riscos profundos de garras na lataria da porta (Cena 6 ao amanhecer!)
    if scratches_on_door:
        ctx.set_source_rgb(0.12, 0.05, 0.06)
        ctx.set_line_width(6.5)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for s_i in range(3):
            sx0 = 18 + s_i * 22
            ctx.move_to(sx0, -162)
            ctx.line_to(sx0 + 28, -104)
        ctx.stroke()

    # Para-choque cromado + farol dianteiro
    ctx.set_source_rgb(0.72, 0.76, 0.82)
    _rounded_rect(ctx, -465, -95, 615, 24, 8)
    ctx.fill()

    if headlights_on:
        ctx.set_source_rgb(1.0, 0.94, 0.72)
        _rounded_rect(ctx, 130, -135, 14, 28, 5)
        ctx.fill()
        cone = cairo.LinearGradient(144, -120, 560, -40)
        cone.add_color_stop_rgba(0.0, 1.0, 0.92, 0.62, 0.42)
        cone.add_color_stop_rgba(1.0, 1.0, 0.92, 0.62, 0.0)
        ctx.set_source(cone)
        ctx.move_to(144, -132)
        ctx.line_to(620, -240)
        ctx.line_to(620, 25)
        ctx.line_to(144, -108)
        ctx.close_path()
        ctx.fill()

    # Pisca-alerta âmbar quando pneu está furado
    if flat_front_tire and int(t * 2.4) % 2 == 0:
        ctx.set_source_rgba(1.0, 0.58, 0.10, 0.95)
        ctx.arc(134, -98, 9, 0, math.tau)
        ctx.fill()

    # Rodas traseiras e dianteira (dianteira murcha se flat_front_tire=True!)
    for wx, is_front in ((-340, False), (-220, False), (52, True)):
        ctx.save()
        ctx.translate(wx, -45 if not (is_front and flat_front_tire) else -30)
        if is_front and flat_front_tire:
            ctx.scale(1.22, 0.68)
        ctx.set_source_rgb(0.08, 0.09, 0.11)
        ctx.arc(0, 0, 45, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.62, 0.66, 0.72)
        ctx.arc(0, 0, 21, 0, math.tau)
        ctx.fill()
        ctx.restore()

    ctx.restore()


def _draw_twisted_dead_tree(ctx: cairo.Context, x: float, ground_y: float, scale: float = 1.0, glowing_eyes: bool = False) -> None:
    ctx.save()
    ctx.translate(x, ground_y)
    ctx.scale(scale, scale)
    ctx.set_source_rgb(0.07, 0.06, 0.08)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    # Tronco retorcido
    ctx.set_line_width(48)
    ctx.move_to(0, 0)
    ctx.curve_to(-25, -180, 35, -340, -10, -520)
    ctx.stroke()
    # Galhos secos abertos como garras
    branches = [
        ((-8, -320), (-160, -440), (-240, -540), 22),
        ((6, -380), (150, -470), (255, -590), 20),
        ((-12, -470), (-110, -620), (-175, -720), 15),
        ((-5, -490), (85, -640), (145, -750), 15),
    ]
    for p0, p1, p2, w_b in branches:
        ctx.set_line_width(w_b)
        ctx.move_to(*p0)
        ctx.curve_to(p1[0], p1[1], p1[0], p1[1], p2[0], p2[1])
        ctx.stroke()

    if glowing_eyes:
        # Silhueta esguia agachada no galho alto + 2 olhos pálidos amarelados!
        ctx.set_source_rgb(0.05, 0.05, 0.07)
        ctx.arc(48, -515, 34, 0, math.tau)
        _rounded_rect(ctx, 20, -485, 58, 95, 24)
        ctx.fill()
        ctx.set_source_rgba(0.95, 0.92, 0.55, 0.95)
        ctx.arc(38, -518, 5.5, 0, math.tau)
        ctx.arc(58, -518, 5.5, 0, math.tau)
        ctx.fill()

    ctx.restore()


def _draw_minas_night_road_bg(ctx: cairo.Context, cam_x: float, road_y: float, dawn: bool = False) -> None:
    sky = cairo.LinearGradient(0, 0, 0, road_y)
    if dawn:
        sky.add_color_stop_rgb(0.0, 0.14, 0.20, 0.36)
        sky.add_color_stop_rgb(0.6, 0.58, 0.34, 0.28)
        sky.add_color_stop_rgb(1.0, 0.92, 0.62, 0.32)
    else:
        sky.add_color_stop_rgb(0.0, 0.04, 0.09, 0.08)
        sky.add_color_stop_rgb(1.0, 0.09, 0.19, 0.15)
    ctx.set_source(sky)
    ctx.rectangle(0, 0, W, road_y)
    ctx.fill()

    # Lua cheia (ou sol nascente)
    mx, my = 800 - cam_x * 0.12, 340 if not dawn else 980
    mc = (0.98, 0.82, 0.45) if dawn else (0.92, 0.96, 0.88)
    halo = cairo.RadialGradient(mx, my, 20, mx, my, 220)
    halo.add_color_stop_rgba(0.0, mc[0], mc[1], mc[2], 0.30)
    halo.add_color_stop_rgba(1.0, mc[0], mc[1], mc[2], 0.0)
    ctx.set_source(halo)
    ctx.rectangle(0, 0, W, road_y)
    ctx.fill()
    ctx.set_source_rgb(*mc)
    ctx.arc(mx, my, 58, 0, math.tau)
    ctx.fill()

    # Serras mineiras suaves ao fundo + cerca de mourões
    ctx.set_source_rgb(*(0.18, 0.16, 0.18) if dawn else (0.06, 0.12, 0.10))
    ctx.arc(260 - cam_x * 0.22, road_y + 240, 560, math.pi, math.tau)
    ctx.arc(880 - cam_x * 0.22, road_y + 280, 620, math.pi, math.tau)
    ctx.fill()

    # Cerca rural de madeira ao longo da estrada de terra
    ctx.set_source_rgb(*(0.26, 0.18, 0.14) if dawn else (0.10, 0.12, 0.10))
    for fx in range(-120, W + 240, 120):
        px = fx - (cam_x * 0.55) % 120
        ctx.rectangle(px, road_y - 95, 10, 95)
    ctx.rectangle(0, road_y - 72, W, 6)
    ctx.rectangle(0, road_y - 38, W, 6)
    ctx.fill()

    # Estrada de terra vermelha mineira
    ctx.set_source_rgb(*(0.38, 0.20, 0.14) if dawn else (0.15, 0.09, 0.08))
    ctx.rectangle(0, road_y, W, H - road_y)
    ctx.fill()


def shot_lendas_truck_highway(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    cam_x = -80.0 + 180.0 * prog
    road_y = 1365
    _draw_minas_night_road_bg(ctx, cam_x, road_y, dawn=False)
    _draw_twisted_dead_tree(ctx, 840 - cam_x * 0.65, road_y, scale=1.05, glowing_eyes=False)
    _draw_brazilian_truck(ctx, 180 + 360 * prog, road_y + 30, scale=0.88, headlights_on=True, t=t)
    _draw_snow_or_dust(ctx, particles, t, cam_x, mode="dust")
    _draw_vignette_and_grain(ctx, 0.52)


def shot_lendas_colonial_graveyard(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    cam_x = -50.0 + 100.0 * prog
    road_y = 1380
    _draw_minas_night_road_bg(ctx, cam_x, road_y, dawn=False)

    # Capela colonial mineira antiga ao fundo + cruzes de pedra na colina + névoa verde rasa!
    cx = 540 - cam_x * 0.45
    ctx.set_source_rgb(0.72, 0.74, 0.70)
    _rounded_rect(ctx, cx - 150, 820, 300, 560, 8)
    ctx.fill()
    ctx.set_source_rgb(0.28, 0.18, 0.15)
    ctx.move_to(cx - 175, 830)
    ctx.line_to(cx, 680)
    ctx.line_to(cx + 175, 830)
    ctx.close_path()
    ctx.fill()
    ctx.rectangle(cx - 6, 615, 12, 75)
    ctx.rectangle(cx - 26, 635, 52, 12)
    ctx.fill()

    for gx in (190, 340, 750, 900):
        kx = gx - cam_x * 0.65
        ctx.set_source_rgb(0.22, 0.25, 0.24)
        _rounded_rect(ctx, kx - 32, 1250, 64, 130, 28)
        ctx.rectangle(kx - 7, 1175, 14, 90)
        ctx.rectangle(kx - 28, 1198, 56, 14)
        ctx.fill()

    # Névoa sobrenatural subindo do solo
    mist = cairo.LinearGradient(0, 1160, 0, 1450)
    mist.add_color_stop_rgba(0.0, 0.35, 0.78, 0.52, 0.0)
    mist.add_color_stop_rgba(0.65, 0.35, 0.78, 0.52, 0.28)
    mist.add_color_stop_rgba(1.0, 0.10, 0.22, 0.16, 0.45)
    ctx.set_source(mist)
    ctx.rectangle(0, 1150, W, 340)
    ctx.fill()
    _draw_vignette_and_grain(ctx, 0.58)


def shot_lendas_flat_tire(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    cam_x = 30.0 * prog
    road_y = 1365
    _draw_minas_night_road_bg(ctx, cam_x, road_y, dawn=False)
    _draw_twisted_dead_tree(ctx, 860 - cam_x * 0.65, road_y, scale=1.15, glowing_eyes=False)
    _draw_brazilian_truck(ctx, 410 - cam_x * 0.75, road_y + 35, scale=0.96, flat_front_tire=True, headlights_on=True, t=t)

    # Caminhoneiro com lanterna examinando o pneu dianteiro furado
    _draw_stylized_rig(
        ctx,
        x=645 - cam_x * 0.80,
        foot_y=road_y + 48,
        scale=0.92,
        facing=-1,
        coat_rgb=(0.72, 0.42, 0.18),
        pants_rgb=(0.14, 0.18, 0.24),
        hair_rgb=(0.18, 0.14, 0.10),
        hair_style="short",
        pose="fold_clothes",
        emotion="uneasy",
        t=t,
    )
    _draw_vignette_and_grain(ctx, 0.54)


def shot_lendas_dead_tree_eyes(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    zoom = 1.02 + 0.22 * prog
    ctx.save()
    ctx.translate(W * 0.54, H * 0.42)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.54, -H * 0.42)

    road_y = 1520
    _draw_minas_night_road_bg(ctx, 0.0, road_y, dawn=False)
    _draw_twisted_dead_tree(ctx, 560, road_y, scale=1.65, glowing_eyes=(prog > 0.22))
    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.62)


def shot_lendas_truck_escape(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    road_y = 1365
    _draw_minas_night_road_bg(ctx, 180.0 * prog, road_y, dawn=False)
    _draw_twisted_dead_tree(ctx, 310 - 260 * prog, road_y, scale=1.15, glowing_eyes=True)

    # Silhueta sombria saltando atrás do caminhão enquanto ele arranca!
    if prog > 0.25:
        _draw_stylized_rig(
            ctx,
            x=260 - 110 * prog,
            foot_y=road_y + 25,
            scale=0.96,
            facing=1,
            hair_style="silhouette",
            pose="rush_out",
            emotion="shadow_eyes",
            t=t,
        )

    truck_x = 460 + 420 * (max(0.0, prog - 0.18) ** 1.6)
    _draw_brazilian_truck(ctx, truck_x, road_y + 35, scale=0.96, flat_front_tire=True, headlights_on=True, t=t)
    _draw_vignette_and_grain(ctx, 0.56)


def shot_lendas_dawn_scratches(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    zoom = 1.05 + 0.16 * prog
    road_y = 1380
    ctx.save()
    ctx.translate(W * 0.52, H * 0.58)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.52, -H * 0.58)

    _draw_minas_night_road_bg(ctx, 0.0, road_y, dawn=True)
    _draw_brazilian_truck(ctx, 480, road_y + 30, scale=1.22, flat_front_tire=True, headlights_on=False, scratches_on_door=True, t=t)

    _draw_stylized_rig(
        ctx,
        x=755,
        foot_y=road_y + 52,
        scale=1.0,
        facing=-1,
        coat_rgb=(0.72, 0.42, 0.18),
        pants_rgb=(0.14, 0.18, 0.24),
        hair_rgb=(0.18, 0.14, 0.10),
        hair_style="short",
        pose="step_back",
        emotion="terrified",
        t=t * 0.4,
    )
    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.42)


# ==============================================================================
# CANAL 4: SOBREVIVENTE EM BLOCOS — PRÉDIO DE 12 ANDARES UNIFICADO (ZONA MORTA PT.1)
# ==============================================================================

def shot_apoc_balcony_drone(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """Grua 2.5D da varanda barricada do 12º andar até a avenida enfumaçada cheia de infectados lá embaixo!"""
    smooth_p = prog * prog * (3.0 - 2.0 * prog)
    cam_y = 920.0 * smooth_p

    sky = cairo.LinearGradient(0, -cam_y, 0, 2900 - cam_y)
    sky.add_color_stop_rgb(0.0, 0.12, 0.08, 0.07)
    sky.add_color_stop_rgb(1.0, 0.38, 0.18, 0.10)
    ctx.set_source(sky)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    wy = -cam_y
    # Skyline em ruínas com colunas de fumaça ao fundo
    for bx, bw, bh in ((-30, 260, 2100), (830, 290, 1950)):
        ctx.set_source_rgb(0.09, 0.07, 0.07)
        _rounded_rect(ctx, bx, 550 + wy * 0.45, bw, bh, 8)
        ctx.fill()

    # Fachada de concreto do prédio de 12 andares
    ctx.set_source_rgb(0.18, 0.17, 0.16)
    _rounded_rect(ctx, 160, 120 + wy, 760, 2150, 10)
    ctx.fill()

    # Varanda do 12º andar no topo c/ sobrevivente olhando lá pra baixo!
    bal_y = 580 + wy
    ctx.set_source_rgb(0.11, 0.10, 0.10)
    _rounded_rect(ctx, 350, bal_y - 260, 380, 260, 8)
    ctx.fill()
    _draw_stylized_rig(
        ctx,
        x=540,
        foot_y=bal_y + 15,
        scale=0.86,
        facing=1,
        coat_rgb=(0.32, 0.42, 0.28),
        pants_rgb=(0.15, 0.15, 0.14),
        hair_rgb=(0.16, 0.12, 0.10),
        hair_style="short",
        pose="stand_watch",
        emotion="uneasy",
        t=t,
    )
    # Parapeito barricado da varanda + placa "12º"
    ctx.set_source_rgb(0.26, 0.24, 0.22)
    _rounded_rect(ctx, 320, bal_y - 95, 440, 105, 6)
    ctx.fill()

    # Janelas quebradas/escuras nos andares inferiores
    for fl_y in (920 + wy, 1340 + wy, 1760 + wy):
        for fl_x in (230, 470, 710):
            ctx.set_source_rgb(0.07, 0.07, 0.08)
            _rounded_rect(ctx, fl_x, fl_y, 140, 210, 6)
            ctx.fill()

    # Avenida no térreo tomada por silhuetas de infectados!
    st_y = 2270 + wy
    ctx.set_source_rgb(0.10, 0.09, 0.09)
    ctx.rectangle(0, st_y, W, 800)
    ctx.fill()
    for z_idx, zx in enumerate((190, 340, 490, 650, 810, 910)):
        _draw_stylized_rig(
            ctx,
            x=zx + math.sin(t + z_idx) * 14,
            foot_y=st_y + 48 + (z_idx % 2) * 28,
            scale=0.78,
            facing=1 if z_idx % 2 == 0 else -1,
            hair_style="silhouette",
            pose="walk",
            emotion="shadow_eyes",
            t=t * 0.4 + z_idx,
        )

    _draw_snow_or_dust(ctx, particles, t, cam_y * 0.2, mode="dust")
    _draw_vignette_and_grain(ctx, 0.56)


def _draw_apoc_apartment_12f(ctx: cairo.Context, cam_x: float, floor_y: float) -> None:
    """Mesmo apartamento escuro no 12º andar (Shots 2 e 3 da Parte 1)."""
    ctx.set_source_rgb(0.12, 0.11, 0.11)
    ctx.rectangle(0, 0, W, floor_y)
    ctx.fill()

    # Janela panorâmica ao fundo mostrando o céu laranja enfumaçado do colapso
    wx = 410 - cam_x * 0.45
    wg = cairo.LinearGradient(wx, 440, wx, 960)
    wg.add_color_stop_rgb(0.0, 0.28, 0.12, 0.08)
    wg.add_color_stop_rgb(1.0, 0.65, 0.30, 0.12)
    ctx.set_source(wg)
    _rounded_rect(ctx, wx, 450, 560, 490, 10)
    ctx.fill()
    ctx.set_source_rgb(0.09, 0.08, 0.08)
    _rounded_rect(ctx, wx + 80, 620, 130, 320, 6)
    _rounded_rect(ctx, wx + 290, 560, 160, 380, 6)
    ctx.fill()

    # Porta de entrada do apartamento à esquerda vedada com faixas de fita isolante!
    dx = 70 - cam_x * 0.55
    ctx.set_source_rgb(0.22, 0.19, 0.17)
    _rounded_rect(ctx, dx, 540, 250, floor_y - 540, 8)
    ctx.fill()
    ctx.set_source_rgb(0.06, 0.06, 0.07)
    for ty_tape in (620, 780, 980, 1180):
        ctx.rectangle(dx - 8, ty_tape, 34, 18)
        ctx.rectangle(dx + 224, ty_tape, 34, 18)
    ctx.fill()

    ctx.set_source_rgb(0.08, 0.08, 0.09)
    ctx.rectangle(0, floor_y, W, H - floor_y)
    ctx.fill()


def shot_apoc_apt_door_tape(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    cam_x = -25.0 + 50.0 * prog
    floor_y = 1365
    _draw_apoc_apartment_12f(ctx, cam_x, floor_y)

    # Mesa com a última garrafa d'água pela metade
    mx = 580 - cam_x * 0.75
    ctx.set_source_rgb(0.24, 0.18, 0.14)
    _rounded_rect(ctx, mx, 1170, 320, 22, 8)
    ctx.rectangle(mx + 25, 1192, 16, 175)
    ctx.rectangle(mx + 279, 1192, 16, 175)
    ctx.fill()
    # Garrafa translúcida pela metade
    ctx.set_source_rgba(0.65, 0.85, 0.96, 0.45)
    _rounded_rect(ctx, mx + 85, 1085, 42, 85, 10)
    ctx.fill()
    ctx.set_source_rgba(0.20, 0.68, 0.95, 0.85)
    _rounded_rect(ctx, mx + 88, 1130, 36, 38, 6)
    ctx.fill()

    # Sobrevivente colando fita na porta
    _draw_stylized_rig(
        ctx,
        x=315 - cam_x * 0.72,
        foot_y=floor_y + 42,
        scale=0.98,
        facing=-1,
        coat_rgb=(0.32, 0.42, 0.28),
        pants_rgb=(0.15, 0.15, 0.14),
        hair_rgb=(0.16, 0.12, 0.10),
        hair_style="short",
        pose="fold_clothes",
        emotion="uneasy",
        t=t,
    )
    _draw_vignette_and_grain(ctx, 0.54)


def shot_apoc_radio_signal(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    zoom = 1.06 + 0.16 * prog
    cam_x = 120.0 + 30.0 * prog
    floor_y = 1365
    ctx.save()
    ctx.translate(W * 0.56, H * 0.58)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.56, -H * 0.58)

    _draw_apoc_apartment_12f(ctx, cam_x, floor_y)

    mx = 520 - cam_x * 0.75
    ctx.set_source_rgb(0.24, 0.18, 0.14)
    _rounded_rect(ctx, mx, 1170, 360, 22, 8)
    ctx.rectangle(mx + 25, 1192, 16, 175)
    ctx.rectangle(mx + 319, 1192, 16, 175)
    ctx.fill()

    # Rádio de pilha antigo com antena e ondas vermelhas pulsando!
    rx, ry = mx + 185, 1095
    ctx.set_source_rgb(0.22, 0.24, 0.22)
    _rounded_rect(ctx, rx, ry, 115, 75, 12)
    ctx.fill()
    ctx.set_source_rgb(0.70, 0.74, 0.78)
    ctx.set_line_width(4)
    ctx.move_to(rx + 20, ry)
    ctx.line_to(rx + 75, ry - 75)
    ctx.stroke()
    pulse_r = 18 + ((t * 45) % 65)
    ctx.set_source_rgba(1.0, 0.38, 0.12, max(0.0, 0.75 - pulse_r / 85.0))
    ctx.arc(rx + 88, ry + 26, pulse_r, 0, math.tau)
    ctx.stroke()
    ctx.set_source_rgb(1.0, 0.32, 0.12)
    ctx.arc(rx + 88, ry + 26, 7, 0, math.tau)
    ctx.fill()

    _draw_stylized_rig(
        ctx,
        x=mx + 55,
        foot_y=floor_y + 42,
        scale=0.98,
        facing=1,
        coat_rgb=(0.32, 0.42, 0.28),
        pants_rgb=(0.15, 0.15, 0.14),
        hair_rgb=(0.16, 0.12, 0.10),
        hair_style="short",
        pose="stand_watch",
        emotion="uneasy",
        t=t,
    )
    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.56)


def _draw_concrete_stairwell(ctx: cairo.Context, floor_label: str, broken_door: bool = False) -> None:
    ctx.set_source_rgb(0.09, 0.10, 0.12)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    # Degraus de concreto e corrimão metálico amarelo/cinza
    ctx.set_source_rgb(0.16, 0.17, 0.20)
    for st_i in range(8):
        ctx.rectangle(80 + st_i * 55, 1020 + st_i * 45, 520, 45)
    ctx.fill()

    # Placa do andar pintada no concreto!
    ctx.set_source_rgb(0.85, 0.48, 0.14)
    _rounded_rect(ctx, 130, 520, 210, 74, 10)
    ctx.fill()
    ctx.set_source_rgb(0.08, 0.08, 0.10)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(34)
    ctx.move_to(152, 569)
    ctx.show_text(floor_label)

    # Corredor escuro à direita
    ctx.set_source_rgb(0.04, 0.04, 0.06)
    _rounded_rect(ctx, 560, 540, 430, 840, 8)
    ctx.fill()

    if broken_door:
        # Porta corta-fogo cinza arrancada/inclinada!
        ctx.save()
        ctx.translate(585, 960)
        ctx.rotate(0.18)
        ctx.set_source_rgb(0.28, 0.30, 0.34)
        _rounded_rect(ctx, -40, -380, 145, 760, 8)
        ctx.fill()
        ctx.restore()


def shot_apoc_stairs_12f(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    _draw_concrete_stairwell(ctx, "12º ANDAR", broken_door=False)
    hx = 280 + 180 * prog
    hy = 1180 + 140 * prog

    # Feixe de lanterna volumétrico na escada escura!
    cone = cairo.LinearGradient(hx + 40, hy - 180, hx + 420, hy - 40)
    cone.add_color_stop_rgba(0.0, 1.0, 0.95, 0.78, 0.42)
    cone.add_color_stop_rgba(1.0, 1.0, 0.95, 0.78, 0.0)
    ctx.set_source(cone)
    ctx.move_to(hx + 35, hy - 190)
    ctx.line_to(hx + 480, hy - 310)
    ctx.line_to(hx + 480, hy + 40)
    ctx.close_path()
    ctx.fill()

    _draw_stylized_rig(
        ctx,
        x=hx,
        foot_y=hy,
        scale=0.94,
        facing=1,
        coat_rgb=(0.32, 0.42, 0.28),
        pants_rgb=(0.15, 0.15, 0.14),
        hair_rgb=(0.16, 0.12, 0.10),
        hair_style="short",
        pose="walk",
        emotion="uneasy",
        t=t,
    )
    _draw_vignette_and_grain(ctx, 0.62)


def shot_apoc_hallway_7f(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    zoom = 1.0 + 0.18 * prog
    ctx.save()
    ctx.translate(W * 0.58, H * 0.56)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.58, -H * 0.56)

    _draw_concrete_stairwell(ctx, "7º ANDAR", broken_door=True)

    # Dezenas de pares de olhos brilhando no corredor escuro do 7º andar!
    for eye_pair in ((690, 880), (790, 910), (885, 870), (740, 965), (850, 955)):
        ex, ey = eye_pair
        ctx.set_source_rgba(0.95, 0.88, 0.48, 0.88)
        ctx.arc(ex, ey, 4.8, 0, math.tau)
        ctx.arc(ex + 18, ey, 4.8, 0, math.tau)
        ctx.fill()

    _draw_stylized_rig(
        ctx,
        x=360,
        foot_y=1370,
        scale=0.98,
        facing=1,
        coat_rgb=(0.32, 0.42, 0.28),
        pants_rgb=(0.15, 0.15, 0.14),
        hair_rgb=(0.16, 0.12, 0.10),
        hair_style="short",
        pose="stand_watch",
        emotion="terrified",
        t=t,
    )
    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.64)


def shot_apoc_stairs_ambush(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    _draw_concrete_stairwell(ctx, "7º ANDAR", broken_door=True)

    # Infectados saindo do corredor escuro rumo à escada!
    for z_i, base_zx in enumerate((860, 740, 640)):
        _draw_stylized_rig(
            ctx,
            x=base_zx - 190 * prog,
            foot_y=1380 + z_i * 14,
            scale=0.94,
            facing=-1,
            hair_style="silhouette",
            pose="rush_out",
            emotion="shadow_eyes",
            t=t + z_i * 0.6,
        )

    # Sobrevivente recuando degraus acima!
    _draw_stylized_rig(
        ctx,
        x=340 - 95 * prog,
        foot_y=1350 - 70 * prog,
        scale=0.98,
        facing=1,
        coat_rgb=(0.32, 0.42, 0.28),
        pants_rgb=(0.15, 0.15, 0.14),
        hair_rgb=(0.16, 0.12, 0.10),
        hair_style="short",
        pose="step_back",
        emotion="terrified",
        t=t,
    )
    _draw_vignette_and_grain(ctx, 0.64)


# ==============================================================================
# CANAL 1 (VARIANTE 1): RELATOS — CAFETERIA NOTURNA 24H
# ==============================================================================

def _draw_cafe_interior(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    t: float,
    rain_outside: bool = True,
    spilled_cup: bool = False,
) -> None:
    """Cafeteria noturna 2.5D com janela panorâmica, chuva, balcão de madeira e luminárias quentes."""
    # Parede de tijolos escuros / tom café
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.12, 0.09, 0.08)
    wall.add_color_stop_rgb(1.0, 0.20, 0.14, 0.11)
    ctx.set_source(wall)
    ctx.rectangle(0, 0, W, floor_y)
    ctx.fill()

    # Janela panorâmica mostrando rua noturna e chuva
    win_x = 80 - cam_x * 0.45
    win_y, win_w, win_h = 340, 560, 560
    sky = cairo.LinearGradient(0, win_y, 0, win_y + win_h)
    sky.add_color_stop_rgb(0.0, 0.04, 0.06, 0.12)
    sky.add_color_stop_rgb(1.0, 0.09, 0.13, 0.22)
    ctx.set_source(sky)
    _rounded_rect(ctx, win_x, win_y, win_w, win_h, 10)
    ctx.fill()

    # Prédios distantes na janela
    ctx.set_source_rgb(0.05, 0.07, 0.11)
    for bx, bw, bh in ((40, 90, 260), (150, 110, 320), (280, 95, 220), (400, 120, 290)):
        ctx.rectangle(win_x + bx, win_y + win_h - bh, bw, bh)
    ctx.fill()
    # Luzes de janela nos prédios
    ctx.set_source_rgba(0.95, 0.78, 0.35, 0.65)
    for lx, ly in ((70, 360), (185, 310), (210, 380), (430, 340), (465, 410)):
        ctx.rectangle(win_x + lx, win_y + ly, 16, 22)
    ctx.fill()

    if rain_outside:
        ctx.set_source_rgba(0.62, 0.78, 0.96, 0.32)
        ctx.set_line_width(2.0)
        for i in range(28):
            rx = win_x + ((i * 47 + t * 90) % win_w)
            ry = win_y + ((i * 73 + t * 420) % (win_h - 30))
            ctx.move_to(rx, ry)
            ctx.line_to(rx - 6, ry + 24)
        ctx.stroke()

    # Moldura da janela
    ctx.set_source_rgb(0.08, 0.06, 0.05)
    ctx.set_line_width(14)
    _rounded_rect(ctx, win_x, win_y, win_w, win_h, 10)
    ctx.stroke()
    ctx.move_to(win_x + win_w * 0.5, win_y)
    ctx.line_to(win_x + win_w * 0.5, win_y + win_h)
    ctx.stroke()

    # Letreiro neon "CAFÉ" na parede direita
    neon_x = 760 - cam_x * 0.55
    glow = cairo.RadialGradient(neon_x + 90, 460, 15, neon_x + 90, 460, 170)
    glow.add_color_stop_rgba(0.0, 1.0, 0.42, 0.22, 0.42)
    glow.add_color_stop_rgba(1.0, 1.0, 0.42, 0.22, 0.0)
    ctx.set_source(glow)
    ctx.arc(neon_x + 90, 460, 170, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.14, 0.08, 0.07)
    _rounded_rect(ctx, neon_x, 420, 180, 72, 12)
    ctx.fill()
    ctx.set_source_rgb(1.0, 0.56, 0.28)
    ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(34)
    ctx.move_to(neon_x + 36, 468)
    ctx.show_text("CAFÉ")

    # Luminárias pendentes com luz quente
    for lx in (320 - cam_x * 0.58, 720 - cam_x * 0.58):
        ctx.set_source_rgb(0.07, 0.06, 0.06)
        ctx.rectangle(lx - 3, 0, 6, 260)
        ctx.fill()
        cone = cairo.RadialGradient(lx, 310, 20, lx, 520, 320)
        cone.add_color_stop_rgba(0.0, 1.0, 0.80, 0.45, 0.24)
        cone.add_color_stop_rgba(1.0, 1.0, 0.80, 0.45, 0.0)
        ctx.set_source(cone)
        ctx.arc(lx, 430, 320, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.18, 0.13, 0.10)
        ctx.arc(lx, 275, 42, math.pi, math.tau)
        ctx.fill()

    # Piso de madeira quente
    ctx.set_source_rgb(0.16, 0.11, 0.08)
    ctx.rectangle(0, floor_y, W, H - floor_y)
    ctx.fill()
    ctx.set_source_rgba(0.09, 0.06, 0.04, 0.6)
    ctx.set_line_width(2)
    for py in range(int(floor_y) + 40, H, 52):
        ctx.move_to(0, py)
        ctx.line_to(W, py)
    ctx.stroke()

    # Balcão da cafeteria à direita
    bar_x = 670 - cam_x * 0.65
    ctx.set_source_rgb(0.28, 0.18, 0.12)
    _rounded_rect(ctx, bar_x, floor_y - 190, 420, 190, 10)
    ctx.fill()
    ctx.set_source_rgb(0.38, 0.25, 0.17)
    _rounded_rect(ctx, bar_x - 14, floor_y - 206, 448, 26, 8)
    ctx.fill()
    # Máquina de espresso
    ctx.set_source_rgb(0.72, 0.75, 0.80)
    _rounded_rect(ctx, bar_x + 190, floor_y - 310, 110, 104, 10)
    ctx.fill()
    ctx.set_source_rgb(0.18, 0.20, 0.24)
    _rounded_rect(ctx, bar_x + 206, floor_y - 294, 78, 42, 6)
    ctx.fill()

    # Mesa redonda no centro-esquerda
    tbl_x = 340 - cam_x * 0.68
    ctx.set_source_rgb(0.14, 0.10, 0.08)
    ctx.rectangle(tbl_x - 10, floor_y - 140, 20, 140)
    ctx.fill()
    ctx.set_source_rgb(0.36, 0.24, 0.16)
    _rounded_rect(ctx, tbl_x - 95, floor_y - 156, 190, 22, 10)
    ctx.fill()

    # Xícara (ou derramada)
    if spilled_cup:
        ctx.set_source_rgba(0.24, 0.13, 0.07, 0.85)
        ctx.save()
        ctx.translate(tbl_x + 25, floor_y - 156)
        ctx.scale(1.6, 0.35)
        ctx.arc(0, 0, 28, 0, math.tau)
        ctx.fill()
        ctx.restore()
    else:
        ctx.set_source_rgb(0.94, 0.92, 0.88)
        _rounded_rect(ctx, tbl_x - 16, floor_y - 188, 32, 32, 6)
        ctx.fill()
        # Vapor suave
        ctx.set_source_rgba(0.95, 0.95, 0.98, 0.35)
        ctx.set_line_width(3)
        for s_i in (-8, 6):
            sx = tbl_x + s_i + math.sin(t * 2.5 + s_i) * 4
            ctx.move_to(sx, floor_y - 196)
            ctx.line_to(sx + 3, floor_y - 224)
        ctx.stroke()


def shot_relatos_cafe_arrive(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    cam_x = -50 + prog * 70
    _draw_cafe_interior(ctx, cam_x, 1430.0, t)
    _draw_stylized_rig(
        ctx, 210 + prog * 180, 1430.0, scale=1.08, facing=1,
        coat_rgb=(0.24, 0.38, 0.56), hair_style="short", pose="walk", emotion="calm", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.44)


def shot_relatos_cafe_order(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    cam_x = 15 + prog * 30
    _draw_cafe_interior(ctx, cam_x, 1430.0, t)
    _draw_stylized_rig(
        ctx, 430, 1430.0, scale=1.10, facing=1,
        coat_rgb=(0.24, 0.38, 0.56), hair_style="short", pose="talk_hand", emotion="calm", t=t,
    )
    _draw_stylized_rig(
        ctx, 790, 1430.0, scale=1.08, facing=-1,
        coat_rgb=(0.56, 0.28, 0.24), hair_style="long", pose="listen", emotion="calm", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.44)


def shot_relatos_cafe_whisper(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    cam_x = 30 + prog * 20
    _draw_cafe_interior(ctx, cam_x, 1430.0, t)
    _draw_stylized_rig(
        ctx, 360, 1430.0, scale=1.14, facing=1,
        coat_rgb=(0.24, 0.38, 0.56), hair_style="short", pose="sit_bench", emotion="tense", t=t,
    )
    _draw_stylized_rig(
        ctx, 520, 1430.0, scale=1.12, facing=-1,
        coat_rgb=(0.45, 0.22, 0.32), hair_style="short", pose="talk_hand", emotion="tense", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.52)


def shot_relatos_cafe_spill(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    shake_x = math.sin(t * 28.0) * 5.0 * (1.0 - prog)
    _draw_cafe_interior(ctx, 40 + shake_x, 1430.0, t, spilled_cup=True)
    _draw_stylized_rig(
        ctx, 350, 1430.0, scale=1.16, facing=1,
        coat_rgb=(0.24, 0.38, 0.56), hair_style="short", pose="step_back", emotion="terrified", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.58)


def shot_relatos_cafe_argue(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    _draw_cafe_interior(ctx, 30, 1430.0, t, spilled_cup=True)
    _draw_stylized_rig(
        ctx, 380, 1430.0, scale=1.12, facing=1,
        coat_rgb=(0.24, 0.38, 0.56), hair_style="short", pose="point_argue", emotion="tense", t=t,
    )
    _draw_stylized_rig(
        ctx, 690, 1430.0, scale=1.12, facing=-1,
        coat_rgb=(0.45, 0.22, 0.32), hair_style="short", pose="step_back", emotion="tense", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.50)


def shot_relatos_cafe_rain_exit(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    cam_x = -20 - prog * 50
    _draw_cafe_interior(ctx, cam_x, 1430.0, t, rain_outside=True)
    _draw_stylized_rig(
        ctx, 460 - prog * 260, 1430.0, scale=1.08, facing=-1,
        coat_rgb=(0.24, 0.38, 0.56), hair_style="short", pose="rush_out", emotion="tense", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.54)


# ==============================================================================
# CANAL 1 (VARIANTE 2): RELATOS — ESCRITÓRIO / HOME OFFICE NOTURNO
# ==============================================================================

def _draw_office_interior(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    t: float,
    screen_alert: bool = False,
) -> None:
    """Escritório noturno 2.5D com janela para skyline da cidade, mesa com monitor duplo e estante."""
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.08, 0.11, 0.16)
    wall.add_color_stop_rgb(1.0, 0.14, 0.18, 0.25)
    ctx.set_source(wall)
    ctx.rectangle(0, 0, W, floor_y)
    ctx.fill()

    # Janela ampla com skyline noturno
    wx = 120 - cam_x * 0.45
    wy, ww, wh = 260, 620, 480
    sky = cairo.LinearGradient(0, wy, 0, wy + wh)
    sky.add_color_stop_rgb(0.0, 0.03, 0.05, 0.11)
    sky.add_color_stop_rgb(1.0, 0.08, 0.12, 0.24)
    ctx.set_source(sky)
    _rounded_rect(ctx, wx, wy, ww, wh, 10)
    ctx.fill()

    ctx.set_source_rgb(0.05, 0.07, 0.12)
    for bx, bw, bh in ((30, 85, 230), (130, 110, 310), (260, 95, 250), (375, 120, 340), (510, 85, 210)):
        ctx.rectangle(wx + bx, wy + wh - bh, bw, bh)
    ctx.fill()
    ctx.set_source_rgba(0.45, 0.78, 0.98, 0.55)
    for lx, ly in ((55, 310), (165, 240), (195, 290), (410, 210), (445, 280), (535, 340)):
        ctx.rectangle(wx + lx, wy + ly, 14, 18)
    ctx.fill()

    ctx.set_source_rgb(0.10, 0.12, 0.17)
    ctx.set_line_width(12)
    _rounded_rect(ctx, wx, wy, ww, wh, 10)
    ctx.stroke()

    # Estante de livros/pastas à direita
    sx = 820 - cam_x * 0.55
    ctx.set_source_rgb(0.18, 0.14, 0.11)
    _rounded_rect(ctx, sx, 460, 220, floor_y - 460, 8)
    ctx.fill()
    for sy in (580, 720, 860, 1000):
        ctx.set_source_rgb(0.12, 0.09, 0.07)
        ctx.rectangle(sx + 10, sy, 200, 12)
        ctx.fill()
        for i in range(6):
            ctx.set_source_rgb(0.25 + (i % 3) * 0.18, 0.35, 0.52)
            _rounded_rect(ctx, sx + 18 + i * 28, sy - 64, 20, 64, 3)
            ctx.fill()

    # Piso
    ctx.set_source_rgb(0.11, 0.13, 0.17)
    ctx.rectangle(0, floor_y, W, H - floor_y)
    ctx.fill()

    # Mesa de escritório + monitor
    dx = 260 - cam_x * 0.65
    ctx.set_source_rgb(0.24, 0.19, 0.15)
    _rounded_rect(ctx, dx, floor_y - 165, 480, 24, 6)
    ctx.fill()
    ctx.set_source_rgb(0.14, 0.15, 0.19)
    ctx.rectangle(dx + 25, floor_y - 141, 18, 141)
    ctx.rectangle(dx + 437, floor_y - 141, 18, 141)
    ctx.fill()

    # Monitor
    mx, my, mw, mh = dx + 130, floor_y - 340, 220, 135
    ctx.set_source_rgb(0.06, 0.07, 0.10)
    _rounded_rect(ctx, mx - 8, my - 8, mw + 16, mh + 16, 8)
    ctx.fill()
    ctx.rectangle(dx + 228, floor_y - 205, 24, 40)
    ctx.fill()
    if screen_alert:
        pulse = 0.65 + 0.35 * math.sin(t * 7.0)
        ctx.set_source_rgb(0.85 * pulse, 0.18, 0.22)
    else:
        ctx.set_source_rgb(0.14, 0.36, 0.62)
    _rounded_rect(ctx, mx, my, mw, mh, 4)
    ctx.fill()


def shot_relatos_office_work(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    _draw_office_interior(ctx, -20 + prog * 40, 1430.0, t, screen_alert=False)
    _draw_stylized_rig(
        ctx, 480, 1430.0, scale=1.10, facing=1,
        coat_rgb=(0.20, 0.32, 0.48), hair_style="short", pose="sit_bench", emotion="calm", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.44)


def shot_relatos_office_visitor(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    _draw_office_interior(ctx, 10 + prog * 25, 1430.0, t, screen_alert=False)
    _draw_stylized_rig(
        ctx, 220 + prog * 130, 1430.0, scale=1.08, facing=1,
        coat_rgb=(0.48, 0.24, 0.28), hair_style="long", pose="walk", emotion="tense", t=t,
    )
    _draw_stylized_rig(
        ctx, 640, 1430.0, scale=1.10, facing=-1,
        coat_rgb=(0.20, 0.32, 0.48), hair_style="short", pose="listen", emotion="calm", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.46)


def shot_relatos_office_screen(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    _draw_office_interior(ctx, 20 + prog * 20, 1430.0, t, screen_alert=True)
    _draw_stylized_rig(
        ctx, 460, 1430.0, scale=1.15, facing=1,
        coat_rgb=(0.20, 0.32, 0.48), hair_style="short", pose="hold_phone", emotion="tense", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.52)


def shot_relatos_office_reveal(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    shake = math.sin(t * 24.0) * 4.0 * (1.0 - prog)
    _draw_office_interior(ctx, 25 + shake, 1430.0, t, screen_alert=True)
    _draw_stylized_rig(
        ctx, 470, 1430.0, scale=1.16, facing=1,
        coat_rgb=(0.20, 0.32, 0.48), hair_style="short", pose="step_back", emotion="terrified", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.58)


def shot_relatos_office_confront(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    _draw_office_interior(ctx, 15, 1430.0, t, screen_alert=True)
    _draw_stylized_rig(
        ctx, 390, 1430.0, scale=1.12, facing=1,
        coat_rgb=(0.20, 0.32, 0.48), hair_style="short", pose="point_argue", emotion="tense", t=t,
    )
    _draw_stylized_rig(
        ctx, 700, 1430.0, scale=1.12, facing=-1,
        coat_rgb=(0.48, 0.24, 0.28), hair_style="long", pose="step_back", emotion="tense", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.50)


def shot_relatos_office_leave(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    _draw_office_interior(ctx, -prog * 60, 1430.0, t, screen_alert=False)
    _draw_stylized_rig(
        ctx, 560 - prog * 280, 1430.0, scale=1.08, facing=-1,
        coat_rgb=(0.20, 0.32, 0.48), hair_style="short", pose="rush_out", emotion="tense", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.54)


# ==============================================================================
# CANAL 1 (VARIANTE 3): RELATOS — ESTACIONAMENTO SUBTERRÂNEO
# ==============================================================================

def _draw_garage_interior(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    t: float,
    headlights_on: bool = False,
) -> None:
    """Garagem subterrânea 2.5D com pilares listrados, tubulação, luzes piscando e carro."""
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.08, 0.09, 0.11)
    wall.add_color_stop_rgb(1.0, 0.15, 0.17, 0.20)
    ctx.set_source(wall)
    ctx.rectangle(0, 0, W, floor_y)
    ctx.fill()

    # Tubulação no teto
    ctx.set_source_rgb(0.22, 0.24, 0.28)
    ctx.rectangle(0, 160, W, 24)
    ctx.rectangle(0, 210, W, 14)
    ctx.fill()

    # Lâmpadas fluorescentes no teto (uma piscando)
    for idx, lx in enumerate((260 - cam_x * 0.45, 760 - cam_x * 0.45)):
        flicker = 0.25 if (idx == 1 and math.sin(t * 17.0) > 0.65) else 1.0
        glow = cairo.RadialGradient(lx, 280, 15, lx, 340, 260)
        glow.add_color_stop_rgba(0.0, 0.85, 0.94, 1.0, 0.28 * flicker)
        glow.add_color_stop_rgba(1.0, 0.85, 0.94, 1.0, 0.0)
        ctx.set_source(glow)
        ctx.arc(lx, 310, 260, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgba(0.92, 0.97, 1.0, flicker)
        _rounded_rect(ctx, lx - 90, 245, 180, 16, 6)
        ctx.fill()

    # Pilares de concreto com faixa amarela/preta
    for px in (140 - cam_x * 0.60, 840 - cam_x * 0.60):
        ctx.set_source_rgb(0.24, 0.26, 0.29)
        ctx.rectangle(px, 240, 115, floor_y - 240)
        ctx.fill()
        ctx.set_source_rgb(0.92, 0.74, 0.12)
        ctx.rectangle(px, floor_y - 260, 115, 70)
        ctx.fill()
        ctx.set_source_rgb(0.10, 0.10, 0.12)
        for s_x in range(int(px), int(px + 100), 28):
            ctx.rectangle(s_x, floor_y - 260, 12, 70)
        ctx.fill()

    # Asfalto
    ctx.set_source_rgb(0.09, 0.10, 0.12)
    ctx.rectangle(0, floor_y, W, H - floor_y)
    ctx.fill()

    # Carro estacionado à direita
    cx = 640 - cam_x * 0.65
    ctx.set_source_rgb(0.16, 0.22, 0.30)
    _rounded_rect(ctx, cx, floor_y - 165, 360, 115, 22)
    ctx.fill()
    _rounded_rect(ctx, cx + 65, floor_y - 245, 210, 90, 20)
    ctx.fill()
    ctx.set_source_rgb(0.08, 0.12, 0.18)
    _rounded_rect(ctx, cx + 82, floor_y - 230, 175, 60, 12)
    ctx.fill()
    # Rodas
    for wx in (cx + 75, cx + 285):
        ctx.set_source_rgb(0.06, 0.07, 0.08)
        ctx.arc(wx, floor_y - 45, 42, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.55, 0.58, 0.64)
        ctx.arc(wx, floor_y - 45, 20, 0, math.tau)
        ctx.fill()

    if headlights_on:
        beam = cairo.RadialGradient(cx, floor_y - 110, 10, cx - 220, floor_y - 80, 320)
        beam.add_color_stop_rgba(0.0, 1.0, 0.96, 0.78, 0.55)
        beam.add_color_stop_rgba(1.0, 1.0, 0.96, 0.78, 0.0)
        ctx.set_source(beam)
        ctx.arc(cx - 120, floor_y - 95, 280, 0, math.tau)
        ctx.fill()


def shot_relatos_garage_enter(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    _draw_garage_interior(ctx, -40 + prog * 60, 1430.0, t, headlights_on=False)
    _draw_stylized_rig(
        ctx, 200 + prog * 180, 1430.0, scale=1.08, facing=1,
        coat_rgb=(0.22, 0.44, 0.40), hair_style="short", pose="walk", emotion="calm", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.48)


def shot_relatos_garage_car(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    _draw_garage_interior(ctx, 20 + prog * 25, 1430.0, t, headlights_on=False)
    _draw_stylized_rig(
        ctx, 430, 1430.0, scale=1.10, facing=1,
        coat_rgb=(0.22, 0.44, 0.40), hair_style="short", pose="hold_phone", emotion="tense", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.50)


def shot_relatos_garage_lights(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    _draw_garage_interior(ctx, 30, 1430.0, t, headlights_on=True)
    _draw_stylized_rig(
        ctx, 390, 1430.0, scale=1.12, facing=1,
        coat_rgb=(0.22, 0.44, 0.40), hair_style="short", pose="step_back", emotion="tense", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.54)


def shot_relatos_garage_shock(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    shake = math.sin(t * 26.0) * 5.0 * (1.0 - prog)
    _draw_garage_interior(ctx, 35 + shake, 1430.0, t, headlights_on=True)
    _draw_stylized_rig(
        ctx, 360, 1430.0, scale=1.15, facing=1,
        coat_rgb=(0.22, 0.44, 0.40), hair_style="short", pose="step_back", emotion="terrified", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.60)


def shot_relatos_garage_argue(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    _draw_garage_interior(ctx, 20, 1430.0, t, headlights_on=True)
    _draw_stylized_rig(
        ctx, 370, 1430.0, scale=1.12, facing=1,
        coat_rgb=(0.22, 0.44, 0.40), hair_style="short", pose="point_argue", emotion="tense", t=t,
    )
    _draw_stylized_rig(
        ctx, 640, 1430.0, scale=1.12, facing=-1,
        coat_rgb=(0.35, 0.22, 0.24), hair_style="short", pose="listen", emotion="tense", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.52)


def shot_relatos_garage_drive_out(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    _draw_garage_interior(ctx, -prog * 70, 1430.0, t, headlights_on=True)
    _draw_stylized_rig(
        ctx, 500 - prog * 280, 1430.0, scale=1.08, facing=-1,
        coat_rgb=(0.22, 0.44, 0.40), hair_style="short", pose="rush_out", emotion="tense", t=t,
    )
    _draw_vignette_and_grain(ctx, 0.56)


EXTRA_SHOT_DISPATCH = {
    # Relatos (Variante 0: Apartamento Gamer)
    "relatos_buy_console": shot_relatos_buy_console,
    "relatos_lend_warning": shot_relatos_lend_warning,
    "relatos_night_couch_trophy": shot_relatos_night_couch_trophy,
    "relatos_shock_tv": shot_relatos_shock_tv,
    "relatos_argue_sell": shot_relatos_argue_sell,
    "relatos_turn_back_trophy": shot_relatos_turn_back_trophy,
    # Relatos (Variante 1: Cafeteria Noturna)
    "relatos_cafe_arrive": shot_relatos_cafe_arrive,
    "relatos_cafe_order": shot_relatos_cafe_order,
    "relatos_cafe_whisper": shot_relatos_cafe_whisper,
    "relatos_cafe_spill": shot_relatos_cafe_spill,
    "relatos_cafe_argue": shot_relatos_cafe_argue,
    "relatos_cafe_rain_exit": shot_relatos_cafe_rain_exit,
    # Relatos (Variante 2: Escritório Noturno)
    "relatos_office_work": shot_relatos_office_work,
    "relatos_office_visitor": shot_relatos_office_visitor,
    "relatos_office_screen": shot_relatos_office_screen,
    "relatos_office_reveal": shot_relatos_office_reveal,
    "relatos_office_confront": shot_relatos_office_confront,
    "relatos_office_leave": shot_relatos_office_leave,
    # Relatos (Variante 3: Garagem Subterrânea)
    "relatos_garage_enter": shot_relatos_garage_enter,
    "relatos_garage_car": shot_relatos_garage_car,
    "relatos_garage_lights": shot_relatos_garage_lights,
    "relatos_garage_shock": shot_relatos_garage_shock,
    "relatos_garage_argue": shot_relatos_garage_argue,
    "relatos_garage_drive_out": shot_relatos_garage_drive_out,
    # Lendas BR (Corpo-Seco)
    "lendas_truck_highway": shot_lendas_truck_highway,
    "lendas_colonial_graveyard": shot_lendas_colonial_graveyard,
    "lendas_flat_tire": shot_lendas_flat_tire,
    "lendas_dead_tree_eyes": shot_lendas_dead_tree_eyes,
    "lendas_truck_escape": shot_lendas_truck_escape,
    "lendas_dawn_scratches": shot_lendas_dawn_scratches,
    # Apocalipse Zumbi (Zona Morta Pt.1)
    "apoc_balcony_drone": shot_apoc_balcony_drone,
    "apoc_apt_door_tape": shot_apoc_apt_door_tape,
    "apoc_radio_signal": shot_apoc_radio_signal,
    "apoc_stairs_12f": shot_apoc_stairs_12f,
    "apoc_hallway_7f": shot_apoc_hallway_7f,
    "apoc_stairs_ambush": shot_apoc_stairs_ambush,
}

from src.legends_skinwalker_shots import LEGENDS_SKINWALKER_DISPATCH
from src.curated_batch_shots import CURATED_BATCH_DISPATCH
from src.apocalypse_zumbi_shots import APOCALYPSE_ZUMBI_DISPATCH
EXTRA_SHOT_DISPATCH.update(LEGENDS_SKINWALKER_DISPATCH)
EXTRA_SHOT_DISPATCH.update(CURATED_BATCH_DISPATCH)
EXTRA_SHOT_DISPATCH.update(APOCALYPSE_ZUMBI_DISPATCH)

CHANNEL_DEFAULT_SEQUENCES = {
    "relatos": [
        "relatos_buy_console",
        "relatos_lend_warning",
        "relatos_night_couch_trophy",
        "relatos_shock_tv",
        "relatos_argue_sell",
        "relatos_turn_back_trophy",
    ],
    "lendas": [
        "lendas_truck_highway",
        "lendas_colonial_graveyard",
        "lendas_flat_tire",
        "lendas_dead_tree_eyes",
        "lendas_truck_escape",
        "lendas_dawn_scratches",
    ],
    "apocalipse": [
        "apoc_balcony_drone",
        "apoc_apt_door_tape",
        "apoc_radio_signal",
        "apoc_stairs_12f",
        "apoc_hallway_7f",
        "apoc_stairs_ambush",
    ],
}

CHANNEL_SEQUENCE_VARIANTS = {
    "relatos": [
        CHANNEL_DEFAULT_SEQUENCES["relatos"],
        [
            "relatos_cafe_arrive",
            "relatos_cafe_order",
            "relatos_cafe_whisper",
            "relatos_cafe_spill",
            "relatos_cafe_argue",
            "relatos_cafe_rain_exit",
        ],
        [
            "relatos_office_work",
            "relatos_office_visitor",
            "relatos_office_screen",
            "relatos_office_reveal",
            "relatos_office_confront",
            "relatos_office_leave",
        ],
        [
            "relatos_garage_enter",
            "relatos_garage_car",
            "relatos_garage_lights",
            "relatos_garage_shock",
            "relatos_garage_argue",
            "relatos_garage_drive_out",
        ],
    ],
}
