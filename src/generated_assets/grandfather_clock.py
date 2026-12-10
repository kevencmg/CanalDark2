"""Prop 3D gerado automaticamente: Relógio de Pêndulo Antigo (`grandfather_clock`)."""

from __future__ import annotations

import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = "grandfather_clock"
ASSET_KIND = "prop"
FALLBACK_NATIVE = "wall_mirror"


class GeneratedAsset:
    """Relógio de pêndulo antigo (2.15m) com caixa em madeira, mostrador emissivo e pêndulo articulado."""

    def __init__(self, scale: float = 1.0, seed: int = 0) -> None:
        s = max(0.35, float(scale))
        self.scale = s
        self.seed = int(seed)
        self.is_emissive = True
        self.light_color = (0.95, 0.82, 0.56)

        wood_dark = (0.18, 0.11, 0.07)
        wood_mid = (0.26, 0.16, 0.10)
        brass = (0.78, 0.62, 0.24)
        dial_col = (0.86, 0.82, 0.72)

        body = PropMeshBuilder()
        # Base e coluna vertical (origem y=0)
        body.add_box((0.0, 0.16 * s, 0.0), (0.64 * s, 0.32 * s, 0.44 * s), wood_dark)
        body.add_box((-0.23 * s, 0.96 * s, -0.02 * s), (0.14 * s, 1.32 * s, 0.36 * s), wood_mid)
        body.add_box((0.23 * s, 0.96 * s, -0.02 * s), (0.14 * s, 1.32 * s, 0.36 * s), wood_mid)
        body.add_box((0.0, 0.96 * s, -0.17 * s), (0.52 * s, 1.32 * s, 0.06 * s), wood_dark)
        # Caixa superior do mostrador e topo arqueado
        body.add_box((0.0, 1.78 * s, 0.0), (0.60 * s, 0.48 * s, 0.42 * s), wood_mid)
        body.add_cone_frustum((0.0, 2.02 * s, 0.0), 0.32 * s, 0.10 * s, 0.20 * s, 6, wood_dark)
        # Mostrador claro levemente emissivo
        body.add_box((0.0, 1.78 * s, 0.215 * s), (0.38 * s, 0.36 * s, 0.02 * s), dial_col, emissive=0.55)
        # Ponteiro das horas fixo / base central
        body.add_box((0.04 * s, 1.79 * s, 0.232 * s), (0.11 * s, 0.022 * s, 0.015 * s), (0.08, 0.08, 0.09))

        pendulum = PropMeshBuilder()
        # Pivô no topo do compartimento interno (y = 1.44*s), haste desce até -0.82*s
        pendulum.add_box((0.0, -0.38 * s, 0.0), (0.025 * s, 0.76 * s, 0.02 * s), brass)
        pendulum.add_cone_frustum((0.0, -0.86 * s, 0.0), 0.11 * s, 0.11 * s, 0.04 * s, 8, brass, cap_bottom=True)

        minute_hand = PropMeshBuilder()
        minute_hand.add_box((0.0, 0.065 * s, 0.0), (0.018 * s, 0.14 * s, 0.012 * s), (0.05, 0.05, 0.06))

        self.parts = {
            "cabinet": {
                "verts": body.build_array(),
                "pivot": (0.0, 0.0, 0.0),
                "parent": None,
                "is_emissive": False,
                "is_eye": False,
            },
            "pendulum": {
                "verts": pendulum.build_array(),
                "pivot": (0.0, 1.44 * s, 0.04 * s),
                "parent": "cabinet",
                "is_emissive": False,
                "is_eye": False,
            },
            "minute_hand": {
                "verts": minute_hand.build_array(),
                "pivot": (0.0, 1.78 * s, 0.236 * s),
                "parent": "cabinet",
                "is_emissive": False,
                "is_eye": False,
            },
        }

    def update(self, t: float, action: str = "idle") -> dict:
        speed = 3.8 if action in ("vibrate_shake", "active", "power_on_flicker") else 2.2
        amp = 0.24 if action in ("vibrate_shake", "active") else 0.16
        swing_z = math.sin(t * speed) * amp
        jitter = math.sin(t * 28.0) * 0.012 if action == "vibrate_shake" else 0.0
        hand_rot = -(t * 1.1) % (2.0 * math.pi)
        em = 1.15 + 0.35 * math.sin(t * 14.0) if action in ("power_on_flicker", "active") else 0.72
        return {
            "pos": (jitter, 0.0, 0.0),
            "rot": (0.0, 0.0, 0.0),
            "emissive_mult": em,
            "part_transforms": {
                "cabinet": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, 0.0), "emissive_mult": em},
                "pendulum": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, swing_z), "emissive_mult": 1.0},
                "minute_hand": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, hand_rot), "emissive_mult": 1.0},
            },
        }
