from src.prop_factory_3d import PropMeshBuilder
import numpy as np
import math

ASSET_ID = 'bedside_nightstand'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'bed_with_blanket'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.scale = scale
        self.seed = seed
        self.is_emissive = False
        self.light_color = (1.0, 1.0, 1.0)
        self.parts = {}

        s = scale
        wood_dark = (0.22, 0.14, 0.08)
        wood_drawer = (0.28, 0.18, 0.11)
        handle_col = (0.75, 0.65, 0.35)

        # 1. Corpo principal do criado-mudo (Nightstand Body)
        mb_body = PropMeshBuilder()
        # Caixa principal do móvel (altura total 0.6m, centralizada verticalmente na metade)
        mb_body.add_box((0.0, 0.30 * s, 0.0), (0.50 * s, 0.44 * s, 0.40 * s), wood_dark)
        
        # 4 Pnas cilíndricas ou finas nos cantos inferiores
        leg_sz = 0.04 * s
        leg_h = 0.16 * s
        leg_y = 0.08 * s
        for lx in (-0.21 * s, 0.21 * s):
            for lz in (-0.16 * s, 0.16 * s):
                mb_body.add_box((lx, leg_y, lz), (leg_sz, leg_h, leg_sz), wood_dark)

        self.parts['body'] = {
            'verts': mb_body.build_array(),
            'pivot': (0.0, 0.0, 0.0),
            'parent': None,
            'is_emissive': False,
            'is_eye': False
        }

        # 2. Gaveta única frontal (Single Drawer) com puxador
        mb_drawer = PropMeshBuilder()
        # Frente da gaveta ligeiramente projetada para fora em -Z (frente)
        mb_drawer.add_box((0.0, 0.36 * s, -0.205 * s), (0.44 * s, 0.18 * s, 0.03 * s), wood_drawer)
        # Puxador da gaveta
        mb_drawer.add_box((0.0, 0.36 * s, -0.23 * s), (0.10 * s, 0.03 * s, 0.03 * s), handle_col)

        self.parts['drawer'] = {
            'verts': mb_drawer.build_array(),
            'pivot': (0.0, 0.36 * s, -0.20 * s),
            'parent': 'body',
            'is_emissive': False,
            'is_eye': False
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        drawer_offset_z = 0.0
        drawer_rot_x = 0.0

        if action == 'use':
            # Abre e fecha suavemente a gaveta baseada no tempo
            drawer_offset_z = max(0.0, math.sin(t * 4.0)) * 0.12 * self.scale
        elif action == 'interact':
            # Pequena vibração / rangido ao interagir
            drawer_rot_x = math.sin(t * 20.0) * 0.05

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': 1.0,
            'part_transforms': {
                'body': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': 1.0
                },
                'drawer': {
                    'pos': (0.0, 0.0, -drawer_offset_z),
                    'rot': (drawer_rot_x, 0.0, 0.0),
                    'emissive_mult': 1.0
                }
            }
        }