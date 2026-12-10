"""12 Planos Cinematográficos 2.5D em Escala Realista (1m ≈ 220px) para a Série 'Diário da Zona Morta' (Partes 1 e 2).

Continuidade Total Entre Episódios:
- Protagonista fixo em todas as 12 cenas: sobrevivente adulto (`scale=0.82` -> ~395px = 1,80m), jaqueta tática
  verde-oliva, calça cargo chumbo, mochila marrom de lona (nas cenas de fuga) e pé de cabra vermelho de aço.
- PARTE 1 (Dia 1 • 12º Andar -> Emboscada no 7º Andar):
  1. `apoc_z01_balcony_ruins`: Grua vertical da varanda barricada do 12º andar até a avenida tomada por infectados.
  2. `apoc_z02_door_tape_water`: Interior unificado do apto (12º andar), vedando a porta com fita isolante + água no fim.
  3. `apoc_z03_radio_broadcast`: Close na mesa com rádio de pilha captando sinal do Hospital Central (5 dias).
  4. `apoc_z04_stairwell_12f`: Descida furtiva na escada de emergência do 12º andar com feixe volumétrico de lanterna.
  5. `apoc_z05_breach_7f`: Chegada ao 7º andar — porta corta-fogo arrancada e olhos brilhando no corredor escuro.
  6. `apoc_z06_glass_ambush_cliff`: Infectados pisam nos cacos de vidro e avançam para a escada (Gancho p/ Parte 2!).
- PARTE 2 (Conexão Imediata no 7º Andar -> Duto de Lixo -> Garagem Subterrânea -> Novo Gancho!):
  7. `apoc_z07_trash_chute_leap`: Mesma escada do 7º andar — horda subindo e salto desesperado no duto de lixo!
  8. `apoc_z08_dumpster_landing`: Queda na caçamba verde de sacos plásticos no Subsolo G2 (braço ralado).
  9. `apoc_z09_blinking_pickup`: Caminhonete 4x4 abandonada com pisca-alerta âmbar iluminando o breu da garagem.
  10. `apoc_z10_keys_and_chain`: Chave pendurada na ignição da cabine, mas portão de ferro travado na corrente grossa.
  11. `apoc_z11_crowbar_snap_echo`: Pé de cabra estoura o cadeado com faíscas; o eco desperta vultos atrás dos carros.
  12. `apoc_z12_backpack_grab_cliff`: Portão sobe um palmo, mas uma garra gelada puxa a mochila dele no escuro (Gancho Pt.3!).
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
from src.legends_skinwalker_shots import _draw_true_scale_4x4_suv


# Paleta fixa do protagonista da série "Diário da Zona Morta"
HERO_COAT = (0.27, 0.36, 0.23)   # Verde-oliva tático
HERO_PANTS = (0.13, 0.14, 0.17)  # Cargo chumbo
HERO_HAIR = (0.14, 0.11, 0.09)   # Castanho escuro desalinhado
HERO_SKIN = (0.89, 0.72, 0.59)


# ==============================================================================
# UTILITÁRIOS DE EQUIPAMENTO DE SOBREVIVÊNCIA, INFECTADOS E ARQUITETURA
# ==============================================================================

def _draw_survivor_hero(
    ctx: cairo.Context,
    x: float,
    foot_y: float,
    scale: float = 0.82,
    facing: int = 1,
    pose: str = "walk",
    emotion: str = "uneasy",
    t: float = 0.0,
    has_backpack: bool = True,
    has_crowbar: bool = False,
    crowbar_raised: bool = False,
    has_flashlight: bool = False,
    scraped_arm: bool = False,
    look_offset: float = 0.0,
) -> None:
    """Desenha o protagonista com mochila de lona, pé de cabra vermelho, lanterna e arranhão da Parte 2."""
    # Mochila marrom nas costas (desenhada imediatamente atrás do tronco p/ oclusão natural!)
    if has_backpack:
        ctx.save()
        ctx.translate(x, foot_y)
        ctx.scale(scale * facing, scale)
        bob = abs(math.sin(t * (7.4 if pose == "rush_out" else 4.5))) * 6.0 if pose in ("walk", "rush_out") else 0.0
        crouch_off = 55.0 if pose == "crouch_hide" else 0.0
        bx, by = -58, -365 + bob + crouch_off
        # Corpo da mochila de lona marrom-couro
        ctx.set_source_rgb(0.36, 0.23, 0.14)
        _rounded_rect(ctx, bx, by, 48, 128, 14)
        ctx.fill()
        # Bolso externo inferior + fivela metálica
        ctx.set_source_rgb(0.28, 0.17, 0.10)
        _rounded_rect(ctx, bx - 6, by + 56, 32, 58, 9)
        ctx.fill()
        ctx.set_source_rgb(0.72, 0.66, 0.52)
        _rounded_rect(ctx, bx + 4, by + 36, 18, 8, 3)
        ctx.fill()
        # Rolo térmico / colchonete amarrado no topo
        ctx.set_source_rgb(0.22, 0.25, 0.22)
        _rounded_rect(ctx, bx + 4, by - 16, 40, 20, 9)
        ctx.fill()
        ctx.restore()

    _draw_stylized_rig(
        ctx,
        x=x,
        foot_y=foot_y,
        scale=scale,
        facing=facing,
        coat_rgb=HERO_COAT,
        pants_rgb=HERO_PANTS,
        hair_rgb=HERO_HAIR,
        skin_rgb=HERO_SKIN,
        hair_style="short",
        pose=pose,
        emotion=emotion,
        t=t,
        look_offset=look_offset,
        outfit_style="jacket",
    )

    # Alça da mochila no peito + pé de cabra + lanterna + ralado no antebraço
    ctx.save()
    ctx.translate(x, foot_y)
    ctx.scale(scale * facing, scale)
    crouch_off = 55.0 if pose == "crouch_hide" else 0.0

    if has_backpack:
        ctx.set_source_rgba(0.22, 0.14, 0.09, 0.88)
        ctx.set_line_width(7.0)
        ctx.move_to(-18, -360 + crouch_off)
        ctx.line_to(18, -245 + crouch_off)
        ctx.stroke()

    if scraped_arm:
        # Faixa improvisada / ralado avermelhado no braço pós-queda no duto (Parte 2)
        ctx.set_source_rgba(0.84, 0.80, 0.72, 0.90)
        _rounded_rect(ctx, 8, -268 + crouch_off, 24, 18, 5)
        ctx.fill()
        ctx.set_source_rgba(0.72, 0.16, 0.16, 0.85)
        _rounded_rect(ctx, 13, -263 + crouch_off, 12, 7, 3)
        ctx.fill()

    if has_crowbar:
        ctx.save()
        if crowbar_raised:
            ctx.translate(38, -295 + crouch_off)
            ctx.rotate(-0.78 + math.sin(t * 7.0) * 0.06)
        else:
            ctx.translate(26, -218 + crouch_off)
            ctx.rotate(0.28)
        # Haste de aço vermelho com ponta curva prateada (pé de cabra icônico)
        ctx.set_source_rgb(0.78, 0.16, 0.15)
        _rounded_rect(ctx, -6, -6, 12, 108, 4)
        ctx.fill()
        ctx.set_source_rgb(0.68, 0.72, 0.76)
        ctx.set_line_width(9.0)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.arc(10, -6, 16, math.pi, math.pi * 1.82)
        ctx.stroke()
        ctx.restore()

    if has_flashlight:
        fx, fy = 44, -246 + crouch_off
        # Corpo metálico da lanterna tática
        ctx.set_source_rgb(0.16, 0.18, 0.20)
        _rounded_rect(ctx, fx - 12, fy - 7, 34, 14, 4)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.96, 0.78)
        ctx.arc(fx + 22, fy, 6, 0, math.tau)
        ctx.fill()
        # Cone volumétrico de luz cortando o breu
        cone = cairo.LinearGradient(fx + 22, fy, fx + 520, fy + 40)
        cone.add_color_stop_rgba(0.0, 1.0, 0.95, 0.76, 0.44)
        cone.add_color_stop_rgba(0.55, 1.0, 0.93, 0.70, 0.18)
        cone.add_color_stop_rgba(1.0, 1.0, 0.93, 0.70, 0.0)
        ctx.set_source(cone)
        ctx.move_to(fx + 20, fy - 6)
        ctx.line_to(fx + 540, fy - 155)
        ctx.line_to(fx + 540, fy + 185)
        ctx.line_to(fx + 20, fy + 6)
        ctx.close_path()
        ctx.fill()

    ctx.restore()


def _draw_infected_zombie(
    ctx: cairo.Context,
    x: float,
    foot_y: float,
    scale: float = 0.81,
    facing: int = -1,
    lunge: bool = False,
    shadow_mode: bool = False,
    t: float = 0.0,
    seed: int = 0,
) -> None:
    """Infectado em escala adulta (~390px) com postura curvada, roupas surradas e olhos pálidos/âmbar."""
    coats = [
        (0.18, 0.20, 0.19),
        (0.24, 0.19, 0.18),
        (0.15, 0.18, 0.23),
        (0.22, 0.23, 0.18),
    ]
    z_coat = coats[seed % len(coats)]
    _draw_stylized_rig(
        ctx,
        x=x,
        foot_y=foot_y,
        scale=scale,
        facing=facing,
        coat_rgb=z_coat,
        pants_rgb=(0.09, 0.10, 0.12),
        hair_rgb=(0.10, 0.10, 0.11),
        skin_rgb=(0.56, 0.62, 0.55),  # Pele acinzentada-esverdeada de infectado
        hair_style="silhouette" if shadow_mode else ("bald_beard" if seed % 3 == 0 else "short"),
        pose="rush_out" if lunge else ("reach_claws" if seed % 2 == 0 else "walk"),
        emotion="shadow_eyes" if shadow_mode else "hollow_red_eyes",
        t=t + seed * 0.7,
    )


def _draw_embers_and_ash(ctx: cairo.Context, particles: np.ndarray, t: float, cam_y: float = 0.0) -> None:
    """Cinzas e fagulhas alaranjadas subindo suavemente no ar pós-apocalíptico."""
    for i in range(min(42, len(particles))):
        px, py, r, spd, drift = particles[i]
        xx = (px + math.sin(t * 1.4 + i) * 28.0 * drift) % W
        yy = (py - t * spd * 0.65 - cam_y * 0.25) % H
        if i % 4 == 0:
            ctx.set_source_rgba(1.0, 0.48, 0.14, 0.58)
            ctx.arc(xx, yy, r * 0.78, 0, math.tau)
        else:
            ctx.set_source_rgba(0.72, 0.68, 0.64, 0.26)
            ctx.arc(xx, yy, r * 0.65, 0, math.tau)
        ctx.fill()


def _draw_tactical_hud_tag(ctx: cairo.Context, label: str, sublabel: str = "", alert: bool = False, t: float = 0.0) -> None:
    """Selo discreto de Diário de Sobrevivência (posicionado fora da área do Card inicial e das legendas .ASS)."""
    ctx.save()
    y_pos = 140.0
    x_pos = 54.0
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(24)
    ext = ctx.text_extents(label)
    sub_w = 0.0
    if sublabel:
        ctx.set_font_size(19)
        sub_w = ctx.text_extents(sublabel).width
        ctx.set_font_size(24)
    w_box = max(260.0, ext.width + 74.0, sub_w + 74.0)
    h_box = 68.0 if sublabel else 48.0

    ctx.set_source_rgba(0.07, 0.08, 0.09, 0.82)
    _rounded_rect(ctx, x_pos, y_pos, w_box, h_box, 12)
    ctx.fill()

    col = (0.96, 0.26, 0.18) if alert else (0.96, 0.56, 0.12)
    ctx.set_source_rgba(col[0], col[1], col[2], 0.90)
    ctx.set_line_width(2.6)
    _rounded_rect(ctx, x_pos, y_pos, w_box, h_box, 12)
    ctx.stroke()

    # Ponto REC / Sinal piscando
    blink = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 6.5))
    ctx.set_source_rgba(col[0], col[1], col[2], blink)
    ctx.arc(x_pos + 26, y_pos + 24, 7.5, 0, math.tau)
    ctx.fill()

    ctx.set_source_rgba(0.96, 0.97, 0.98, 0.95)
    ctx.move_to(x_pos + 46, y_pos + 32)
    ctx.show_text(label)

    if sublabel:
        ctx.set_font_size(19)
        ctx.set_source_rgba(0.76, 0.80, 0.84, 0.88)
        ctx.move_to(x_pos + 46, y_pos + 56)
        ctx.show_text(sublabel)
    ctx.restore()


# ==============================================================================
# PLANTA UNIFICADA 1: APARTAMENTO DO 12º ANDAR (PARTE 1 — SHOTS 2 E 3)
# ==============================================================================

def _draw_unified_12f_apartment(ctx: cairo.Context, cam_x: float, floor_y: float, t: float) -> None:
    """Interior escuro sem energia elétrica no 12º andar, iluminado pelo céu laranja enfumaçado lá fora."""
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.07, 0.07, 0.08)
    wall.add_color_stop_rgb(1.0, 0.13, 0.12, 0.12)
    ctx.set_source(wall)
    ctx.rectangle(-120, 0, W + 240, floor_y)
    ctx.fill()

    # Janela panorâmica da varanda ao fundo mostrando prédios em ruínas e colunas de fumaça
    wx = 415 - cam_x * 0.45
    wy, ww, wh = 620, 560, 505
    sky = cairo.LinearGradient(wx, wy, wx, wy + wh)
    sky.add_color_stop_rgb(0.0, 0.22, 0.10, 0.07)
    sky.add_color_stop_rgb(0.65, 0.58, 0.25, 0.10)
    sky.add_color_stop_rgb(1.0, 0.78, 0.38, 0.14)
    ctx.set_source(sky)
    _rounded_rect(ctx, wx, wy, ww, wh, 8)
    ctx.fill()

    # Silhuetas de prédios + fumaça subindo lá fora
    ctx.set_source_rgb(0.08, 0.07, 0.07)
    for bx, bw, bh in ((35, 95, 290), (155, 130, 360), (315, 110, 260), (445, 90, 330)):
        ctx.rectangle(wx + bx, wy + wh - bh, bw, bh)
    ctx.fill()
    for sm_i in range(4):
        sy_s = wy + 220 - ((t * 24 + sm_i * 48) % 180)
        ctx.set_source_rgba(0.12, 0.10, 0.10, 0.34)
        ctx.arc(wx + 215 + math.sin(t + sm_i) * 16, sy_s, 36 + sm_i * 10, 0, math.tau)
        ctx.fill()

    # Esquadria metálica da janela + luz alaranjada projetada no piso
    ctx.set_source_rgb(0.10, 0.10, 0.12)
    ctx.set_line_width(14)
    _rounded_rect(ctx, wx, wy, ww, wh, 8)
    ctx.stroke()
    ctx.move_to(wx + ww * 0.5, wy)
    ctx.line_to(wx + ww * 0.5, wy + wh)
    ctx.stroke()

    # Porta de entrada do apto à esquerda (escala real: 495px alt x 235px larg = 2,25m x 1,06m)
    dx = 72 - cam_x * 0.58
    dy = floor_y - 495
    ctx.set_source_rgb(0.22, 0.17, 0.14)
    _rounded_rect(ctx, dx, dy, 235, 495, 6)
    ctx.fill()
    ctx.set_source_rgb(0.16, 0.12, 0.10)
    ctx.set_line_width(6)
    _rounded_rect(ctx, dx + 14, dy + 16, 207, 468, 4)
    ctx.stroke()
    # Maçaneta a 230px do piso (altura exata da mão/cintura!)
    ctx.set_source_rgb(0.68, 0.64, 0.52)
    _rounded_rect(ctx, dx + 188, floor_y - 235, 26, 10, 4)
    ctx.fill()

    # Faixas pretas de fita isolante vedando as frestas da porta!
    ctx.set_source_rgb(0.05, 0.05, 0.06)
    for tape_y in (dy + 48, dy + 145, dy + 255, dy + 365, dy + 445):
        ctx.rectangle(dx - 12, tape_y, 38, 15)
        ctx.rectangle(dx + 209, tape_y, 38, 15)
    ctx.fill()
    # Fita longa vertical na fresta direita
    ctx.rectangle(dx + 226, dy + 20, 14, 460)
    ctx.fill()

    # Piso de madeira escura empoeirada + rodapé
    ctx.set_source_rgb(0.09, 0.08, 0.09)
    ctx.rectangle(-120, floor_y - 18, W + 240, 18)
    ctx.fill()
    ctx.set_source_rgb(0.11, 0.09, 0.08)
    ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
    ctx.fill()

    # Reflexo alaranjado da janela no piso
    glow_fl = cairo.LinearGradient(wx, floor_y, wx, floor_y + 180)
    glow_fl.add_color_stop_rgba(0.0, 0.85, 0.38, 0.12, 0.20)
    glow_fl.add_color_stop_rgba(1.0, 0.85, 0.38, 0.12, 0.0)
    ctx.set_source(glow_fl)
    ctx.rectangle(wx - 30, floor_y + 4, ww + 60, 180)
    ctx.fill()


# ==============================================================================
# PLANTA UNIFICADA 2: ESCADA DE EMERGÊNCIA DO PRÉDIO (PARTE 1 & PARTE 2!)
# ==============================================================================

def _draw_unified_stairwell(
    ctx: cairo.Context,
    floor_tag: str,
    floor_y: float,
    cam_x: float = 0.0,
    broken_fire_door: bool = False,
    show_trash_chute: bool = False,
    chute_open: float = 0.0,
    glass_shards: bool = False,
    t: float = 0.0,
) -> None:
    """Caixa de escada de concreto armado com placa do andar, porta corta-fogo e duto de lixo lateral."""
    ctx.set_source_rgb(0.06, 0.07, 0.09)
    ctx.rectangle(-120, 0, W + 240, H)
    ctx.fill()

    # Parede de concreto aparente com juntas horizontais
    ctx.set_source_rgba(0.12, 0.13, 0.16, 0.55)
    for ry in range(280, int(floor_y), 140):
        ctx.rectangle(-80, ry, W + 160, 3)
    ctx.fill()

    # Luminária de emergência no alto piscando fraco
    em_x = 420 - cam_x * 0.45
    flick = 0.25 if math.sin(t * 19.0) > 0.78 else 0.85
    ctx.set_source_rgb(0.16, 0.18, 0.20)
    _rounded_rect(ctx, em_x - 48, 360, 96, 34, 6)
    ctx.fill()
    ctx.set_source_rgba(0.95, 0.32, 0.14, 0.85 * flick)
    _rounded_rect(ctx, em_x - 36, 368, 72, 18, 4)
    ctx.fill()
    halo = cairo.RadialGradient(em_x, 380, 10, em_x, 420, 260)
    halo.add_color_stop_rgba(0.0, 0.95, 0.32, 0.12, 0.18 * flick)
    halo.add_color_stop_rgba(1.0, 0.95, 0.32, 0.12, 0.0)
    ctx.set_source(halo)
    ctx.arc(em_x, 410, 260, 0, math.tau)
    ctx.fill()

    # Placa laranja do andar estencilada no concreto (abaixo da área do Card inicial)
    sx = 110 - cam_x * 0.50
    ctx.set_source_rgb(0.84, 0.44, 0.12)
    _rounded_rect(ctx, sx, 655, 225, 76, 8)
    ctx.fill()
    ctx.set_source_rgb(0.07, 0.07, 0.09)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(35)
    ctx.move_to(sx + 20, 705)
    ctx.show_text(floor_tag)

    # Duto metálico de lixo na parede esquerda (usado na conexão exata da Parte 2!)
    if show_trash_chute:
        cx_c = 155 - cam_x * 0.55
        cy_c = floor_y - 355  # Altura do peito humano (~1,15m a 1,60m do chão)
        ctx.set_source_rgb(0.32, 0.35, 0.39)
        _rounded_rect(ctx, cx_c, cy_c, 150, 165, 10)
        ctx.fill()
        ctx.set_source_rgb(0.06, 0.07, 0.08)
        _rounded_rect(ctx, cx_c + 14, cy_c + 16, 122, 118, 6)
        ctx.fill()
        # Portinhola basculante de aço escovado ("DUTO / LIXO")
        ctx.save()
        ctx.translate(cx_c + 14, cy_c + 134)
        ctx.scale(1.0, max(0.18, 1.0 - 0.82 * chute_open))
        ctx.set_source_rgb(0.52, 0.56, 0.62)
        _rounded_rect(ctx, 0, -118, 122, 118, 6)
        ctx.fill()
        ctx.set_source_rgb(0.20, 0.22, 0.26)
        _rounded_rect(ctx, 42, -98, 38, 10, 4)
        ctx.fill()
        ctx.restore()
        ctx.set_source_rgba(0.88, 0.90, 0.94, 0.72)
        ctx.set_font_size(18)
        ctx.move_to(cx_c + 48, cy_c - 10)
        ctx.show_text("LIXO")

    # Vão escuro do corredor do andar à direita (495px de altura real de porta!)
    corr_x = 615 - cam_x * 0.60
    corr_y = floor_y - 510
    ctx.set_source_rgb(0.02, 0.02, 0.03)
    _rounded_rect(ctx, corr_x, corr_y, 390, 510, 6)
    ctx.fill()

    if broken_fire_door:
        # Porta corta-fogo cinza arrancada da dobradiça superior, caída em diagonal!
        ctx.save()
        ctx.translate(corr_x + 28, floor_y - 245)
        ctx.rotate(0.22)
        ctx.set_source_rgb(0.28, 0.31, 0.35)
        _rounded_rect(ctx, -45, -245, 165, 490, 6)
        ctx.fill()
        # Barra antipânico vermelha torta
        ctx.set_source_rgb(0.72, 0.18, 0.16)
        _rounded_rect(ctx, -30, -10, 135, 16, 4)
        ctx.fill()
        ctx.restore()
    else:
        # Porta corta-fogo entreaberta no 12º andar
        ctx.set_source_rgb(0.28, 0.31, 0.35)
        _rounded_rect(ctx, corr_x, corr_y, 130, 510, 6)
        ctx.fill()
        ctx.set_source_rgb(0.72, 0.18, 0.16)
        _rounded_rect(ctx, corr_x + 14, floor_y - 245, 102, 14, 4)
        ctx.fill()

    # Lance de degraus de concreto à esquerda + corrimão tubular amarelo
    ctx.set_source_rgb(0.14, 0.15, 0.18)
    for st_i in range(7):
        sx_step = 30 + st_i * 68 - cam_x * 0.65
        sy_step = floor_y - 210 + st_i * 35
        ctx.rectangle(sx_step, sy_step, 460, 38)
    ctx.fill()

    # Corrimão metálico amarelo-segurança
    ctx.set_source_rgb(0.82, 0.64, 0.14)
    ctx.set_line_width(9.0)
    ctx.move_to(55 - cam_x * 0.65, floor_y - 365)
    ctx.line_to(485 - cam_x * 0.65, floor_y - 150)
    ctx.stroke()

    # Piso do patamar
    ctx.set_source_rgb(0.10, 0.11, 0.13)
    ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
    ctx.fill()

    if glass_shards:
        # Cacos de vidro brilhando no chão na entrada do corredor do 7º andar
        ctx.set_source_rgba(0.78, 0.90, 0.98, 0.68)
        for gx, gy, gw in ((640, 18, 22), (685, 32, 16), (725, 14, 26), (765, 28, 18), (615, 36, 15)):
            sx_g = gx - cam_x * 0.65
            ctx.move_to(sx_g, floor_y + gy)
            ctx.line_to(sx_g + gw, floor_y + gy - 6)
            ctx.line_to(sx_g + gw * 0.6, floor_y + gy + 9)
            ctx.close_path()
            ctx.fill()


# ==============================================================================
# PLANTA UNIFICADA 3: GARAGEM SUBTERRÂNEA G2 (PARTE 2 — SHOTS 8 A 12)
# ==============================================================================

def _draw_underground_garage_g2(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    t: float,
    show_chute_and_dumpster: bool = False,
    show_gate: bool = True,
    gate_lift_px: float = 0.0,
    chain_intact: bool = True,
    hazard_amber_on: bool = False,
) -> None:
    """Garagem subterrânea G2 com pilares listrados, tubulação aérea, caçamba verde e portão gradeado."""
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.04, 0.05, 0.07)
    wall.add_color_stop_rgb(1.0, 0.10, 0.11, 0.14)
    ctx.set_source(wall)
    ctx.rectangle(-160, 0, W + 320, floor_y)
    ctx.fill()

    # Tubulações industriais no teto do subsolo
    ctx.set_source_rgb(0.16, 0.18, 0.22)
    ctx.rectangle(-120, 250, W + 240, 26)
    ctx.rectangle(-120, 305, W + 240, 14)
    ctx.fill()

    # Pilares largos de concreto com listras diagonais amarelo/preto ("G2")
    for p_idx, base_px in enumerate((120, 880)):
        px = base_px - cam_x * 0.48
        ctx.set_source_rgb(0.18, 0.20, 0.24)
        ctx.rectangle(px, 276, 128, floor_y - 276)
        ctx.fill()
        # Faixa de alerta na altura da cintura
        hy = floor_y - 290
        ctx.set_source_rgb(0.86, 0.66, 0.12)
        ctx.rectangle(px, hy, 128, 76)
        ctx.fill()
        ctx.set_source_rgb(0.08, 0.08, 0.10)
        for st_x in range(int(px), int(px + 116), 28):
            ctx.rectangle(st_x, hy, 13, 76)
        ctx.fill()
        ctx.set_source_rgba(0.88, 0.90, 0.95, 0.55)
        ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(32)
        ctx.move_to(px + 40, hy - 26)
        ctx.show_text("G2")

    # Portão automático de grade de ferro ao fundo/direita (520px alt x 520px larg)
    if show_gate:
        gx = 520 - cam_x * 0.55
        gy_top = floor_y - 525
        gw, gh = 510, 525

        # Luz fria azulada da rua chuvosa lá fora vazando pelas grades!
        ext_sky = cairo.LinearGradient(gx, gy_top, gx, floor_y)
        ext_sky.add_color_stop_rgb(0.0, 0.06, 0.10, 0.18)
        ext_sky.add_color_stop_rgb(1.0, 0.14, 0.22, 0.34)
        ctx.set_source(ext_sky)
        ctx.rectangle(gx, gy_top, gw, gh)
        ctx.fill()

        # Grade pesada de ferro (sobe gate_lift_px quando a corrente estoura!)
        ctx.save()
        ctx.rectangle(gx, gy_top, gw, gh)
        ctx.clip()
        g_bottom = floor_y - gate_lift_px
        ctx.set_source_rgb(0.22, 0.24, 0.28)
        ctx.rectangle(gx, gy_top - gate_lift_px, gw, 28)
        ctx.rectangle(gx, g_bottom - 24, gw, 24)
        ctx.fill()
        ctx.set_line_width(10.0)
        for bar_x in range(int(gx + 18), int(gx + gw - 10), 38):
            ctx.move_to(bar_x, gy_top - gate_lift_px)
            ctx.line_to(bar_x, g_bottom)
        ctx.stroke()
        # Travessa central da grade
        ctx.rectangle(gx, g_bottom - 245, gw, 18)
        ctx.fill()
        ctx.restore()

        # Moldura de concreto do portão
        ctx.set_source_rgb(0.14, 0.15, 0.18)
        ctx.set_line_width(16.0)
        ctx.rectangle(gx, gy_top, gw, gh)
        ctx.stroke()

        # Corrente grossa + cadeado travando o centro da grade dupla na altura da cintura (floor_y - 235)
        chain_x = gx + gw * 0.44
        chain_y = floor_y - 235 - gate_lift_px * 0.4
        ctx.set_source_rgb(0.54, 0.58, 0.64)
        ctx.set_line_width(8.5)
        if chain_intact:
            ctx.arc(chain_x + 18, chain_y, 26, 0, math.tau)
            ctx.stroke()
            # Cadeado pesado amarelo/latão
            ctx.set_source_rgb(0.82, 0.66, 0.18)
            _rounded_rect(ctx, chain_x + 6, chain_y + 14, 28, 32, 6)
            ctx.fill()
        else:
            # Corrente arrebentada balançando!
            sw = math.sin(t * 9.0) * 10.0
            ctx.move_to(chain_x, chain_y - 12)
            ctx.line_to(chain_x + sw, chain_y + 52)
            ctx.stroke()

    # Duto vertical do teto + Caçamba industrial verde (295px alt x 450px larg = altura do peito humano!)
    if show_chute_and_dumpster:
        dx = 150 - cam_x * 0.65
        # Tubo cilíndrico de aço vindo do teto (duto de lixo dos andares)
        ctx.set_source_rgb(0.30, 0.33, 0.38)
        ctx.rectangle(dx + 145, 0, 125, 760)
        ctx.fill()
        ctx.set_source_rgb(0.22, 0.25, 0.29)
        ctx.rectangle(dx + 135, 745, 145, 24)
        ctx.fill()

        # Sacos plásticos pretos amontoados amortecendo a queda no topo da caçamba
        dmp_y = floor_y - 285
        ctx.set_source_rgb(0.08, 0.09, 0.11)
        for bx_b, by_b, br_b in ((95, -18, 56), (185, -32, 64), (285, -22, 58), (365, -12, 48)):
            ctx.arc(dx + bx_b, dmp_y + by_b + 24, br_b, 0, math.tau)
        ctx.fill()

        # Corpo de aço verde-escuro da caçamba com nervuras de reforço
        ctx.set_source_rgb(0.13, 0.30, 0.20)
        _rounded_rect(ctx, dx, dmp_y, 445, 270, 10)
        ctx.fill()
        ctx.set_source_rgb(0.09, 0.22, 0.14)
        ctx.rectangle(dx - 8, dmp_y, 461, 24)
        for rib_x in (dx + 95, dx + 215, dx + 335):
            ctx.rectangle(rib_x, dmp_y + 28, 16, 225)
        ctx.fill()
        # Rodízios da caçamba apoiados no chão
        ctx.set_source_rgb(0.12, 0.12, 0.14)
        ctx.arc(dx + 45, floor_y - 8, 16, 0, math.tau)
        ctx.arc(dx + 400, floor_y - 8, 16, 0, math.tau)
        ctx.fill()

    # Piso de concreto polido úmido do subsolo
    ctx.set_source_rgb(0.07, 0.08, 0.10)
    ctx.rectangle(-160, floor_y, W + 320, H - floor_y + 140)
    ctx.fill()

    if hazard_amber_on:
        amb = cairo.RadialGradient(540 - cam_x * 0.65, floor_y - 80, 30, 540 - cam_x * 0.65, floor_y + 40, 480)
        amb.add_color_stop_rgba(0.0, 1.0, 0.58, 0.08, 0.30)
        amb.add_color_stop_rgba(1.0, 1.0, 0.58, 0.08, 0.0)
        ctx.set_source(amb)
        ctx.rectangle(-120, floor_y - 380, W + 240, 560)
        ctx.fill()


# ==============================================================================
# PARTE 1 — OS 6 PLANOS DIRIGIDOS (DIA 1: 12º ANDAR -> EMBOSCADA NO 7º ANDAR)
# ==============================================================================

def shot_apoc_z01_balcony_ruins(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P1 Cena 1: Grua dramática da varanda barricada do 12º andar (visível sob o Card!) até o mar de infectados."""
    # Mantém a varanda em destaque durante o Card inicial (prog < 0.25) e depois desce suavemente até a avenida!
    crane_t = max(0.0, (prog - 0.22) / 0.78)
    smooth_p = crane_t * crane_t * (3.0 - 2.0 * crane_t)
    cam_y = 760.0 * smooth_p

    sky = cairo.LinearGradient(0, -cam_y, 0, 2750 - cam_y)
    sky.add_color_stop_rgb(0.0, 0.10, 0.06, 0.06)
    sky.add_color_stop_rgb(0.55, 0.36, 0.15, 0.08)
    sky.add_color_stop_rgb(1.0, 0.58, 0.24, 0.10)
    ctx.set_source(sky)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    wy = -cam_y
    # Prédios distantes em ruínas + colunas densas de fumaça preta
    for bx, bw, bh in ((-40, 250, 2150), (850, 280, 2050), (220, 190, 1750)):
        ctx.set_source_rgb(0.07, 0.06, 0.06)
        _rounded_rect(ctx, bx, 580 + wy * 0.42, bw, bh, 6)
        ctx.fill()
    for sm_k in range(5):
        sy_smoke = 760 + wy * 0.45 - ((t * 32 + sm_k * 75) % 360)
        ctx.set_source_rgba(0.08, 0.07, 0.07, 0.36)
        ctx.arc(140 + sm_k * 205 + math.sin(t + sm_k) * 18, sy_smoke, 55 + sm_k * 12, 0, math.tau)
        ctx.fill()

    # Edifício residencial de 12 andares em concreto aparente
    ctx.set_source_rgb(0.17, 0.16, 0.15)
    _rounded_rect(ctx, 145, 360 + wy, 790, 1820, 10)
    ctx.fill()

    # Varanda do 12º andar perfeitamente visível logo abaixo do Card de abertura (y ≈ 660..980 em prog=0)
    bal_y = 975 + wy
    ctx.set_source_rgb(0.09, 0.09, 0.10)
    _rounded_rect(ctx, 330, bal_y - 310, 420, 310, 8)
    ctx.fill()
    _draw_survivor_hero(
        ctx,
        x=540,
        foot_y=bal_y + 18,
        scale=0.80,
        facing=1,
        pose="stand_watch",
        emotion="uneasy",
        t=t,
        has_backpack=False,
    )
    # Guarda-corpo de concreto + tábuas pregadas de barricada
    ctx.set_source_rgb(0.25, 0.23, 0.22)
    _rounded_rect(ctx, 305, bal_y - 115, 470, 125, 6)
    ctx.fill()
    ctx.set_source_rgb(0.38, 0.25, 0.15)
    _rounded_rect(ctx, 325, bal_y - 142, 195, 22, 4)
    _rounded_rect(ctx, 545, bal_y - 136, 205, 22, 4)
    ctx.fill()

    # Andares inferiores com janelas quebradas
    for fl_y in (1220 + wy, 1560 + wy, 1860 + wy):
        for fl_x in (215, 470, 725):
            ctx.set_source_rgb(0.06, 0.06, 0.07)
            _rounded_rect(ctx, fl_x, fl_y, 145, 210, 6)
            ctx.fill()

    # Avenida no térreo tomada por carros destruídos, fogo e um mar de infectados!
    st_y = 2130 + wy
    ctx.set_source_rgb(0.08, 0.08, 0.09)
    ctx.rectangle(0, st_y, W, 760)
    ctx.fill()

    # Fogueira / destroço ardendo na calçada iluminando a horda
    fire_glow = cairo.RadialGradient(260, st_y + 35, 10, 260, st_y + 35, 290)
    fire_glow.add_color_stop_rgba(0.0, 1.0, 0.45, 0.10, 0.52)
    fire_glow.add_color_stop_rgba(1.0, 1.0, 0.45, 0.10, 0.0)
    ctx.set_source(fire_glow)
    ctx.arc(260, st_y + 35, 290, 0, math.tau)
    ctx.fill()

    for z_idx, zx in enumerate((120, 255, 385, 515, 645, 780, 915)):
        _draw_infected_zombie(
            ctx,
            x=zx + math.sin(t * 1.1 + z_idx) * 16,
            foot_y=st_y + 58 + (z_idx % 3) * 26,
            scale=0.72,
            facing=1 if z_idx % 2 == 0 else -1,
            shadow_mode=True,
            t=t * 0.55,
            seed=z_idx,
        )

    _draw_embers_and_ash(ctx, particles, t, cam_y)
    _draw_vignette_and_grain(ctx, 0.56)


