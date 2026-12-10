"""Fábrica completa de personagens, criptídeos, vilões humanos e aparições 3D Low-Poly (`EntityFactory3D`)."""

from __future__ import annotations

import math

import numpy as np

from src.lowpoly3d_rigs import (
    AnimationState,
    CharacterRig3D,
    RigPart,
    _NPC_PALETTES,
    _RigMeshBuilder,
    evaluate_animation_pose,
)

ENTITY_FAMILIES: dict[str, tuple[str, ...]] = {
    "humans": (
        "female_casual",
        "male_casual",
        "explorer_hiker",
        "ranger_guard",
        "partner_or_friend",
        "child_or_elderly",
    ),
    "cryptids": (
        "skinwalker_biped",
        "crawler_quadruped",
        "mimic_doppleganger",
        "glowing_eyes_swarm",
    ),
    "villains": (
        "hooded_stalker",
        "masked_intruder",
        "creepy_stranger",
    ),
    "apparitions": (
        "shadow_person",
        "pale_woman_ghost",
        "mirror_reflection_entity",
        "ceiling_corner_entity",
    ),
}

ALL_ENTITY_TYPES: tuple[str, ...] = tuple(
    name for group in ENTITY_FAMILIES.values() for name in group
) + ("protagonist", "human_npc", "skinwalker_creature", "ghost_apparition")

_ANIM_ALIASES: dict[str, str] = {
    "walk_cautious": "sneak",
    "sitting_couch": "sitting_stare",
    "lying_bed": "lying_sofa",
    "recoil_fear": "react_door",
    "stand_staring": "idle_nervous",
    "slow_approach": "sneak",
    "hide_behind_cover": "lurk_peek",
    "peek_doorway": "lurk_peek",
    "float_hover": "idle_nervous",
    "vanish_on_light": "flicker_phase",
    "flicker_phase": "idle_nervous",
}


