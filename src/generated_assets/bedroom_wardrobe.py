import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'bedroom_wardrobe'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'bed_with_blanket'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.is_emissive = False
        self.light_color = (1.0, 1.0, 1.0)
        self.parts = {}

        s = scale
        wood_dark = (0.22, 0.14, 0.08)
        wood_panel = (0.28, 0.18, 0.11)
        brass = (0.75, 0.65, 0.35)

        # Main Wardrobe Body (Static Frame)
        mb_body = PropMeshBuilder()
        # Main cabinet box (1.2m wide, 2.1m high, 0.6m deep approx)
        mb_body.add_box((0.0, 1.05 * s, 0.0), (1.2 * s, 2.1 * s, 0.6 * s), wood_dark)
        # Inner depth backing illusion / subtle inner shadow tone
        mb_body.add_box((0.0, 1.05 * s, -0.28 * s), (1.14 * s, 2.02 * s, 0.02 * s), (0.12, 0.08, 0.04))
        self.parts['body'] = {
            'verts': mb_body.build_array(),
            'pivot': (0.0, 0.0, 0.0),
            'parent': None,
            'is_emissive': False,
            'is_eye': False
        }

        # Left Door (Pivot on left edge: x = -0.6 * s)
        mb_ldoor = PropMeshBuilder()
        # Door panel relative to its hinge
        mb_ldoor.add_box((0.29 * s, 1.05 * s, 0.02 * s), (0.58 * s, 2.04 * s, 0.04 * s), wood_panel)
        # Decorative inset panel on left door
        mb_ldoor.add_box((0.29 * s, 1.05 * s, 0.04 * s), (0.42 * s, 1.70 * s, 0.02 * s), wood_dark)
        # Handle on right side of left door
        mb_ldoor.add_box((0.52 * s, 1.05 * s, 0.07 * s), (0.04 * s, 0.22 * s, 0.04 * s), brass)
        self.parts['left_door'] = {
            'verts': mb_ldoor.build_array(),
            'pivot': (-0.6 * s, 0.0, 0.0),
            'parent': None,
            'is_emissive': False,
            'is_eye': False
        }

        # Right Door (Pivot on right edge: x = +0.6 * s)
        mb_rdoor = PropMeshBuilder()
        # Door panel relative to its hinge
        mb_rdoor.add_box((-0.29 * s, 1.05 * s, 0.02 * s), (0.58 * s, 2.04 * s, 0.04 * s), wood_panel)
        # Decorative inset panel on right door
        mb_rdoor.add_box((-0.29 * s, 1.05 * s, 0.04 * s), (0.42 * s, 1.70 * s, 0.02 * s), wood_dark)
        # Handle on left side of right door
        mb_rdoor.add_box((-0.52 * s, 1.05 * s, 0.07 * s), (0.04 * s, 0.22 * s, 0.04 * s), brass)
        self.parts['right_door'] = {
            'verts': mb_rdoor.build_array(),
            'pivot': (0.6 * s, 0.0, 0.0),
            'parent': None,
            'is_emissive': False,
            'is_eye': False
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        emissive_mult = 1.0
        left_door_rot_y = 0.0
        right_door_rot_y = 0.0

        if action == 'open' or action == 'active':
            # Doors swing open slightly or creak
            open_amount = 0.5 + 0.4 * math.sin(t * 2.0)
            left_door_rot_y = -35.0 * max(0.0, open_amount)
            right_door_rot_y = 35.0 * max(0.0, open_amount)
        elif action == 'creak' or action == 'disturbance':
            # Creaking rattle vibration
            vibe = math.sin(t * 15.0) * 3.0
            left_door_rot_y = -10.0 + vibe
            right_door_rot_y = 10.0 - vibe
        else:
            # Idle subtle breathing / settling
            left_door_rot_y = math.sin(t * 1.5) * 1.5
            right_door_rot_y = -math.sin(t * 1.5) * 1.5

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': emissive_mult,
            'part_transforms': {
                'body': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': 1.0
                },
                'left_door': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, left_door_rot_y, 0.0),
                    'emissive_mult': 1.0
                },
                'right_door': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, right_door_rot_y, 0.0),
                    'emissive_mult': 1.0
                }
            }
        }