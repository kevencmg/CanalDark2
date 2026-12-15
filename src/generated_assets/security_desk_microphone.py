import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'security_desk_microphone'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'cardboard_box_stack'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.is_emissive = True
        self.light_color = (0.2, 0.9, 0.4)
        s = scale

        # Base assembly (weighted desk stand + small status LED)
        mb_base = PropMeshBuilder()
        # Round/octagonal heavy base using cone frustum or box instead of cylinder
        mb_base.add_cone_frustum((0.0, 0.0, 0.0), 0.10 * s, 0.08 * s, 0.03 * s, 8, (0.15, 0.15, 0.16))
        # Base neck collar
        mb_base.add_cone_frustum((0.0, 0.03 * s, 0.0), 0.03 * s, 0.03 * s, 0.03 * s, 6, (0.1, 0.1, 0.1))
        # Status LED indicator (green emissive)
        mb_base.add_box((0.06 * s, 0.02 * s, 0.0), (0.015 * s, 0.01 * s, 0.015 * s), (0.2, 1.0, 0.4), emissive=1.0)
        # Wire coming out the back
        mb_base.add_box((0.0, 0.01 * s, 0.08 * s), (0.02 * s, 0.01 * s, 0.12 * s), (0.05, 0.05, 0.05))

        # Gooseneck (flexible metallic stem)
        mb_neck = PropMeshBuilder()
        for i in range(5):
            h_offset = (i * 0.035) * s
            col = (0.22, 0.22, 0.24) if i % 2 == 0 else (0.18, 0.18, 0.19)
            mb_neck.add_cone_frustum((0.0, h_offset, 0.0), 0.02 * s, 0.02 * s, 0.035 * s, 6, col)

        # Microphone head (capsule + grill)
        mb_head = PropMeshBuilder()
        # Swivel joint connector
        mb_head.add_box((0.0, 0.0, 0.0), (0.03 * s, 0.04 * s, 0.03 * s), (0.12, 0.12, 0.13))
        # Cylindrical directional mic capsule
        mb_head.add_cone_frustum((0.0, 0.04 * s, 0.0), 0.035 * s, 0.035 * s, 0.08 * s, 8, (0.1, 0.1, 0.11))
        # Foam windscreen cap
        mb_head.add_cone_frustum((0.0, 0.09 * s, 0.0), 0.032 * s, 0.032 * s, 0.04 * s, 8, (0.08, 0.08, 0.08))

        self.parts = {
            'base': {
                'verts': mb_base.build_array(),
                'pivot': (0.0, 0.0, 0.0),
                'parent': None,
                'is_emissive': False,
                'is_eye': False
            },
            'gooseneck': {
                'verts': mb_neck.build_array(),
                'pivot': (0.0, 0.045 * s, 0.0),
                'parent': 'base',
                'is_emissive': False,
                'is_eye': False
            },
            'head': {
                'verts': mb_head.build_array(),
                'pivot': (0.0, 0.22 * s, 0.0),
                'parent': 'gooseneck',
                'is_emissive': True,
                'is_eye': False
            }
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        emissive_mult = 1.0
        neck_rot_z = 0.0
        head_rot_x = 0.0

        if action == 'active' or action == 'talk':
            emissive_mult = 1.2 + 0.3 * math.sin(t * 12.0)
            neck_rot_z = 0.05 * math.sin(t * 6.0)
            head_rot_x = 0.1 * math.sin(t * 8.0)
        elif action == 'idle':
            emissive_mult = 1.0 + 0.1 * math.sin(t * 3.0)
            neck_rot_z = 0.02 * math.sin(t * 2.0)

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': emissive_mult,
            'part_transforms': {
                'base': {'pos': (0.0, 0.0, 0.0), 'rot': (0.0, 0.0, 0.0), 'emissive_mult': 1.0},
                'gooseneck': {'pos': (0.0, 0.045 * scale if 'scale' in locals() else 0.045, 0.0), 'rot': (0.0, 0.0, neck_rot_z), 'emissive_mult': 1.0},
                'head': {'pos': (0.0, 0.175, 0.0), 'rot': (head_rot_x, 0.0, 0.0), 'emissive_mult': emissive_mult}
            }
        }