def _build_human_archetype(
    entity_type: str,
    seed: int = 0,
    outfit: str = "casual_home",
    has_backpack: bool | None = None,
    has_flashlight: bool | None = None,
    hair_style: str = "short",
    coat_override: tuple[float, float, float] | None = None,
) -> CharacterRig3D:
    is_fem = entity_type == "female_casual" or (
        entity_type == "child_or_elderly" and seed % 2 == 1
    )
    is_child = entity_type == "child_or_elderly" and seed % 2 == 0
    is_elder = entity_type == "child_or_elderly" and seed % 2 == 1
    is_ranger = entity_type == "ranger_guard"
    is_explorer = entity_type == "explorer_hiker" or outfit == "explorer_night"

    scale = 0.78 if is_child else (0.94 if is_elder else (0.96 if is_fem else 1.0))

    if coat_override is not None:
        coat_col = coat_override
        pants_col = (0.14, 0.15, 0.19)
        hair_col = (0.12, 0.09, 0.07)
    elif is_ranger:
        coat_col = (0.11, 0.16, 0.24)  # uniforme azul escuro
        pants_col = (0.09, 0.11, 0.16)
        hair_col = (0.10, 0.08, 0.06)
    elif is_fem:
        coat_col = (0.34, 0.24, 0.30) if outfit == "casual_home" else (0.20, 0.24, 0.30)
        pants_col = (0.15, 0.15, 0.20)
        hair_col = (0.14, 0.09, 0.06)
    elif entity_type in ("partner_or_friend", "human_npc"):
        coat_col, pants_col, hair_col = _NPC_PALETTES[seed % len(_NPC_PALETTES)]
    elif entity_type == "creepy_stranger":
        coat_col, pants_col, hair_col = (0.20, 0.19, 0.18), (0.12, 0.12, 0.13), (0.08, 0.07, 0.07)
    elif is_explorer:
        coat_col = (0.16, 0.21, 0.28)
        pants_col = (0.11, 0.13, 0.17)
        hair_col = (0.12, 0.09, 0.07)
    else:
        coat_col = (0.28, 0.30, 0.36)
        pants_col = (0.14, 0.15, 0.19)
        hair_col = (0.12, 0.09, 0.07)

    skin_col = (0.76, 0.62, 0.52) if not is_elder else (0.72, 0.61, 0.54)
    if is_elder:
        hair_col = (0.64, 0.65, 0.68)

    eff_bp = (is_explorer and outfit != "casual_home") if has_backpack is None else bool(has_backpack)
    eff_fl = (is_explorer or is_ranger) if has_flashlight is None else bool(has_flashlight)
    if outfit == "casual_home" and has_backpack is None:
        eff_bp = False
    if outfit == "casual_home" and has_flashlight is None and not is_ranger:
        eff_fl = False

    boot_col = (0.11, 0.10, 0.10)
    parts: list[RigPart] = []

    mb = _RigMeshBuilder()
    mb.add_box((0.0, 0.0, 0.0), (0.34 * scale, 0.16 * scale, 0.22 * scale), pants_col)
    parts.append(RigPart("pelvis", None, (0.0, 0.90 * scale, 0.0), mb.build_array()))

    mb = _RigMeshBuilder()
    w_chest = 0.35 * scale if is_fem else 0.40 * scale
    mb.add_box((0.0, 0.26 * scale, 0.0), (w_chest, 0.52 * scale, 0.23 * scale), coat_col)
    mb.add_box((0.0, 0.52 * scale, 0.0), (0.18 * scale, 0.06 * scale, 0.17 * scale), (coat_col[0] * 0.85, coat_col[1] * 0.85, coat_col[2] * 0.85))
    if eff_bp:
        mb.add_box((0.0, 0.28 * scale, 0.17 * scale), (0.32 * scale, 0.40 * scale, 0.14 * scale), (0.20, 0.16, 0.11))
        mb.add_box((0.0, 0.34 * scale, 0.245 * scale), (0.26 * scale, 0.16 * scale, 0.04 * scale), (0.15, 0.12, 0.09))
    parts.append(RigPart("torso", "pelvis", (0.0, 0.08 * scale, 0.0), mb.build_array()))

    mb = _RigMeshBuilder()
    mb.add_box((0.0, 0.05 * scale, 0.0), (0.11 * scale, 0.10 * scale, 0.11 * scale), skin_col)
    parts.append(RigPart("neck", "torso", (0.0, 0.52 * scale, 0.0), mb.build_array()))

    mb = _RigMeshBuilder()
    mb.add_box((0.0, 0.14 * scale, 0.0), (0.23 * scale, 0.26 * scale, 0.23 * scale), skin_col)
    # Cabelo curto / longo / preso / boné de vigia
    mb.add_box((0.0, 0.26 * scale, 0.01 * scale), (0.25 * scale, 0.08 * scale, 0.25 * scale), hair_col)
    mb.add_box((0.0, 0.16 * scale, 0.115 * scale), (0.24 * scale, 0.20 * scale, 0.05 * scale), hair_col)
    if is_fem or hair_style in ("long", "ponytail"):
        if hair_style == "ponytail":
            mb.add_box((0.0, 0.12 * scale, 0.16 * scale), (0.10 * scale, 0.22 * scale, 0.08 * scale), hair_col)
        else:
            mb.add_box((0.0, -0.02 * scale, 0.11 * scale), (0.24 * scale, 0.28 * scale, 0.07 * scale), hair_col)
            mb.add_box((-0.125 * scale, 0.06 * scale, 0.03 * scale), (0.04 * scale, 0.26 * scale, 0.18 * scale), hair_col)
            mb.add_box((0.125 * scale, 0.06 * scale, 0.03 * scale), (0.04 * scale, 0.26 * scale, 0.18 * scale), hair_col)
    if is_ranger:
        cap_col = (0.08, 0.11, 0.18)
        mb.add_box((0.0, 0.29 * scale, 0.0), (0.26 * scale, 0.09 * scale, 0.26 * scale), cap_col)
        mb.add_box((0.0, 0.25 * scale, -0.17 * scale), (0.22 * scale, 0.03 * scale, 0.12 * scale), cap_col)
    parts.append(RigPart("head", "neck", (0.0, 0.09 * scale, 0.0), mb.build_array()))

    sh_x = w_chest * 0.5 + 0.06 * scale
    for side, s_name, e_name in ((-1.0, "l_shoulder", "l_elbow"), (1.0, "r_shoulder", "r_elbow")):
        mb = _RigMeshBuilder()
        mb.add_box((0.0, -0.14 * scale, 0.0), (0.11 * scale, 0.28 * scale, 0.12 * scale), coat_col)
        parts.append(RigPart(s_name, "torso", (side * sh_x, 0.46 * scale, 0.0), mb.build_array()))

        mb = _RigMeshBuilder()
        mb.add_box((0.0, -0.12 * scale, 0.0), (0.095 * scale, 0.24 * scale, 0.10 * scale), (coat_col[0] * 0.9, coat_col[1] * 0.9, coat_col[2] * 0.9))
        mb.add_box((0.0, -0.27 * scale, 0.0), (0.085 * scale, 0.09 * scale, 0.09 * scale), skin_col)
        has_lamp_part = side > 0 and eff_fl
        if has_lamp_part:
            mb.add_box((0.0, -0.32 * scale, -0.07 * scale), (0.055 * scale, 0.055 * scale, 0.20 * scale), (0.10, 0.11, 0.13))
            mb.add_box((0.0, -0.32 * scale, -0.18 * scale), (0.065 * scale, 0.065 * scale, 0.025 * scale), (1.0, 0.94, 0.72), emissive=1.0)
        parts.append(RigPart(e_name, s_name, (0.0, -0.28 * scale, 0.0), mb.build_array(), is_lamp=has_lamp_part))

    for side, h_name, k_name in ((-1.0, "l_hip", "l_knee"), (1.0, "r_hip", "r_knee")):
        mb = _RigMeshBuilder()
        mb.add_box((0.0, -0.22 * scale, 0.0), (0.14 * scale, 0.44 * scale, 0.15 * scale), pants_col)
        parts.append(RigPart(h_name, "pelvis", (side * 0.10 * scale, -0.04 * scale, 0.0), mb.build_array()))

        mb = _RigMeshBuilder()
        mb.add_box((0.0, -0.21 * scale, 0.0), (0.125 * scale, 0.42 * scale, 0.14 * scale), pants_col)
        mb.add_box((0.0, -0.43 * scale, -0.03 * scale), (0.13 * scale, 0.09 * scale, 0.22 * scale), boot_col)
        parts.append(RigPart(k_name, h_name, (0.0, -0.44 * scale, 0.0), mb.build_array()))

    return CharacterRig3D(
        char_type=entity_type,
        parts=parts,
        flashlight_local_tip=(0.0, -0.32 * scale, -0.20 * scale) if eff_fl else None,
        has_backpack=eff_bp,
        has_flashlight=eff_fl,
    )


