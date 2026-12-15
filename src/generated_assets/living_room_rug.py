import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'living_room_rug'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'sofa_couch'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.is_emissive = False
        self.light_color = (0.0, 0.0, 0.0)
        self.parts = {}

        mb = PropMeshBuilder()
        s = scale
        
        # Rug size: 2.0m width (X) x 1.5m depth (-Z), placed on floor (y=0)
        # We'll make it very thin (0.01m) resting right on the floor.
        
        # Base dark rug body
        rug_w = 2.0 * s
        rug_d = 1.5 * s
        rug_h = 0.01 * s
        
        base_color = (0.15, 0.14, 0.18)
        pattern_color = (0.24, 0.22, 0.28)
        accent_color = (0.35, 0.28, 0.32)
        
        # Main rug plane
        mb.add_box((0.0, rug_h * 0.5, 0.0), (rug_w, rug_h, rug_d), base_color)
        
        # Faded geometric patterns (slightly raised or inset low-poly stripes/diamonds)
        pat_h = rug_h * 1.1
        
        # Center diamond/rectangle pattern
        mb.add_box((0.0, pat_h, 0.0), (rug_w * 0.6, rug_h * 0.2, rug_d * 0.5), pattern_color)
        mb.add_box((0.0, pat_h * 1.05, 0.0), (rug_w * 0.2, rug_h * 0.3, rug_d * 0.2), accent_color)
        
        # Border stripes along X axis
        stripe_w = rug_w * 0.9
        stripe_d = rug_d * 0.08
        mb.add_box((0.0, pat_h, rug_d * 0.38), (stripe_w, rug_h * 0.2, stripe_d), pattern_color)
        mb.add_box((0.0, pat_h, -rug_d * 0.38), (stripe_w, rug_h * 0.2, stripe_d), pattern_color)

        # Border stripes along Z axis
        stripe_wz = rug_w * 0.08
        stripe_dz = rug_d * 0.8
        mb.add_box((rug_w * 0.42, pat_h, 0.0), (stripe_wz, rug_h * 0.2, stripe_dz), pattern_color)
        mb.add_box((-rug_w * 0.42, pat_h, 0.0), (stripe_wz, rug_h * 0.2, stripe_dz), pattern_color)

        self.parts['root'] = {
            'verts': mb.build_array(),
            'pivot': (0.0, 0.0, 0.0),
            'parent': None,
            'is_emissive': False,
            'is_eye': False
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        emissive_mult = 1.0
        if action == 'creepy':
            # Subtle spooky pulse if interacted with
            emissive_mult = 1.0 + 0.15 * math.sin(t * 3.0)

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': emissive_mult,
            'part_transforms': {
                'root': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': 1.0
                }
            }
        }