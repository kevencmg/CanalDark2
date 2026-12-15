import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'bedroom_floor_boards'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'bed_with_blanket'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.is_emissive = False
        self.light_color = (1.0, 1.0, 1.0)
        s = scale

        mb = PropMeshBuilder()

        # Wooden floorboards layout: 
        # A flat rectangular floor section made of multiple dark brown planks,
        # 0.05 meters thickness, oriented along the Z-axis, centered around origin at y = 0.
        
        plank_colors = [
            (0.24, 0.15, 0.09),
            (0.20, 0.12, 0.07),
            (0.27, 0.17, 0.10),
            (0.22, 0.13, 0.08),
            (0.25, 0.16, 0.09)
        ]

        num_planks = 6
        total_width = 2.0 * s
        plank_width = total_width / num_planks
        plank_length = 3.0 * s
        plank_thickness = 0.05 * s

        np.random.seed(seed)
        
        for i in range(num_planks):
            x_pos = -total_width / 2.0 + (i + 0.5) * plank_width
            color = plank_colors[i % len(plank_colors)]
            
            # Slight random vertical offset to simulate uneven worn floorboards that creak under pressure
            y_offset = (np.random.rand() - 0.5) * 0.008 * s
            
            mb.add_box(
                (x_pos, y_offset, 0.0),
                (plank_width * 0.96, plank_thickness, plank_length),
                color
            )

        self.parts = {
            'body': {
                'verts': mb.build_array(),
                'pivot': (0.0, 0.0, 0.0),
                'parent': None,
                'is_emissive': False,
                'is_eye': False
            }
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        emissive_mult = 1.0
        pos_y = 0.0
        rot_x = 0.0
        rot_z = 0.0

        if action == 'active' or action == 'walk':
            # Creaking pressure effect: subtle vibration/tilt when stepped on
            rot_x = math.sin(t * 18.0) * 0.005
            rot_z = math.cos(t * 14.0) * 0.004
            pos_y = math.sin(t * 22.0) * 0.002

        return {
            'pos': (0.0, pos_y, 0.0),
            'rot': (rot_x, 0.0, rot_z),
            'emissive_mult': emissive_mult,
            'part_transforms': {}
        }