def _build_skinwalker_or_mimic(entity_type: str, has_antlers: bool = True) -> CharacterRig3D:
    if entity_type == "crawler_quadruped":
        # Criptídeo pálido esguio preparado para postura quadrúpede rente ao chão
        rig = CharacterRig3D._build_skinwalker(has_antlers=False)
        rig.char_type = entity_type
        return rig
    if entity_type == "mimic_doppleganger":
        pale_skin = (0.72, 0.70, 0.68)
        dark_cloth = (0.18, 0.20, 0.24)
        parts: list[RigPart] = []

        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.0, 0.0), (0.34, 0.16, 0.22), (0.12, 0.13, 0.16))
        parts.append(RigPart("pelvis", None, (0.0, 0.96, 0.0), mb.build_array()))

        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.29, 0.0), (0.38, 0.58, 0.22), dark_cloth)
        parts.append(RigPart("torso", "pelvis", (0.0, 0.08, 0.0), mb.build_array()))

        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.08, 0.0), (0.10, 0.16, 0.10), pale_skin)
        parts.append(RigPart("neck", "torso", (0.0, 0.58, 0.0), mb.build_array()))

        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.15, 0.0), (0.24, 0.28, 0.24), pale_skin)
        mb.add_box((0.0, 0.27, 0.01), (0.25, 0.08, 0.25), (0.10, 0.09, 0.08))
        mb.add_box((-0.055, 0.16, -0.122), (0.042, 0.028, 0.02), (1.0, 0.92, 0.75), emissive=1.0)
        mb.add_box((0.055, 0.16, -0.122), (0.042, 0.028, 0.02), (1.0, 0.92, 0.75), emissive=1.0)
        # Sorriso largo escuro antinatural
        mb.add_box((0.0, 0.07, -0.122), (0.12, 0.032, 0.015), (0.04, 0.02, 0.02))
        parts.append(RigPart("head", "neck", (0.0, 0.14, 0.0), mb.build_array(), is_eye=True))

        for side, s_name, e_name in ((-1.0, "l_shoulder", "l_elbow"), (1.0, "r_shoulder", "r_elbow")):
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.18, 0.0), (0.10, 0.36, 0.10), dark_cloth)
            parts.append(RigPart(s_name, "torso", (side * 0.25, 0.52, 0.0), mb.build_array()))
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.18, 0.0), (0.09, 0.36, 0.09), pale_skin)
            parts.append(RigPart(e_name, s_name, (0.0, -0.36, 0.0), mb.build_array()))

        for side, h_name, k_name in ((-1.0, "l_hip", "l_knee"), (1.0, "r_hip", "r_knee")):
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.24, 0.0), (0.13, 0.48, 0.13), (0.12, 0.13, 0.16))
            parts.append(RigPart(h_name, "pelvis", (side * 0.10, -0.04, 0.0), mb.build_array()))
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.24, 0.0), (0.11, 0.48, 0.12), (0.10, 0.11, 0.14))
            parts.append(RigPart(k_name, h_name, (0.0, -0.48, 0.0), mb.build_array()))

        return CharacterRig3D(char_type=entity_type, parts=parts)

    if entity_type == "glowing_eyes_swarm":
        # Enxame de pares de olhos brilhantes ocultos em profundidades diferentes na neblina
        parts = []
        mb_root = _RigMeshBuilder()
        mb_root.add_box((0.0, 0.0, 0.0), (0.01, 0.01, 0.01), (0.02, 0.02, 0.02))
        parts.append(RigPart("pelvis", None, (0.0, 1.45, 0.0), mb_root.build_array()))

        mb_eyes = _RigMeshBuilder()
        for ox, oy, oz, col in (
            (0.0, 0.12, 0.0, (1.0, 0.56, 0.16)),
            (-1.25, -0.15, -1.8, (1.0, 0.38, 0.14)),
            (1.40, 0.25, -2.4, (1.0, 0.72, 0.26)),
        ):
            mb_eyes.add_box((ox - 0.065, oy, oz), (0.05, 0.036, 0.04), col, emissive=1.0)
            mb_eyes.add_box((ox + 0.065, oy, oz), (0.05, 0.036, 0.04), col, emissive=1.0)
        parts.append(RigPart("head", "pelvis", (0.0, 0.0, 0.0), mb_eyes.build_array(), is_eye=True))
        return CharacterRig3D(char_type=entity_type, parts=parts)

    rig = CharacterRig3D._build_skinwalker(has_antlers=has_antlers)
    rig.char_type = entity_type
    return rig


