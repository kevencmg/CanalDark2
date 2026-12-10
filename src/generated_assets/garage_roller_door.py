import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'garage_roller_door'
ASSET_KIND = 'prop'
FALLBACK_NATIVE = 'door_with_handle'

class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.scale = scale
        self.seed = seed
        self.is_emissive = True
        self.light_color = (0.95, 0.25, 0.10)

        s = scale
        self.parts = {}

        # -------------------------------------------------------------
        # Part 1: Frame & Overhead Housing Box
        # -------------------------------------------------------------
        mb_frame = PropMeshBuilder()

        dark_metal = (0.16, 0.17, 0.19)
        inner_track_col = (0.08, 0.08, 0.09)
        housing_col = (0.22, 0.21, 0.23)
        housing_dark = (0.15, 0.14, 0.15)
        rust_col = (0.36, 0.22, 0.14)
        yellow_strip = (0.72, 0.58, 0.12)
        black_strip = (0.12, 0.12, 0.13)

        # Side Guide Rails (Left & Right)
        rail_w = 0.12 * s
        rail_h = 2.50 * s
        rail_d = 0.16 * s
        rail_x = 1.75 * s

        # Left Guide Rail
        mb_frame.add_box((-rail_x, 1.25 * s, 0.0), (rail_w, rail_h, rail_d), dark_metal)
        mb_frame.add_box((-1.70 * s, 1.25 * s, 0.0), (0.06 * s, rail_h, 0.08 * s), inner_track_col)

        # Right Guide Rail
        mb_frame.add_box((rail_x, 1.25 * s, 0.0), (rail_w, rail_h, rail_d), dark_metal)
        mb_frame.add_box((1.70 * s, 1.25 * s, 0.0), (0.06 * s, rail_h, 0.08 * s), inner_track_col)

        # Overhead Roll Housing Unit
        box_w = 3.68 * s
        box_h = 0.44 * s
        box_d = 0.42 * s
        box_y = 2.72 * s

        mb_frame.add_box((0.0, box_y, 0.0), (box_w, box_h, box_d), housing_col)
        # End Brackets
        mb_frame.add_box((-1.86 * s, box_y, 0.0), (0.08 * s, 0.48 * s, 0.46 * s), housing_dark)
        mb_frame.add_box((1.86 * s, box_y, 0.0), (0.08 * s, 0.48 * s, 0.46 * s), housing_dark)

        # Rusted Upper Mount Lip
        mb_frame.add_box((0.0, 2.96 * s, 0.0), (3.72 * s, 0.05 * s, 0.44 * s), rust_col)
        mb_frame.add_box((0.0, 2.50 * s, 0.0), (3.60 * s, 0.04 * s, 0.20 * s), rust_col)

        # Hazard Warning Stripes along overhead fascia
        num_stripes = 14
        stripe_w = 3.50 * s / num_stripes
        for i in range(num_stripes):
            sx = -1.75 * s + (i + 0.5) * stripe_w
            scol = yellow_strip if i % 2 == 0 else black_strip
            mb_frame.add_box((sx, 2.54 * s, 0.215 * s), (stripe_w * 0.9, 0.06 * s, 0.01 * s), scol)

        # Overhead Red Warning/Status Indicator Light
        mb_frame.add_box((1.40 * s, 2.75 * s, 0.22 * s), (0.12 * s, 0.14 * s, 0.06 * s), housing_dark)
        mb_frame.add_box((1.40 * s, 2.75 * s, 0.26 * s), (0.08 * s, 0.08 * s, 0.04 * s), (0.95, 0.25, 0.10), emissive=1.0)

        # Rear Wall Brackets
        mb_frame.add_box((-1.50 * s, 2.72 * s, -0.22 * s), (0.12 * s, 0.36 * s, 0.06 * s), housing_dark)
        mb_frame.add_box((1.50 * s, 2.72 * s, -0.22 * s), (0.12 * s, 0.36 * s, 0.06 * s), housing_dark)

        self.parts['housing'] = {
            'verts': mb_frame.build_array(),
            'pivot': (0.0, 0.0, 0.0),
            'parent': None,
            'is_emissive': True,
            'is_eye': False
        }

        # -------------------------------------------------------------
        # Part 2: Corrugated Metal Rolling Shutter
        # -------------------------------------------------------------
        mb_shutter = PropMeshBuilder()

        num_slats = 16
        door_h = 2.48 * s
        door_w = 3.42 * s
        slat_h = door_h / num_slats

        slat_base_1 = (0.28, 0.29, 0.31)
        slat_base_2 = (0.22, 0.23, 0.25)
        rust_patch = (0.38, 0.24, 0.16)
        rust_patch_2 = (0.32, 0.20, 0.14)

        for i in range(num_slats):
            y_pos = (i + 0.5) * slat_h
            z_offset = 0.012 * s if i % 2 == 0 else -0.012 * s

            if i in (2, 3, 7, 11, 12):
                col = rust_patch if i % 2 == 0 else rust_patch_2
            else:
                col = slat_base_1 if i % 2 == 0 else slat_base_2

            # Main Slat Surface
            mb_shutter.add_box((0.0, y_pos, z_offset), (door_w, slat_h * 0.92, 0.04 * s), col)

            # Corrugated Horizontal Rib
            mb_shutter.add_box((0.0, y_pos, z_offset + 0.02 * s), (door_w * 0.99, slat_h * 0.35, 0.02 * s), col)

            # Rust Details
            if i in (3, 8, 12):
                rx = (-0.8 * s) if i % 2 == 0 else (0.6 * s)
                mb_shutter.add_box((rx, y_pos, z_offset + 0.025 * s), (0.60 * s, slat_h * 0.70, 0.015 * s), rust_patch)

        # Bottom Reinforcement Rail
        bottom_bar_y = 0.06 * s
        mb_shutter.add_box((0.0, bottom_bar_y, 0.0), (door_w + 0.02 * s, 0.12 * s, 0.08 * s), (0.18, 0.17, 0.18))
        # Rubber Seal
        mb_shutter.add_box((0.0, 0.01 * s, 0.0), (door_w + 0.02 * s, 0.02 * s, 0.06 * s), (0.05, 0.05, 0.06))

        # Bottom Handles & Center Lock Unit
        mb_shutter.add_box((-0.65 * s, 0.08 * s, 0.05 * s), (0.22 * s, 0.04 * s, 0.04 * s), (0.12, 0.12, 0.13))
        mb_shutter.add_box((0.65 * s, 0.08 * s, 0.05 * s), (0.22 * s, 0.04 * s, 0.04 * s), (0.12, 0.12, 0.13))
        mb_shutter.add_box((0.0, 0.08 * s, 0.045 * s), (0.18 * s, 0.08 * s, 0.03 * s), (0.45, 0.42, 0.32))
        mb_shutter.add_box((0.0, 0.08 * s, 0.062 * s), (0.04 * s, 0.04 * s, 0.01 * s), (0.10, 0.10, 0.10))

        self.parts['shutter'] = {
            'verts': mb_shutter.build_array(),
            'pivot': (0.0, 0.0, 0.0),
            'parent': None,
            'is_emissive': False,
            'is_eye': False
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        shutter_dy = 0.0
        shutter_dz = 0.0

        pulse = 0.8 + 0.2 * math.sin(t * 3.0)

        if action == 'open':
            open_factor = min(1.0, max(0.0, (t * 0.5) % 2.0))
            shutter_dy = open_factor * 2.10 * self.scale
            pulse = 0.5 + 0.5 * math.sin(t * 10.0)
        elif action == 'close':
            close_factor = 1.0 - min(1.0, max(0.0, (t * 0.5) % 2.0))
            shutter_dy = close_factor * 2.10 * self.scale
            pulse = 0.5 + 0.5 * math.sin(t * 10.0)
        elif action == 'shake':
            shutter_dy = math.sin(t * 25.0) * 0.015 * self.scale
            shutter_dz = math.cos(t * 30.0) * 0.010 * self.scale
            pulse = 0.3 + 0.7 * math.sin(t * 15.0)

        emissive_mult = pulse

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': emissive_mult,
            'part_transforms': {
                'housing': {
                    'pos': (0.0, 0.0, 0.0),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': emissive_mult
                },
                'shutter': {
                    'pos': (0.0, shutter_dy, shutter_dz),
                    'rot': (0.0, 0.0, 0.0),
                    'emissive_mult': 1.0
                }
            }
        }