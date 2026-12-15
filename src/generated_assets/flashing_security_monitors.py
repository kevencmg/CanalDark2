import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'flashing_security_monitors'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'security_monitors'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.scale = scale
        self.seed = seed
        self.is_emissive = True
        self.light_color = (0.25, 0.85, 0.45)  # Phosphor green / CRT screen glow
        
        s = scale
        self.parts = {}

        # ------------------------------------------------------------------
        # 1. BASE FRAME, RACK & CRT HOUSINGS
        # ------------------------------------------------------------------
        mb_frame = PropMeshBuilder()
        dark_metal = (0.12, 0.13, 0.15)
        frame_steel = (0.20, 0.22, 0.25)
        casing_beige = (0.28, 0.27, 0.24)
        casing_dark = (0.16, 0.16, 0.18)
        cable_black = (0.05, 0.05, 0.06)
        led_red = (0.9, 0.1, 0.05)
        led_green = (0.1, 0.9, 0.2)

        # Main Wall Mounting Plate & Vertical Support Struts
        mb_frame.add_box((0.0, 1.25 * s, -0.32 * s), (1.70 * s, 1.30 * s, 0.04 * s), dark_metal)
        mb_frame.add_box((-0.65 * s, 1.25 * s, -0.28 * s), (0.08 * s, 1.40 * s, 0.06 * s), frame_steel)
        mb_frame.add_box((0.65 * s, 1.25 * s, -0.28 * s), (0.08 * s, 1.40 * s, 0.06 * s), frame_steel)
        
        # Horizontal Mounting Arms (Top & Bottom pairs)
        mb_frame.add_box((0.0, 1.55 * s, -0.24 * s), (1.60 * s, 0.06 * s, 0.06 * s), frame_steel)
        mb_frame.add_box((0.0, 0.95 * s, -0.24 * s), (1.60 * s, 0.06 * s, 0.06 * s), frame_steel)

        # Rack Shelf Unit (Multiplexer / VCR Switcher at base of mount)
        mb_frame.add_box((0.0, 0.50 * s, -0.20 * s), (1.40 * s, 0.18 * s, 0.30 * s), casing_dark)
        # VCR Buttons & Details
        mb_frame.add_box((-0.40 * s, 0.52 * s, -0.04 * s), (0.45 * s, 0.06 * s, 0.02 * s), (0.08, 0.08, 0.09))
        mb_frame.add_box((0.35 * s, 0.54 * s, -0.04 * s), (0.04 * s, 0.04 * s, 0.02 * s), led_red, emissive=0.8)
        mb_frame.add_box((0.45 * s, 0.54 * s, -0.04 * s), (0.04 * s, 0.04 * s, 0.02 * s), led_green, emissive=0.8)
        mb_frame.add_box((0.55 * s, 0.54 * s, -0.04 * s), (0.04 * s, 0.04 * s, 0.02 * s), led_green, emissive=0.8)

        # 4 CRT Outer Housings (2 Top, 2 Bottom) - Tilted slightly forward
        monitor_positions = [
            (-0.44 * s, 1.55 * s, -0.16 * s),  # Top Left
            (0.44 * s, 1.55 * s, -0.16 * s),   # Top Right
            (-0.44 * s, 0.95 * s, -0.16 * s),  # Bottom Left
            (0.44 * s, 0.95 * s, -0.16 * s),   # Bottom Right
        ]

        for i, (mx, my, mz) in enumerate(monitor_positions):
            # Outer beige plastic box (deep tube rear)
            mb_frame.add_box((mx, my, mz), (0.72 * s, 0.50 * s, 0.40 * s), casing_beige, tilt_x=0.08)
            # Front bezel frame
            mb_frame.add_box((mx, my, mz + 0.18 * s), (0.74 * s, 0.52 * s, 0.06 * s), casing_dark, tilt_x=0.08)
            # Power LED on monitor bezel
            led_col = led_green if i % 2 == 0 else led_red
            mb_frame.add_box((mx + 0.30 * s, my - 0.21 * s, mz + 0.22 * s), (0.025 * s, 0.025 * s, 0.02 * s), led_col, emissive=0.9)
            # Hanging Cables behind each monitor
            mb_frame.add_box((mx, my - 0.20 * s, mz - 0.15 * s), (0.04 * s, 0.25 * s, 0.04 * s), cable_black)

        self.parts['frame'] = {
            'verts': mb_frame.build_array(),
            'pivot': (0.0, 0.0, 0.0),
            'parent': None,
            'is_emissive': False,
            'is_eye': False
        }

        # ------------------------------------------------------------------
        # 2. INDIVIDUAL FLICKERING SCREENS
        # ------------------------------------------------------------------
        
        # Screen 1: Top Left - Glitched Surveillance Corridor Footage (Dark Cyan/Blue + Geometry)
        mb_s1 = PropMeshBuilder()
        s1_pos = (-0.44 * s, 1.55 * s, 0.03 * s)
        # Curved CRT Face Base
        mb_s1.add_box(s1_pos, (0.64 * s, 0.44 * s, 0.02 * s), (0.10, 0.15, 0.20), emissive=0.7, tilt_x=0.08)
        # Dark Hallway Silhouette lines
        mb_s1.add_box((s1_pos[0], s1_pos[1] - 0.05 * s, s1_pos[2] + 0.01 * s), (0.24 * s, 0.32 * s, 0.01 * s), (0.03, 0.05, 0.08), emissive=0.3, tilt_x=0.08)
        mb_s1.add_box((s1_pos[0] - 0.18 * s, s1_pos[1], s1_pos[2] + 0.01 * s), (0.12 * s, 0.40 * s, 0.01 * s), (0.18, 0.24, 0.32), emissive=0.8, tilt_x=0.08)
        # Glitch scanline bar across top left screen
        mb_s1.add_box((s1_pos[0], s1_pos[1] + 0.10 * s, s1_pos[2] + 0.015 * s), (0.64 * s, 0.04 * s, 0.01 * s), (0.40, 0.60, 0.70), emissive=1.0, tilt_x=0.08)
        
        self.parts['screen_top_left'] = {
            'verts': mb_s1.build_array(),
            'pivot': s1_pos,
            'parent': 'frame',
            'is_emissive': True,
            'is_eye': False
        }

        # Screen 2: Top Right - Glowing Green Matrix / Error Codes
        mb_s2 = PropMeshBuilder()
        s2_pos = (0.44 * s, 1.55 * s, 0.03 * s)
        # Green Phosphor Base
        mb_s2.add_box(s2_pos, (0.64 * s, 0.44 * s, 0.02 * s), (0.05, 0.35, 0.12), emissive=0.9, tilt_x=0.08)
        # Vertical / Horizontal Code Blocks (Low poly text lines)
        for line_y in [-0.12, -0.04, 0.04, 0.12]:
            mb_s2.add_box((s2_pos[0] - 0.08 * s, s2_pos[1] + line_y * s, s2_pos[2] + 0.01 * s), (0.40 * s, 0.03 * s, 0.01 * s), (0.25, 0.95, 0.40), emissive=1.0, tilt_x=0.08)
            mb_s2.add_box((s2_pos[0] + 0.20 * s, s2_pos[1] + line_y * s, s2_pos[2] + 0.01 * s), (0.10 * s, 0.03 * s, 0.01 * s), (0.15, 0.70, 0.28), emissive=0.8, tilt_x=0.08)
        
        self.parts['screen_top_right'] = {
            'verts': mb_s2.build_array(),
            'pivot': s2_pos,
            'parent': 'frame',
            'is_emissive': True,
            'is_eye': True
        }

        # Screen 3: Bottom Left - Static Noise & Glitch Bars
        mb_s3 = PropMeshBuilder()
        s3_pos = (-0.44 * s, 0.95 * s, 0.03 * s)
        # White / Grey Noise Screen
        mb_s3.add_box(s3_pos, (0.64 * s, 0.44 * s, 0.02 * s), (0.50, 0.52, 0.55), emissive=0.85, tilt_x=0.08)
        # Glitch interference block 1
        mb_s3.add_box((s3_pos[0] + 0.05 * s, s3_pos[1] + 0.06 * s, s3_pos[2] + 0.01 * s), (0.50 * s, 0.08 * s, 0.01 * s), (0.10, 0.10, 0.12), emissive=0.2, tilt_x=0.08)
        # Glitch interference block 2
        mb_s3.add_box((s3_pos[0] - 0.10 * s, s3_pos[1] - 0.08 * s, s3_pos[2] + 0.01 * s), (0.35 * s, 0.05 * s, 0.01 * s), (0.85, 0.90, 0.95), emissive=1.0, tilt_x=0.08)
        
        self.parts['screen_bot_left'] = {
            'verts': mb_s3.build_array(),
            'pivot': s3_pos,
            'parent': 'frame',
            'is_emissive': True,
            'is_eye': False
        }

        # Screen 4: Bottom Right - Camera Offline / Dark Red Warning Symbol
        mb_s4 = PropMeshBuilder()
        s4_pos = (0.44 * s, 0.95 * s, 0.03 * s)
        # Dark Tinted Screen
        mb_s4.add_box(s4_pos, (0.64 * s, 0.44 * s, 0.02 * s), (0.08, 0.06, 0.07), emissive=0.4, tilt_x=0.08)
        # Red Warning Box in Center
        mb_s4.add_box((s4_pos[0], s4_pos[1], s4_pos[2] + 0.01 * s), (0.22 * s, 0.16 * s, 0.01 * s), (0.85, 0.15, 0.10), emissive=0.95, tilt_x=0.08)
        mb_s4.add_box((s4_pos[0], s4_pos[1], s4_pos[2] + 0.015 * s), (0.16 * s, 0.10 * s, 0.01 * s), (0.05, 0.02, 0.02), emissive=0.2, tilt_x=0.08)

        self.parts['screen_bot_right'] = {
            'verts': mb_s4.build_array(),
            'pivot': s4_pos,
            'parent': 'frame',
            'is_emissive': True,
            'is_eye': False
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        # High-frequency erratic CRT flickering logic using pseudo-random sine wave combinations
        seed_offset = self.seed * 3.1415
        
        # Base global flicker multiplier
        flicker_fast = math.sin(t * 55.0 + seed_offset) * math.cos(t * 33.0)
        flicker_slow = math.sin(t * 8.0 + seed_offset)
        
        # Occasional blackout dropouts (CRT sync dropouts)
        drop_chance = math.sin(t * 12.5 + seed_offset)
        is_dropped = drop_chance > 0.92

        global_emissive = 0.05 if is_dropped else max(0.2, 0.85 + 0.25 * flicker_fast + 0.1 * flicker_slow)

        # Individual screen flickers & micro glitch displacements
        # Top-Left (Dark Hallway footage)
        tl_flicker = 0.0 if is_dropped else max(0.1, 0.8 + 0.3 * math.sin(t * 41.0))
        tl_shift = 0.008 * math.sin(t * 90.0) if math.sin(t * 19.0) > 0.7 else 0.0

        # Top-Right (Green Error Code text lines)
        tr_flicker = 0.0 if is_dropped else max(0.2, 0.9 + 0.4 * math.sin(t * 67.0 + 1.2))
        tr_shift = 0.012 * math.cos(t * 110.0) if math.sin(t * 23.0) > 0.6 else 0.0

        # Bottom-Left (Static Noise)
        bl_flicker = 0.0 if is_dropped else max(0.3, 0.75 + 0.35 * math.cos(t * 83.0 + 2.4))
        bl_shift = 0.015 * math.sin(t * 130.0) if math.sin(t * 15.0) > 0.5 else 0.0

        # Bottom-Right (Red Warning)
        br_pulse = 0.5 + 0.5 * math.sin(t * 6.0)
        br_flicker = 0.0 if is_dropped else max(0.15, br_pulse * 0.9 + 0.2 * math.sin(t * 37.0))
        br_shift = 0.0

        # Static frame vibration under severe glitch
        frame_shake = 0.002 * math.sin(t * 75.0) if is_dropped else 0.0

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': global_emissive,
            'part_transforms': {
                'frame': {
                    'pos': (frame_shake, 0.0, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': 1.0,
                },
                'screen_top_left': {
                    'pos': (0.0, tl_shift, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': tl_flicker,
                },
                'screen_top_right': {
                    'pos': (tr_shift, 0.0, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': tr_flicker,
                },
                'screen_bot_left': {
                    'pos': (0.0, bl_shift, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': bl_flicker,
                },
                'screen_bot_right': {
                    'pos': (br_shift, 0.0, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': br_flicker,
                },
            }
        }