def _build_villain(entity_type: str, seed: int = 0) -> CharacterRig3D:
    if entity_type == "creepy_stranger":
        return _build_human_archetype("creepy_stranger", seed=seed, outfit="casual_home", has_backpack=False, has_flashlight=False)

    is_masked = entity_type == "masked_intruder"
    coat_col = (0.07, 0.07, 0.09) if not is_masked else (0.14, 0.14, 0.16)
    pants_col = (0.06, 0.06, 0.08)
    parts: list[RigPart] = []

    mb = _RigMeshBuilder()
    mb.add_box((0.0, 0.0, 0.0), (0.36, 0.17, 0.24), pants_col)
    parts.append(RigPart("pelvis", None, (0.0, 0.92, 0.0), mb.build_array()))

    mb = _RigMeshBuilder()
    mb.add_box((0.0, 0.27, 0.0), (0.44, 0.54, 0.26), coat_col)
    parts.append(RigPart("torso", "pelvis", (0.0, 0.08, 0.0), mb.build_array()))

    mb = _RigMeshBuilder()
    mb.add_box((0.0, 0.05, 0.0), (0.13, 0.10, 0.13), coat_col)
    parts.append(RigPart("neck", "torso", (0.0, 0.54, 0.0), mb.build_array()))

    mb = _RigMeshBuilder()
    if is_masked:
        # Máscara branca lisa com cavidades escuras nos olhos
        mb.add_box((0.0, 0.14, 0.0), (0.24, 0.27, 0.24), (0.10, 0.10, 0.11))
        mb.add_box((0.0, 0.14, -0.115), (0.22, 0.25, 0.04), (0.86, 0.86, 0.84))
        mb.add_box((-0.055, 0.16, -0.138), (0.048, 0.036, 0.02), (0.04, 0.04, 0.05))
        mb.add_box((0.055, 0.16, -0.138), (0.048, 0.036, 0.02), (0.04, 0.04, 0.05))
    else:
        # Capuz escuro sombrio sobre o rosto oculto
        mb.add_box((0.0, 0.15, 0.0), (0.28, 0.30, 0.28), (0.07, 0.07, 0.09))
        mb.add_box((0.0, 0.13, -0.12), (0.20, 0.20, 0.06), (0.02, 0.02, 0.03))
    parts.append(RigPart("head", "neck", (0.0, 0.09, 0.0), mb.build_array()))

    for side, s_name, e_name in ((-1.0, "l_shoulder", "l_elbow"), (1.0, "r_shoulder", "r_elbow")):
        mb = _RigMeshBuilder()
        mb.add_box((0.0, -0.14, 0.0), (0.12, 0.28, 0.13), coat_col)
        parts.append(RigPart(s_name, "torso", (side * 0.28, 0.48, 0.0), mb.build_array()))
        mb = _RigMeshBuilder()
        mb.add_box((0.0, -0.14, 0.0), (0.10, 0.28, 0.11), coat_col)
        parts.append(RigPart(e_name, s_name, (0.0, -0.28, 0.0), mb.build_array()))

    for side, h_name, k_name in ((-1.0, "l_hip", "l_knee"), (1.0, "r_hip", "r_knee")):
        mb = _RigMeshBuilder()
        mb.add_box((0.0, -0.22, 0.0), (0.15, 0.44, 0.15), pants_col)
        parts.append(RigPart(h_name, "pelvis", (side * 0.11, -0.04, 0.0), mb.build_array()))
        mb = _RigMeshBuilder()
        mb.add_box((0.0, -0.22, 0.0), (0.13, 0.44, 0.14), pants_col)
        parts.append(RigPart(k_name, h_name, (0.0, -0.44, 0.0), mb.build_array()))

    return CharacterRig3D(char_type=entity_type, parts=parts)


