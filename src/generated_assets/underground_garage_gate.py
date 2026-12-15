import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'underground_garage_gate'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'cardboard_box_stack'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.scale = scale
        self.seed = seed
        self.is_emissive = True
        self.light_color = (0.7, 0.7, 0.7)
        self.parts = {}
        
        s = scale
        
        # 1. Main Frame / Housing structure at the top and sides
        mb_frame = PropMeshBuilder()
        # Left pillar
        mb_frame.add_box((-2.05 * s, 1.5 * s, 0.0), (0.1 * s, 3.0 * s, 0.2 * s), (0.22, 0.23, 0.25))
        # Right pillar
        mb_frame.add_box((2.05 * s, 1.5 * s, 0.0), (0.1 * s, 3.0 * s, 0.2 * s), (0.22, 0.23, 0.25))
        # Top roll housing drum container
        mb_frame.add_box((0.0, 3.0 * s, 0.0), (4.2 * s, 0.4 * s, 0.4 * s), (0.18, 0.19, 0.21))
        # Rust streaks on frame
        mb_frame.add_box((-2.02 * s, 1.2 * s, 0.05 * s), (0.02 * s, 0.8 * s, 0.05 * s), (0.42, 0.22, 0.12))
        mb_frame.add_box((2.02 * s, 1.8 * s, -0.05 * s), (0.02 * s, 0.6 * s, 0.05 * s), (0.40, 0.20, 0.10))
        
        self.parts['frame'] = {
            'verts': mb_frame.build_array(),
            'pivot': (0.0, 0.0, 0.0),
            'parent': None,
            'is_emissive': False,
            'is_eye': False
        }

        # 2. Manual Chain Hoist Mechanism on the right side
        mb_hoist = PropMeshBuilder()
        # Gear box housing
        mb_hoist.add_box((2.2 * s, 2.8 * s, 0.0), (0.2 * s, 0.3 * s, 0.3 * s), (0.25, 0.25, 0.27))
        # Chain loop hanging down
        mb_hoist.add_box((2.25 * s, 1.6 * s, 0.12 * s), (0.04 * s, 1.8 * s, 0.04 * s), (0.35, 0.35, 0.38))
        mb_hoist.add_box((2.15 * s, 1.6 * s, 0.12 * s), (0.04 * s, 1.8 * s, 0.04 * s), (0.35, 0.35, 0.38))
        
        self.parts['chain_hoist'] = {
            'verts': mb_hoist.build_array(),
            'pivot': (2.2 * s, 2.8 * s, 0.0),
            'parent': 'frame',
            'is_emissive': False,
            'is_eye': False
        }

        # 3. Roll-up Metal Gate Curtain (Slats) - can slide up/down dynamically
        mb_gate = PropMeshBuilder()
        # Create horizontal ribbed metal slats stacked vertically
        num_slats = 15
        slat_h = 3.0 / num_slats
        for i in range(num_slats):
            y_pos = (i + 0.5) * slat_h * s
            # Alternate slightly in shade/rust for PS1 look
            col = (0.32, 0.34, 0.36) if i % 2 == 0 else (0.28, 0.30, 0.32)
            if i % 5 == 1:
                col = (0.38, 0.22, 0.14) # Rust patch
            mb_gate.add_box((0.0, y_pos, 0.0), (3.9 * s, slat_h * s * 0.95, 0.08 * s), col)
            
        self.parts['gate_curtain'] = {
            'verts': mb_gate.build_array(),
            'pivot': (0.0, 3.0 * s, 0.0),
            'parent': 'frame',
            'is_emissive': False,
            'is_eye': False
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        # Idle gentle swing/clanking vibration, or active rolling up/down based on action
        dy = 0.0
        rot_chain = 0.0
        
        if action == 'open':
            # Roll up gate
            progress = (math.sin(t * 1.5) + 1.0) * 0.5 # 0 to 1 cycle
            dy = progress * 2.2
            rot_chain = t * 180.0
        elif action == 'close':
            dy = 0.0
        else:
            # Idle industrial vibration
            dy = math.sin(t * 12.0) * 0.01
            rot_chain = math.sin(t * 4.0) * 5.0

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': 1.0,
            'part_transforms': {
                'frame': {'pos': (0.0, 0.0, 0.0), 'rot': (0.0, 0.0, 0.0), 'emissive_mult': 1.0},
                'chain_hoist': {'pos': (0.0, 0.0, 0.0), 'rot': (0.0, 0.0, rot_chain), 'emissive_mult': 1.0},
                'gate_curtain': {'pos': (0.0, dy, 0.0), 'rot': (0.0, 0.0, 0.0), 'emissive_mult': 1.0}
            }
        }