def shot_apoc_z02_door_tape_water(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P1 Cena 2: Vedando a porta com fita isolante no 12º andar sem energia e água acabando."""
    cam_x = -25.0 + 55.0 * prog
    floor_y = 1425.0
    _draw_unified_12f_apartment(ctx, cam_x, floor_y, t)

    # Mesa de madeira na altura real da cintura (172px alt = 0,78m)
    mx = 585 - cam_x * 0.72
    my = floor_y - 172
    ctx.set_source_rgb(0.24, 0.17, 0.12)
    _rounded_rect(ctx, mx, my, 340, 22, 6)
    ctx.rectangle(mx + 24, my + 22, 18, 150)
    ctx.rectangle(mx + 298, my + 22, 18, 150)
    ctx.fill()

    # Garrafa d'água translúcida no fim (só um terço restante!) + lanterna apagada
    bx_w, by_w = mx + 86, my - 92
    ctx.set_source_rgba(0.70, 0.88, 0.98, 0.38)
    _rounded_rect(ctx, bx_w, by_w, 42, 92, 10)
    ctx.fill()
    ctx.set_source_rgba(0.18, 0.68, 0.96, 0.85)
    _rounded_rect(ctx, bx_w + 4, by_w + 60, 34, 28, 6)
    ctx.fill()
    ctx.set_source_rgb(0.18, 0.48, 0.82)
    _rounded_rect(ctx, bx_w + 11, by_w - 10, 20, 12, 3)
    ctx.fill()

    # Protagonista colando fita isolante preta na porta do apartamento
    _draw_survivor_hero(
        ctx,
        x=320 - cam_x * 0.68,
        foot_y=floor_y + 18,
        scale=0.82,
        facing=-1,
        pose="fold_clothes",
        emotion="tense",
        t=t,
        has_backpack=False,
    )
    _draw_tactical_hud_tag(ctx, "DIA 01 • 12º ANDAR", "ÁGUA RESTANTE: < 500ml  |  ENERGIA: OFF", t=t)
    _draw_vignette_and_grain(ctx, 0.52)


def shot_apoc_z03_radio_broadcast(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P1 Cena 3: Push-in no rádio de pilha captando a transmissão do último helicóptero (Hospital Central)."""
    zoom = 1.06 + 0.16 * prog
    cam_x = 125.0 + 30.0 * prog
    floor_y = 1425.0

    ctx.save()
    ctx.translate(W * 0.56, H * 0.58)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.56, -H * 0.58)

    _draw_unified_12f_apartment(ctx, cam_x, floor_y, t)

    mx = 510 - cam_x * 0.72
    my = floor_y - 172
    ctx.set_source_rgb(0.24, 0.17, 0.12)
    _rounded_rect(ctx, mx, my, 380, 22, 6)
    ctx.rectangle(mx + 24, my + 22, 18, 150)
    ctx.rectangle(mx + 338, my + 22, 18, 150)
    ctx.fill()

    # Rádio tático de pilha com antena metálica e ondas de transmissão pulsando!
    rx, ry = mx + 185, my - 78
    ctx.set_source_rgb(0.18, 0.21, 0.19)
    _rounded_rect(ctx, rx, ry, 124, 78, 10)
    ctx.fill()
    ctx.set_source_rgb(0.10, 0.12, 0.11)
    _rounded_rect(ctx, rx + 14, ry + 18, 56, 42, 6)
    ctx.fill()
    # Visor âmbar iluminado
    ctx.set_source_rgb(1.0, 0.62, 0.16)
    _rounded_rect(ctx, rx + 78, ry + 18, 34, 18, 4)
    ctx.fill()
    # Antena telescópica
    ctx.set_source_rgb(0.74, 0.78, 0.82)
    ctx.set_line_width(4.0)
    ctx.move_to(rx + 22, ry)
    ctx.line_to(rx + 84, ry - 86)
    ctx.stroke()

    # Ondas concêntricas do sinal de resgate
    for ring_i in range(3):
        pr = ((t * 58.0 + ring_i * 32.0) % 96.0) + 12.0
        alpha = max(0.0, 0.72 - pr / 108.0)
        ctx.set_source_rgba(1.0, 0.46, 0.14, alpha)
        ctx.set_line_width(3.0)
        ctx.arc(rx + 84, ry - 86, pr, 0, math.tau)
        ctx.stroke()

    # Pé de cabra vermelho apoiado na mesa pronto para partir
    ctx.set_source_rgb(0.78, 0.16, 0.15)
    _rounded_rect(ctx, mx + 42, my - 12, 96, 11, 4)
    ctx.fill()

    _draw_survivor_hero(
        ctx,
        x=mx - 35,
        foot_y=floor_y + 18,
        scale=0.82,
        facing=1,
        pose="stand_watch",
        emotion="tense",
        t=t,
        has_backpack=False,
    )
    ctx.restore()

    _draw_tactical_hud_tag(ctx, "RÁDIO AM • 104.8 kHz", "EXTRAÇÃO: HOSPITAL CENTRAL (5 DIAS)", alert=True, t=t)
    _draw_vignette_and_grain(ctx, 0.55)