def _build_apparition(entity_type: str) -> CharacterRig3D:
    if entity_type == "shadow_person":
        col = (0.02, 0.02, 0.03)
        parts: list[RigPart] = []
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.0, 0.0), (0.36, 0.18, 0.22), col)
        parts.append(RigPart("pelvis", None, (0.0, 1.02, 0.0), mb.build_array()))
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.30, 0.0), (0.44, 0.62, 0.24), col)
        parts.append(RigPart("torso", "pelvis", (0.0, 0.08, 0.0), mb.build_array()))
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.06, 0.0), (0.11, 0.12, 0.11), col)
        parts.append(RigPart("neck", "torso", (0.0, 0.62, 0.0), mb.build_array()))
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.15, 0.0), (0.24, 0.30, 0.24), col)
        parts.append(RigPart("head", "neck", (0.0, 0.10, 0.0), mb.build_array()))
        for side, s_name, e_name in ((-1.0, "l_shoulder", "l_elbow"), (1.0, "r_shoulder", "r_elbow")):
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.17, 0.0), (0.11, 0.34, 0.11), col)
            parts.append(RigPart(s_name, "torso", (side * 0.28, 0.56, 0.0), mb.build_array()))
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.17, 0.0), (0.09, 0.34, 0.09), col)
            parts.append(RigPart(e_name, s_name, (0.0, -0.34, 0.0), mb.build_array()))
        for side, h_name, k_name in ((-1.0, "l_hip", "l_knee"), (1.0, "r_hip", "r_knee")):
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.25, 0.0), (0.14, 0.50, 0.14), col)
            parts.append(RigPart(h_name, "pelvis", (side * 0.11, -0.04, 0.0), mb.build_array()))
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.24, 0.0), (0.12, 0.48, 0.13), col)
            parts.append(RigPart(k_name, h_name, (0.0, -0.50, 0.0), mb.build_array()))
        return CharacterRig3D(char_type=entity_type, parts=parts)

    if entity_type == "pale_woman_ghost":
        pale = (0.76, 0.78, 0.84)
        gown = (0.64, 0.66, 0.74)
        hair = (0.06, 0.06, 0.08)
        parts = []
        mb = _RigMeshBuilder()
        mb.add_box((0.0, -0.28, 0.0), (0.42, 0.90, 0.28), gown)
        parts.append(RigPart("pelvis", None, (0.0, 0.98, 0.0), mb.build_array()))
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.26, 0.0), (0.34, 0.52, 0.20), gown)
        parts.append(RigPart("torso", "pelvis", (0.0, 0.14, 0.0), mb.build_array()))
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.06, 0.0), (0.09, 0.12, 0.09), pale)
        parts.append(RigPart("neck", "torso", (0.0, 0.52, 0.0), mb.build_array()))
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.14, 0.0), (0.22, 0.27, 0.22), pale)
        mb.add_box((0.0, 0.06, 0.10), (0.26, 0.42, 0.08), hair)
        mb.add_box((-0.12, 0.06, 0.02), (0.05, 0.40, 0.18), hair)
        mb.add_box((0.12, 0.06, 0.02), (0.05, 0.40, 0.18), hair)
        mb.add_box((-0.05, 0.15, -0.112), (0.045, 0.032, 0.02), (0.04, 0.04, 0.06))
        mb.add_box((0.05, 0.15, -0.112), (0.045, 0.032, 0.02), (0.04, 0.04, 0.06))
        parts.append(RigPart("head", "neck", (0.0, 0.10, 0.0), mb.build_array()))
        for side, s_name, e_name in ((-1.0, "l_shoulder", "l_elbow"), (1.0, "r_shoulder", "r_elbow")):
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.15, 0.0), (0.09, 0.30, 0.09), gown)
            parts.append(RigPart(s_name, "torso", (side * 0.22, 0.48, 0.0), mb.build_array()))
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.15, 0.0), (0.08, 0.30, 0.08), pale)
            parts.append(RigPart(e_name, s_name, (0.0, -0.30, 0.0), mb.build_array()))
        return CharacterRig3D(char_type=entity_type, parts=parts)

    # mirror_reflection_entity / ceiling_corner_entity / ghost_apparition
    rig = CharacterRig3D._build_ghost()
    rig.char_type = entity_type
    return rig


