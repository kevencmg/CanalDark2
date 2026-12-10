import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'reception_desk'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'kitchen_counter'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        s = float(scale)
        mb = PropMeshBuilder()

        # Color palette
        c_dark_wood = (0.18, 0.12, 0.08)
        c_panel_wood = (0.22, 0.14, 0.09)
        c_top_wood = (0.14, 0.09, 0.06)
        c_desk_top = (0.24, 0.16, 0.11)
        c_steel = (0.70, 0.72, 0.75)
        c_dark_metal = (0.12, 0.13, 0.15)
        c_screen = (0.12, 0.35, 0.45)
        c_led = (1.0, 0.88, 0.65)

        # 1. Base Kickplate
        mb.add_box((0.0, 0.04 * s, 0.0), (2.30 * s, 0.08 * s, 0.76 * s), c_dark_metal)

        # 2. Main Counter Body Panel (Front wall)
        mb.add_box((0.0, 0.58 * s, -0.30 * s), (2.36 * s, 1.00 * s, 0.10 * s), c_dark_wood)

        # 3. Side Outer Walls
        mb.add_box((-1.16 * s, 0.58 * s, 0.02 * s), (0.08 * s, 1.00 * s, 0.74 * s), c_dark_wood)
        mb.add_box((1.16 * s, 0.58 * s, 0.02 * s), (0.08 * s, 1.00 * s, 0.74 * s), c_dark_wood)

        # 4. Front Decorative Recessed Wood Panels
        for px in (-0.72 * s, 0.0, 0.72 * s):
            mb.add_box((px, 0.54 * s, -0.355 * s), (0.64 * s, 0.68 * s, 0.02 * s), c_panel_wood)

        # 5. Front Steel Trim Strips (Horizontal & Vertical)
        mb.add_box((0.0, 0.92 * s, -0.362 * s), (2.32 * s, 0.025 * s, 0.015 * s), c_steel)
        mb.add_box((0.0, 0.14 * s, -0.362 * s), (2.32 * s, 0.025 * s, 0.015 * s), c_steel)
        mb.add_box((-1.17 * s, 0.58 * s, -0.362 * s), (0.025 * s, 0.98 * s, 0.015 * s), c_steel)
        mb.add_box((1.17 * s, 0.58 * s, -0.362 * s), (0.025 * s, 0.98 * s, 0.015 * s), c_steel)

        # 6. Upper Counter Surface (Customer Transaction Top)
        mb.add_box((0.0, 1.08 * s, -0.22 * s), (2.42 * s, 0.06 * s, 0.36 * s), c_top_wood)

        # Steel Trim edge on Upper Counter
        mb.add_box((0.0, 1.08 * s, -0.405 * s), (2.44 * s, 0.065 * s, 0.02 * s), c_steel)
        mb.add_box((-1.215 * s, 1.08 * s, -0.22 * s), (0.02 * s, 0.065 * s, 0.37 * s), c_steel)
        mb.add_box((1.215 * s, 1.08 * s, -0.22 * s), (0.02 * s, 0.065 * s, 0.37 * s), c_steel)

        # 7. Lower Work Ledge (Receptionist Desk Top)
        mb.add_box((0.0, 0.74 * s, 0.12 * s), (2.24 * s, 0.04 * s, 0.52 * s), c_desk_top)

        # 8. Pedestal Drawers (Left and Right)
        for ped_x in (-0.85 * s, 0.85 * s):
            mb.add_box((ped_x, 0.40 * s, 0.12 * s), (0.50 * s, 0.64 * s, 0.48 * s), c_dark_wood)
            for d in range(3):
                dy = (0.18 + d * 0.20) * s
                mb.add_box((ped_x, dy, 0.365 * s), (0.46 * s, 0.17 * s, 0.02 * s), c_panel_wood)
                mb.add_box((ped_x, dy, 0.38 * s), (0.12 * s, 0.02 * s, 0.015 * s), c_steel)

        # Modesty Panel for Knee Space
        mb.add_box((0.0, 0.42 * s, -0.12 * s), (1.20 * s, 0.60 * s, 0.03 * s), c_dark_wood)

        # 9. Under-Counter Emissive LED Strip Light
        mb.add_box((0.0, 1.045 * s, -0.06 * s), (2.20 * s, 0.015 * s, 0.03 * s), c_led, emissive=1.0)

        # 10. Office Props on Inner Ledge (Terminal & Tray)
        mb.add_box((0.0, 0.77 * s, 0.15 * s), (0.22 * s, 0.02 * s, 0.20 * s), c_dark_metal)
        mb.add_box((0.0, 0.82 * s, 0.15 * s), (0.06 * s, 0.08 * s, 0.06 * s), c_dark_metal)
        mb.add_box((0.0, 0.96 * s, 0.13 * s), (0.38 * s, 0.26 * s, 0.06 * s), (0.20, 0.22, 0.24))
        mb.add_box((0.0, 0.96 * s, 0.098 * s), (0.34 * s, 0.22 * s, 0.01 * s), c_screen, emissive=0.85)
        mb.add_box((0.0, 0.765 * s, 0.28 * s), (0.36 * s, 0.015 * s, 0.14 * s), (0.25, 0.26, 0.28))
        mb.add_box((-0.35 * s, 0.77 * s, 0.15 * s), (0.24 * s, 0.04 * s, 0.32 * s), (0.15, 0.15, 0.18))
        mb.add_box((-0.35 * s, 0.80 * s, 0.15 * s), (0.21 * s, 0.02 * s, 0.29 * s), (0.85, 0.83, 0.78))

        verts = mb.build_array()

        self.is_emissive = True
        self.light_color = (1.0, 0.88, 0.65)
        self.parts = {
            'main': {
                'verts': verts,
                'pivot': (0.0, 0.0, 0.0),
                'parent': None,
                'is_emissive': True,
                'is_eye': False,
            }
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': 1.0,
            'part_transforms': {
                'main': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': 1.0,
                }
            }
        }