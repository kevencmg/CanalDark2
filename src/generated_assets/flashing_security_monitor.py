import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'flashing_security_monitor'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'security_monitors'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.scale = scale
        self.seed = seed
        self.is_emissive = True
        self.light_color = (0.1, 0.9, 0.3)
        self.parts = {}
        
        s = scale
        
        # Monitor housing (Main Body)
        mb_body = PropMeshBuilder()
        # Wall mount bracket in the back
        mb_body.add_box((0.0, 0.0, 0.22 * s), (0.18 * s, 0.18 * s, 0.06 * s), (0.18, 0.18, 0.18))
        # Neck connecting mount to chassis
        mb_body.add_box((0.0, 0.0, 0.14 * s), (0.12 * s, 0.12 * s, 0.12 * s), (0.22, 0.22, 0.22))
        # Main CRT plastic case (beige/gray office style)
        mb_body.add_box((0.0, 0.0, -0.02 * s), (0.50 * s, 0.40 * s, 0.36 * s), (0.75, 0.72, 0.62))
        # Bezel recess front rim
        mb_body.add_box((0.0, 0.0, -0.21 * s), (0.44 * s, 0.34 * s, 0.04 * s), (0.55, 0.52, 0.45))
        # Ventilation vents on top
        for vx in (-0.12 * s, -0.04 * s, 0.04 * s, 0.12 * s):
            mb_body.add_box((vx, 0.21 * s, -0.02 * s), (0.05 * s, 0.02 * s, 0.18 * s), (0.25, 0.25, 0.25))
        # Control buttons panel on bottom right
        mb_body.add_box((0.14 * s, -0.15 * s, -0.20 * s), (0.10 * s, 0.05 * s, 0.03 * s), (0.35, 0.35, 0.33))
        mb_body.add_box((0.11 * s, -0.15 * s, -0.205 * s), (0.015 * s, 0.025 * s, 0.01 * s), (0.8, 0.2, 0.2)) # power led
        
        self.parts['body'] = {
            'verts': mb_body.build_array(),
            'pivot': (0.0, 0.3 * s, 0.0),
            'parent': None,
            'is_emissive': False,
            'is_eye': False
        }
        
        # Glitching CRT Screen (Emissive Part)
        mb_screen = PropMeshBuilder()
        # Convex CRT tube glass face
        mb_screen.add_box((0.0, 0.0, 0.0), (0.38 * s, 0.28 * s, 0.04 * s), (0.1, 0.85, 0.3), emissive=1.0)
        # Scanlines / static bars across the screen
        for i in range(5):
            oy = (-0.1 + i * 0.05) * s
            mb_screen.add_box((0.0, oy, 0.022 * s), (0.36 * s, 0.012 * s, 0.01 * s), (0.05, 0.3, 0.1), emissive=0.5)
            
        self.parts['screen'] = {
            'verts': mb_screen.build_array(),
            'pivot': (0.0, 0.3 * s, -0.19 * s),
            'parent': 'body',
            'is_emissive': True,
            'is_eye': False
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        # Simulate severe CRT glitching, flashing, and scanline rolling
        flicker_noise = math.sin(t * 37.0) * math.cos(t * 19.0)
        emissive_mult = max(0.2, min(1.8, 1.0 + flicker_noise * 0.8))
        
        # Occasional violent static jolt/jitter
        jitter_x = 0.0
        jitter_y = 0.0
        if math.sin(t * 7.5) > 0.85:
            jitter_x = (math.sin(t * 120.0) * 0.008) * self.scale
            jitter_y = (math.cos(t * 95.0) * 0.005) * self.scale

        # Slight body vibration from old internal transformer humming
        body_rot_z = math.sin(t * 45.0) * 0.003 if action == 'idle' else math.sin(t * 90.0) * 0.01

        return {
            'pos': (0.0, 0.3 * self.scale, 0.0),
            'rot': (0.0, 0.0, body_rot_z),
            'emissive_mult': emissive_mult,
            'part_transforms': {
                'body': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': 1.0
                },
                'screen': {
                    'pos': (jitter_x, jitter_y, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': emissive_mult
                }
            }
        }