def shot_apoc_z04_stairwell_12f(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P1 Cena 4: Descendo devagar a escada de emergência do 12º andar com mochila, pé de cabra e lanterna."""
    floor_y = 1435.0
    cam_x = -20.0 + 45.0 * prog
    _draw_unified_stairwell(ctx, "12º ANDAR", floor_y, cam_x=cam_x, broken_fire_door=False, show_trash_chute=True, t=t)

    hx = 265 + 175 * prog
    hy = floor_y - 95 + 95 * prog
    _draw_survivor_hero(
        ctx,
        x=hx,
        foot_y=hy,
        scale=0.82,
        facing=1,
        pose="walk",
        emotion="uneasy",
        t=t,
        has_backpack=True,
        has_crowbar=True,
        has_flashlight=True,
    )
    _draw_embers_and_ash(ctx, particles, t * 0.5)
    _draw_vignette_and_grain(ctx, 0.62)


def shot_apoc_z05_breach_7f(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P1 Cena 5: Chegada ao 7º andar — porta corta-fogo arrancada e olhos brilhando no corredor escuro!"""
    zoom = 1.02 + 0.16 * prog
    floor_y = 1435.0

    ctx.save()
    ctx.translate(W * 0.58, H * 0.56)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.58, -H * 0.56)

    _draw_unified_stairwell(
        ctx, "7º ANDAR", floor_y, cam_x=15.0,
        broken_fire_door=True, show_trash_chute=True, glass_shards=True, t=t,
    )

    # Silhuetas imóveis e dezenas de olhos brilhando dentro do breu do corredor do 7º andar!
    eye_positions = [(695, -310), (775, -295), (855, -320), (735, -250), (825, -260), (915, -300)]
    for idx_e, (ex, ey_off) in enumerate(eye_positions):
        ey = floor_y + ey_off + math.sin(t * 2.2 + idx_e) * 2.5
        glow_a = 0.55 + 0.40 * (0.5 + 0.5 * math.sin(t * 4.0 + idx_e))
        ctx.set_source_rgba(1.0, 0.78, 0.32, glow_a)
        ctx.arc(ex, ey, 4.8, 0, math.tau)
        ctx.arc(ex + 17, ey, 4.8, 0, math.tau)
        ctx.fill()

    _draw_survivor_hero(
        ctx,
        x=335,
        foot_y=floor_y + 10,
        scale=0.82,
        facing=1,
        pose="stand_watch",
        emotion="terrified",
        t=t,
        has_backpack=True,
        has_crowbar=True,
        has_flashlight=True,
    )
    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.64)


