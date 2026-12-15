import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'time_punch_clock'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'cardboard_box_stack'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.is_emissive = True
        self.light_color = (1.0, 0.2, 0.1)
        s = scale

        self.parts = {}

        # 1. Main body (metal box mounted on wall)
        mb_body = PropMeshBuilder()
        # Dimensões: 0.3m largura, 0.4m altura, 0.2m profundidade
        metal_gray = (0.35, 0.38, 0.42)
        dark_metal = (0.22, 0.24, 0.27)
        rust_brown = (0.45, 0.30, 0.20)
        
        # Corpo principal
        mb_body.add_box((0.0, 0.20 * s, 0.0), (0.30 * s, 0.40 * s, 0.20 * s), metal_gray)
        # Borda / Painel frontal detalhado
        mb_body.add_box((0.0, 0.25 * s, 0.105 * s), (0.26 * s, 0.28 * s, 0.02 * s), dark_metal)
        # Detalhe de ferrugem/sujeira canto inferior
        mb_body.add_box((-0.12 * s, 0.05 * s, 0.05 * s), (0.06 * s, 0.08 * s, 0.12 * s), rust_brown)
        
        # Visor digital LED (vermelho brilhante)
        mb_body.add_box((0.0, 0.32 * s, 0.115 * s), (0.16 * s, 0.06 * s, 0.01 * s), (1.0, 0.15, 0.1), emissive=1.0)
        
        self.parts['body'] = {
            'verts': mb_body.build_array(),
            'pivot': (0.0, 0.0, 0.0),
            'parent': None,
            'is_emissive': True,
            'is_eye': False
        }

        # 2. Slot de cartão e cartões saindo (com leve oscilação)
        mb_cards = PropMeshBuilder()
        cardboard_color = (0.88, 0.85, 0.72)
        stripe_color = (0.30, 0.45, 0.75)
        
        # Abertura do slot (fenda preta)
        mb_cards.add_box((0.0, 0.12 * s, 0.11 * s), (0.18 * s, 0.02 * s, 0.03 * s), (0.05, 0.05, 0.05))
        # Cartões de ponto enfiados/saindo para cima
        mb_cards.add_box((-0.03 * s, 0.22 * s, 0.105 * s), (0.08 * s, 0.22 * s, 0.01 * s), cardboard_color, tilt_x=-0.1, tilt_z=0.05)
        mb_cards.add_box((0.04 * s, 0.20 * s, 0.095 * s), (0.08 * s, 0.20 * s, 0.01 * s), cardboard_color, tilt_x=-0.05, tilt_z=-0.08)
        # Linhas impressas no cartão
        mb_cards.add_box((-0.03 * s, 0.24 * s, 0.112 * s), (0.06 * s, 0.02 * s, 0.002 * s), stripe_color)
        mb_cards.add_box((-0.03 * s, 0.18 * s, 0.112 * s), (0.06 * s, 0.02 * s, 0.002 * s), stripe_color)

        self.parts['cards'] = {
            'verts': mb_cards.build_array(),
            'pivot': (0.0, 0.12 * s, 0.11 * s),
            'parent': 'body',
            'is_emissive': False,
            'is_eye': False
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        emissive_mult = 1.0
        card_rot_z = 0.0
        card_pos_y = 0.0

        if action == 'active' or action == 'use':
            # Piscar display digital e vibrar cartões ao passar o ponto
            emissive_mult = 1.0 + 0.3 * math.sin(t * 25.0)
            card_rot_z = math.sin(t * 30.0) * 0.04
            card_pos_y = math.cos(t * 40.0) * 0.005
        else:
            # Idle leve respiração / zumbido elétrico
            emissive_mult = 0.95 + 0.05 * math.sin(t * 4.0)
            card_rot_z = math.sin(t * 2.0) * 0.01

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': emissive_mult,
            'part_transforms': {
                'body': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': emissive_mult
                },
                'cards': {
                    'pos': (0.0, card_pos_y, 0.0),
                    'rot': (0.0, 0.0, card_rot_z),
                    'emissive_mult': 1.0
                }
            }
        }