class EntityFactory3D:
    """Fábrica parametrizada das 4 famílias de entidades articuladas (Humanos, Criptídeos, Vilões e Aparições)."""

    @staticmethod
    def create(
        entity_type: str,
        seed: int = 1998,
        outfit: str = "casual_home",
        has_backpack: bool | None = None,
        has_flashlight: bool | None = None,
        hair_style: str = "short",
        has_antlers: bool = False,
        coat_color: tuple[float, float, float] | None = None,
    ) -> CharacterRig3D:
        if entity_type in ("female_casual", "male_casual", "explorer_hiker", "ranger_guard", "partner_or_friend", "child_or_elderly", "protagonist", "human_npc"):
            resolved_type = entity_type
            if entity_type == "protagonist":
                resolved_type = "explorer_hiker" if outfit == "explorer_night" else ("female_casual" if hair_style in ("long", "ponytail") else "male_casual")
            return _build_human_archetype(
                entity_type=resolved_type,
                seed=seed,
                outfit=outfit,
                has_backpack=has_backpack,
                has_flashlight=has_flashlight,
                hair_style=hair_style,
                coat_override=coat_color,
            )

        if entity_type in ("skinwalker_biped", "crawler_quadruped", "mimic_doppleganger", "glowing_eyes_swarm", "skinwalker_creature"):
            return _build_skinwalker_or_mimic(entity_type, has_antlers=has_antlers)

        if entity_type in ("hooded_stalker", "masked_intruder", "creepy_stranger"):
            return _build_villain(entity_type, seed=seed)

        return _build_apparition(entity_type)