def shot_apoc_z06_glass_ambush_cliff(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P1 Cena 6 (GANCHO PARTE 1): Estalo nos cacos de vidro e horda disparando do corredor para a escada!"""
    shake_x = math.sin(t * 34.0) * 6.5 * min(1.0, prog * 1.8)
    shake_y = math.cos(t * 29.0) * 4.5 * min(1.0, prog * 1.8)
    floor_y = 1435.0

    ctx.save()
    ctx.translate(shake_x, shake_y)
    _draw_unified_stairwell(
        ctx, "7º ANDAR", floor_y, cam_x=10.0,
        broken_fire_door=True, show_trash_chute=True, glass_shards=True, t=t,
    )

    # Ondas sonoras visuais no chão quando o infectado pisa nos cacos de vidro (início do plano)
    if prog < 0.42:
        rp = prog / 0.42
        ctx.set_source_rgba(0.95, 0.96, 1.0, (1.0 - rp) * 0.75)
        ctx.set_line_width(3.5)
        ctx.arc(680, floor_y + 18, 22 + rp * 150, 0, math.tau)
        ctx.stroke()

    # 4 infectados arrancando do corredor escuro para cima do protagonista!
    for z_i, start_x in enumerate((675, 760, 845, 930)):
        _draw_infected_zombie(
            ctx,
            x=start_x - 215 * prog,
            foot_y=floor_y + 12 + (z_i % 2) * 16,
            scale=0.81,
            facing=-1,
            lunge=True,
            shadow_mode=(z_i >= 2),
            t=t,
            seed=z_i,
        )

    # Protagonista recuando nos degraus com o pé de cabra erguido!
    _draw_survivor_hero(
        ctx,
        x=330 - 85 * prog,
        foot_y=floor_y + 6 - 55 * prog,
        scale=0.82,
        facing=1,
        pose="step_back",
        emotion="terrified",
        t=t,
        has_backpack=True,
        has_crowbar=True,
        crowbar_raised=True,
    )
    ctx.restore()

    _draw_tactical_hud_tag(ctx, "ALERTA CRÍTICO • 7º ANDAR", "CONTINUA NA PARTE 2...", alert=True, t=t)
    _draw_vignette_and_grain(ctx, 0.66)


# ==============================================================================
# PARTE 2 — OS 6 PLANOS DIRIGIDOS (CONEXÃO EXATA DO GANCHO -> GARAGEM G2)
# ==============================================================================

def shot_apoc_z07_trash_chute_leap(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P2 Cena 1 (CONEXÃO DIRETA): Na mesma escada do 7º andar, abre o duto de lixo e se joga antes das garras!"""
    shake = math.sin(t * 30.0) * 5.0
    floor_y = 1435.0
    chute_open = min(1.0, prog * 2.4)

    ctx.save()
    ctx.translate(shake, 0)
    _draw_unified_stairwell(
        ctx, "7º ANDAR", floor_y, cam_x=0.0,
        broken_fire_door=True, show_trash_chute=True, chute_open=chute_open, glass_shards=True, t=t,
    )

    # Protagonista abrindo a portinhola e mergulhando no duto (desaparece pra dentro em prog > 0.68)
    if prog < 0.86:
        leap_p = max(0.0, (prog - 0.25) / 0.61)
        hero_x = 295 - 75 * leap_p
        hero_y = floor_y - 20 - 165 * math.sin(leap_p * math.pi * 0.65)
        hero_sc = 0.82 * (1.0 - 0.35 * leap_p)
        _draw_survivor_hero(
            ctx,
            x=hero_x,
            foot_y=hero_y,
            scale=hero_sc,
            facing=-1,
            pose="rush_out",
            emotion="terrified",
            t=t,
            has_backpack=True,
            has_crowbar=True,
        )

    # Infectados já subindo os degraus e alcançando a parede onde ele estava!
    for z_i, start_x in enumerate((530, 635, 745)):
        _draw_infected_zombie(
            ctx,
            x=start_x - 235 * prog,
            foot_y=floor_y + 10 - 30 * prog + z_i * 14,
            scale=0.82,
            facing=-1,
            lunge=True,
            shadow_mode=(z_i == 2),
            t=t,
            seed=z_i + 1,
        )
    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.64)


