"""Entidade 3D gerada automaticamente: Criatura Alada (`mothman_winged`)."""

from __future__ import annotations

import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = "mothman_winged"
ASSET_KIND = "entity"
FALLBACK_NATIVE = "skinwalker_biped"


class GeneratedAsset:
    """Criptídeo alado noturno (2.2m) com asas articuladas, antenas e olhos vermelhos emissivos."""

    def __init__(self, scale: float = 1.0, seed: int = 0) -> None:
        s = max(0.5, float(scale))
        self.scale = s
        self.seed = int(seed)
        self.is_emissive = True
        self.light_color = (1.0, 0.16, 0.12)

        dark_chitin = (0.06, 0.06, 0.08)
        wing_dark = (0.11, 0.10, 0.13)
        eye_red = (1.0, 0.14, 0.10)

        pelvis_mb = PropMeshBuilder()
        pelvis_mb.add_box((0.0, 0.0, 0.0), (0.36 * s, 0.20 * s, 0.22 * s), dark_chitin)

        torso_mb = PropMeshBuilder()
        torso_mb.add_box((0.0, 0.36 * s, 0.0), (0.48 * s, 0.72 * s, 0.26 * s), dark_chitin)

        head_mb = PropMeshBuilder()
        head_mb.add_box((0.0, 0.15 * s, 0.0), (0.28 * s, 0.30 * s, 0.26 * s), dark_chitin)
        # Olhos grandes vermelhos voltados para -Z (convenção CharacterRig3D)
        head_mb.add_box((-0.072 * s, 0.17 * s, -0.135 * s), (0.075 * s, 0.055 * s, 0.03 * s), eye_red, emissive=1.0)
        head_mb.add_box((0.072 * s, 0.17 * s, -0.135 * s), (0.075 * s, 0.055 * s, 0.03 * s), eye_red, emissive=1.0)
        # Antenas
        head_mb.add_box((-0.08 * s, 0.36 * s, -0.02 * s), (0.03 * s, 0.22 * s, 0.03 * s), wing_dark, tilt_z=0.35)
        head_mb.add_box((0.08 * s, 0.36 * s, -0.02 * s), (0.03 * s, 0.22 * s, 0.03 * s), wing_dark, tilt_z=-0.35)

        l_wing_mb = PropMeshBuilder()
        l_wing_mb.add_box((-0.55 * s, 0.08 * s, 0.04 * s), (1.10 * s, 0.92 * s, 0.04 * s), wing_dark, tilt_z=0.14)
        l_wing_mb.add_box((-0.95 * s, -0.22 * s, 0.06 * s), (0.56 * s, 0.58 * s, 0.03 * s), dark_chitin, tilt_z=-0.22)

        r_wing_mb = PropMeshBuilder()
        r_wing_mb.add_box((0.55 * s, 0.08 * s, 0.04 * s), (1.10 * s, 0.92 * s, 0.04 * s), wing_dark, tilt_z=-0.14)
        r_wing_mb.add_box((0.95 * s, -0.22 * s, 0.06 * s), (0.56 * s, 0.58 * s, 0.03 * s), dark_chitin, tilt_z=0.22)

        l_arm_mb = PropMeshBuilder()
        l_arm_mb.add_box((0.0, -0.34 * s, 0.0), (0.10 * s, 0.68 * s, 0.10 * s), dark_chitin)
        r_arm_mb = PropMeshBuilder()
        r_arm_mb.add_box((0.0, -0.34 * s, 0.0), (0.10 * s, 0.68 * s, 0.10 * s), dark_chitin)

        l_leg_mb = PropMeshBuilder()
        l_leg_mb.add_box((0.0, -0.52 * s, 0.0), (0.13 * s, 1.04 * s, 0.14 * s), dark_chitin)
        r_leg_mb = PropMeshBuilder()
        r_leg_mb.add_box((0.0, -0.52 * s, 0.0), (0.13 * s, 1.04 * s, 0.14 * s), dark_chitin)

        self.parts = {
            "pelvis": {"verts": pelvis_mb.build_array(), "pivot": (0.0, 1.04 * s, 0.0), "parent": None, "is_emissive": False, "is_eye": False},
            "torso": {"verts": torso_mb.build_array(), "pivot": (0.0, 0.10 * s, 0.0), "parent": "pelvis", "is_emissive": False, "is_eye": False},
            "head": {"verts": head_mb.build_array(), "pivot": (0.0, 0.72 * s, 0.0), "parent": "torso", "is_emissive": True, "is_eye": True},
            "l_wing": {"verts": l_wing_mb.build_array(), "pivot": (-0.22 * s, 0.56 * s, 0.12 * s), "parent": "torso", "is_emissive": False, "is_eye": False},
            "r_wing": {"verts": r_wing_mb.build_array(), "pivot": (0.22 * s, 0.56 * s, 0.12 * s), "parent": "torso", "is_emissive": False, "is_eye": False},
            "l_shoulder": {"verts": l_arm_mb.build_array(), "pivot": (-0.30 * s, 0.64 * s, 0.0), "parent": "torso", "is_emissive": False, "is_eye": False},
            "r_shoulder": {"verts": r_arm_mb.build_array(), "pivot": (0.30 * s, 0.64 * s, 0.0), "parent": "torso", "is_emissive": False, "is_eye": False},
            "l_hip": {"verts": l_leg_mb.build_array(), "pivot": (-0.12 * s, -0.02 * s, 0.0), "parent": "pelvis", "is_emissive": False, "is_eye": False},
            "r_hip": {"verts": r_leg_mb.build_array(), "pivot": (0.12 * s, -0.02 * s, 0.0), "parent": "pelvis", "is_emissive": False, "is_eye": False},
        }

    def update(self, t: float, action: str = "idle") -> dict:
        flap = math.sin(t * (7.5 if action in ("sprint_charge", "active") else 2.6)) * 0.34
        hover_y = 0.08 + 0.07 * math.sin(t * 2.1)
        head_tilt = math.sin(t * 1.9) * 0.22
        head_yaw = math.sin(t * 1.3) * 0.28
        arm_sw = math.sin(t * 2.6) * 0.14
        em = 1.45 if (4.42 <= (t % 6.0) <= 4.52) is False else 0.12
        return {
            "pos": (0.0, hover_y, 0.0),
            "rot": (0.0, 0.0, 0.0),
            "emissive_mult": em,
            "part_transforms": {
                "pelvis": {"pos": (0.0, hover_y, 0.0), "rot": (0.06, 0.0, 0.0), "emissive_mult": 1.0},
                "torso": {"pos": (0.0, 0.0, 0.0), "rot": (0.08, 0.0, 0.0), "emissive_mult": 1.0},
                "head": {"pos": (0.0, 0.0, 0.0), "rot": (0.04, head_yaw, head_tilt), "emissive_mult": em},
                "l_wing": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, -0.35 - flap, 0.10), "emissive_mult": 1.0},
                "r_wing": {"pos": (0.0, 0.0, 0.0), "rot": (0.0, 0.35 + flap, -0.10), "emissive_mult": 1.0},
                "l_shoulder": {"pos": (0.0, 0.0, 0.0), "rot": (0.22 + arm_sw, 0.0, -0.12), "emissive_mult": 1.0},
                "r_shoulder": {"pos": (0.0, 0.0, 0.0), "rot": (0.22 - arm_sw, 0.0, 0.12), "emissive_mult": 1.0},
                "l_hip": {"pos": (0.0, 0.0, 0.0), "rot": (-0.12, 0.0, 0.0), "emissive_mult": 1.0},
                "r_hip": {"pos": (0.0, 0.0, 0.0), "rot": (-0.12, 0.0, 0.0), "emissive_mult": 1.0},
            },
        }
