import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'parking_gate_barrier'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'cardboard_box_stack'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.scale = scale
        self.is_emissive = True
        self.light_color = (1.0, 0.25, 0.1)

        s = scale

        # --- Cabinet / Housing Base ---
        mb_housing = PropMeshBuilder()

        # Concrete mounting base foundation
        mb_housing.add_box((0.0, 0.04 * s, 0.0), (0.48 * s, 0.08 * s, 0.48 * s), (0.25, 0.25, 0.27))

        # Lower dark steel skirt base
        mb_housing.add_box((0.0, 0.12 * s, 0.0), (0.40 * s, 0.08 * s, 0.40 * s), (0.15, 0.16, 0.18))

        # Main housing cabinet body (Safety Orange)
        mb_housing.add_box((0.0, 0.54 * s, 0.0), (0.36 * s, 0.76 * s, 0.36 * s), (0.90, 0.42, 0.05))

        # Dark front recessed face panel
        mb_housing.add_box((0.0, 0.54 * s, -0.17 * s), (0.28 * s, 0.60 * s, 0.04 * s), (0.18, 0.20, 0.22))

        # Rear access hatch panel
        mb_housing.add_box((0.0, 0.48 * s, 0.17 * s), (0.26 * s, 0.50 * s, 0.04 * s), (0.80, 0.38, 0.05))

        # Card reader / key display panel block
        mb_housing.add_box((0.0, 0.68 * s, -0.185 * s), (0.20 * s, 0.16 * s, 0.03 * s), (0.12, 0.12, 0.14))

        # Cyan LED status screen (emissive)
        mb_housing.add_box((0.0, 0.72 * s, -0.195 * s), (0.14 * s, 0.06 * s, 0.02 * s), (0.15, 0.85, 0.95), emissive=0.9)

        # Ticket / Card insert slot
        mb_housing.add_box((0.0, 0.62 * s, -0.195 * s), (0.12 * s, 0.02 * s, 0.02 * s), (0.05, 0.05, 0.06))

        # Housing top cap lid
        mb_housing.add_box((0.0, 0.95 * s, 0.0), (0.40 * s, 0.06 * s, 0.40 * s), (0.14, 0.15, 0.17))

        # Warning beacon mount stem
        mb_housing.add_box((0.0, 1.01 * s, 0.0), (0.12 * s, 0.06 * s, 0.12 * s), (0.10, 0.10, 0.12))

        # Red warning light beacon dome (emissive)
        mb_housing.add_box((0.0, 1.08 * s, 0.0), (0.10 * s, 0.08 * s, 0.10 * s), (1.0, 0.15, 0.05), emissive=1.0)

        housing_verts = mb_housing.build_array()

        # --- Barrier Arm (Red & White Striped Metal Boom) ---
        mb_arm = PropMeshBuilder()

        # Local origin is relative to pivot (0.0, 0.88 * s, 0.0)
        # Mechanical pivot axis hub
        mb_arm.add_box((0.0, 0.0, 0.0), (0.22 * s, 0.16 * s, 0.22 * s), (0.20, 0.22, 0.25))
        # Mounting clamp bracket
        mb_arm.add_box((0.0, 0.0, 0.11 * s), (0.18 * s, 0.14 * s, 0.04 * s), (0.55, 0.58, 0.62))

        # Rear counterweight section
        mb_arm.add_box((-0.25 * s, 0.0, 0.0), (0.35 * s, 0.12 * s, 0.08 * s), (0.12, 0.13, 0.15))

        # Main 3-meter boom with alternating Red and White stripes
        num_stripes = 9
        stripe_len = 0.31 * s
        red_col = (0.88, 0.12, 0.10)
        white_col = (0.92, 0.92, 0.90)

        for i in range(num_stripes):
            cx = (i * stripe_len) + (stripe_len * 0.5)
            col = red_col if i % 2 == 0 else white_col
            mb_arm.add_box((cx, 0.0, 0.0), (stripe_len, 0.10 * s, 0.05 * s), col)

        # Tip rubber end cap
        tip_x = num_stripes * stripe_len + 0.05 * s
        mb_arm.add_box((tip_x, 0.0, 0.0), (0.10 * s, 0.11 * s, 0.06 * s), (0.10, 0.10, 0.10))

        # Red tip LED reflector (emissive)
        mb_arm.add_box((tip_x + 0.04 * s, 0.0, 0.0), (0.03 * s, 0.06 * s, 0.07 * s), (1.0, 0.1, 0.1), emissive=0.8)

        arm_verts = mb_arm.build_array()

        self.parts = {
            'housing': {
                'verts': housing_verts,
                'pivot': (0.0, 0.0, 0.0),
                'parent': None,
                'is_emissive': True,
                'is_eye': False,
            },
            'barrier_arm': {
                'verts': arm_verts,
                'pivot': (0.0, 0.88 * s, 0.0),
                'parent': 'housing',
                'is_emissive': True,
                'is_eye': False,
            },
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        if action in ('open', 'raise'):
            target_rot_z = 82.0
        elif action == 'toggle':
            target_rot_z = (math.sin(t * 1.2) * 0.5 + 0.5) * 82.0
        else:
            target_rot_z = math.sin(t * 3.0) * 0.3

        flash = 0.75 + 0.45 * math.sin(t * 8.0)

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': flash,
            'part_transforms': {
                'housing': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': flash,
                },
                'barrier_arm': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, 0.0, target_rot_z),
                    'emissive_mult': 1.0,
                },
            },
        }