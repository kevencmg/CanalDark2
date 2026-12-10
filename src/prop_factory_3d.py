"""Fábrica modular e paramétrica de objetos 3D Low-Poly / PS1 Horror (`PropFactory3D`) com animações determinísticas."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from src.lowpoly3d_rigs import (
    _mat_rot_x,
    _mat_rot_y,
    _mat_rot_z,
    _mat_translate,
    _smoothstep,
)

ALLOWED_PROP_ACTIONS: tuple[str, ...] = (
    "idle_subtle",
    "vibrate_shake",
    "slide_across",
    "swing_or_rock",
    "power_on_flicker",
    "topple_fall",
    "creak_open",
)

PROP_ACTION_ALIASES: dict[str, str] = {
    "slide_object": "slide_across",
    "vibrate_object": "vibrate_shake",
    "handle_shake": "vibrate_shake",
    "light_or_screen_flash": "power_on_flicker",
    "door_creak_open": "creak_open",
}

PROP_NAMES: tuple[str, ...] = (
    # Eletrônicos & Vigilância
    "crt_tv",
    "security_monitors",
    "baby_monitor",
    "landline_phone",
    "smartphone_glow",
    "flashlight_beam",
    "table_lamp",
    "ceiling_pull_bulb",
    # Arquitetura & Pontos de Tensão
    "door_with_handle",
    "window_with_glass",
    "wall_mirror",
    "stairs_section",
    "rocking_chair",
    # Veículos & Estrada
    "sedan_car",
    "pickup_truck",
    "street_lamp",
    "wooden_fence",
    "rural_mailbox",
    # Floresta & Acampamento
    "campfire",
    "camping_tent",
    "pine_tree",
    "dead_tree",
    "boulder_cluster",
    "fallen_log",
    # Domésticos & Interativos
    "sofa_couch",
    "bed_with_blanket",
    "kitchen_counter",
    "dining_table_chairs",
    "cardboard_box_stack",
    "glass_or_mug",
    "wall_frames",
)


def normalize_prop_action(action: str) -> str:
    clean = (action or "idle_subtle").strip()
    mapped = PROP_ACTION_ALIASES.get(clean, clean)
    return mapped if mapped in ALLOWED_PROP_ACTIONS else "idle_subtle"


class PropMeshBuilder:
    """Construtor de malhas triangulares flat-shaded `(x, y, z, nx, ny, nz, r, g, b, emissive)` em espaço local do prop."""

    def __init__(self) -> None:
        self._verts: list[tuple[float, ...]] = []

    def add_triangle(
        self,
        p0: np.ndarray,
        p1: np.ndarray,
        p2: np.ndarray,
        color: tuple[float, float, float],
        emissive: float = 0.0,
        outward_hint: np.ndarray | None = None,
    ) -> None:
        v0 = np.asarray(p0, dtype=np.float32)
        v1 = np.asarray(p1, dtype=np.float32)
        v2 = np.asarray(p2, dtype=np.float32)
        n = np.cross(v1 - v0, v2 - v0)
        norm = float(np.linalg.norm(n))
        if norm < 1e-8:
            return
        n = n / norm
        if outward_hint is not None and float(np.dot(n, outward_hint)) < 0.0:
            v1, v2 = v2, v1
            n = -n
        r, g, b = float(color[0]), float(color[1]), float(color[2])
        em = float(emissive)
        nx, ny, nz = float(n[0]), float(n[1]), float(n[2])
        self._verts.append((float(v0[0]), float(v0[1]), float(v0[2]), nx, ny, nz, r, g, b, em))
        self._verts.append((float(v1[0]), float(v1[1]), float(v1[2]), nx, ny, nz, r, g, b, em))
        self._verts.append((float(v2[0]), float(v2[1]), float(v2[2]), nx, ny, nz, r, g, b, em))

    def add_quad(
        self,
        p0: np.ndarray,
        p1: np.ndarray,
        p2: np.ndarray,
        p3: np.ndarray,
        color: tuple[float, float, float],
        emissive: float = 0.0,
        outward_hint: np.ndarray | None = None,
    ) -> None:
        self.add_triangle(p0, p1, p2, color, emissive=emissive, outward_hint=outward_hint)
        self.add_triangle(p0, p2, p3, color, emissive=emissive, outward_hint=outward_hint)

    def add_box(
        self,
        center: tuple[float, float, float],
        size: tuple[float, float, float],
        color: tuple[float, float, float],
        yaw: float = 0.0,
        tilt_x: float = 0.0,
        tilt_z: float = 0.0,
        emissive: float = 0.0,
    ) -> None:
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        local = np.array(
            [
                [-hx, -hy, -hz],
                [hx, -hy, -hz],
                [hx, hy, -hz],
                [-hx, hy, -hz],
                [-hx, -hy, hz],
                [hx, -hy, hz],
                [hx, hy, hz],
                [-hx, hy, hz],
            ],
            dtype=np.float32,
        )
        if abs(tilt_x) > 1e-5:
            cx, sx = math.cos(tilt_x), math.sin(tilt_x)
            local = local @ np.array([[1, 0, 0], [0, cx, sx], [0, -sx, cx]], dtype=np.float32)
        if abs(tilt_z) > 1e-5:
            cz, sz = math.cos(tilt_z), math.sin(tilt_z)
            local = local @ np.array([[cz, sz, 0], [-sz, cz, 0], [0, 0, 1]], dtype=np.float32)
        if abs(yaw) > 1e-5:
            cy, sy = math.cos(yaw), math.sin(yaw)
            local = local @ np.array([[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]], dtype=np.float32)
        c_arr = np.array(center, dtype=np.float32)
        pts = local + c_arr
        faces = (
            (0, 3, 2, 1),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (3, 7, 6, 2),
            (0, 4, 7, 3),
            (1, 2, 6, 5),
        )
        for f0, f1, f2, f3 in faces:
            fc = (pts[f0] + pts[f1] + pts[f2] + pts[f3]) * 0.25
            self.add_quad(pts[f0], pts[f1], pts[f2], pts[f3], color, emissive=emissive, outward_hint=fc - c_arr)

    def add_cone_frustum(
        self,
        base_center: tuple[float, float, float],
        r_bottom: float,
        r_top: float,
        height: float,
        sides: int,
        color: tuple[float, float, float],
        lean_x: float = 0.0,
        lean_z: float = 0.0,
        emissive: float = 0.0,
        cap_bottom: bool = False,
        cap_top: bool = True,
    ) -> None:
        bx, by, bz = base_center
        tx, ty, tz = bx + lean_x, by + height, bz + lean_z
        mid = np.array([(bx + tx) * 0.5, (by + ty) * 0.5, (bz + tz) * 0.5], dtype=np.float32)
        for i in range(sides):
            a0 = (2.0 * math.pi * i) / sides
            a1 = (2.0 * math.pi * (i + 1)) / sides
            b0 = np.array([bx + r_bottom * math.cos(a0), by, bz + r_bottom * math.sin(a0)], dtype=np.float32)
            b1 = np.array([bx + r_bottom * math.cos(a1), by, bz + r_bottom * math.sin(a1)], dtype=np.float32)
            if r_top <= 0.005:
                apex = np.array([tx, ty, tz], dtype=np.float32)
                tri_c = (b0 + b1 + apex) / 3.0
                self.add_triangle(b0, apex, b1, color, emissive=emissive, outward_hint=tri_c - mid)
            else:
                t0 = np.array([tx + r_top * math.cos(a0), ty, tz + r_top * math.sin(a0)], dtype=np.float32)
                t1 = np.array([tx + r_top * math.cos(a1), ty, tz + r_top * math.sin(a1)], dtype=np.float32)
                q_c = (b0 + b1 + t1 + t0) * 0.25
                self.add_quad(b0, t0, t1, b1, color, emissive=emissive, outward_hint=q_c - mid)
            if cap_bottom:
                bc = np.array([bx, by, bz], dtype=np.float32)
                self.add_triangle(bc, b1, b0, color, emissive=emissive, outward_hint=np.array([0.0, -1.0, 0.0], dtype=np.float32))
            if cap_top and r_top > 0.005:
                tc = np.array([tx, ty, tz], dtype=np.float32)
                t0 = np.array([tx + r_top * math.cos(a0), ty, tz + r_top * math.sin(a0)], dtype=np.float32)
                t1 = np.array([tx + r_top * math.cos(a1), ty, tz + r_top * math.sin(a1)], dtype=np.float32)
                self.add_triangle(tc, t0, t1, color, emissive=emissive, outward_hint=np.array([0.0, 1.0, 0.0], dtype=np.float32))

    def build_array(self) -> np.ndarray:
        if not self._verts:
            return np.zeros((0, 10), dtype=np.float32)
        return np.array(self._verts, dtype=np.float32)


@dataclass
class ProceduralProp3D:
    prop_type: str
    verts: np.ndarray
    pivot: np.ndarray
    action: str = "idle_subtle"
    yaw: float = 0.0
    scale: float = 1.0
    is_emissive: bool = False
    base_emissive: float = 1.0
    slide_axis: tuple[float, float, float] = (1.0, 0.0, 0.0)
    hinge_angle_deg: float = 36.0
    light_color: tuple[float, float, float] = (1.0, 0.85, 0.65)
    dynamic_rig: Any = None


def evaluate_prop_transform(
    prop: ProceduralProp3D,
    t: float,
    duration_sec: float,
) -> tuple[np.ndarray, float]:
    """Calcula `(model_matrix, emissive_mult)` determinístico para qualquer ação temporal de prop."""
    dur = max(0.4, duration_sec)
    prog = max(0.0, min(1.0, t / dur))
    act = normalize_prop_action(prop.action)
    px, py, pz = float(prop.pivot[0]), float(prop.pivot[1]), float(prop.pivot[2])
    base_rot = _mat_rot_y(prop.yaw)

    if act == "vibrate_shake":
        burst = min(1.0, max(0.0, math.sin(t * 3.1) + 0.35))
        jx = math.sin(t * 43.0) * 0.022 * burst
        jz = math.cos(t * 39.0) * 0.018 * burst
        ang_z = math.sin(t * 36.0) * 0.16 * burst
        mat = _mat_translate(px + jx, py, pz + jz) @ base_rot @ _mat_rot_z(ang_z)
        return mat, prop.base_emissive

    if act == "slide_across":
        disp = 0.44 * _smoothstep(0.10, 0.88, prog) + 0.015 * math.sin(t * 5.0)
        ax, ay, az = prop.slide_axis
        mat = _mat_translate(px + ax * disp, py + ay * disp, pz + az * disp) @ base_rot
        return mat, prop.base_emissive

    if act == "swing_or_rock":
        if prop.prop_type in ("rocking_chair",):
            ang = math.sin(t * 2.8) * 0.22
            mat = _mat_translate(px, py, pz) @ base_rot @ _mat_rot_x(ang)
        else:
            ang_z = math.sin(t * 3.1) * 0.26
            ang_x = math.cos(t * 2.3) * 0.12
            mat = _mat_translate(px, py, pz) @ base_rot @ _mat_rot_z(ang_z) @ _mat_rot_x(ang_x)
        return mat, prop.base_emissive

    if act == "power_on_flicker":
        # Desligado brevemente no início, liga com estática/pisca tenso
        if prog < 0.12:
            em = 0.12
        else:
            strobe = 0.16 if math.sin(t * 23.0 + math.sin(t * 7.5)) < -0.15 else 1.85
            em = strobe
        mat = _mat_translate(px, py, pz) @ base_rot
        return mat, em

    if act == "topple_fall":
        fall_u = _smoothstep(0.28, 0.72, prog)
        tilt = math.radians(74.0) * fall_u
        bounce = abs(math.sin(max(0.0, prog - 0.70) * 18.0)) * 0.06 * math.exp(-max(0.0, prog - 0.70) * 8.0)
        mat = _mat_translate(px + 0.22 * fall_u, py + bounce, pz) @ base_rot @ _mat_rot_z(-tilt)
        return mat, prop.base_emissive

    if act == "creak_open":
        open_rad = math.radians(prop.hinge_angle_deg) * _smoothstep(0.08, 0.90, prog)
        mat = _mat_translate(px, py, pz) @ base_rot @ _mat_rot_y(open_rad)
        return mat, prop.base_emissive

    # idle_subtle
    subtle = math.sin(t * 1.8) * 0.004 if prop.is_emissive else 0.0
    em = prop.base_emissive + (0.28 * math.sin(t * 13.0) if prop.prop_type == "campfire" else subtle)
    mat = _mat_translate(px, py, pz) @ base_rot
    return mat, max(0.20, em)


class PropFactory3D:
    """Construtor parametrizado dos 27+ objetos e pontos de tensão 3D low-poly reutilizáveis."""

    @staticmethod
    def create(
        prop_type: str,
        pivot: tuple[float, float, float] | np.ndarray = (0.0, 0.0, 0.0),
        yaw: float = 0.0,
        scale: float = 1.0,
        action: str = "idle_subtle",
        seed: int = 0,
    ) -> ProceduralProp3D:
        mb = PropMeshBuilder()
        rng = np.random.default_rng(seed)
        s = max(0.3, float(scale))
        act = normalize_prop_action(action)
        piv = np.array([float(pivot[0]), float(pivot[1]), float(pivot[2])], dtype=np.float32)

        is_em = False
        base_em = 1.0
        slide_axis = (1.0, 0.0, 0.0)
        hinge_deg = 36.0
        light_col = (1.0, 0.85, 0.65)

        # ------------------------------------------------------------------
        # 1. ELETRÔNICOS & VIGILÂNCIA
        # ------------------------------------------------------------------
        if prop_type == "crt_tv":
            mb.add_box((0.0, 0.28 * s, 0.0), (0.78 * s, 0.56 * s, 0.52 * s), (0.14, 0.14, 0.16))
            mb.add_box((0.0, 0.29 * s, 0.24 * s), (0.64 * s, 0.42 * s, 0.06 * s), (0.50, 0.80, 0.96), emissive=1.0)
            mb.add_box((-0.15 * s, 0.68 * s, -0.05 * s), (0.02 * s, 0.26 * s, 0.02 * s), (0.35, 0.36, 0.38), tilt_z=0.45)
            mb.add_box((0.15 * s, 0.68 * s, -0.05 * s), (0.02 * s, 0.26 * s, 0.02 * s), (0.35, 0.36, 0.38), tilt_z=-0.45)
            is_em, base_em, light_col = True, 0.65, (0.52, 0.82, 0.98)

        elif prop_type == "security_monitors":
            mb.add_box((0.0, 0.0, 0.0), (2.2 * s, 0.06 * s, 0.85 * s), (0.18, 0.19, 0.21))
            for mx in (-0.70 * s, 0.0, 0.70 * s):
                mb.add_box((mx, 0.28 * s, -0.10 * s), (0.60 * s, 0.44 * s, 0.32 * s), (0.12, 0.13, 0.15))
                mb.add_box((mx, 0.28 * s, 0.07 * s), (0.50 * s, 0.34 * s, 0.03 * s), (0.45, 0.88, 0.90), emissive=1.0)
            is_em, base_em, light_col = True, 0.75, (0.45, 0.88, 0.92)

        elif prop_type == "baby_monitor":
            mb.add_box((0.0, 0.09 * s, 0.0), (0.14 * s, 0.18 * s, 0.10 * s), (0.76, 0.78, 0.80))
            mb.add_box((0.04 * s, 0.22 * s, -0.02 * s), (0.02 * s, 0.12 * s, 0.02 * s), (0.30, 0.32, 0.34))
            mb.add_box((0.0, 0.11 * s, 0.052 * s), (0.09 * s, 0.07 * s, 0.01 * s), (0.38, 0.72, 0.46), emissive=1.0)
            mb.add_box((-0.04 * s, 0.04 * s, 0.055 * s), (0.025 * s, 0.025 * s, 0.01 * s), (1.0, 0.20, 0.16), emissive=1.0)
            is_em, base_em, light_col = True, 0.95, (1.0, 0.32, 0.22)

        elif prop_type == "landline_phone":
            mb.add_box((0.0, 0.05 * s, 0.0), (0.24 * s, 0.09 * s, 0.24 * s), (0.15, 0.15, 0.17))
            mb.add_box((0.0, 0.11 * s, 0.0), (0.28 * s, 0.05 * s, 0.08 * s), (0.12, 0.12, 0.14))

        elif prop_type == "smartphone_glow":
            mb.add_box((0.0, 0.015 * s, 0.0), (0.11 * s, 0.022 * s, 0.20 * s), (0.12, 0.13, 0.16))
            mb.add_box((0.0, 0.028 * s, 0.0), (0.09 * s, 0.006 * s, 0.17 * s), (0.55, 0.80, 1.0), emissive=1.0)
            is_em, base_em, light_col = True, 0.85, (0.55, 0.80, 1.0)

        elif prop_type == "flashlight_beam":
            mb.add_cone_frustum((0.0, 0.0, 0.0), 0.04 * s, 0.05 * s, 0.24 * s, 6, (0.22, 0.24, 0.26))
            mb.add_box((0.0, 0.25 * s, 0.0), (0.09 * s, 0.03 * s, 0.09 * s), (1.0, 0.94, 0.72), emissive=1.0)
            is_em, base_em, light_col = True, 1.0, (1.0, 0.94, 0.72)

        elif prop_type == "table_lamp":
            mb.add_box((0.0, 0.04 * s, 0.0), (0.22 * s, 0.08 * s, 0.22 * s), (0.22, 0.16, 0.11))
            mb.add_box((0.0, 0.20 * s, 0.0), (0.06 * s, 0.26 * s, 0.06 * s), (0.26, 0.22, 0.16))
            mb.add_cone_frustum((0.0, 0.30 * s, 0.0), 0.22 * s, 0.14 * s, 0.24 * s, 7, (1.0, 0.78, 0.46), emissive=1.0)
            is_em, base_em, light_col = True, 0.95, (1.0, 0.78, 0.46)

        elif prop_type == "ceiling_pull_bulb":
            # Pivô no teto; cordão e lâmpada pendurados para baixo (-Y) permitindo `swing_or_rock` natural
            mb.add_box((0.0, -0.30 * s, 0.0), (0.03 * s, 0.60 * s, 0.03 * s), (0.14, 0.14, 0.16))
            mb.add_cone_frustum((0.0, -0.68 * s, 0.0), 0.16 * s, 0.04 * s, 0.12 * s, 6, (0.26, 0.26, 0.28))
            mb.add_box((0.0, -0.73 * s, 0.0), (0.10 * s, 0.11 * s, 0.10 * s), (1.0, 0.84, 0.50), emissive=1.0)
            mb.add_box((0.09 * s, -0.96 * s, 0.0), (0.015 * s, 0.38 * s, 0.015 * s), (0.64, 0.62, 0.58))
            is_em, base_em, light_col = True, 0.90, (1.0, 0.84, 0.50)

        # ------------------------------------------------------------------
        # 2. ARQUITETURA & PONTOS DE TENSÃO
        # ------------------------------------------------------------------
        elif prop_type == "door_with_handle":
            # Folha pivotada na dobradiça esquerda (x=0 -> x=1.02*s) para abrir/vibrar cleanly
            mb.add_box((0.51 * s, 1.07 * s, 0.0), (1.02 * s, 2.14 * s, 0.07 * s), (0.28, 0.18, 0.11))
            mb.add_box((0.51 * s, 1.56 * s, 0.04 * s), (0.72 * s, 0.68 * s, 0.03 * s), (0.23, 0.14, 0.09))
            mb.add_box((0.51 * s, 0.62 * s, 0.04 * s), (0.72 * s, 0.74 * s, 0.03 * s), (0.23, 0.14, 0.09))
            mb.add_box((0.86 * s, 1.02 * s, 0.055 * s), (0.07 * s, 0.20 * s, 0.03 * s), (0.70, 0.60, 0.32))
            mb.add_box((0.81 * s, 1.02 * s, 0.08 * s), (0.18 * s, 0.036 * s, 0.04 * s), (0.94, 0.86, 0.54))
            hinge_deg = 38.0

        elif prop_type == "window_with_glass":
            mb.add_box((-0.90 * s, 0.0, 0.0), (0.10 * s, 1.40 * s, 0.12 * s), (0.16, 0.11, 0.08))
            mb.add_box((0.90 * s, 0.0, 0.0), (0.10 * s, 1.40 * s, 0.12 * s), (0.16, 0.11, 0.08))
            mb.add_box((0.0, 0.66 * s, 0.0), (1.90 * s, 0.10 * s, 0.12 * s), (0.16, 0.11, 0.08))
            mb.add_box((0.0, -0.66 * s, 0.0), (1.90 * s, 0.10 * s, 0.12 * s), (0.16, 0.11, 0.08))
            mb.add_box((0.0, 0.0, 0.0), (0.06 * s, 1.24 * s, 0.08 * s), (0.14, 0.10, 0.07))
            mb.add_box((0.0, 0.0, 0.0), (1.72 * s, 0.06 * s, 0.08 * s), (0.14, 0.10, 0.07))
            mb.add_box((0.0, 0.0, -0.02 * s), (1.70 * s, 1.24 * s, 0.03 * s), (0.16, 0.28, 0.50), emissive=0.75)
            is_em, base_em, light_col = True, 0.85, (0.35, 0.52, 0.85)

        elif prop_type == "wall_mirror":
            mb.add_box((0.0, 0.0, 0.0), (1.06 * s, 1.24 * s, 0.06 * s), (0.18, 0.12, 0.08))
            mb.add_box((0.0, 0.0, 0.03 * s), (0.92 * s, 1.10 * s, 0.02 * s), (0.32, 0.40, 0.48), emissive=0.55)
            is_em, base_em, light_col = True, 0.65, (0.65, 0.78, 0.90)

        elif prop_type == "stairs_section":
            for st in range(6):
                mb.add_box((0.0, st * 0.22 * s + 0.11 * s, -st * 0.34 * s), (1.45 * s, 0.22 * s, 0.36 * s), (0.24, 0.22, 0.20))
            mb.add_box((-0.70 * s, 0.95 * s, -0.95 * s), (0.06 * s, 0.06 * s, 2.2 * s), (0.18, 0.12, 0.08), tilt_x=-0.56)

        elif prop_type == "rocking_chair":
            col = (0.26, 0.17, 0.11)
            for rx in (-0.28 * s, 0.28 * s):
                mb.add_box((rx, 0.05 * s, 0.0), (0.06 * s, 0.07 * s, 0.78 * s), col)
                mb.add_box((rx, 0.26 * s, -0.22 * s), (0.06 * s, 0.40 * s, 0.06 * s), col)
                mb.add_box((rx, 0.26 * s, 0.22 * s), (0.06 * s, 0.40 * s, 0.06 * s), col)
                mb.add_box((rx, 0.68 * s, 0.0), (0.06 * s, 0.06 * s, 0.50 * s), col)
            mb.add_box((0.0, 0.48 * s, 0.0), (0.62 * s, 0.06 * s, 0.56 * s), col)
            mb.add_box((0.0, 0.88 * s, -0.24 * s), (0.58 * s, 0.78 * s, 0.07 * s), col, tilt_x=0.14)

        # ------------------------------------------------------------------
        # 3. VEÍCULOS & ESTRADA
        # ------------------------------------------------------------------
        elif prop_type == "sedan_car":
            body_col = (0.16, 0.19, 0.23)
            mb.add_box((0.0, 0.52 * s, 0.0), (1.78 * s, 0.62 * s, 4.10 * s), body_col)
            mb.add_box((0.0, 1.04 * s, -0.10 * s), (1.46 * s, 0.50 * s, 2.05 * s), (0.08, 0.11, 0.15))
            for wx in (-0.84 * s, 0.84 * s):
                for wz in (-1.28 * s, 1.28 * s):
                    mb.add_box((wx, 0.26 * s, wz), (0.22 * s, 0.52 * s, 0.52 * s), (0.06, 0.06, 0.07))
            mb.add_box((-0.62 * s, 0.55 * s, 2.07 * s), (0.32 * s, 0.18 * s, 0.05 * s), (1.0, 0.92, 0.70), emissive=1.0)
            mb.add_box((0.62 * s, 0.55 * s, 2.07 * s), (0.32 * s, 0.18 * s, 0.05 * s), (1.0, 0.92, 0.70), emissive=1.0)
            mb.add_box((-0.62 * s, 0.56 * s, -2.07 * s), (0.30 * s, 0.14 * s, 0.04 * s), (0.95, 0.14, 0.14), emissive=1.0)
            mb.add_box((0.62 * s, 0.56 * s, -2.07 * s), (0.30 * s, 0.14 * s, 0.04 * s), (0.95, 0.14, 0.14), emissive=1.0)
            is_em, base_em, light_col = True, 0.90, (1.0, 0.92, 0.70)

        elif prop_type == "pickup_truck":
            body_col = (0.24, 0.15, 0.12)
            mb.add_box((0.0, 0.62 * s, 0.0), (1.92 * s, 0.74 * s, 4.55 * s), body_col)
            mb.add_box((0.0, 1.24 * s, 0.55 * s), (1.72 * s, 0.64 * s, 1.65 * s), (0.10, 0.12, 0.16))
            mb.add_box((0.0, 0.96 * s, -1.20 * s), (1.78 * s, 0.18 * s, 1.90 * s), (0.16, 0.11, 0.09))
            for wx in (-0.92 * s, 0.92 * s):
                for wz in (-1.40 * s, 1.40 * s):
                    mb.add_box((wx, 0.34 * s, wz), (0.28 * s, 0.68 * s, 0.68 * s), (0.06, 0.06, 0.07))
            mb.add_box((-0.68 * s, 0.70 * s, 2.29 * s), (0.34 * s, 0.20 * s, 0.05 * s), (1.0, 0.88, 0.60), emissive=1.0)
            mb.add_box((0.68 * s, 0.70 * s, 2.29 * s), (0.34 * s, 0.20 * s, 0.05 * s), (1.0, 0.88, 0.60), emissive=1.0)
            is_em, base_em, light_col = True, 0.90, (1.0, 0.88, 0.60)

        elif prop_type == "street_lamp":
            mb.add_box((0.0, 2.45 * s, 0.0), (0.14 * s, 4.90 * s, 0.14 * s), (0.22, 0.23, 0.25))
            mb.add_box((0.48 * s, 4.82 * s, 0.0), (1.05 * s, 0.10 * s, 0.12 * s), (0.22, 0.23, 0.25))
            mb.add_box((0.92 * s, 4.70 * s, 0.0), (0.24 * s, 0.14 * s, 0.20 * s), (1.0, 0.76, 0.36), emissive=1.0)
            is_em, base_em, light_col = True, 1.0, (1.0, 0.76, 0.36)

        elif prop_type == "wooden_fence":
            col = (0.22, 0.16, 0.11)
            for fx in (-1.2 * s, -0.4 * s, 0.4 * s, 1.2 * s):
                mb.add_box((fx, 0.62 * s, 0.0), (0.10 * s, 1.24 * s, 0.10 * s), col)
            mb.add_box((0.0, 0.42 * s, 0.0), (2.8 * s, 0.10 * s, 0.06 * s), col)
            mb.add_box((0.0, 0.96 * s, 0.0), (2.8 * s, 0.10 * s, 0.06 * s), col)

        elif prop_type == "rural_mailbox":
            mb.add_box((0.0, 0.56 * s, 0.0), (0.11 * s, 1.12 * s, 0.11 * s), (0.22, 0.16, 0.10))
            mb.add_box((0.0, 1.18 * s, 0.05 * s), (0.24 * s, 0.22 * s, 0.46 * s), (0.34, 0.36, 0.40))
            mb.add_box((0.13 * s, 1.28 * s, 0.0), (0.03 * s, 0.16 * s, 0.05 * s), (0.85, 0.18, 0.16))

        # ------------------------------------------------------------------
        # 4. FLORESTA & ACAMPAMENTO
        # ------------------------------------------------------------------
        elif prop_type == "campfire":
            for k in range(8):
                ang = k * (math.tau / 8.0)
                mb.add_box((math.cos(ang) * 0.52 * s, 0.09 * s, math.sin(ang) * 0.52 * s), (0.20 * s, 0.16 * s, 0.20 * s), (0.24, 0.24, 0.26), yaw=ang)
            mb.add_box((0.0, 0.10 * s, 0.0), (0.76 * s, 0.10 * s, 0.13 * s), (0.22, 0.14, 0.09), yaw=0.55)
            mb.add_box((0.0, 0.10 * s, 0.0), (0.76 * s, 0.10 * s, 0.13 * s), (0.20, 0.12, 0.08), yaw=-0.55)
            mb.add_cone_frustum((0.0, 0.10 * s, 0.0), 0.24 * s, 0.0, 0.62 * s, 5, (1.0, 0.56, 0.14), emissive=1.0)
            mb.add_cone_frustum((-0.10 * s, 0.10 * s, 0.05 * s), 0.14 * s, 0.0, 0.42 * s, 4, (1.0, 0.78, 0.22), emissive=1.0)
            is_em, base_em, light_col = True, 1.05, (1.0, 0.56, 0.20)

        elif prop_type == "camping_tent":
            mb.add_box((0.0, 0.65 * s, 0.0), (1.95 * s, 1.30 * s, 2.55 * s), (0.24, 0.34, 0.26))
            mb.add_box((0.0, 0.45 * s, 1.28 * s), (0.86 * s, 0.84 * s, 0.06 * s), (0.06, 0.06, 0.07))
            mb.add_box((0.0, 0.38 * s, 0.90 * s), (0.16 * s, 0.22 * s, 0.16 * s), (1.0, 0.72, 0.32), emissive=1.0)
            is_em, base_em, light_col = True, 0.90, (1.0, 0.72, 0.32)

        elif prop_type == "pine_tree":
            lean_x = float(rng.uniform(-0.12, 0.12)) * s
            mb.add_cone_frustum((0.0, 0.0, 0.0), 0.22 * s, 0.12 * s, 2.5 * s, 5, (0.16, 0.11, 0.08), lean_x=lean_x * 0.4)
            for h_f, r_f, th_f, c_f in ((0.44, 1.50, 2.25, (0.11, 0.21, 0.14)), (0.68, 1.20, 1.95, (0.13, 0.24, 0.16)), (0.88, 0.88, 1.70, (0.15, 0.26, 0.18))):
                mb.add_cone_frustum((lean_x * 0.2, 2.5 * s * h_f, 0.0), r_f * s, 0.0, th_f * s, 6, c_f, cap_bottom=True)

        elif prop_type == "dead_tree":
            col = (0.14, 0.11, 0.09)
            mb.add_cone_frustum((0.0, 0.0, 0.0), 0.26 * s, 0.11 * s, 3.6 * s, 5, col, lean_x=0.18 * s)
            mb.add_box((-0.55 * s, 2.4 * s, 0.0), (1.15 * s, 0.10 * s, 0.10 * s), col, tilt_z=0.52)
            mb.add_box((0.60 * s, 2.8 * s, 0.08 * s), (1.05 * s, 0.09 * s, 0.09 * s), col, tilt_z=-0.46)

        elif prop_type == "boulder_cluster":
            for idx_b, (bx, bz, bs) in enumerate(((0.0, 0.0, 0.75), (0.65, 0.35, 0.48), (-0.52, -0.28, 0.56))):
                sh = float(rng.uniform(-0.02, 0.02))
                mb.add_box((bx * s, bs * 0.36 * s, bz * s), (bs * 1.3 * s, bs * 0.8 * s, bs * 1.1 * s), (0.18 + sh, 0.19 + sh, 0.21 + sh), yaw=idx_b * 0.7)

        elif prop_type == "fallen_log":
            mb.add_box((0.0, 0.22 * s, 0.0), (2.40 * s, 0.42 * s, 0.42 * s), (0.20, 0.14, 0.09), tilt_z=0.03)

        # ------------------------------------------------------------------
        # 5. DOMÉSTICOS & INTERATIVOS
        # ------------------------------------------------------------------
        elif prop_type == "sofa_couch":
            sofa_col = (0.28, 0.24, 0.22)
            cushion_col = (0.34, 0.29, 0.26)
            mb.add_box((0.0, 0.22 * s, 0.0), (2.25 * s, 0.26 * s, 0.92 * s), sofa_col)
            mb.add_box((-0.56 * s, 0.40 * s, 0.04 * s), (0.98 * s, 0.14 * s, 0.78 * s), cushion_col)
            mb.add_box((0.56 * s, 0.40 * s, 0.04 * s), (0.98 * s, 0.14 * s, 0.78 * s), cushion_col)
            mb.add_box((0.0, 0.76 * s, -0.36 * s), (2.25 * s, 0.62 * s, 0.22 * s), sofa_col)
            mb.add_box((-1.04 * s, 0.52 * s, 0.0), (0.20 * s, 0.48 * s, 0.92 * s), sofa_col)
            mb.add_box((1.04 * s, 0.52 * s, 0.0), (0.20 * s, 0.48 * s, 0.92 * s), sofa_col)

        elif prop_type == "bed_with_blanket":
            mb.add_box((0.0, 0.58 * s, -1.05 * s), (1.72 * s, 1.16 * s, 0.12 * s), (0.20, 0.13, 0.08))
            mb.add_box((0.0, 0.28 * s, 0.0), (1.66 * s, 0.34 * s, 2.05 * s), (0.36, 0.34, 0.32))
            mb.add_box((0.0, 0.36 * s, 0.28 * s), (1.70 * s, 0.24 * s, 1.45 * s), (0.22, 0.26, 0.34))
            mb.add_box((-0.40 * s, 0.50 * s, -0.72 * s), (0.58 * s, 0.12 * s, 0.36 * s), (0.64, 0.64, 0.66))
            mb.add_box((0.40 * s, 0.50 * s, -0.72 * s), (0.58 * s, 0.12 * s, 0.36 * s), (0.64, 0.64, 0.66))

        elif prop_type == "kitchen_counter":
            mb.add_box((0.0, 0.43 * s, 0.0), (2.40 * s, 0.86 * s, 0.78 * s), (0.24, 0.18, 0.14))
            mb.add_box((0.0, 0.89 * s, 0.0), (2.52 * s, 0.07 * s, 0.88 * s), (0.48, 0.46, 0.44))

        elif prop_type == "dining_table_chairs":
            mb.add_box((0.0, 0.74 * s, 0.0), (1.65 * s, 0.07 * s, 1.05 * s), (0.24, 0.16, 0.10))
            for lx in (-0.70 * s, 0.70 * s):
                for lz in (-0.42 * s, 0.42 * s):
                    mb.add_box((lx, 0.36 * s, lz), (0.08 * s, 0.72 * s, 0.08 * s), (0.18, 0.12, 0.08))
            for cx in (-0.48 * s, 0.48 * s):
                mb.add_box((cx, 0.44 * s, -0.68 * s), (0.42 * s, 0.06 * s, 0.42 * s), (0.22, 0.15, 0.10))
                mb.add_box((cx, 0.72 * s, -0.86 * s), (0.42 * s, 0.52 * s, 0.06 * s), (0.22, 0.15, 0.10))

        elif prop_type == "cardboard_box_stack":
            # Pilha composta onde a caixa superior pode cair (`topple_fall`) ou tremer (`vibrate_shake`)
            mb.add_box((-0.18 * s, 0.24 * s, 0.0), (0.58 * s, 0.48 * s, 0.54 * s), (0.42, 0.31, 0.20), yaw=0.08)
            mb.add_box((0.36 * s, 0.20 * s, 0.12 * s), (0.46 * s, 0.40 * s, 0.44 * s), (0.38, 0.28, 0.18), yaw=-0.12)
            mb.add_box((0.04 * s, 0.66 * s, 0.04 * s), (0.44 * s, 0.36 * s, 0.40 * s), (0.46, 0.34, 0.22), yaw=0.18)

        elif prop_type == "glass_or_mug":
            mb.add_cone_frustum((0.0, -0.075 * s, 0.0), 0.06 * s, 0.072 * s, 0.16 * s, 7, (0.82, 0.80, 0.76))
            mb.add_box((0.075 * s, -0.005 * s, 0.0), (0.04 * s, 0.08 * s, 0.02 * s), (0.82, 0.80, 0.76))

        elif prop_type == "wall_frames":
            mb.add_box((-0.45 * s, 0.0, 0.0), (0.48 * s, 0.64 * s, 0.04 * s), (0.16, 0.11, 0.07), tilt_z=0.08)
            mb.add_box((-0.45 * s, 0.0, 0.02 * s), (0.36 * s, 0.50 * s, 0.02 * s), (0.28, 0.30, 0.32), tilt_z=0.08)
            mb.add_box((0.45 * s, -0.06 * s, 0.0), (0.44 * s, 0.56 * s, 0.04 * s), (0.16, 0.11, 0.07), tilt_z=-0.05)

        else:
            mb.add_box((0.0, 0.25 * s, 0.0), (0.50 * s, 0.50 * s, 0.50 * s), (0.35, 0.32, 0.30))

        return ProceduralProp3D(
            prop_type=prop_type,
            verts=mb.build_array(),
            pivot=piv,
            action=act,
            yaw=float(yaw),
            scale=s,
            is_emissive=is_em,
            base_emissive=base_em,
            slide_axis=slide_axis,
            hinge_angle_deg=hinge_deg,
            light_color=light_col,
        )
