import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'underground_parking_pillar'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'boulder_cluster'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.is_emissive = True
        self.light_color = (1.0, 0.9, 0.5)
        
        mb = PropMeshBuilder()
        s = scale
        
        # Concrete rectangular support pillar (3.0 meters tall)
        # Main body (Weathered gray concrete)
        concrete_color = (0.55, 0.55, 0.53)
        weathered_dark = (0.42, 0.42, 0.40)
        weathered_light = (0.62, 0.62, 0.60)
        
        # Main structural column shaft
        mb.add_box((0.0, 1.5 * s, 0.0), (0.6 * s, 3.0 * s, 0.6 * s), concrete_color)
        
        # Weathering patches (adds PS1 low-poly noise/detail)
        mb.add_box((0.31 * s, 1.2 * s, 0.0), (0.02 * s, 1.8 * s, 0.4 * s), weathered_dark)
        mb.add_box((-0.31 * s, 2.0 * s, 0.1 * s), (0.02 * s, 1.0 * s, 0.3 * s), weathered_light)
        mb.add_box((0.0, 2.5 * s, -0.31 * s), (0.4 * s, 0.6 * s, 0.02 * s), weathered_dark)
        
        # Hazard stripes near the base (Yellow and Black stripes from y=0 to y=0.5m)
        yellow = (0.85, 0.75, 0.10)
        black = (0.15, 0.15, 0.15)
        
        stripe_height = 0.1 * s
        for i in range(5):
            y_pos = (i * 0.1 + 0.05) * s
            col = yellow if i % 2 == 0 else black
            # Wrap around the 4 sides
            mb.add_box((0.0, y_pos, 0.31 * s), (0.6 * s, stripe_height, 0.02 * s), col)
            mb.add_box((0.0, y_pos, -0.31 * s), (0.6 * s, stripe_height, 0.02 * s), col)
            mb.add_box((0.31 * s, y_pos, 0.0), (0.02 * s, stripe_height, 0.6 * s), col)
            mb.add_box((-0.31 * s, y_pos, 0.0), (0.02 * s, stripe_height, 0.6 * s), col)

        # Concrete Base footing (slightly wider at the very bottom)
        mb.add_box((0.0, 0.05 * s, 0.0), (0.7 * s, 0.1 * s, 0.7 * s), weathered_dark)
        
        # Concrete Capital (top support plate)
        mb.add_box((0.0, 2.95 * s, 0.0), (0.75 * s, 0.1 * s, 0.75 * s), weathered_dark)

        pillar_verts = mb.build_array()

        self.parts = {
            'pillar': {
                'verts': pillar_verts,
                'pivot': (0.0, 0.0, 0.0),
                'parent': None,
                'is_emissive': False,
                'is_eye': False
            }
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        emissive_mult = 1.0
        if action == 'damaged':
            # Slight rumble effect
            dx = math.sin(t * 30.0) * 0.005
            dz = math.cos(t * 25.0) * 0.005
            return {
                'pos': (dx, 0.0, dz),
                'rot': (0.0, 0.0, 0.0),
                'emissive_mult': emissive_mult,
                'part_transforms': {}
            }
            
        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': emissive_mult,
            'part_transforms': {}
        }