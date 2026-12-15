import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'panic_button_panel'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'landline_phone'


class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.scale = scale
        self.seed = seed
        self.is_emissive = True
        self.light_color = (1.0, 0.15, 0.1)

        s = scale

        # Base part: wall plate, red housing, yellow warning bezel, red button, lock
        mb_base = PropMeshBuilder()

        # Wall Backplate (Dark Industrial Metal)
        mb_base.add_box((0.0, 0.10 * s, 0.005 * s), (0.15 * s, 0.20 * s, 0.01 * s), (0.20, 0.20, 0.22))
        
        # 4 Wall Mounting Corner Screws
        for sx in (-0.065 * s, 0.065 * s):
            for sy in (0.015 * s, 0.185 * s):
                mb_base.add_box((sx, sy, 0.011 * s), (0.01 * s, 0.01 * s, 0.004 * s), (0.42, 0.42, 0.46))

        # Main Red Box Housing (Hard Red Plastic)
        mb_base.add_box((0.0, 0.10 * s, 0.03 * s), (0.13 * s, 0.16 * s, 0.04 * s), (0.78, 0.09, 0.09))

        # Yellow Hazard Bezel Frame around Button
        mb_base.add_box((0.0, 0.10 * s, 0.051 * s), (0.095 * s, 0.095 * s, 0.006 * s), (0.90, 0.72, 0.05))
        # Inner Recess Frame (Dark Grey)
        mb_base.add_box((0.0, 0.10 * s, 0.053 * s), (0.075 * s, 0.075 * s, 0.005 * s), (0.12, 0.12, 0.14))

        # Metallic Button Base Collar
        mb_base.add_box((0.0, 0.10 * s, 0.057 * s), (0.06 * s, 0.06 * s, 0.008 * s), (0.58, 0.58, 0.62))

        # Emergency Red Push Button (Emissive Core)
        mb_base.add_box((0.0, 0.10 * s, 0.066 * s), (0.048 * s, 0.048 * s, 0.014 * s), (1.0, 0.12, 0.12), emissive=0.85)
        # Inner Push Surface Cap Highlight
        mb_base.add_box((0.0, 0.10 * s, 0.074 * s), (0.034 * s, 0.034 * s, 0.004 * s), (1.0, 0.35, 0.35), emissive=1.0)

        # Status Indicator LED (Top Right)
        mb_base.add_box((0.045 * s, 0.16 * s, 0.052 * s), (0.012 * s, 0.012 * s, 0.006 * s), (0.1, 0.9, 0.2), emissive=1.0)

        # Keyhole / Reset Lock (Bottom Left)
        mb_base.add_box((-0.04 * s, 0.04 * s, 0.052 * s), (0.014 * s, 0.014 * s, 0.004 * s), (0.35, 0.35, 0.40))
        mb_base.add_box((-0.04 * s, 0.04 * s, 0.055 * s), (0.004 * s, 0.009 * s, 0.003 * s), (0.1, 0.1, 0.1))

        # Protective Flip Cover Part
        # Pivot positioned at top edge of the housing box
        pivot_cover = (0.0, 0.17 * s, 0.052 * s)
        mb_cover = PropMeshBuilder()

        # Top Hinge Pin
        mb_cover.add_box((0.0, 0.0, 0.0), (0.12 * s, 0.012 * s, 0.012 * s), (0.85, 0.68, 0.05))
        # Tinted Yellow Protective Face Shield
        mb_cover.add_box((0.0, -0.07 * s, 0.012 * s), (0.115 * s, 0.135 * s, 0.004 * s), (0.95, 0.85, 0.25), emissive=0.2)
        # Left Guard Flange
        mb_cover.add_box((-0.056 * s, -0.07 * s, 0.006 * s), (0.004 * s, 0.135 * s, 0.016 * s), (0.85, 0.75, 0.2), emissive=0.2)
        # Right Guard Flange
        mb_cover.add_box((0.056 * s, -0.07 * s, 0.006 * s), (0.004 * s, 0.135 * s, 0.016 * s), (0.85, 0.75, 0.2), emissive=0.2)
        # Red Lift Tab at bottom of cover
        mb_cover.add_box((0.0, -0.138 * s, 0.012 * s), (0.045 * s, 0.010 * s, 0.014 * s), (0.85, 0.1, 0.1))

        self.parts = {
            'base': {
                'verts': mb_base.build_array(),
                'pivot': (0.0, 0.0, 0.0),
                'parent': None,
                'is_emissive': True,
                'is_eye': False,
            },
            'cover': {
                'verts': mb_cover.build_array(),
                'pivot': pivot_cover,
                'parent': 'base',
                'is_emissive': False,
                'is_eye': False,
            }
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        emissive_mult = 1.0
        cover_rx = 0.0

        if action in ('open', 'active', 'triggered', 'panic', 'alarm'):
            # Cover flipped up (rotated back/up around pivot X axis)
            cover_rx = -2.0 + math.sin(t * 8.0) * 0.03
            # Pulsing alarm glow
            emissive_mult = 0.7 + 0.6 * (0.5 + 0.5 * math.sin(t * 12.0))
        elif action == 'press':
            cover_rx = -2.1
            emissive_mult = 1.8
        else:  # idle
            # Subtle slow breathing pulse on standby
            emissive_mult = 0.85 + 0.15 * math.sin(t * 2.5)
            cover_rx = 0.0

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': emissive_mult,
            'part_transforms': {
                'base': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': emissive_mult,
                },
                'cover': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (cover_rx, 0.0, 0.0),
                    'emissive_mult': 1.0,
                }
            }
        }