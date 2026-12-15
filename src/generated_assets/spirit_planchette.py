import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'spirit_planchette'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'cardboard_box_stack'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.is_emissive = True
        self.light_color = (0.75, 0.90, 1.0)
        s = scale

        wood_color = (0.35, 0.22, 0.13)
        trim_color = (0.85, 0.75, 0.50)
        glass_color = (0.60, 0.85, 0.95)

        # 1. Base Planchette Board (Static)
        mb_board = PropMeshBuilder()
        # Main heart/tear shape body approximated with boxes/wedges
        mb_board.add_box((0.0, 0.02 * s, 0.0), (0.45 * s, 0.03 * s, 0.55 * s), wood_color)
        # Viewing window (hole rim)
        mb_board.add_box((0.0, 0.035 * s, -0.08 * s), (0.16 * s, 0.02 * s, 0.16 * s), trim_color)
        
        # 2. Moving Planchette Pointer (The part that slides around)
        mb_pointer = PropMeshBuilder()
        # Heart-shaped pointer base
        mb_pointer.add_box((0.0, 0.02 * s, 0.0), (0.18 * s, 0.04 * s, 0.22 * s), trim_color)
        # Glowing spirit core inside the pointer
        mb_pointer.add_box((0.0, 0.04 * s, -0.02 * s), (0.08 * s, 0.05 * s, 0.08 * s), (0.80, 0.95, 1.0), emissive=1.0)
        # Tiny felt feet / markers
        mb_pointer.add_box((-0.06 * s, 0.008 * s, 0.06 * s), (0.03 * s, 0.015 * s, 0.03 * s), (0.1, 0.1, 0.1))
        mb_pointer.add_box((0.06 * s, 0.008 * s, 0.06 * s), (0.03 * s, 0.015 * s, 0.03 * s), (0.1, 0.1, 0.1))
        mb_pointer.add_box((0.0, 0.008 * s, -0.08 * s), (0.03 * s, 0.015 * s, 0.03 * s), (0.1, 0.1, 0.1))

        self.parts = {
            'board': {
                'verts': mb_board.build_array(),
                'pivot': (0.0, 0.0, 0.0),
                'parent': None,
                'is_emissive': False,
                'is_eye': False
            },
            'pointer': {
                'verts': mb_pointer.build_array(),
                'pivot': (0.0, 0.0, 0.05 * s),
                'parent': 'board',
                'is_emissive': True,
                'is_eye': True
            }
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        emissive_mult = 1.0
        dx, dz = 0.0, 0.0
        ry = 0.0

        if action == 'active' or action == 'spell_gus':
            # Spells G-U-S by moving in jerky, eerie paths
            phase = t * 3.5
            dx = math.sin(phase * 0.7) * 0.12 + math.cos(phase * 1.3) * 0.05
            dz = math.cos(phase * 0.5) * 0.10 + math.sin(phase * 1.1) * 0.04
            ry = math.sin(phase * 2.0) * 15.0
            emissive_mult = 1.2 + 0.4 * math.sin(t * 10.0)
        elif action == 'hover' or action == 'idle':
            phase = t * 1.5
            dx = math.sin(phase) * 0.03
            dz = math.cos(phase * 0.8) * 0.03
            ry = math.sin(phase * 0.5) * 5.0
            emissive_mult = 1.0 + 0.2 * math.sin(t * 4.0)

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': emissive_mult,
            'part_transforms': {
                'board': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': 1.0
                },
                'pointer': {
                    'pos': (dx, 0.0, dz),
                    'rot': (0.0, ry, 0.0),
                    'emissive_mult': emissive_mult
                }
            }
        }