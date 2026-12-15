import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'oil_lantern'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'table_lamp'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.scale = scale
        self.seed = seed
        self.is_emissive = True
        self.light_color = (1.0, 0.78, 0.42)
        
        s = scale
        self.parts = {}
        
        # 1. Base (Corpo principal da lanterna)
        mb_base = PropMeshBuilder()
        # Tanque inferior de óleo (latão)
        mb_base.add_cone_frustum((0.0, 0.0, 0.0), 0.12 * s, 0.15 * s, 0.10 * s, 8, (0.72, 0.54, 0.22))
        # Grade protetora inferior e aro
        mb_base.add_box((0.0, 0.11 * s, 0.0), (0.28 * s, 0.02 * s, 0.28 * s), (0.60, 0.44, 0.18))
        # Hastes laterais da estrutura fixa
        for side in (-1.0, 1.0):
            mb_base.add_box((side * 0.12 * s, 0.22 * s, 0.0), (0.02 * s, 0.24 * s, 0.02 * s), (0.55, 0.40, 0.16))
        # Topo da lanterna
        mb_base.add_cone_frustum((0.0, 0.34 * s, 0.0), 0.13 * s, 0.06 * s, 0.08 * s, 8, (0.65, 0.48, 0.20))
        mb_base.add_box((0.0, 0.39 * s, 0.0), (0.06 * s, 0.04 * s, 0.06 * s), (0.50, 0.36, 0.14))
        
        # Núcleo de vidro com chama (emissivo)
        mb_base.add_cone_frustum((0.0, 0.15 * s, 0.0), 0.11 * s, 0.11 * s, 0.16 * s, 8, (0.85, 0.90, 0.95), emissive=0.3)
        mb_base.add_box((0.0, 0.22 * s, 0.0), (0.04 * s, 0.08 * s, 0.04 * s), (1.0, 0.78, 0.42), emissive=1.0)
        
        self.parts['base'] = {
            'verts': mb_base.build_array(),
            'pivot': (0.0, 0.0, 0.0),
            'parent': None,
            'is_emissive': True,
            'is_eye': False
        }
        
        # 2. Alça oscilante (swinging handle)
        mb_handle = PropMeshBuilder()
        # Arco da alça pivotado no topo da lanterna (y = 0.38*s)
        mb_handle.add_box((0.0, 0.20 * s, 0.0), (0.02 * s, 0.40 * s, 0.30 * s), (0.50, 0.36, 0.14))
        mb_handle.add_box((0.0, 0.40 * s, 0.0), (0.02 * s, 0.02 * s, 0.32 * s), (0.55, 0.40, 0.16))
        
        self.parts['handle'] = {
            'verts': mb_handle.build_array(),
            'pivot': (0.0, 0.38 * s, 0.0),
            'parent': 'base',
            'is_emissive': False,
            'is_eye': False
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        emissive_mult = 1.0
        handle_rot_z = 0.0
        base_rot_y = 0.0
        base_pos_y = 0.0
        
        if action == 'idle':
            # Piscar suave da chama do óleo
            emissive_mult = 0.85 + 0.15 * math.sin(t * 12.0 + self.seed) * math.cos(t * 7.3)
            # Leve balanço natural da alça
            handle_rot_z = math.sin(t * 3.0) * 8.0
        elif action == 'walk' or action == 'run':
            emissive_mult = 0.80 + 0.20 * math.sin(t * 18.0)
            handle_rot_z = math.sin(t * 8.0) * 22.0
            base_pos_y = abs(math.sin(t * 10.0)) * 0.03 * self.scale
        elif action == 'interact':
            emissive_mult = 1.2
            handle_rot_z = math.sin(t * 15.0) * 35.0
            base_rot_y = math.sin(t * 5.0) * 15.0

        return {
            'pos': (0.0, base_pos_y, 0.0),
            'rot': (0.0, base_rot_y, 0.0),
            'emissive_mult': emissive_mult,
            'part_transforms': {
                'handle': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, 0.0, handle_rot_z),
                    'emissive_mult': 1.0
                }
            }
        }