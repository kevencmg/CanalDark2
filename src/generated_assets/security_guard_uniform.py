import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'security_guard_uniform'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'cardboard_box_stack'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.is_emissive = False
        self.light_color = (0.0, 0.0, 0.0)
        s = scale

        shirt_col = (0.12, 0.18, 0.32)       # Dark blue polyester shirt
        patch_col = (0.85, 0.72, 0.15)       # Gold/yellow shoulder patches
        belt_col = (0.10, 0.10, 0.10)        # Black utility belt
        buckle_col = (0.75, 0.75, 0.75)      # Silver buckle
        badge_col = (0.90, 0.82, 0.20)       # Gold badge

        # --- Base / Torso ---
        mb_base = PropMeshBuilder()
        # Torso (folded shirt resting on desk)
        mb_base.add_box((0.0, 0.18 * s, 0.0), (0.90 * s, 0.22 * s, 0.65 * s), shirt_col)
        # Collar
        mb_base.add_box((0.0, 0.30 * s, -0.15 * s), (0.30 * s, 0.05 * s, 0.18 * s), (0.08, 0.12, 0.22))
        # Shoulder Patches
        mb_base.add_box((-0.38 * s, 0.27 * s, 0.0), (0.08 * s, 0.04 * s, 0.22 * s), patch_col)
        mb_base.add_box((0.38 * s, 0.27 * s, 0.0), (0.08 * s, 0.04 * s, 0.22 * s), patch_col)
        # Badge on chest
        mb_base.add_box((-0.20 * s, 0.22 * s, -0.33 * s), (0.07 * s, 0.09 * s, 0.02 * s), badge_col, emissive=0.3)

        # --- Utility Belt (Articulated / Subpart) ---
        mb_belt = PropMeshBuilder()
        # Main belt strap resting across/near the shirt
        mb_belt.add_box((0.0, 0.0, 0.0), (0.94 * s, 0.08 * s, 0.15 * s), belt_col)
        # Buckle
        mb_belt.add_box((0.0, 0.0, 0.08 * s), (0.14 * s, 0.10 * s, 0.04 * s), buckle_col, emissive=0.2)
        # Holster / Pouch on belt
        mb_belt.add_box((-0.32 * s, -0.05 * s, 0.0), (0.14 * s, 0.18 * s, 0.14 * s), belt_col)
        mb_belt.add_box((0.30 * s, -0.03 * s, 0.0), (0.12 * s, 0.12 * s, 0.12 * s), belt_col)

        self.parts = {
            'base': {
                'verts': mb_base.build_array(),
                'pivot': (0.0, 0.0, 0.0),
                'parent': None,
                'is_emissive': False,
                'is_eye': False
            },
            'utility_belt': {
                'verts': mb_belt.build_array(),
                'pivot': (0.0, 0.08 * s, -0.20 * s),
                'parent': 'base',
                'is_emissive': False,
                'is_eye': False
            }
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        emissive_mult = 1.0
        belt_rot_y = 0.0
        belt_pos_y = 0.0

        if action == 'interact':
            # Subtle spooky shift or inspection movement
            belt_rot_y = math.sin(t * 6.0) * 0.15
            belt_pos_y = math.sin(t * 8.0) * 0.02
        elif action == 'idle':
            # Very subtle fabric settling / ambient drift
            belt_rot_y = math.sin(t * 1.5) * 0.04

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': emissive_mult,
            'part_transforms': {
                'utility_belt': {
                    'pos': (0.0, belt_pos_y, 0.0),
                    'rot': (0.0, belt_rot_y, 0.0),
                    'emissive_mult': 1.0
                }
            }
        }