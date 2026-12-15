import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'flashing_doorknob'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'door_with_handle'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        s = scale
        self.is_emissive = True
        self.light_color = (1.0, 0.88, 0.45)
        self.parts = {}

        # ------------------------------------------------------------------
        # 1. Door Base & Frame
        # ------------------------------------------------------------------
        mb_door = PropMeshBuilder()
        frame_col = (0.22, 0.14, 0.08)
        wood_dark = (0.18, 0.11, 0.06)
        wood_main = (0.32, 0.20, 0.11)
        hinge_col = (0.65, 0.55, 0.28)

        # Outer Door Frame (Left, Right, Top Header)
        mb_door.add_box((-0.46 * s, 1.05 * s, 0.0), (0.08 * s, 2.10 * s, 0.10 * s), frame_col)
        mb_door.add_box((0.46 * s, 1.05 * s, 0.0), (0.08 * s, 2.10 * s, 0.10 * s), frame_col)
        mb_door.add_box((0.0, 2.06 * s, 0.0), (1.00 * s, 0.08 * s, 0.10 * s), frame_col)

        # Main Door Panel
        mb_door.add_box((0.0, 1.01 * s, 0.0), (0.84 * s, 2.00 * s, 0.04 * s), wood_main)

        # Decorative Recessed Panels (Front & Back)
        for side in (-0.015 * s, 0.015 * s):
            mb_door.add_box((0.0, 1.45 * s, side), (0.64 * s, 0.70 * s, 0.02 * s), wood_dark)
            mb_door.add_box((0.0, 0.55 * s, side), (0.64 * s, 0.70 * s, 0.02 * s), wood_dark)

        # Brass Hinges
        mb_door.add_box((-0.41 * s, 1.65 * s, 0.0), (0.03 * s, 0.12 * s, 0.045 * s), hinge_col)
        mb_door.add_box((-0.41 * s, 0.35 * s, 0.0), (0.03 * s, 0.12 * s, 0.045 * s), hinge_col)

        # Latch Plate (Right Side)
        mb_door.add_box((0.31 * s, 1.00 * s, 0.0), (0.04 * s, 0.18 * s, 0.042 * s), hinge_col)

        self.parts['door_base'] = {
            'verts': mb_door.build_array(),
            'pivot': (0.0, 0.0, 0.0),
            'parent': None,
            'is_emissive': False,
            'is_eye': False
        }

        # ------------------------------------------------------------------
        # 2. Main Brass Doorknob
        # ------------------------------------------------------------------
        knob_x = 0.30 * s
        knob_y = 1.00 * s
        knob_z = 0.02 * s

        mb_knob = PropMeshBuilder()
        brass_base = (0.75, 0.62, 0.25)
        brass_mid = (0.90, 0.76, 0.30)
        brass_bright = (0.98, 0.86, 0.38)
        keyhole_dark = (0.10, 0.08, 0.05)

        # Mounting Rose / Backplate
        mb_knob.add_box((0.0, 0.0, 0.004 * s), (0.09 * s, 0.09 * s, 0.008 * s), brass_base)
        mb_knob.add_box((0.0, 0.0, 0.010 * s), (0.075 * s, 0.075 * s, 0.006 * s), brass_mid)

        # Stem / Neck
        mb_knob.add_box((0.0, 0.0, 0.025 * s), (0.03 * s, 0.03 * s, 0.026 * s), brass_base)

        # Main Round Knob Body (~0.1m diameter approximation via multi-layer poly)
        mb_knob.add_box((0.0, 0.0, 0.055 * s), (0.095 * s, 0.095 * s, 0.036 * s), brass_bright)
        mb_knob.add_box((0.0, 0.0, 0.055 * s), (0.075 * s, 0.105 * s, 0.036 * s), brass_bright)
        mb_knob.add_box((0.0, 0.0, 0.055 * s), (0.105 * s, 0.075 * s, 0.036 * s), brass_bright)
        mb_knob.add_box((0.0, 0.0, 0.074 * s), (0.07 * s, 0.07 * s, 0.012 * s), brass_mid)

        # Front Keyhole slot detail
        mb_knob.add_box((0.0, -0.004 * s, 0.081 * s), (0.012 * s, 0.024 * s, 0.003 * s), keyhole_dark)

        self.parts['knob_main'] = {
            'verts': mb_knob.build_array(),
            'pivot': (knob_x, knob_y, knob_z),
            'parent': 'door_base',
            'is_emissive': False,
            'is_eye': False
        }

        # ------------------------------------------------------------------
        # 3. Motion Blur Ghost Shells
        # ------------------------------------------------------------------
        mb_blur1 = PropMeshBuilder()
        blur_col1 = (1.0, 0.88, 0.40)
        mb_blur1.add_box((0.0, 0.0, 0.055 * s), (0.105 * s, 0.105 * s, 0.040 * s), blur_col1, emissive=0.4)
        mb_blur1.add_box((0.0, 0.0, 0.055 * s), (0.085 * s, 0.118 * s, 0.040 * s), blur_col1, emissive=0.4)

        self.parts['knob_blur_1'] = {
            'verts': mb_blur1.build_array(),
            'pivot': (0.0, 0.0, 0.0),
            'parent': 'knob_main',
            'is_emissive': True,
            'is_eye': False
        }

        mb_blur2 = PropMeshBuilder()
        blur_col2 = (1.0, 0.95, 0.55)
        mb_blur2.add_box((0.0, 0.0, 0.055 * s), (0.118 * s, 0.118 * s, 0.045 * s), blur_col2, emissive=0.7)

        self.parts['knob_blur_2'] = {
            'verts': mb_blur2.build_array(),
            'pivot': (0.0, 0.0, 0.0),
            'parent': 'knob_main',
            'is_emissive': True,
            'is_eye': False
        }

        # ------------------------------------------------------------------
        # 4. Flashing Core Element
        # ------------------------------------------------------------------
        mb_flash = PropMeshBuilder()
        flash_col = (1.0, 0.96, 0.70)
        mb_flash.add_box((0.0, 0.0, 0.058 * s), (0.05 * s, 0.05 * s, 0.03 * s), flash_col, emissive=1.0)
        mb_flash.add_box((0.0, 0.0, 0.080 * s), (0.035 * s, 0.035 * s, 0.01 * s), (1.0, 1.0, 0.90), emissive=1.0)

        self.parts['flash_light'] = {
            'verts': mb_flash.build_array(),
            'pivot': (0.0, 0.0, 0.0),
            'parent': 'knob_main',
            'is_emissive': True,
            'is_eye': True
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        # Rapid rattling vibration calculation (high-frequency sinusoids)
        vib_x = math.sin(t * 75.0) * 0.003 + math.cos(t * 130.0) * 0.002
        vib_y = math.cos(t * 85.0) * 0.003 + math.sin(t * 145.0) * 0.002
        vib_z = math.sin(t * 95.0) * 0.004

        rot_x = math.sin(t * 90.0) * 0.15 + math.cos(t * 160.0) * 0.10
        rot_y = math.cos(t * 105.0) * 0.15 + math.sin(t * 175.0) * 0.10
        rot_z = math.sin(t * 120.0) * 0.35 + math.cos(t * 200.0) * 0.20

        # Subtle frame vibration
        door_rot_y = math.sin(t * 40.0) * 0.012

        # Dynamic motion blur offsets trailing behind main vibration
        blur1_dx = -vib_x * 1.8
        blur1_dy = -vib_y * 1.8
        blur1_dz = -vib_z * 1.8

        blur2_dx = -vib_x * 3.2
        blur2_dy = -vib_y * 3.2
        blur2_dz = -vib_z * 3.2

        # Flashing light pulse and stroboscopic burst
        strobe = 0.5 + 0.5 * math.sin(t * 50.0)
        burst = 1.0 if (math.sin(t * 13.0) > 0.6) else 0.35
        flash_emissive = (strobe * burst) * 2.2

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': 1.0,
            'part_transforms': {
                'door_base': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, door_rot_y, 0.0),
                    'emissive_mult': 1.0
                },
                'knob_main': {
                    'pos': (vib_x, vib_y, vib_z),
                    'rot': (rot_x, rot_y, rot_z),
                    'emissive_mult': 1.0
                },
                'knob_blur_1': {
                    'pos': (blur1_dx, blur1_dy, blur1_dz),
                    'rot': (rot_x * 0.7, rot_y * 0.7, rot_z * 0.7),
                    'emissive_mult': 0.7 + 0.3 * strobe
                },
                'knob_blur_2': {
                    'pos': (blur2_dx, blur2_dy, blur2_dz),
                    'rot': (rot_x * 0.4, rot_y * 0.4, rot_z * 0.4),
                    'emissive_mult': 0.4 + 0.6 * strobe
                },
                'flash_light': {
                    'pos': (vib_x * 0.5, vib_y * 0.5, vib_z * 0.5),
                    'rot': (rot_x, rot_y, rot_z),
                    'emissive_mult': flash_emissive
                }
            }
        }