def evaluate_entity_pose(
    entity_type: str,
    anim: str,
    t: float,
    duration_sec: float,
    seed: int = 0,
    target_world_pos: np.ndarray | None = None,
    root_pos: np.ndarray | None = None,
    root_yaw: float = 0.0,
    light_flicker: float = 1.0,
    peek_side: float = 1.0,
    has_flashlight: bool = False,
) -> AnimationState:
    """Avalia qualquer animação das 4 famílias (suportando novos ciclos e aliases legados)."""
    raw_anim = (anim or "idle_nervous").strip()

    if raw_anim == "lying_bed":
        state = AnimationState()
        breath = math.sin(t * 2.0)
        head_turn = math.sin(t * 1.1) * 0.22
        # Deitado de costas sobre o colchão (com yaw=pi no mundo: cabeça no travesseiro, rosto para cima)
        state.pelvis_offset = (0.0, -0.78, 0.0)
        state.joint_rotations["pelvis"] = (1.48, 0.0, 0.0)
        state.joint_rotations["torso"] = (0.04 + breath * 0.02, 0.0, 0.0)
        state.joint_rotations["neck"] = (-0.12, head_turn * 0.5, 0.0)
        state.joint_rotations["head"] = (-0.18, head_turn, 0.0)
        state.joint_rotations["l_shoulder"] = (0.12, 0.0, 0.16)
        state.joint_rotations["r_shoulder"] = (0.14, 0.0, -0.16)
        state.joint_rotations["l_elbow"] = (0.18, 0.0, 0.0)
        state.joint_rotations["r_elbow"] = (0.20, 0.0, 0.0)
        state.joint_rotations["l_hip"] = (-0.06, 0.0, 0.05)
        state.joint_rotations["r_hip"] = (-0.06, 0.0, -0.05)
        return state

    if raw_anim == "holding_phone":
        state = evaluate_animation_pose(
            char_type="protagonist",
            anim="idle_nervous",
            t=t,
            duration_sec=duration_sec,
            seed=seed,
            target_world_pos=target_world_pos,
            root_pos=root_pos,
            root_yaw=root_yaw,
            light_flicker=light_flicker,
            peek_side=peek_side,
            has_flashlight=False,
        )
        # Braço direito erguido olhando para tela do celular perto do rosto
        state.joint_rotations["r_shoulder"] = (0.72, -0.18, 0.0)
        state.joint_rotations["r_elbow"] = (1.15, 0.0, 0.0)
        state.joint_rotations["head"] = (-0.28, 0.05 * math.sin(t * 1.4), 0.0)
        return state

    if raw_anim == "looking_out_window":
        state = evaluate_animation_pose(
            char_type="protagonist",
            anim="idle_nervous",
            t=t,
            duration_sec=duration_sec,
            seed=seed,
            target_world_pos=target_world_pos,
            root_pos=root_pos,
            root_yaw=root_yaw,
            light_flicker=light_flicker,
            peek_side=peek_side,
            has_flashlight=has_flashlight,
        )
        state.joint_rotations["torso"] = (0.14, 0.0, 0.0)
        state.joint_rotations["head"] = (-0.08, 0.14 * math.sin(t * 1.1), 0.0)
        return state

    if raw_anim == "knock_window_door":
        state = AnimationState()
        knock = max(0.0, math.sin(t * 11.0))
        state.joint_rotations["torso"] = (0.08, 0.0, 0.0)
        state.joint_rotations["r_shoulder"] = (1.25 + 0.28 * knock, -0.1, 0.0)
        state.joint_rotations["r_elbow"] = (0.85 + 0.35 * knock, 0.0, 0.0)
        state.joint_rotations["head"] = (0.04, 0.0, 0.04)
        return state

    if raw_anim == "twitch_neck":
        state = evaluate_animation_pose(
            char_type="skinwalker_creature",
            anim="idle_nervous",
            t=t,
            duration_sec=duration_sec,
            seed=seed,
            target_world_pos=target_world_pos,
            root_pos=root_pos,
            root_yaw=root_yaw,
            light_flicker=light_flicker,
            peek_side=peek_side,
            has_flashlight=False,
        )
        snap = math.sin(t * 19.0) * 0.38 if (math.sin(t * 2.7) > 0.45) else 0.08 * math.sin(t * 3.0)
        state.joint_rotations["neck"] = (0.18, snap, 0.46 * math.cos(t * 1.9))
        return state

    if raw_anim == "vanish_on_light":
        vis = light_flicker < 0.72
        state = evaluate_animation_pose(
            char_type="ghost_apparition",
            anim="idle_nervous",
            t=t,
            duration_sec=duration_sec,
            seed=seed,
            target_world_pos=target_world_pos,
            root_pos=root_pos,
            root_yaw=root_yaw,
            light_flicker=light_flicker,
            peek_side=peek_side,
            has_flashlight=False,
        )
        state.visible = vis
        return state

    if raw_anim == "float_hover":
        state = evaluate_animation_pose(
            char_type="ghost_apparition",
            anim="idle_nervous",
            t=t,
            duration_sec=duration_sec,
            seed=seed,
            target_world_pos=target_world_pos,
            root_pos=root_pos,
            root_yaw=root_yaw,
            light_flicker=light_flicker,
            peek_side=peek_side,
            has_flashlight=False,
        )
        state.pelvis_offset = (0.0, 0.16 + 0.08 * math.sin(t * 2.4), 0.0)
        state.visible = True
        return state

    if entity_type == "crawler_quadruped" and raw_anim not in ("stalk_crawl", "sprint_charge"):
        raw_anim = "stalk_crawl"

    mapped_anim = _ANIM_ALIASES.get(raw_anim, raw_anim)
    mapped_type = (
        "skinwalker_creature"
        if entity_type in ("skinwalker_biped", "crawler_quadruped", "mimic_doppleganger", "glowing_eyes_swarm")
        else ("ghost_apparition" if entity_type in ("shadow_person", "pale_woman_ghost", "mirror_reflection_entity", "ceiling_corner_entity") else "human_npc" if entity_type in ("partner_or_friend", "child_or_elderly", "hooded_stalker", "masked_intruder", "creepy_stranger", "ranger_guard") else "protagonist")
    )
    return evaluate_animation_pose(
        char_type=mapped_type,
        anim=mapped_anim,
        t=t,
        duration_sec=duration_sec,
        seed=seed,
        target_world_pos=target_world_pos,
        root_pos=root_pos,
        root_yaw=root_yaw,
        light_flicker=light_flicker,
        peek_side=peek_side,
        has_flashlight=has_flashlight,
    )
