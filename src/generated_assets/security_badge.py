from src.prop_factory_3d import PropMeshBuilder
import math
import numpy as np

ASSET_ID = 'security_badge'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'cardboard_box_stack'


class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.scale = scale
        self.seed = seed
        self.is_emissive = False
        self.light_color = (0.0, 0.0, 0.0)

        mb = PropMeshBuilder()
        s = scale

        # Palette definition
        c_sleeve = (0.82, 0.85, 0.88)
        c_card = (0.94, 0.94, 0.95)
        c_header = (0.08, 0.20, 0.58)
        c_logo = (0.90, 0.92, 0.98)
        c_photo_bg = (0.35, 0.28, 0.22)
        c_hair = (0.12, 0.10, 0.08)
        c_shirt = (0.20, 0.45, 0.75)
        c_text = (0.22, 0.24, 0.26)
        c_barcode = (0.15, 0.15, 0.15)
        c_metal = (0.75, 0.78, 0.82)
        c_metal_dark = (0.55, 0.58, 0.62)
        c_strap = (0.08, 0.16, 0.48)
        c_strap_inner = (0.06, 0.12, 0.38)

        # 1. Plastic Sleeve Base (Outer holder)
        mb.add_box((0.0, 0.002 * s, 0.0), (0.070 * s, 0.003 * s, 0.100 * s), c_sleeve)

        # 2. White Card Inside Sleeve
        mb.add_box((0.0, 0.004 * s, 0.002 * s), (0.062 * s, 0.002 * s, 0.088 * s), c_card)

        # 3. Security Header Banner (Blue top section)
        mb.add_box((0.0, 0.0055 * s, -0.028 * s), (0.062 * s, 0.001 * s, 0.024 * s), c_header)
        mb.add_box((0.0, 0.0062 * s, -0.028 * s), (0.036 * s, 0.001 * s, 0.008 * s), c_logo)

        # 4. Photo ID Section (Face avatar layout)
        mb.add_box((-0.016 * s, 0.0055 * s, 0.006 * s), (0.022 * s, 0.001 * s, 0.026 * s), c_photo_bg)
        mb.add_box((-0.016 * s, 0.0062 * s, -0.002 * s), (0.018 * s, 0.001 * s, 0.008 * s), c_hair)
        mb.add_box((-0.016 * s, 0.0062 * s, 0.014 * s), (0.020 * s, 0.001 * s, 0.008 * s), c_shirt)

        # 5. Text Lines & Information Details
        mb.add_box((0.012 * s, 0.0055 * s, -0.003 * s), (0.028 * s, 0.001 * s, 0.004 * s), c_text)
        mb.add_box((0.012 * s, 0.0055 * s, 0.006 * s), (0.024 * s, 0.001 * s, 0.004 * s), c_text)
        mb.add_box((0.012 * s, 0.0055 * s, 0.015 * s), (0.020 * s, 0.001 * s, 0.004 * s), c_text)

        # 6. Barcode Strip at Bottom of Card
        mb.add_box((0.0, 0.0055 * s, 0.032 * s), (0.050 * s, 0.001 * s, 0.010 * s), c_barcode)

        # 7. Badge Plastic Clip Slot (Top extension)
        mb.add_box((0.0, 0.002 * s, -0.054 * s), (0.032 * s, 0.003 * s, 0.012 * s), c_sleeve)
        mb.add_box((0.0, 0.0025 * s, -0.054 * s), (0.018 * s, 0.003 * s, 0.004 * s), (0.2, 0.2, 0.2))

        # 8. Metallic Clip Assembly
        mb.add_box((0.0, 0.005 * s, -0.056 * s), (0.022 * s, 0.006 * s, 0.010 * s), c_metal)
        mb.add_box((0.0, 0.009 * s, -0.058 * s), (0.016 * s, 0.006 * s, 0.014 * s), c_metal_dark)
        mb.add_box((0.0, 0.008 * s, -0.068 * s), (0.018 * s, 0.004 * s, 0.008 * s), c_metal)

        # 9. Lanyard Ribbon Path (Coiled naturally on reception desk)
        strap_points = [
            (0.000, 0.006, -0.072),
            (-0.020, 0.005, -0.086),
            (-0.045, 0.004, -0.096),
            (-0.070, 0.003, -0.082),
            (-0.075, 0.002, -0.052),
            (-0.060, 0.002, -0.026),
            (-0.030, 0.003, -0.014),
            (0.020, 0.003, -0.010),
            (0.055, 0.002, -0.022),
            (0.075, 0.002, -0.048),
            (0.070, 0.002, -0.078),
            (0.045, 0.003, -0.096),
            (0.020, 0.005, -0.086),
            (0.000, 0.006, -0.072),
        ]

        for i in range(len(strap_points) - 1):
            p1 = strap_points[i]
            p2 = strap_points[i + 1]
            cx = (p1[0] + p2[0]) * 0.5 * s
            cy = (p1[1] + p2[1]) * 0.5 * s
            cz = (p1[2] + p2[2]) * 0.5 * s
            dx = abs(p2[0] - p1[0]) * s + 0.010 * s
            dz = abs(p2[2] - p1[2]) * s + 0.010 * s
            col = c_strap if (i % 2 == 0) else c_strap_inner
            mb.add_box((cx, cy, cz), (dx, 0.0015 * s, dz), col)

        verts = mb.build_array()
        self.parts = {
            'body': {
                'verts': verts,
                'pivot': (0.0, 0.0, 0.0),
                'parent': None,
                'is_emissive': False,
                'is_eye': False
            }
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': 1.0,
            'part_transforms': {
                'body': {'pos': (0.0, 0.0, 0.0), 'rot': (0.0, 0.0, 0.0), 'emissive_mult': 1.0}
            }
        }