def shot_apoc_z08_dumpster_landing(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P2 Cena 2: Despenca pelo duto na caçamba de sacos plásticos no Subsolo G2 e sai segurando o braço ralado."""
    floor_y = 1435.0
    impact_shake = math.sin(t * 36.0) * 9.0 * max(0.0, 1.0 - prog * 3.2)

    ctx.save()
    ctx.translate(0, impact_shake)
    _draw_underground_garage_g2(
        ctx, cam_x=-20.0 + 35.0 * prog, floor_y=floor_y, t=t,
        show_chute_and_dumpster=True, show_gate=False, hazard_amber_on=True,
    )

    # Nuvem de poeira subindo da caçamba logo após o impacto inicial
    if prog < 0.55:
        dp = prog / 0.55
        for p_i in range(5):
            ctx.set_source_rgba(0.62, 0.64, 0.68, (1.0 - dp) * 0.34)
            ctx.arc(240 + p_i * 58, floor_y - 295 - dp * 85, 38 + dp * 34, 0, math.tau)
            ctx.fill()

    # Protagonista saindo da caçamba para o chão do subsolo com o braço ralado
    climb_p = min(1.0, max(0.0, (prog - 0.18) / 0.65))
    hx = 360 + 235 * climb_p
    hy = (floor_y - 235) + 250 * (climb_p ** 0.85)
    _draw_survivor_hero(
        ctx,
        x=hx,
        foot_y=hy,
        scale=0.82,
        facing=1,
        pose="crouch_hide" if climb_p > 0.7 else "rush_out",
        emotion="tense",
        t=t,
        has_backpack=True,
        has_crowbar=True,
        scraped_arm=True,
    )
    ctx.restore()

    _draw_tactical_hud_tag(ctx, "SUBSOLO G2 • GARAGEM", "QUEDA AMORTECIDA  |  BRAÇO FERIDO", t=t)
    _draw_vignette_and_grain(ctx, 0.58)


def shot_apoc_z09_blinking_pickup(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P2 Cena 3: Caminhonete 4x4 abandonada com pisca-alerta âmbar cortando o breu da garagem."""
    cam_x = -45.0 + 85.0 * prog
    floor_y = 1435.0
    blinker_on = (int(t / 0.52) % 2) == 0

    _draw_underground_garage_g2(
        ctx, cam_x=cam_x, floor_y=floor_y, t=t,
        show_chute_and_dumpster=False, show_gate=True, chain_intact=True, hazard_amber_on=blinker_on,
    )

    # Caminhonete 4x4 em escala real (scale=0.86 -> ~347px alt x 825px comp) perto do portão
    truck_x = 560 - cam_x * 0.65
    _draw_true_scale_4x4_suv(
        ctx,
        x=truck_x,
        ground_y=floor_y + 8,
        facing=1,
        scale=0.84,
        headlights_on=False,
        occupants=0,
        dim=0.72,
    )

    # Luzes âmbar do pisca-alerta dianteiro e traseiro piscando no escuro!
    if blinker_on:
        for lx_b, ly_b in ((truck_x + 388, floor_y - 178), (truck_x - 392, floor_y - 192)):
            glow = cairo.RadialGradient(lx_b, ly_b, 4, lx_b, ly_b, 135)
            glow.add_color_stop_rgba(0.0, 1.0, 0.64, 0.08, 0.92)
            glow.add_color_stop_rgba(0.35, 1.0, 0.52, 0.05, 0.42)
            glow.add_color_stop_rgba(1.0, 1.0, 0.52, 0.05, 0.0)
            ctx.set_source(glow)
            ctx.arc(lx_b, ly_b, 135, 0, math.tau)
            ctx.fill()
            ctx.set_source_rgb(1.0, 0.82, 0.25)
            ctx.arc(lx_b, ly_b, 11, 0, math.tau)
            ctx.fill()

    # Protagonista avançando agachado pelas sombras até a caminhonete
    _draw_survivor_hero(
        ctx,
        x=155 + 150 * prog,
        foot_y=floor_y + 18,
        scale=0.82,
        facing=1,
        pose="crouch_hide",
        emotion="uneasy",
        t=t,
        has_backpack=True,
        has_crowbar=True,
        scraped_arm=True,
    )
    _draw_vignette_and_grain(ctx, 0.60)


def shot_apoc_z10_keys_and_chain(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P2 Cena 4: Espia a chave pendurada no contato da caminhonete, mas vê o portão travado na corrente!"""
    zoom = 1.04 + 0.12 * prog
    cam_x = 120.0 + 45.0 * prog
    floor_y = 1435.0
    blinker_on = (int(t / 0.52) % 2) == 0

    ctx.save()
    ctx.translate(W * 0.54, H * 0.58)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.54, -H * 0.58)

    _draw_underground_garage_g2(
        ctx, cam_x=cam_x, floor_y=floor_y, t=t,
        show_chute_and_dumpster=False, show_gate=True, chain_intact=True, hazard_amber_on=blinker_on,
    )

    truck_x = 260 - cam_x * 0.65
    _draw_true_scale_4x4_suv(
        ctx, x=truck_x, ground_y=floor_y + 8, facing=1, scale=0.86, headlights_on=False, dim=0.78,
    )

    # Callout diegético circular destacando a chave prateada balançando na ignição!
    kx, ky = truck_x + 125, floor_y - 255
    ctx.set_source_rgba(0.08, 0.11, 0.15, 0.90)
    ctx.arc(kx, ky - 115, 62, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgba(1.0, 0.66, 0.16, 0.92)
    ctx.set_line_width(3.5)
    ctx.arc(kx, ky - 115, 62, 0, math.tau)
    ctx.stroke()
    # Ícone nítido da chave + chaveiro balançando
    sw_k = math.sin(t * 5.0) * 0.14
    ctx.save()
    ctx.translate(kx, ky - 135)
    ctx.rotate(sw_k)
    ctx.set_source_rgb(0.88, 0.90, 0.94)
    ctx.arc(0, 0, 14, 0, math.tau)
    ctx.stroke()
    _rounded_rect(ctx, -4, 14, 8, 34, 3)
    _rounded_rect(ctx, 4, 34, 10, 5, 2)
    _rounded_rect(ctx, 4, 42, 8, 5, 2)
    ctx.fill()
    ctx.restore()

    # Protagonista entre a porta da caminhonete e o cadeado do portão
    _draw_survivor_hero(
        ctx,
        x=475 - cam_x * 0.60,
        foot_y=floor_y + 16,
        scale=0.82,
        facing=1,
        pose="stand_watch",
        emotion="tense",
        t=t,
        has_backpack=True,
        has_crowbar=True,
        scraped_arm=True,
    )
    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.58)


def shot_apoc_z11_crowbar_snap_echo(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P2 Cena 5: Estoura o cadeado com o pé de cabra — faíscas + onda de eco despertam vultos atrás dos carros!"""
    snapped = prog >= 0.40
    shake_x = math.sin(t * 40.0) * 7.5 * max(0.0, 1.0 - abs(prog - 0.42) * 5.0) if snapped else 0.0
    floor_y = 1435.0
    cam_x = 95.0

    ctx.save()
    ctx.translate(shake_x, 0)
    _draw_underground_garage_g2(
        ctx, cam_x=cam_x, floor_y=floor_y, t=t,
        show_chute_and_dumpster=False, show_gate=True,
        gate_lift_px=(35.0 * (prog - 0.40) / 0.60) if snapped else 0.0,
        chain_intact=not snapped,
        hazard_amber_on=(int(t / 0.52) % 2 == 0),
    )

    # Silhuetas de infectados levantando atrás da caminhonete no fundo quando o ferro estala!
    if prog > 0.44:
        rise_p = min(1.0, (prog - 0.44) / 0.35)
        for z_i, zx in enumerate((135, 245, 355)):
            _draw_infected_zombie(
                ctx,
                x=zx,
                foot_y=floor_y + 95 * (1.0 - rise_p) + 6,
                scale=0.78,
                facing=1,
                shadow_mode=True,
                t=t,
                seed=z_i + 3,
            )

    _draw_true_scale_4x4_suv(
        ctx, x=145, ground_y=floor_y + 12, facing=1, scale=0.80, headlights_on=False, dim=0.62,
    )

    # Protagonista forçando o pé de cabra no cadeado central do portão
    gate_lock_x = (520 - cam_x * 0.55) + 510 * 0.44 + 18
    gate_lock_y = floor_y - 235
    _draw_survivor_hero(
        ctx,
        x=gate_lock_x - 75,
        foot_y=floor_y + 16,
        scale=0.82,
        facing=1,
        pose="knock_door" if not snapped else "step_back",
        emotion="tense" if not snapped else "terrified",
        t=t,
        has_backpack=True,
        has_crowbar=True,
        crowbar_raised=snapped,
        scraped_arm=True,
        look_offset=-8.0 if prog > 0.55 else 0.0,
    )

    # Faíscas metálicas + anéis acústicos do estalo ecoando pela garagem!
    if 0.36 <= prog <= 0.78:
        sp = (prog - 0.36) / 0.42
        ctx.set_source_rgba(1.0, 0.82, 0.32, max(0.0, 1.0 - sp * 1.6))
        ctx.set_line_width(4.0)
        for ang_i in range(8):
            ang = ang_i * (math.tau / 8.0) + 0.3
            r0 = 12 + sp * 95
            ctx.move_to(gate_lock_x + math.cos(ang) * (r0 * 0.5), gate_lock_y + math.sin(ang) * (r0 * 0.5))
            ctx.line_to(gate_lock_x + math.cos(ang) * r0, gate_lock_y + math.sin(ang) * r0)
        ctx.stroke()

        ctx.set_source_rgba(0.90, 0.94, 1.0, (1.0 - sp) * 0.55)
        ctx.set_line_width(3.0)
        ctx.arc(gate_lock_x, gate_lock_y, 30 + sp * 420, 0, math.tau)
        ctx.stroke()

    ctx.restore()
    _draw_vignette_and_grain(ctx, 0.62)


def shot_apoc_z12_backpack_grab_cliff(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P2 Cena 6 (GANCHO PARTE 3): O portão sobe um palmo, mas um infectado agarra a mochila dele por trás!"""
    zoom = 1.08 + 0.18 * prog
    shake_x = math.sin(t * 38.0) * 6.5 * min(1.0, prog * 1.8)
    floor_y = 1435.0
    cam_x = 135.0

    ctx.save()
    ctx.translate(W * 0.55 + shake_x, H * 0.62)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.55, -H * 0.62)

    _draw_underground_garage_g2(
        ctx, cam_x=cam_x, floor_y=floor_y, t=t,
        show_chute_and_dumpster=False, show_gate=True,
        gate_lift_px=155.0 + 45.0 * prog,
        chain_intact=False,
        hazard_amber_on=True,
    )

    # Mais infectados correndo no fundo da garagem
    for z_bg in (155, 255):
        _draw_infected_zombie(
            ctx, x=z_bg + 120 * prog, foot_y=floor_y + 8, scale=0.79,
            facing=1, lunge=True, shadow_mode=True, t=t, seed=z_bg,
        )

    # Protagonista tentando avançar pro vão do portão, mas sendo puxado para trás!
    pull_back = max(0.0, (prog - 0.30) * 55.0)
    hero_x = 485 - pull_back
    _draw_survivor_hero(
        ctx,
        x=hero_x,
        foot_y=floor_y + 18,
        scale=0.84,
        facing=1,
        pose="rush_out",
        emotion="terrified",
        t=t,
        has_backpack=True,
        has_crowbar=True,
        scraped_arm=True,
        look_offset=-9.0,
    )

    # Infectado pálido colado atrás dele cravando a mão na mochila marrom!
    grab_x = hero_x - 128 + min(26.0, prog * 45.0)
    _draw_infected_zombie(
        ctx,
        x=grab_x,
        foot_y=floor_y + 20,
        scale=0.84,
        facing=1,
        lunge=False,
        shadow_mode=False,
        t=t,
        seed=0,
    )
    # Braço estendido em destaque agarrando diretamente a alça/bolso da mochila!
    ctx.set_source_rgb(0.52, 0.58, 0.50)
    ctx.set_line_width(15.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(grab_x + 22, floor_y - 275)
    ctx.line_to(hero_x - 42, floor_y - 268)
    ctx.stroke()
    # Dedos/garras cravados na lona da mochila
    ctx.set_source_rgb(0.62, 0.68, 0.60)
    for fy_off in (-8, 0, 8):
        _rounded_rect(ctx, hero_x - 46, floor_y - 272 + fy_off, 18, 6, 3)
    ctx.fill()

    ctx.restore()

    _draw_tactical_hud_tag(ctx, "ALERTA CRÍTICO • SUBSOLO G2", "CONTINUA NA PARTE 3...", alert=True, t=t)
    _draw_vignette_and_grain(ctx, 0.66)


# ==============================================================================
# PARTES 3 E 4: PERSONAGENS RECORRENTES, CENÁRIOS (FARMÁCIA & METRÔ) E 12 SHOTS
# ==============================================================================

def _draw_helena_survivor(
    ctx: cairo.Context,
    x: float,
    foot_y: float,
    scale: float = 0.80,
    facing: int = 1,
    pose: str = "stand_watch",
    emotion: str = "tense",
    t: float = 0.0,
    aiming_flare: bool = False,
    holding_flare_low: bool = False,
    holding_map: bool = False,
    look_offset: float = 0.0,
) -> None:
    """Sobrevivente recorrente Helena (jaqueta impermeável amarela e rabo de cavalo)."""
    eff_pose = "point_argue" if aiming_flare else ("read_paper" if holding_map else pose)
    _draw_stylized_rig(
        ctx,
        x=x,
        foot_y=foot_y,
        scale=scale,
        facing=facing,
        coat_rgb=(0.88, 0.68, 0.14),
        pants_rgb=(0.13, 0.15, 0.19),
        hair_rgb=(0.18, 0.12, 0.09),
        skin_rgb=(0.91, 0.76, 0.64),
        hair_style="ponytail",
        pose=eff_pose,
        emotion=emotion,
        t=t,
        look_offset=look_offset,
        outfit_style="jacket",
        is_female=True,
    )
    ctx.save()
    ctx.translate(x, foot_y)
    ctx.scale(scale * facing, scale)
    if aiming_flare:
        # Sinalizador vermelho apontado horizontalmente na ponta do braço estendido
        ctx.set_source_rgb(0.84, 0.18, 0.16)
        _rounded_rect(ctx, 134, -326, 44, 16, 4)
        _rounded_rect(ctx, 132, -314, 14, 24, 4)
        ctx.fill()
        ctx.set_source_rgb(0.18, 0.19, 0.22)
        _rounded_rect(ctx, 168, -324, 12, 12, 2)
        ctx.fill()
    elif holding_flare_low:
        ctx.set_source_rgb(0.84, 0.18, 0.16)
        _rounded_rect(ctx, 32, -218, 34, 14, 4)
        ctx.fill()
    elif holding_map:
        ctx.set_source_rgb(0.92, 0.90, 0.82)
        _rounded_rect(ctx, 44, -304, 62, 46, 5)
        ctx.fill()
        ctx.set_source_rgb(0.22, 0.56, 0.86)
        ctx.set_line_width(3.0)
        ctx.move_to(52, -288)
        ctx.line_to(98, -274)
        ctx.stroke()
    ctx.restore()


def _draw_boy_survivor(
    ctx: cairo.Context,
    x: float,
    foot_y: float,
    scale: float = 0.54,
    facing: int = 1,
    pose: str = "stand_watch",
    emotion: str = "terrified",
    t: float = 0.0,
    look_offset: float = 0.0,
) -> None:
    """Garotinho sobrevivente protegido por Helena (~260px = escala infantil)."""
    _draw_stylized_rig(
        ctx,
        x=x,
        foot_y=foot_y,
        scale=scale,
        facing=facing,
        coat_rgb=(0.24, 0.38, 0.54),
        pants_rgb=(0.12, 0.14, 0.18),
        hair_rgb=(0.16, 0.12, 0.10),
        skin_rgb=(0.90, 0.74, 0.61),
        hair_style="short",
        pose=pose,
        emotion=emotion,
        t=t,
        look_offset=look_offset,
        outfit_style="hoodie",
    )


def _draw_rain_streaks(ctx: cairo.Context, t: float, intensity: int = 34) -> None:
    """Chuva fina diagonal e poças sutis na rua asfaltada."""
    ctx.save()
    ctx.set_source_rgba(0.66, 0.82, 0.98, 0.28)
    ctx.set_line_width(2.0)
    for ri in range(intensity):
        rx = (ri * 97 + t * 140) % (W + 120) - 60
        ry = (ri * 173 + t * 680) % (H - 120)
        ctx.move_to(rx, ry)
        ctx.line_to(rx - 14, ry + 42)
    ctx.stroke()
    ctx.restore()


def _draw_ransacked_pharmacy(
    ctx: cairo.Context, cam_x: float, floor_y: float, t: float, mode: str = "interior", fire_glow: float = 0.0
) -> None:
    """Cenário unificado da farmácia de esquina (entrada com grade torta ou interior saqueado)."""
    if mode == "exterior_entry":
        sky = cairo.LinearGradient(0, 0, 0, floor_y)
        sky.add_color_stop_rgb(0.0, 0.02, 0.04, 0.08)
        sky.add_color_stop_rgb(1.0, 0.07, 0.11, 0.18)
        ctx.set_source(sky)
        ctx.rectangle(-120, 0, W + 240, floor_y)
        ctx.fill()

        # Fachada escura de farmácia de esquina (x=210..1080)
        fx = 220 - cam_x * 0.55
        ctx.set_source_rgb(0.14, 0.16, 0.20)
        ctx.rectangle(fx, floor_y - 760, 880, 760)
        ctx.fill()
        # Marquise e letreiro verde falhando
        ctx.set_source_rgb(0.08, 0.22, 0.17)
        _rounded_rect(ctx, fx - 16, floor_y - 680, 880, 96, 8)
        ctx.fill()
        flick = 0.25 if math.sin(t * 21.0) > 0.72 else 0.92
        ctx.set_source_rgba(0.18, 0.84, 0.54, flick)
        _rounded_rect(ctx, fx + 44, floor_y - 655, 42, 42, 6)
        ctx.fill()
        ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(34)
        ctx.move_to(fx + 106, floor_y - 622)
        ctx.show_text("FARMÁCIA 24H")

        # Interior escuro visível atrás da porta + grade metálica torta entreaberta
        dx = fx + 120
        ctx.set_source_rgb(0.04, 0.05, 0.07)
        _rounded_rect(ctx, dx, floor_y - 510, 460, 510, 6)
        ctx.fill()
        # Prateleiras reviradas visíveis no breu interno
        ctx.set_source_rgb(0.11, 0.13, 0.16)
        for sh_i in range(3):
            ctx.rectangle(dx + 60, floor_y - 380 + sh_i * 110, 320, 14)
        ctx.fill()

        # Grade de enrolar torta erguida à esquerda (~205px de vão para agachar)
        ctx.save()
        ctx.translate(dx, floor_y - 510)
        ctx.rotate(-0.08)
        ctx.set_source_rgb(0.24, 0.27, 0.32)
        _rounded_rect(ctx, -6, 0, 472, 315, 6)
        ctx.fill()
        ctx.set_source_rgba(0.08, 0.10, 0.13, 0.65)
        for slat_y in range(28, 305, 32):
            ctx.rectangle(4, slat_y, 452, 6)
        ctx.fill()
        ctx.restore()

        # Calçada molhada + asfalto
        ctx.set_source_rgb(0.12, 0.14, 0.18)
        ctx.rectangle(-120, floor_y, W + 240, 78)
        ctx.fill()
        ctx.set_source_rgb(0.05, 0.06, 0.09)
        ctx.rectangle(-120, floor_y + 78, W + 240, H - floor_y)
        ctx.fill()
        return

    # Modo interior saqueado
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.06, 0.07, 0.09)
    wall.add_color_stop_rgb(1.0, 0.12, 0.13, 0.16)
    ctx.set_source(wall)
    ctx.rectangle(-140, 0, W + 280, floor_y)
    ctx.fill()

    # Vitrine frontal larga à direita (deixa entrar luar frio ou clarão de fogo!)
    wx = 490 - cam_x * 0.48
    wy, ww, wh = 560.0, 530.0, 530.0
    sky = cairo.LinearGradient(wx, wy, wx, wy + wh)
    if fire_glow > 0.1:
        sky.add_color_stop_rgb(0.0, 0.18 * fire_glow, 0.06, 0.04)
        sky.add_color_stop_rgb(0.6, 0.65 * fire_glow, 0.22 * fire_glow, 0.06)
        sky.add_color_stop_rgb(1.0, 0.92 * fire_glow, 0.42 * fire_glow, 0.10)
    else:
        sky.add_color_stop_rgb(0.0, 0.03, 0.05, 0.10)
        sky.add_color_stop_rgb(1.0, 0.09, 0.13, 0.22)
    ctx.set_source(sky)
    _rounded_rect(ctx, wx, wy, ww, wh, 8)
    ctx.fill()
    ctx.set_source_rgb(0.16, 0.18, 0.22)
    ctx.set_line_width(12.0)
    _rounded_rect(ctx, wx, wy, ww, wh, 8)
    ctx.stroke()

    # Gôndola caída ao fundo + prateleira esquerda
    gx_s = 70 - cam_x * 0.56
    ctx.set_source_rgb(0.16, 0.18, 0.22)
    _rounded_rect(ctx, gx_s, floor_y - 430, 210, 430, 6)
    ctx.fill()
    for si in range(3):
        ctx.set_source_rgb(0.11, 0.12, 0.15)
        ctx.rectangle(gx_s + 12, floor_y - 360 + si * 105, 186, 16)
    ctx.fill()

    # Balcão branco da farmácia ao centro (195px de altura com cruz verde)
    cx_c = 385 - cam_x * 0.60
    ctx.set_source_rgb(0.74, 0.78, 0.80)
    _rounded_rect(ctx, cx_c, floor_y - 195, 290, 195, 8)
    ctx.fill()
    ctx.set_source_rgb(0.16, 0.56, 0.36)
    ctx.rectangle(cx_c + 125, floor_y - 125, 40, 14)
    ctx.rectangle(cx_c + 138, floor_y - 138, 14, 40)
    ctx.fill()

    # Piso de ladrilho + cacos/frascos espalhados
    ctx.set_source_rgb(0.13, 0.14, 0.17)
    ctx.rectangle(-140, floor_y, W + 280, H - floor_y + 140)
    ctx.fill()
    for pi in range(7):
        px_b = 140 + pi * 115 - cam_x * 0.65
        ctx.set_source_rgb(0.84, 0.86, 0.90) if pi % 2 == 0 else ctx.set_source_rgb(0.24, 0.58, 0.78)
        _rounded_rect(ctx, px_b, floor_y + 18 + (pi % 3) * 14, 18, 24, 4)
    ctx.fill()

    if fire_glow > 0.1:
        fg = cairo.RadialGradient(wx + ww * 0.5, wy + wh * 0.65, 20, wx + ww * 0.3, floor_y, 580)
        fg.add_color_stop_rgba(0.0, 1.0, 0.44, 0.12, 0.34 * fire_glow)
        fg.add_color_stop_rgba(1.0, 1.0, 0.44, 0.12, 0.0)
        ctx.set_source(fg)
        ctx.rectangle(-140, 320, W + 280, H - 320)
        ctx.fill()


def _draw_subway_tunnel(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    t: float,
    show_overhead_hatch: bool = False,
    show_barricade: bool = False,
    crate_open: float = 0.0,
) -> None:
    """Túnel subterrâneo abobadado do metrô com trilhos, dormentes e barricada militar."""
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.03, 0.04, 0.06)
    wall.add_color_stop_rgb(1.0, 0.08, 0.10, 0.13)
    ctx.set_source(wall)
    ctx.rectangle(-160, 0, W + 320, floor_y)
    ctx.fill()

    # Arcos estruturais de concreto e faixa azul da estação ao fundo
    ctx.set_source_rgb(0.11, 0.24, 0.42)
    ctx.rectangle(-160, floor_y - 470, W + 320, 32)
    ctx.fill()
    for ri in range(6):
        rx = -90 + ri * 280 - (cam_x * 0.55) % 280
        ctx.set_source_rgb(0.11, 0.13, 0.16)
        _rounded_rect(ctx, rx, 240, 36, floor_y - 240, 6)
        ctx.fill()

    # Escotilha de manutenção no teto + escada fixa (Shot 21)
    if show_overhead_hatch:
        hx = 535 - cam_x * 0.55
        ctx.set_source_rgb(0.18, 0.20, 0.24)
        _rounded_rect(ctx, hx - 95, 420, 190, 44, 8)
        ctx.fill()
        ctx.set_source_rgb(0.28, 0.30, 0.35)
        ctx.rectangle(hx - 36, 464, 72, 14)
        ctx.fill()
        # Escada de ferro vertical
        ctx.set_source_rgb(0.30, 0.32, 0.36)
        ctx.rectangle(hx - 48, 464, 10, floor_y - 464)
        ctx.rectangle(hx + 38, 464, 10, floor_y - 464)
        for ry_l in range(520, int(floor_y), 74):
            ctx.rectangle(hx - 48, ry_l, 96, 8)
        ctx.fill()

    # Brita escura, dormentes de madeira e trilhos metálicos do metrô
    ctx.set_source_rgb(0.06, 0.07, 0.09)
    ctx.rectangle(-160, floor_y, W + 320, H - floor_y + 140)
    ctx.fill()
    ctx.set_source_rgb(0.15, 0.11, 0.09)
    for di in range(-2, 16):
        dx_s = di * 95 - (cam_x * 0.65) % 95
        _rounded_rect(ctx, dx_s, floor_y + 18, 46, 22, 3)
    ctx.fill()
    ctx.set_source_rgb(0.40, 0.44, 0.50)
    ctx.rectangle(-160, floor_y + 8, W + 320, 10)
    ctx.rectangle(-160, floor_y + 38, W + 320, 12)
    ctx.fill()

    # Barricada militar abandonada + caixas verdes lacradas ("BIO-04")
    if show_barricade:
        bx_m = 635 - cam_x * 0.62
        # Sacos de areia empilhados
        for row_s in range(3):
            for col_s in range(3):
                ctx.set_source_rgb(0.28, 0.25, 0.19)
                _rounded_rect(ctx, bx_m + 145 + col_s * 68 - row_s * 8, floor_y - 42 - row_s * 34, 72, 36, 12)
        ctx.fill()
        # Cavalete zebrado amarelo/preto
        ctx.set_source_rgb(0.84, 0.66, 0.14)
        _rounded_rect(ctx, bx_m + 130, floor_y - 195, 220, 28, 5)
        ctx.fill()
        ctx.set_source_rgb(0.08, 0.08, 0.10)
        for st_x in range(int(bx_m + 145), int(bx_m + 335), 42):
            ctx.rectangle(st_x, floor_y - 195, 20, 28)
        ctx.fill()
        # Caixas militares oliva-escuro (frente = x=bx_m, abrindo quando crate_open > 0)
        ctx.set_source_rgb(0.18, 0.26, 0.17)
        _rounded_rect(ctx, bx_m - 20, floor_y - 128, 205, 128, 8)
        _rounded_rect(ctx, bx_m + 165, floor_y - 245, 165, 115, 8)
        ctx.fill()
        if crate_open > 0.02:
            # Luz verde tóxica saindo da caixa militar aberta!
            cg = cairo.RadialGradient(bx_m + 80, floor_y - 130, 12, bx_m + 80, floor_y - 170, 390)
            cg.add_color_stop_rgba(0.0, 0.22, 1.0, 0.48, 0.62 * crate_open)
            cg.add_color_stop_rgba(1.0, 0.22, 1.0, 0.48, 0.0)
            ctx.set_source(cg)
            ctx.arc(bx_m + 80, floor_y - 170, 390, 0, math.tau)
            ctx.fill()
            ctx.save()
            ctx.translate(bx_m - 16, floor_y - 128)
            ctx.rotate(-0.55 * crate_open)
            ctx.set_source_rgb(0.22, 0.31, 0.20)
            _rounded_rect(ctx, 0, -24, 200, 22, 5)
            ctx.fill()
            ctx.restore()


# --- 6 SHOTS CURADOS DA PARTE 3 (apoc_z13 .. apoc_z18) ---

def shot_apoc_z13_drop_pack_gate_roll(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P3 Cena 1: Solta a mochila para os infectados atrás da grade e rola para a rua chuvosa."""
    floor_y = 1435.0
    cam_x = -20.0 + 95.0 * prog
    gate_lift = max(58.0, 215.0 * (1.0 - prog * 0.72))

    _draw_underground_garage_g2(
        ctx, cam_x=cam_x, floor_y=floor_y, t=t,
        show_chute_and_dumpster=False, show_gate=True,
        gate_lift_px=gate_lift, chain_intact=False, hazard_amber_on=False,
    )
    # Mochila marrom solta na mão dos infectados atrás do portão
    px_drop = 385 - cam_x * 0.55
    ctx.set_source_rgb(0.36, 0.23, 0.14)
    _rounded_rect(ctx, px_drop, floor_y - 96, 62, 82, 14)
    ctx.fill()
    for zi, zx in enumerate((195, 290, 385)):
        _draw_infected_zombie(
            ctx, x=zx - cam_x * 0.55, foot_y=floor_y + 8, scale=0.80,
            facing=1, lunge=(zi == 2), shadow_mode=(zi == 0), t=t, seed=zi + 1,
        )
    # Protagonista já SEM mochila deslizando sob o portão fechado para a rua!
    hx = 480 + 335 * min(1.0, prog * 1.15) - cam_x * 0.45
    _draw_survivor_hero(
        ctx, x=hx, foot_y=floor_y + 20, scale=0.82, facing=1,
        pose="crouch_hide" if prog < 0.58 else "rush_out",
        emotion="terrified", t=t,
        has_backpack=False, has_crowbar=True, scraped_arm=True,
    )
    _draw_rain_streaks(ctx, t, intensity=28)
    _draw_vignette_and_grain(ctx, 0.60)


def shot_apoc_z14_rain_street_no_supplies(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P3 Cena 2: Na rua sob chuva fina olhando para a garagem; perdeu água e rádio na mochila."""
    floor_y = 1435.0
    cam_x = -25.0 + 40.0 * prog

    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    sky.add_color_stop_rgb(0.0, 0.02, 0.04, 0.08)
    sky.add_color_stop_rgb(1.0, 0.08, 0.12, 0.20)
    ctx.set_source(sky)
    ctx.rectangle(-120, 0, W + 240, floor_y)
    ctx.fill()

    # Fachada lateral com o portão da garagem fechado atrás dele à esquerda
    ctx.set_source_rgb(0.13, 0.15, 0.19)
    ctx.rectangle(-80, floor_y - 680, 470 - cam_x * 0.5, 680)
    ctx.fill()
    ctx.set_source_rgb(0.22, 0.24, 0.28)
    _rounded_rect(ctx, 30 - cam_x * 0.5, floor_y - 470, 310, 470, 6)
    ctx.fill()
    ctx.set_source_rgb(0.11, 0.13, 0.16)
    ctx.rectangle(-120, floor_y, W + 240, 82)
    ctx.fill()
    ctx.set_source_rgb(0.05, 0.06, 0.09)
    ctx.rectangle(-120, floor_y + 82, W + 240, H - floor_y)
    ctx.fill()

    _draw_survivor_hero(
        ctx, x=645 - cam_x * 0.6, foot_y=floor_y + 22, scale=0.82, facing=-1,
        pose="stand_watch", emotion="tense", t=t,
        has_backpack=False, has_crowbar=True, scraped_arm=True,
    )

    # Callout diegético mostrando a mochila perdida lá dentro (água + rádio cortados)
    cx_i, cy_i = 345.0, 680.0
    ctx.set_source_rgba(0.07, 0.09, 0.13, 0.88)
    ctx.arc(cx_i, cy_i, 86, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgba(0.92, 0.28, 0.26, 0.90)
    ctx.set_line_width(4.0)
    ctx.arc(cx_i, cy_i, 86, 0, math.tau)
    ctx.stroke()
    ctx.set_source_rgb(0.36, 0.23, 0.14)
    _rounded_rect(ctx, cx_i - 36, cy_i - 38, 42, 68, 8)
    ctx.fill()
    ctx.set_source_rgb(0.30, 0.72, 0.98)
    _rounded_rect(ctx, cx_i + 14, cy_i - 22, 22, 46, 5)
    ctx.fill()
    ctx.set_source_rgba(0.96, 0.24, 0.24, 0.94)
    ctx.set_line_width(6.0)
    ctx.move_to(cx_i - 52, cy_i + 48)
    ctx.line_to(cx_i + 52, cy_i - 48)
    ctx.stroke()

    _draw_rain_streaks(ctx, t, intensity=34)
    _draw_tactical_hud_tag(ctx, "DIA 2 • RUA CHUVOSA", "MOCHILA PERDIDA • SEM ÁGUA", alert=False, t=t)
    _draw_vignette_and_grain(ctx, 0.58)


def shot_apoc_z15_pharmacy_sneak_entry(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P3 Cena 3: Entra agachado sob a grade torta da farmácia saqueada de esquina."""
    floor_y = 1435.0
    cam_x = -30.0 + 75.0 * prog
    _draw_ransacked_pharmacy(ctx, cam_x=cam_x, floor_y=floor_y, t=t, mode="exterior_entry")

    hx = 185 + 375 * min(1.0, prog * 1.1) - cam_x * 0.55
    _draw_survivor_hero(
        ctx, x=hx, foot_y=floor_y + 20, scale=0.82, facing=1,
        pose="crouch_hide" if prog < 0.65 else "walk",
        emotion="uneasy", t=t,
        has_backpack=False, has_crowbar=True, scraped_arm=True,
    )
    _draw_rain_streaks(ctx, t, intensity=28)
    _draw_tactical_hud_tag(ctx, "DIA 2 • 4 QUADRAS ADIANTE", "FARMÁCIA SAQUEADA", alert=False, t=t)
    _draw_vignette_and_grain(ctx, 0.58)


def shot_apoc_z16_counter_loot_click(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P3 Cena 4: Encontra gaze e 2 garrafas d'água atrás do balcão até ouvir um engatilhar nas costas!"""
    zoom = 1.04 + 0.13 * prog
    floor_y = 1435.0
    cam_x = 15.0 + 35.0 * prog

    ctx.save()
    ctx.translate(W * 0.5, H * 0.58)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.5, -H * 0.58)

    _draw_ransacked_pharmacy(ctx, cam_x=cam_x, floor_y=floor_y, t=t, mode="interior")
    # Duas garrafas d'água e caixa de gaze no topo do balcão
    cx_b = 385 - cam_x * 0.60
    ctx.set_source_rgb(0.28, 0.72, 0.96)
    _rounded_rect(ctx, cx_b + 88, floor_y - 242, 22, 46, 5)
    _rounded_rect(ctx, cx_b + 118, floor_y - 242, 22, 46, 5)
    ctx.fill()
    ctx.set_source_rgb(0.92, 0.94, 0.96)
    _rounded_rect(ctx, cx_b + 150, floor_y - 224, 46, 28, 4)
    ctx.fill()

    froze = prog >= 0.52
    _draw_survivor_hero(
        ctx, x=485 - cam_x * 0.60, foot_y=floor_y + 18, scale=0.82, facing=1,
        pose="crouch_hide" if not froze else "stand_watch",
        emotion="uneasy" if not froze else "terrified",
        t=t, has_backpack=False, has_crowbar=True, scraped_arm=True,
        look_offset=-7.0 if froze else 0.0,
    )

    # Cano do sinalizador entrando pela esquerda + anéis sonoros do engatilhar seco!
    if froze:
        gun_p = min(1.0, (prog - 0.52) / 0.22)
        gx_f = 155 + 115 * gun_p
        gy_f = floor_y - 295
        ctx.set_source_rgb(0.18, 0.14, 0.12)
        _rounded_rect(ctx, gx_f - 95, gy_f - 10, 96, 22, 6)
        ctx.fill()
        ctx.set_source_rgb(0.84, 0.18, 0.16)
        _rounded_rect(ctx, gx_f, gy_f - 12, 46, 18, 4)
        ctx.fill()
        pulse = (t * 2.8) % 1.0
        ctx.set_source_rgba(1.0, 0.88, 0.42, (1.0 - pulse) * 0.75)
        ctx.set_line_width(3.5)
        ctx.arc(gx_f + 35, gy_f - 3, 16 + pulse * 68, -0.5 * math.pi, 0.5 * math.pi)
        ctx.stroke()

    ctx.restore()
    _draw_tactical_hud_tag(ctx, "BALCÃO DA FARMÁCIA", "ÁGUA E REMÉDIOS" if not froze else "PERIGO NAS COSTAS!", alert=froze, t=t)
    _draw_vignette_and_grain(ctx, 0.62)


def shot_apoc_z17_helena_flare_standoff(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P3 Cena 5: Helena aponta o sinalizador para ele protegendo o garotinho atrás da prateleira."""
    floor_y = 1435.0
    cam_x = -20.0 + 35.0 * prog
    _draw_ransacked_pharmacy(ctx, cam_x=cam_x, floor_y=floor_y, t=t, mode="interior")

    _draw_boy_survivor(ctx, x=205 - cam_x * 0.62, foot_y=floor_y + 18, scale=0.54, facing=1, emotion="terrified", t=t)
    _draw_helena_survivor(
        ctx, x=340 - cam_x * 0.60, foot_y=floor_y + 20, scale=0.80, facing=1,
        emotion="angry", t=t, aiming_flare=True,
    )
    _draw_survivor_hero(
        ctx, x=755 - cam_x * 0.60, foot_y=floor_y + 20, scale=0.82, facing=-1,
        pose="step_back", emotion="shocked", t=t,
        has_backpack=False, has_crowbar=True, scraped_arm=True,
    )
    _draw_tactical_hud_tag(ctx, "NOVOS SOBREVIVENTES", "HELENA & O GAROTO", alert=False, t=t)
    _draw_vignette_and_grain(ctx, 0.58)


def shot_apoc_z18_truck_explosion_cliff(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P3 Cena 6 (GANCHO PARTE 4): Caminhão explode no poste lá fora atraindo toda a rua para a farmácia!"""
    boom = prog >= 0.16
    shake_x = math.sin(t * 42.0) * 9.0 * max(0.0, 1.0 - (prog - 0.16) * 1.8) if boom else 0.0
    floor_y = 1435.0
    cam_x = 40.0

    ctx.save()
    ctx.translate(shake_x, 0)
    _draw_ransacked_pharmacy(ctx, cam_x=cam_x, floor_y=floor_y, t=t, mode="interior", fire_glow=1.0 if boom else 0.1)

    # Dentro da vitrine da direita: caminhão desgovernado colidindo no poste + bola de fogo!
    wx, wy, ww, wh = 490 - cam_x * 0.48, 560.0, 530.0, 530.0
    ctx.save()
    _rounded_rect(ctx, wx, wy, ww, wh, 8)
    ctx.clip()
    # Poste inclinado + cabine de caminhão em escala realista fora da loja
    ctx.set_source_rgb(0.20, 0.22, 0.26)
    ctx.rectangle(wx + 375, wy + 70, 16, wh - 70)
    ctx.fill()
    ctx.set_source_rgb(0.28, 0.30, 0.36)
    _rounded_rect(ctx, wx + 95, wy + 185, 290, 225, 16)
    ctx.fill()
    ctx.set_source_rgb(0.06, 0.07, 0.09)
    ctx.arc(wx + 165, wy + 425, 58, 0, math.tau)
    ctx.arc(wx + 325, wy + 425, 58, 0, math.tau)
    ctx.fill()
    if boom:
        fl = 0.85 + 0.15 * math.sin(t * 18.0)
        ex = cairo.RadialGradient(wx + 365, wy + 290, 20, wx + 365, wy + 290, 260 * fl)
        ex.add_color_stop_rgba(0.0, 1.0, 0.96, 0.65, 0.98)
        ex.add_color_stop_rgba(0.45, 1.0, 0.48, 0.10, 0.90)
        ex.add_color_stop_rgba(1.0, 0.85, 0.14, 0.06, 0.0)
        ctx.set_source(ex)
        ctx.arc(wx + 365, wy + 290, 260 * fl, 0, math.tau)
        ctx.fill()
    ctx.restore()

    _draw_boy_survivor(ctx, x=155, foot_y=floor_y + 18, scale=0.54, facing=1, emotion="terrified", t=t)
    _draw_helena_survivor(ctx, x=265, foot_y=floor_y + 20, scale=0.80, facing=1, emotion="shocked", t=t, holding_flare_low=True)
    _draw_survivor_hero(
        ctx, x=450, foot_y=floor_y + 20, scale=0.82, facing=1,
        pose="step_back", emotion="terrified", t=t,
        has_backpack=False, has_crowbar=True, scraped_arm=True,
    )
    if boom:
        _draw_embers_and_ash(ctx, particles, t)
    ctx.restore()
    _draw_tactical_hud_tag(ctx, "EXPLOSÃO NA AVENIDA!", "CONTINUA NA PARTE 4...", alert=True, t=t)
    _draw_vignette_and_grain(ctx, 0.64)


# --- 6 SHOTS CURADOS DA PARTE 4 (apoc_z19 .. apoc_z24) ---

def shot_apoc_z19_pharmacy_fire_alliance(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P4 Cena 1: Chamas lá fora e infectados avançando; o herói grita propondo aliança para Helena!"""
    floor_y = 1435.0
    cam_x = -15.0 + 35.0 * prog
    _draw_ransacked_pharmacy(ctx, cam_x=cam_x, floor_y=floor_y, t=t, mode="interior", fire_glow=1.0)

    # Silhuetas de infectados correndo diante da vitrine em chamas
    for zi, zx in enumerate((650, 790, 920)):
        _draw_infected_zombie(
            ctx, x=zx - 110 * prog, foot_y=1092, scale=0.68,
            facing=-1, lunge=True, shadow_mode=True, t=t, seed=zi,
        )

    _draw_boy_survivor(ctx, x=185 - cam_x * 0.55, foot_y=floor_y + 18, scale=0.54, facing=1, emotion="terrified", t=t)
    _draw_helena_survivor(
        ctx, x=305 - cam_x * 0.55, foot_y=floor_y + 20, scale=0.80, facing=1,
        pose="talk_gesture", emotion="tense", t=t, holding_flare_low=True,
    )
    _draw_survivor_hero(
        ctx, x=565 - cam_x * 0.55, foot_y=floor_y + 20, scale=0.82, facing=-1,
        pose="point_argue", emotion="angry", t=t,
        has_backpack=False, has_crowbar=True, scraped_arm=True,
    )
    _draw_embers_and_ash(ctx, particles, t)
    _draw_vignette_and_grain(ctx, 0.62)


def shot_apoc_z20_hatch_ladder_descent(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P4 Cena 2: Corte em dois níveis mostrando o alçapão nos fundos e a descida para a galeria pluvial."""
    upper_y = 1085.0
    cam_x = -20.0 + 50.0 * prog

    # Fundo superior (fundos da farmácia com fumaça laranja vindo da direita)
    ctx.set_source_rgb(0.08, 0.09, 0.11)
    ctx.rectangle(-120, 0, W + 240, upper_y)
    ctx.fill()
    fg = cairo.LinearGradient(W, 750, 620, upper_y)
    fg.add_color_stop_rgba(0.0, 1.0, 0.44, 0.12, 0.42)
    fg.add_color_stop_rgba(1.0, 1.0, 0.44, 0.12, 0.0)
    ctx.set_source(fg)
    ctx.rectangle(420, 480, W - 420, upper_y - 480)
    ctx.fill()

    # Subsolo abaixo (galeria pluvial escura de tijolos)
    ctx.set_source_rgb(0.04, 0.05, 0.07)
    ctx.rectangle(-120, upper_y, W + 240, H - upper_y)
    ctx.fill()
    ctx.set_source_rgb(0.14, 0.15, 0.18)
    ctx.rectangle(-120, upper_y - 18, 560 - cam_x * 0.5, 36)
    ctx.rectangle(640 - cam_x * 0.5, upper_y - 18, W, 36)
    ctx.fill()

    # Tampa de ferro aberta + escada vertical descendo pro túnel
    hx = 540 - cam_x * 0.5
    ctx.set_source_rgb(0.24, 0.26, 0.30)
    _rounded_rect(ctx, hx - 115, upper_y - 135, 22, 135, 4)
    ctx.fill()
    ctx.set_source_rgb(0.32, 0.34, 0.38)
    ctx.rectangle(hx - 48, upper_y, 10, 680)
    ctx.rectangle(hx + 38, upper_y, 10, 680)
    for ry_l in range(int(upper_y) + 45, int(upper_y) + 660, 74):
        ctx.rectangle(hx - 48, ry_l, 96, 8)
    ctx.fill()

    # Garotinho descendo pela escada enquanto Helena orienta e o herói cobre a retaguarda
    _draw_boy_survivor(
        ctx, x=hx, foot_y=upper_y + 210 + 185 * prog, scale=0.54,
        facing=-1, pose="walk", emotion="tense", t=t,
    )
    _draw_helena_survivor(
        ctx, x=hx - 205, foot_y=upper_y + 12, scale=0.80, facing=1,
        pose="point_argue", emotion="tense", t=t, holding_flare_low=True,
    )
    _draw_survivor_hero(
        ctx, x=hx + 225, foot_y=upper_y + 12, scale=0.82, facing=-1,
        pose="stand_watch", emotion="tense", t=t,
        has_backpack=False, has_crowbar=True, crowbar_raised=True, scraped_arm=True, look_offset=6.0,
    )
    _draw_tactical_hud_tag(ctx, "FUNDOS DA FARMÁCIA", "DESCIDA P/ GALERIA PLUVIAL", alert=False, t=t)
    _draw_vignette_and_grain(ctx, 0.60)


def shot_apoc_z21_subway_hatch_lock(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P4 Cena 3: Tranca a escotilha de ferro no teto do metrô quando a vitrine estilhaça acima!"""
    shatter = prog >= 0.36
    shake_x = math.sin(t * 42.0) * 6.5 * max(0.0, 1.0 - (prog - 0.36) * 2.5) if shatter else 0.0
    floor_y = 1435.0
    cam_x = 20.0 * prog

    ctx.save()
    ctx.translate(shake_x, 0)
    _draw_subway_tunnel(ctx, cam_x=cam_x, floor_y=floor_y, t=t, show_overhead_hatch=True)

    # Helena protegendo o garoto nos trilhos lá embaixo
    _draw_boy_survivor(ctx, x=235 - cam_x * 0.5, foot_y=floor_y + 18, scale=0.54, facing=1, emotion="terrified", t=t)
    _draw_helena_survivor(ctx, x=340 - cam_x * 0.5, foot_y=floor_y + 20, scale=0.80, facing=1, emotion="tense", t=t, holding_flare_low=True)

    # Herói no topo da escada travando a escotilha de ferro!
    hx = 535 - cam_x * 0.55
    _draw_survivor_hero(
        ctx, x=hx, foot_y=floor_y - 260, scale=0.80, facing=-1,
        pose="knock_door", emotion="tense" if not shatter else "shocked", t=t,
        has_backpack=False, has_crowbar=True, scraped_arm=True,
    )
    if shatter:
        sp = (prog - 0.36) / 0.64
        ctx.set_source_rgba(0.95, 0.56, 0.22, max(0.0, (1.0 - sp * 1.4) * 0.72))
        ctx.set_line_width(4.0)
        ctx.arc(hx, 445, 45 + sp * 240, 0, math.pi)
        ctx.stroke()
        ctx.set_source_rgba(0.75, 0.78, 0.84, 0.45 * (1.0 - sp))
        for di in range(12):
            ctx.arc(hx - 85 + di * 15, 480 + sp * (240 + (di % 4) * 55), 4.0, 0, math.tau)
        ctx.fill()
    ctx.restore()
    _draw_tactical_hud_tag(ctx, "TÚNEIS DO METRÔ", "ESCOTILHA SELADA" if shatter else "TRANCANDO O ACESSO...", alert=shatter, t=t)
    _draw_vignette_and_grain(ctx, 0.62)


def shot_apoc_z22_helena_subway_map(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P4 Cena 4: Ao redor da lanterna nos trilhos, Helena mostra a rota do metrô até o Hospital Central."""
    floor_y = 1435.0
    cam_x = -20.0 + 35.0 * prog
    _draw_subway_tunnel(ctx, cam_x=cam_x, floor_y=floor_y, t=t)

    # Caixote com lampião quente no centro dos trilhos
    lx = 520 - cam_x * 0.55
    ctx.set_source_rgb(0.28, 0.20, 0.14)
    _rounded_rect(ctx, lx - 48, floor_y - 72, 96, 72, 6)
    ctx.fill()
    glow = cairo.RadialGradient(lx, floor_y - 102, 8, lx, floor_y - 102, 260)
    glow.add_color_stop_rgba(0.0, 1.0, 0.84, 0.48, 0.52)
    glow.add_color_stop_rgba(1.0, 1.0, 0.84, 0.48, 0.0)
    ctx.set_source(glow)
    ctx.arc(lx, floor_y - 102, 260, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.96, 0.86, 0.52)
    _rounded_rect(ctx, lx - 14, floor_y - 118, 28, 44, 6)
    ctx.fill()

    _draw_boy_survivor(ctx, x=lx - 295, foot_y=floor_y + 18, scale=0.54, facing=1, emotion="uneasy", t=t)
    _draw_helena_survivor(
        ctx, x=lx - 155, foot_y=floor_y + 20, scale=0.80, facing=1,
        emotion="tense", t=t, holding_map=True,
    )
    _draw_survivor_hero(
        ctx, x=lx + 190, foot_y=floor_y + 20, scale=0.82, facing=-1,
        pose="stand_watch", emotion="uneasy", t=t,
        has_backpack=False, has_crowbar=True, scraped_arm=True,
    )

    # Cartão diegético do mapa subterrâneo rumo ao Hospital Central
    mx, my, mw, mh = 320.0, 650.0, 440.0, 210.0
    ctx.set_source_rgba(0.07, 0.10, 0.15, 0.90)
    _rounded_rect(ctx, mx, my, mw, mh, 16)
    ctx.fill()
    ctx.set_source_rgba(0.28, 0.68, 0.96, 0.85)
    ctx.set_line_width(3.0)
    _rounded_rect(ctx, mx, my, mw, mh, 16)
    ctx.stroke()
    ctx.set_line_width(6.0)
    ctx.move_to(mx + 46, my + 128)
    ctx.line_to(mx + 195, my + 82)
    ctx.line_to(mx + 382, my + 82)
    ctx.stroke()
    ctx.set_source_rgb(0.96, 0.34, 0.28)
    ctx.arc(mx + 382, my + 82, 11, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.94, 0.96, 0.98)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(20)
    ctx.move_to(mx + 38, my + 42)
    ctx.show_text("ROTA SUBTERRÂNEA • LINHA AZUL")
    ctx.set_font_size(18)
    ctx.move_to(mx + 225, my + 118)
    ctx.show_text("HOSPITAL CENTRAL (+)")

    _draw_tactical_hud_tag(ctx, "HELENA • MAPA DO METRÔ", "DESTINO: HOSPITAL CENTRAL", alert=False, t=t)
    _draw_vignette_and_grain(ctx, 0.56)


def shot_apoc_z23_abandoned_military_barricade(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P4 Cena 5: Caminham pelos trilhos e descobrem uma barricada militar abandonada cheia de caixas."""
    floor_y = 1435.0
    cam_x = -35.0 + 90.0 * prog
    _draw_subway_tunnel(ctx, cam_x=cam_x, floor_y=floor_y, t=t, show_barricade=True, crate_open=0.0)

    hx = 215 + 185 * prog - cam_x * 0.5
    _draw_helena_survivor(ctx, x=hx - 155, foot_y=floor_y + 20, scale=0.80, facing=1, pose="walk", emotion="uneasy", t=t, holding_flare_low=True)
    _draw_boy_survivor(ctx, x=hx - 85, foot_y=floor_y + 18, scale=0.54, facing=1, pose="walk", emotion="uneasy", t=t)
    _draw_survivor_hero(
        ctx, x=hx, foot_y=floor_y + 20, scale=0.82, facing=1,
        pose="walk", emotion="tense", t=t,
        has_backpack=False, has_crowbar=True, has_flashlight=True, scraped_arm=True,
    )
    _draw_tactical_hud_tag(ctx, "1 HORA PELOS TRILHOS", "BARRICADA MILITAR VAZIA", alert=False, t=t)
    _draw_vignette_and_grain(ctx, 0.60)


def shot_apoc_z24_military_crate_cliff(ctx: cairo.Context, prog: float, t: float, particles: np.ndarray) -> None:
    """P4 Cena 6 (GANCHO PARTE 5): Ao abrir a caixa lacrada, luz verde tóxica revela o perigo no túnel!"""
    zoom = 1.05 + 0.17 * prog
    floor_y = 1435.0
    cam_x = 35.0
    crate_open = max(0.0, min(1.0, (prog - 0.25) / 0.40))

    ctx.save()
    ctx.translate(W * 0.56, H * 0.62)
    ctx.scale(zoom, zoom)
    ctx.translate(-W * 0.56, -H * 0.62)

    _draw_subway_tunnel(ctx, cam_x=cam_x, floor_y=floor_y, t=t, show_barricade=True, crate_open=crate_open)

    # Raízes cinzentas orgânicas na borda escura do túnel à frente (presságio da Parte 5)
    ctx.set_source_rgba(0.42, 0.48, 0.44, 0.45 + 0.25 * crate_open)
    ctx.set_line_width(7.0)
    for vi in range(4):
        ctx.move_to(W - 60 + vi * 20, 460)
        ctx.curve_to(W - 140, 680 + vi * 50, W - 40, 880, W - 110, 1140)
    ctx.stroke()

    em = "tense" if crate_open < 0.2 else "terrified"
    _draw_boy_survivor(ctx, x=190, foot_y=floor_y + 18, scale=0.54, facing=1, emotion="terrified", t=t)
    _draw_helena_survivor(ctx, x=305, foot_y=floor_y + 20, scale=0.80, facing=1, emotion=em, t=t, holding_flare_low=True)
    _draw_survivor_hero(
        ctx, x=535 - 55 * crate_open, foot_y=floor_y + 20, scale=0.82, facing=1,
        pose="knock_door" if crate_open < 0.2 else "step_back",
        emotion=em, t=t, has_backpack=False, has_crowbar=True,
        crowbar_raised=crate_open >= 0.2, scraped_arm=True,
    )
    ctx.restore()
    _draw_tactical_hud_tag(ctx, "CAIXA MILITAR VIOLADA", "CONTINUA NA PARTE 5...", alert=True, t=t)
    _draw_vignette_and_grain(ctx, 0.64)


APOCALYPSE_ZUMBI_DISPATCH = {
    # Parte 1 (6 shots)
    "apoc_z01_balcony_ruins": shot_apoc_z01_balcony_ruins,
    "apoc_z02_door_tape_water": shot_apoc_z02_door_tape_water,
    "apoc_z03_radio_broadcast": shot_apoc_z03_radio_broadcast,
    "apoc_z04_stairwell_12f": shot_apoc_z04_stairwell_12f,
    "apoc_z05_breach_7f": shot_apoc_z05_breach_7f,
    "apoc_z06_glass_ambush_cliff": shot_apoc_z06_glass_ambush_cliff,
    # Parte 2 (6 shots)
    "apoc_z07_trash_chute_leap": shot_apoc_z07_trash_chute_leap,
    "apoc_z08_dumpster_landing": shot_apoc_z08_dumpster_landing,
    "apoc_z09_blinking_pickup": shot_apoc_z09_blinking_pickup,
    "apoc_z10_keys_and_chain": shot_apoc_z10_keys_and_chain,
    "apoc_z11_crowbar_snap_echo": shot_apoc_z11_crowbar_snap_echo,
    "apoc_z12_backpack_grab_cliff": shot_apoc_z12_backpack_grab_cliff,
    # Parte 3 (6 shots)
    "apoc_z13_drop_pack_gate_roll": shot_apoc_z13_drop_pack_gate_roll,
    "apoc_z14_rain_street_no_supplies": shot_apoc_z14_rain_street_no_supplies,
    "apoc_z15_pharmacy_sneak_entry": shot_apoc_z15_pharmacy_sneak_entry,
    "apoc_z16_counter_loot_click": shot_apoc_z16_counter_loot_click,
    "apoc_z17_helena_flare_standoff": shot_apoc_z17_helena_flare_standoff,
    "apoc_z18_truck_explosion_cliff": shot_apoc_z18_truck_explosion_cliff,
    # Parte 4 (6 shots)
    "apoc_z19_pharmacy_fire_alliance": shot_apoc_z19_pharmacy_fire_alliance,
    "apoc_z20_hatch_ladder_descent": shot_apoc_z20_hatch_ladder_descent,
    "apoc_z21_subway_hatch_lock": shot_apoc_z21_subway_hatch_lock,
    "apoc_z22_helena_subway_map": shot_apoc_z22_helena_subway_map,
    "apoc_z23_abandoned_military_barricade": shot_apoc_z23_abandoned_military_barricade,
    "apoc_z24_military_crate_cliff": shot_apoc_z24_military_crate_cliff,
}
