"""Prop 3D gerado automaticamente: Cadeira de Rodas Enferrujada (`rusty_wheelchair`)."""

from __future__ import annotations

import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = "rusty_wheelchair"
ASSET_KIND = "prop"
FALLBACK_NATIVE = "rocking_chair"


class GeneratedAsset:
    """Prop articulado procedural `rusty_wheelchair` com origem em y=0 e animação determinística."""

    def __init__(self, scale: float = 1.0, seed: int = 0) -> None:
        s = max(0.35, float(scale))
        self.scale = s
        self.seed = int(seed)
        self.is_emissive = True
        self.light_color = (0.95, 0.78, 0.48)

        base_col = (0.24, 0.18, 0.13)
        accent_col = (0.58, 0.48, 0.28)
        glow_col = (0.98, 0.74, 0.36)

        base_mb = PropMeshBuilder()
        base_mb.add_box((0.0, 0.24 * s, 0.0), (0.52 * s, 0.48 * s, 0.46 * s), base_col)
        base_mb.add_box((0.0, 0.56 * s, 0.0), (0.40 * s, 0.24 * s, 0.36 * s), accent_col)

        moving_mb = PropMeshBuilder()
        moving_mb.add_box((0.0, 0.14 * s, 0.0), (0.34 * s, 0.28 * s, 0.30 * s), base_col)
        moving_mb.add_box((0.0, 0.16 * s, 0.16 * s), (0.14 * s, 0.14 * s, 0.03 * s), glow_col, emissive=0.9)

        self.parts = {
            "base": {"verts": base_mb.build_array(), "pivot": (0.0, 0.0, 0.0), "parent": None, "is_emissive": False, "is_eye": False},
            "moving_part": {"verts": moving_mb.build_array(), "pivot": (0.0, 0.68 * s, 0.0), "parent": "base", "is_emissive": True, "is_eye": False},
        }

    def update(self, t: float, action: str = "idle") -> dict:
        osc = math.sin(t * (5.2 if action != "idle" else 2.0)) * 0.18
        em = 0.85 + 0.35 * math.sin(t * 10.0)
        return {
            "pos": (0.0, 0.0, 0.0),
            "rot": (0.0, 0.0, 0.0),
            "emissive_mult": em,
            "part_transforms": {
                "base": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.0, 0.0), "emissive_mult": 1.0},
                "moving_part": {"pos": (0.0, 0.0, 0.0), "rot": (osc * 0.5, osc, 0.0), "emissive_mult": em},
            },
        }
