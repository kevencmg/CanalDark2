"""Rigs 3D Low-Poly Hierárquicos Articulados (`CharacterRig3D`) e Animações Corporais Procedurais (`AnimationState`).

Convenção de espaço local do personagem:
- `-Z` = frente (rosto, olhos, lanterna)
- `+Z` = costas (mochila)
- `+X` = direita do personagem
- `+Y` = cima
- `Ry(yaw)`: `yaw = 0` olha para `-Z`; `yaw = pi` olha para `+Z`.
- Membros pendentes construídos de `(0, 0, 0)` até `(0, -L, 0)`: `Rx(+theta)` balança para frente (`-Z`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import moderngl
import numpy as np


def _normalize(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-8 else v


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    u = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return u * u * (3.0 - 2.0 * u)


def _mat_translate(x: float, y: float, z: float) -> np.ndarray:
    m = np.eye(4, dtype=np.float32)
    m[0, 3], m[1, 3], m[2, 3] = x, y, z
    return m


def _mat_rot_x(a: float) -> np.ndarray:
    if abs(a) < 1e-6:
        return np.eye(4, dtype=np.float32)
    c, s = math.cos(a), math.sin(a)
    return np.array(
        [[1.0, 0.0, 0.0, 0.0], [0.0, c, -s, 0.0], [0.0, s, c, 0.0], [0.0, 0.0, 0.0, 1.0]],
        dtype=np.float32,
    )


def _mat_rot_y(a: float) -> np.ndarray:
    if abs(a) < 1e-6:
        return np.eye(4, dtype=np.float32)
    c, s = math.cos(a), math.sin(a)
    return np.array(
        [[c, 0.0, s, 0.0], [0.0, 1.0, 0.0, 0.0], [-s, 0.0, c, 0.0], [0.0, 0.0, 0.0, 1.0]],
        dtype=np.float32,
    )


def _mat_rot_z(a: float) -> np.ndarray:
    if abs(a) < 1e-6:
        return np.eye(4, dtype=np.float32)
    c, s = math.cos(a), math.sin(a)
    return np.array(
        [[c, -s, 0.0, 0.0], [s, c, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 0.0, 1.0]],
        dtype=np.float32,
    )


def _mat_euler(rx: float, ry: float, rz: float) -> np.ndarray:
    return _mat_rot_y(ry) @ _mat_rot_x(rx) @ _mat_rot_z(rz)


class _RigMeshBuilder:
    """Construtor leve de caixas e prismas flat-shaded para partes articuladas."""

    def __init__(self) -> None:
        self._verts: list[list[float]] = []

    def add_triangle(
        self,
        p0: np.ndarray,
        p1: np.ndarray,
        p2: np.ndarray,
        color: tuple[float, float, float],
        emissive: float = 0.0,
        outward_hint: np.ndarray | None = None,
    ) -> None:
        normal = np.cross(p1 - p0, p2 - p0)
        norm_len = float(np.linalg.norm(normal))
        if norm_len < 1e-7:
            return
        normal /= norm_len
        if outward_hint is not None and float(np.dot(normal, outward_hint)) < 0.0:
            normal = -normal
        r, g, b = color
        for pt in (p0, p1, p2):
            self._verts.append(
                [
                    float(pt[0]),
                    float(pt[1]),
                    float(pt[2]),
                    float(normal[0]),
                    float(normal[1]),
                    float(normal[2]),
                    r,
                    g,
                    b,
                    float(emissive),
                ]
            )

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
        cx, cy, cz = center
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        corners = np.array(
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
        if abs(tilt_z) > 1e-5:
            cz0, sz0 = math.cos(tilt_z), math.sin(tilt_z)
            rz = np.array([[cz0, -sz0, 0], [sz0, cz0, 0], [0, 0, 1]], dtype=np.float32)
            corners = corners @ rz.T
        if abs(tilt_x) > 1e-5:
            ct, st = math.cos(tilt_x), math.sin(tilt_x)
            rx = np.array([[1, 0, 0], [0, ct, -st], [0, st, ct]], dtype=np.float32)
            corners = corners @ rx.T
        if abs(yaw) > 1e-5:
            cyw, syw = math.cos(yaw), math.sin(yaw)
            ry = np.array([[cyw, 0, syw], [0, 1, 0], [-syw, 0, cyw]], dtype=np.float32)
            corners = corners @ ry.T
        corners += np.array([cx, cy, cz], dtype=np.float32)
        c_arr = np.array([cx, cy, cz], dtype=np.float32)

        faces = [
            (0, 3, 2, 1),
            (4, 5, 6, 7),
            (0, 4, 7, 3),
            (1, 2, 6, 5),
            (3, 7, 6, 2),
            (0, 1, 5, 4),
        ]
        for a, b, c, d in faces:
            face_center = (corners[a] + corners[b] + corners[c] + corners[d]) * 0.25
            self.add_quad(
                corners[a],
                corners[b],
                corners[c],
                corners[d],
                color,
                emissive=emissive,
                outward_hint=face_center - c_arr,
            )

    def build_array(self) -> np.ndarray:
        if not self._verts:
            return np.zeros((0, 10), dtype=np.float32)
        return np.array(self._verts, dtype=np.float32)


@dataclass
class RigPart:
    name: str
    parent: str | None
    pivot_offset: tuple[float, float, float]
    verts: np.ndarray
    is_eye: bool = False
    is_lamp: bool = False
    vbo: moderngl.Buffer | None = None
    vao: moderngl.VertexArray | None = None


@dataclass
class AnimationState:
    """Estado de pose hierárquica calculado deterministicamente para o instante `t`."""

    pelvis_offset: tuple[float, float, float] = (0.0, 0.0, 0.0)
    joint_rotations: dict[str, tuple[float, float, float]] = field(default_factory=dict)
    visible: bool = True


_NPC_PALETTES: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = [
    ((0.20, 0.26, 0.34), (0.12, 0.14, 0.18), (0.16, 0.12, 0.10)),  # vigia noturno azul-marinho
    ((0.36, 0.22, 0.18), (0.14, 0.15, 0.19), (0.12, 0.09, 0.08)),  # flanela/casaco marrom
    ((0.22, 0.28, 0.22), (0.13, 0.14, 0.16), (0.24, 0.18, 0.12)),  # jaqueta oliva campista
    ((0.28, 0.26, 0.32), (0.11, 0.12, 0.15), (0.10, 0.10, 0.12)),  # sobretudo escuro
]


class CharacterRig3D:
    """Esqueleto hierárquico 3D low-poly com pivôs reais nos ombros, quadris, joelhos e pescoço."""

    def __init__(
        self,
        char_type: str,
        parts: list[RigPart],
        flashlight_local_tip: tuple[float, float, float] | None = None,
        has_backpack: bool = False,
        has_flashlight: bool = False,
        dynamic_rig: Any = None,
    ) -> None:
        self.char_type = char_type
        self.parts = parts
        self.part_map = {p.name: p for p in parts}
        self.flashlight_local_tip = flashlight_local_tip
        self.has_backpack = has_backpack
        self.has_flashlight = has_flashlight
        self.dynamic_rig = dynamic_rig

    def upload(self, ctx: moderngl.Context, prog: moderngl.Program) -> None:
        for p in self.parts:
            if len(p.verts) == 0:
                continue
            p.vbo = ctx.buffer(p.verts.tobytes())
            p.vao = ctx.vertex_array(
                prog,
                [(p.vbo, "3f 3f 3f 1f", "in_pos", "in_normal", "in_color", "in_emissive")],
            )

    def release(self) -> None:
        for p in self.parts:
            for attr in ("vao", "vbo"):
                obj = getattr(p, attr, None)
                if obj is not None:
                    try:
                        obj.release()
                    except Exception:
                        pass
                    setattr(p, attr, None)

    def compute_world_transforms(
        self,
        root_pos: np.ndarray,
        root_yaw: float,
        pose: AnimationState,
    ) -> dict[str, np.ndarray]:
        world_mats: dict[str, np.ndarray] = {}
        root_mat = _mat_translate(float(root_pos[0]), float(root_pos[1]), float(root_pos[2])) @ _mat_rot_y(root_yaw)

        for p in self.parts:
            parent_mat = root_mat if p.parent is None else world_mats[p.parent]
            px, py, pz = p.pivot_offset
            if p.name == "pelvis":
                ox, oy, oz = pose.pelvis_offset
                px, py, pz = px + ox, py + oy, pz + oz
            rx, ry, rz = pose.joint_rotations.get(p.name, (0.0, 0.0, 0.0))
            local_mat = _mat_translate(px, py, pz) @ _mat_euler(rx, ry, rz)
            world_mats[p.name] = parent_mat @ local_mat
        return world_mats

    def get_flashlight_beam(self, world_mats: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray] | None:
        """Retorna (origem_mundo, direcao_mundo) da lanterna presa à mão direita do protagonista."""
        if "r_elbow" not in world_mats or self.flashlight_local_tip is None:
            return None
        m = world_mats["r_elbow"]
        tip_h = np.array([*self.flashlight_local_tip, 1.0], dtype=np.float32)
        world_pos = (m @ tip_h)[:3]
        # O antebraço e a lanterna apontam ao longo de -Y local
        world_dir = _normalize((m[:3, :3] @ np.array([0.0, -1.0, 0.0], dtype=np.float32)))
        return world_pos.astype(np.float32), world_dir.astype(np.float32)

    def get_head_world_pos(self, world_mats: dict[str, np.ndarray]) -> np.ndarray:
        if "head" in world_mats:
            return (world_mats["head"] @ np.array([0.0, 0.14, -0.06, 1.0], dtype=np.float32))[:3].astype(np.float32)
        first = next(iter(world_mats.values()))
        return first[:3, 3].astype(np.float32)

    def render(
        self,
        prog: moderngl.Program,
        world_mats: dict[str, np.ndarray],
        emissive_mult: float = 1.0,
        eye_mult: float = 1.25,
        visible: bool = True,
    ) -> None:
        if not visible:
            return
        for p in self.parts:
            if p.vao is None:
                continue
            mat = world_mats[p.name]
            prog["u_model"].write(mat.T.astype("f4").tobytes())
            if p.is_eye:
                prog["u_emissive_mult"].value = eye_mult
            elif p.is_lamp:
                prog["u_emissive_mult"].value = emissive_mult
            else:
                prog["u_emissive_mult"].value = 1.0
            p.vao.render(moderngl.TRIANGLES, vertices=len(p.verts))

    @classmethod
    def create(
        cls,
        char_type: str,
        seed: int = 1998,
        has_antlers: bool = True,
        outfit: str = "explorer_night",
        has_backpack: bool | None = None,
        has_flashlight: bool | None = None,
    ) -> "CharacterRig3D":
        if char_type == "skinwalker_creature":
            return cls._build_skinwalker(has_antlers=has_antlers)
        if char_type == "ghost_apparition":
            return cls._build_ghost()
        if char_type == "human_npc":
            return cls._build_human(
                is_protagonist=False,
                seed=seed,
                outfit=outfit,
                has_backpack=False if has_backpack is None else has_backpack,
                has_flashlight=False if has_flashlight is None else has_flashlight,
            )
        eff_bp = (outfit != "casual_home") if has_backpack is None else bool(has_backpack)
        eff_fl = (outfit != "casual_home") if has_flashlight is None else bool(has_flashlight)
        return cls._build_human(
            is_protagonist=True,
            seed=seed,
            outfit=outfit,
            has_backpack=eff_bp,
            has_flashlight=eff_fl,
        )

    @classmethod
    def _build_human(
        cls,
        is_protagonist: bool,
        seed: int,
        outfit: str = "explorer_night",
        has_backpack: bool = True,
        has_flashlight: bool = True,
    ) -> "CharacterRig3D":
        if is_protagonist:
            if outfit == "casual_home":
                # Roupa doméstica casual (suéter/camiseta confortável, sem jaqueta pesada nem mochila)
                coat_col = (0.28, 0.30, 0.36)
                pants_col = (0.14, 0.15, 0.19)
            else:
                coat_col = (0.16, 0.21, 0.28)
                pants_col = (0.11, 0.13, 0.17)
            hair_col = (0.12, 0.09, 0.07)
            skin_col = (0.76, 0.62, 0.52)
        else:
            coat_col, pants_col, hair_col = _NPC_PALETTES[seed % len(_NPC_PALETTES)]
            skin_col = (0.74, 0.60, 0.50)

        boot_col = (0.12, 0.11, 0.11) if outfit == "casual_home" else (0.08, 0.08, 0.09)
        parts: list[RigPart] = []

        # Pelve (y=0.90m do chão)
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.0, 0.0), (0.34, 0.16, 0.22), pants_col)
        parts.append(RigPart("pelvis", None, (0.0, 0.90, 0.0), mb.build_array()))

        # Tronco
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.26, 0.0), (0.40, 0.52, 0.24), coat_col)
        # Gola
        mb.add_box((0.0, 0.52, 0.0), (0.20, 0.07, 0.18), (coat_col[0] * 0.85, coat_col[1] * 0.85, coat_col[2] * 0.85))
        if is_protagonist and has_backpack:
            # Mochila de sobrevivente presa às costas (+Z) apenas em ambientes externos/exploracao
            mb.add_box((0.0, 0.27, 0.19), (0.30, 0.38, 0.16), (0.24, 0.20, 0.13))
            mb.add_box((0.0, 0.36, 0.26), (0.24, 0.14, 0.06), (0.18, 0.15, 0.10))
        parts.append(RigPart("torso", "pelvis", (0.0, 0.08, 0.0), mb.build_array()))

        # Pescoço + Cabeça
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.05, 0.0), (0.11, 0.12, 0.11), skin_col)
        parts.append(RigPart("neck", "torso", (0.0, 0.53, 0.0), mb.build_array()))

        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.14, 0.0), (0.22, 0.25, 0.23), skin_col)
        # Cabelo / boné no topo e atrás (+Z)
        mb.add_box((0.0, 0.24, 0.01), (0.24, 0.09, 0.25), hair_col)
        mb.add_box((0.0, 0.15, 0.10), (0.23, 0.18, 0.06), hair_col)
        if not is_protagonist and outfit != "casual_home" and seed % 2 == 0:
            # Aba de boné de vigia
            mb.add_box((0.0, 0.21, -0.15), (0.22, 0.04, 0.11), coat_col)
        parts.append(RigPart("head", "neck", (0.0, 0.10, 0.0), mb.build_array()))

        # Braços (ombros em x=+-0.26, y=0.46 do torso)
        for side_name, sx in (("l", -0.26), ("r", 0.26)):
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.15, 0.0), (0.12, 0.32, 0.12), coat_col)
            parts.append(RigPart(f"{side_name}_shoulder", "torso", (sx, 0.46, 0.0), mb.build_array()))

            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.13, 0.0), (0.10, 0.26, 0.10), (coat_col[0] * 0.9, coat_col[1] * 0.9, coat_col[2] * 0.9))
            mb.add_box((0.0, -0.28, 0.0), (0.08, 0.09, 0.08), skin_col)
            if is_protagonist and has_flashlight and side_name == "r":
                # Lanterna na mão direita apontando ao longo do antebraço (-Y local)
                mb.add_box((0.0, -0.31, -0.02), (0.06, 0.16, 0.06), (0.14, 0.15, 0.17))
                mb.add_box((0.0, -0.39, -0.02), (0.075, 0.04, 0.075), (0.20, 0.21, 0.24))
            parts.append(RigPart(f"{side_name}_elbow", f"{side_name}_shoulder", (0.0, -0.30, 0.0), mb.build_array()))

        if is_protagonist and has_flashlight:
            # Lente emissiva separada na ponta da lanterna
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.415, -0.02), (0.055, 0.02, 0.055), (1.0, 0.95, 0.80), emissive=1.0)
            parts.append(RigPart("flashlight_lens", "r_elbow", (0.0, 0.0, 0.0), mb.build_array(), is_lamp=True))

        # Pernas (quadril em x=+-0.10)
        for side_name, hx in (("l", -0.10), ("r", 0.10)):
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.22, 0.0), (0.14, 0.44, 0.15), pants_col)
            parts.append(RigPart(f"{side_name}_hip", "pelvis", (hx, -0.04, 0.0), mb.build_array()))

            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.20, 0.0), (0.12, 0.40, 0.13), (pants_col[0] * 0.9, pants_col[1] * 0.9, pants_col[2] * 0.9))
            mb.add_box((0.0, -0.41, -0.03), (0.12, 0.09, 0.20), boot_col)
            parts.append(RigPart(f"{side_name}_knee", f"{side_name}_hip", (0.0, -0.42, 0.0), mb.build_array()))

        tip = (0.0, -0.44, -0.02) if (is_protagonist and has_flashlight) else None
        return cls(
            char_type="protagonist" if is_protagonist else "human_npc",
            parts=parts,
            flashlight_local_tip=tip,
            has_backpack=bool(is_protagonist and has_backpack),
            has_flashlight=bool(is_protagonist and has_flashlight),
        )

    @classmethod
    def _build_skinwalker(cls, has_antlers: bool = True) -> "CharacterRig3D":
        skin_col = (0.28, 0.29, 0.27)  # pálido acinzentado cadavérico sem estourar na lanterna
        dark_col = (0.14, 0.15, 0.16)
        bone_col = (0.36, 0.34, 0.30)
        parts: list[RigPart] = []

        # Pelve alta (pernas longas ~1.18m)
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.0, 0.0), (0.32, 0.15, 0.20), dark_col)
        parts.append(RigPart("pelvis", None, (0.0, 1.18, 0.0), mb.build_array()))

        # Tronco esguio e alongado
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.34, 0.0), (0.44, 0.70, 0.22), skin_col)
        # Costelas/ombros ossudos
        mb.add_box((0.0, 0.62, 0.0), (0.54, 0.14, 0.24), dark_col)
        parts.append(RigPart("torso", "pelvis", (0.0, 0.08, 0.0), mb.build_array()))

        # Pescoço comprido e torto
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.11, -0.02), (0.10, 0.24, 0.11), skin_col, tilt_x=0.14)
        parts.append(RigPart("neck", "torso", (0.0, 0.68, 0.0), mb.build_array()))

        # Cabeça pálida alongada + galhadas opcionais
        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.15, -0.02), (0.21, 0.30, 0.24), (0.34, 0.35, 0.33))
        mb.add_box((0.0, 0.05, -0.06), (0.15, 0.12, 0.18), (0.26, 0.26, 0.25))  # mandíbula caída
        if has_antlers:
            for s in (-1.0, 1.0):
                mb.add_box((s * 0.14, 0.35, 0.01), (0.045, 0.28, 0.045), bone_col, tilt_z=-s * 0.42)
                mb.add_box((s * 0.21, 0.52, 0.01), (0.036, 0.26, 0.036), bone_col, tilt_z=-s * 0.12)
                mb.add_box((s * 0.17, 0.44, -0.05), (0.032, 0.18, 0.032), bone_col, tilt_x=0.45)
        parts.append(RigPart("head", "neck", (0.0, 0.22, -0.03), mb.build_array()))

        # Olhos emissivos presos à cabeça (giram junto com a cabeça!)
        mb = _RigMeshBuilder()
        mb.add_box((-0.058, 0.16, -0.145), (0.046, 0.036, 0.03), (1.0, 0.56, 0.16), emissive=1.0)
        mb.add_box((0.058, 0.16, -0.145), (0.046, 0.036, 0.03), (1.0, 0.56, 0.16), emissive=1.0)
        parts.append(RigPart("eyes", "head", (0.0, 0.0, 0.0), mb.build_array(), is_eye=True))

        # Braços desproporcionalmente longos (0.50m + 0.52m = 1.02m, chegam perto dos joelhos!)
        for side_name, sx in (("l", -0.30), ("r", 0.30)):
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.25, 0.0), (0.10, 0.50, 0.10), skin_col)
            parts.append(RigPart(f"{side_name}_shoulder", "torso", (sx, 0.63, 0.0), mb.build_array()))

            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.24, 0.0), (0.085, 0.48, 0.085), dark_col)
            mb.add_box((0.0, -0.51, -0.02), (0.09, 0.14, 0.08), (0.20, 0.20, 0.20))  # garras
            parts.append(RigPart(f"{side_name}_elbow", f"{side_name}_shoulder", (0.0, -0.50, 0.0), mb.build_array()))

        # Pernas longas e finas
        for side_name, hx in (("l", -0.11), ("r", 0.11)):
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.29, 0.0), (0.12, 0.58, 0.12), dark_col)
            parts.append(RigPart(f"{side_name}_hip", "pelvis", (hx, -0.04, 0.0), mb.build_array()))

            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.28, 0.0), (0.10, 0.56, 0.10), skin_col)
            mb.add_box((0.0, -0.56, -0.03), (0.11, 0.07, 0.18), (0.12, 0.12, 0.12))
            parts.append(RigPart(f"{side_name}_knee", f"{side_name}_hip", (0.0, -0.58, 0.0), mb.build_array()))

        return cls(char_type="skinwalker_creature", parts=parts)

    @classmethod
    def _build_ghost(cls) -> "CharacterRig3D":
        shroud_col = (0.16, 0.18, 0.22)
        pale_col = (0.58, 0.62, 0.66)
        parts: list[RigPart] = []

        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.0, 0.0), (0.34, 0.18, 0.22), shroud_col)
        parts.append(RigPart("pelvis", None, (0.0, 1.02, 0.0), mb.build_array()))

        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.30, 0.0), (0.42, 0.60, 0.24), shroud_col)
        # Manto esfarrapado pendendo da cintura
        mb.add_box((0.0, -0.18, 0.01), (0.40, 0.44, 0.25), (0.12, 0.14, 0.18))
        parts.append(RigPart("torso", "pelvis", (0.0, 0.08, 0.0), mb.build_array()))

        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.07, 0.0), (0.10, 0.14, 0.10), pale_col)
        parts.append(RigPart("neck", "torso", (0.0, 0.58, 0.0), mb.build_array()))

        mb = _RigMeshBuilder()
        mb.add_box((0.0, 0.14, 0.0), (0.22, 0.27, 0.23), pale_col)
        mb.add_box((0.0, 0.20, 0.06), (0.24, 0.22, 0.18), (0.07, 0.08, 0.10))  # cabelo escuro longo
        parts.append(RigPart("head", "neck", (0.0, 0.12, 0.0), mb.build_array()))

        mb = _RigMeshBuilder()
        mb.add_box((-0.055, 0.14, -0.12), (0.044, 0.036, 0.02), (0.86, 0.94, 1.0), emissive=1.0)
        mb.add_box((0.055, 0.14, -0.12), (0.044, 0.036, 0.02), (0.86, 0.94, 1.0), emissive=1.0)
        parts.append(RigPart("eyes", "head", (0.0, 0.0, 0.0), mb.build_array(), is_eye=True))

        for side_name, sx in (("l", -0.26), ("r", 0.26)):
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.19, 0.0), (0.11, 0.38, 0.11), shroud_col)
            parts.append(RigPart(f"{side_name}_shoulder", "torso", (sx, 0.54, 0.0), mb.build_array()))

            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.18, 0.0), (0.09, 0.36, 0.09), pale_col)
            parts.append(RigPart(f"{side_name}_elbow", f"{side_name}_shoulder", (0.0, -0.37, 0.0), mb.build_array()))

        for side_name, hx in (("l", -0.10), ("r", 0.10)):
            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.25, 0.0), (0.12, 0.50, 0.12), (0.10, 0.11, 0.14))
            parts.append(RigPart(f"{side_name}_hip", "pelvis", (hx, -0.05, 0.0), mb.build_array()))

            mb = _RigMeshBuilder()
            mb.add_box((0.0, -0.24, 0.0), (0.10, 0.48, 0.10), (0.08, 0.09, 0.11))
            parts.append(RigPart(f"{side_name}_knee", f"{side_name}_hip", (0.0, -0.48, 0.0), mb.build_array()))

        return cls(char_type="ghost_apparition", parts=parts)


# ==============================================================================
# CICLOS DE ANIMAÇÃO PROCEDURAL (AnimationState)
# ==============================================================================

def evaluate_animation_pose(
    char_type: str,
    anim: str,
    t: float,
    duration_sec: float,
    seed: int = 0,
    target_world_pos: np.ndarray | None = None,
    root_pos: np.ndarray | None = None,
    root_yaw: float = 0.0,
    light_flicker: float = 1.0,
    peek_side: float = -1.0,
    has_flashlight: bool = True,
) -> AnimationState:
    """Calcula rotações hierárquicas das juntas em função de `t`."""
    dur = max(0.5, duration_sec)
    prog = max(0.0, min(1.0, t / dur))
    ph = (seed % 97) * 0.13
    rots: dict[str, tuple[float, float, float]] = {}
    pelvis_off = (0.0, 0.0, 0.0)
    visible = True

    if char_type == "ghost_apparition":
        # Aparece e pisca de forma inquietante em sincronia com oscilações de luz
        flick_gate = math.sin(t * 11.0 + ph) * math.cos(t * 4.3)
        visible = (light_flicker < 0.76) or (flick_gate > -0.35)

    if anim in ("walk", "sneak"):
        is_sneak = anim == "sneak"
        freq = 4.6 if is_sneak else 6.2
        stride = 0.36 if is_sneak else 0.52
        s = math.sin(t * freq + ph)
        c = math.cos(t * freq + ph)
        bob = abs(s) * (0.025 if is_sneak else 0.045) - (0.14 if is_sneak else 0.0)
        pelvis_off = (0.0, bob, 0.0)

        rots["torso"] = (-0.22 if is_sneak else -0.08, s * 0.05, c * 0.02)
        rots["l_hip"] = (s * stride + (0.28 if is_sneak else 0.0), 0.0, 0.0)
        rots["r_hip"] = (-s * stride + (0.28 if is_sneak else 0.0), 0.0, 0.0)
        rots["l_knee"] = (-max(0.0, -s) * 0.65 - (0.35 if is_sneak else 0.08), 0.0, 0.0)
        rots["r_knee"] = (-max(0.0, s) * 0.65 - (0.35 if is_sneak else 0.08), 0.0, 0.0)

        rots["l_shoulder"] = (-s * stride * 0.72, 0.0, 0.06)
        rots["l_elbow"] = (0.28 + max(0.0, -s) * 0.25, 0.0, 0.0)

        if char_type == "protagonist" and has_flashlight:
            # Braço direito erguido segurando a lanterna para frente com varredura horizontal suave
            aim_yaw = math.sin(t * 1.15 + ph) * 0.26
            aim_pitch = 1.24 + math.sin(t * freq * 2.0) * 0.035 + math.cos(t * 1.1) * 0.04
            rots["r_shoulder"] = (aim_pitch, aim_yaw, -0.08)
            rots["r_elbow"] = (0.38 + math.sin(t * 2.3) * 0.03, 0.0, 0.0)
            rots["head"] = (0.02, math.sin(t * 1.1 + ph) * 0.16, 0.0)
        else:
            rots["r_shoulder"] = (s * stride * 0.72, 0.0, -0.06)
            rots["r_elbow"] = (0.28 + max(0.0, s) * 0.25, 0.0, 0.0)
            if char_type == "protagonist":
                rots["head"] = (0.02, math.sin(t * 1.1 + ph) * 0.18, 0.0)
            elif char_type == "skinwalker_creature":
                rots["torso"] = (-0.26, s * 0.08, 0.04)
                rots["neck"] = (0.18, 0.0, math.sin(t * 1.8) * 0.12)
                rots["head"] = (-0.10, math.sin(t * 1.2) * 0.14, 0.14)

    elif anim == "idle_nervous":
        breath = math.sin(t * 2.8 + ph)
        jitter = math.sin(t * 23.0) * 0.008
        pelvis_off = (0.0, breath * 0.012, 0.0)
        rots["torso"] = (-0.06 + breath * 0.025, jitter, 0.0)
        rots["neck"] = (0.05, math.sin(t * 1.35 + ph) * 0.22, 0.0)
        rots["head"] = (-0.04 + breath * 0.02, math.sin(t * 1.35 + ph) * 0.30, jitter * 1.5)
        rots["l_shoulder"] = (0.08, 0.0, 0.08)
        rots["l_elbow"] = (0.24, 0.0, 0.0)
        if char_type == "protagonist" and has_flashlight:
            rots["r_shoulder"] = (1.02 + breath * 0.03, math.sin(t * 1.35 + ph) * 0.38, -0.06)
            rots["r_elbow"] = (0.54, 0.0, 0.0)
        else:
            rots["r_shoulder"] = (0.08, 0.0, -0.08)
            rots["r_elbow"] = (0.24, 0.0, 0.0)

    elif anim == "turn_head_slow":
        # Corpo imóvel de costas enquanto apenas o pescoço e cabeça giram ~160 graus para o espectador
        u = _smoothstep(0.18, 0.86, prog)
        twitch = math.sin(t * 29.0) * 0.035 if 0.50 <= prog <= 0.72 else 0.0
        turn_total = u * 2.79 + twitch  # ~160 graus
        rots["torso"] = (-0.08, 0.0, 0.0)
        rots["neck"] = (0.06, turn_total * 0.45, 0.04 * u)
        rots["head"] = (-0.04, turn_total * 0.55, 0.12 * u)
        rots["l_shoulder"] = (0.05, 0.0, 0.06)
        rots["r_shoulder"] = (0.05, 0.0, -0.06)

    elif anim == "lurk_peek":
        # Corpo parcialmente oculto atrás de árvore/batente inclinando cabeça e ombro para FORA (Rz < 0 inclina +X; Rz > 0 inclina -X)
        peek_u = _smoothstep(0.08, 0.46, prog)
        lean_z = -peek_side * (0.16 + 0.30 * peek_u)
        head_turn = 0.0
        if target_world_pos is not None and root_pos is not None:
            to_t = target_world_pos - root_pos
            desired_world_yaw = math.atan2(-float(to_t[0]), -float(to_t[2]))
            diff = (desired_world_yaw - root_yaw + math.pi) % (2.0 * math.pi) - math.pi
            avert = -peek_side * 0.72
            track_u = _smoothstep(0.28, 0.65, prog)
            head_turn = avert * (1.0 - track_u) + max(-1.6, min(1.6, diff)) * track_u
        else:
            head_turn = -peek_side * 0.65 * _smoothstep(0.28, 0.68, prog)

        pelvis_off = (peek_side * (0.12 + 0.20 * peek_u), -0.10, 0.0)
        rots["torso"] = (-0.12, -peek_side * 0.12 * peek_u, lean_z)
        rots["neck"] = (0.08, head_turn * 0.45, lean_z * 0.35)
        rots["head"] = (-0.04, head_turn * 0.55, lean_z * 0.35 + math.sin(t * 2.2) * 0.04)
        rots["l_shoulder"] = (0.28, 0.0, 0.12)
        rots["r_shoulder"] = (0.28, 0.0, -0.12)
        rots["l_elbow"] = (0.35, 0.0, 0.0)
        rots["r_elbow"] = (0.35, 0.0, 0.0)
        rots["l_hip"] = (0.16, 0.0, 0.0)
        rots["r_hip"] = (0.16, 0.0, 0.0)
        rots["l_knee"] = (-0.28, 0.0, 0.0)
        rots["r_knee"] = (-0.28, 0.0, 0.0)

    elif anim == "stalk_crawl":
        # Postura quadrúpede / crawler rastejando rápido com cabeça erguida olhando à frente
        s = math.sin(t * 11.5 + ph)
        pelvis_off = (0.0, -0.56 + abs(s) * 0.05, 0.0)
        rots["torso"] = (-1.32, s * 0.12, 0.0)  # inclinado para frente (-Z) quase horizontal
        rots["neck"] = (0.72, 0.0, 0.0)
        rots["head"] = (0.55, math.sin(t * 3.1) * 0.10, math.sin(t * 7.0) * 0.08)
        rots["l_shoulder"] = (1.42 + s * 0.48, 0.0, 0.18)
        rots["r_shoulder"] = (1.42 - s * 0.48, 0.0, -0.18)
        rots["l_elbow"] = (-0.18 + max(0.0, s) * 0.25, 0.0, 0.0)
        rots["r_elbow"] = (-0.18 + max(0.0, -s) * 0.25, 0.0, 0.0)
        rots["l_hip"] = (1.15 - s * 0.52, 0.0, 0.10)
        rots["r_hip"] = (1.15 + s * 0.52, 0.0, -0.10)
        rots["l_knee"] = (-1.35 + s * 0.35, 0.0, 0.0)
        rots["r_knee"] = (-1.35 - s * 0.35, 0.0, 0.0)

    elif anim == "sprint_charge":
        # Corrida agressiva de ataque / fuga
        s = math.sin(t * 14.0 + ph)
        c = math.cos(t * 14.0 + ph)
        pelvis_off = (0.0, abs(s) * 0.08 - 0.06, 0.0)
        rots["torso"] = (-0.34, s * 0.12, c * 0.05)
        rots["l_hip"] = (s * 0.85, 0.0, 0.0)
        rots["r_hip"] = (-s * 0.85, 0.0, 0.0)
        rots["l_knee"] = (-max(0.0, -s) * 1.05 - 0.15, 0.0, 0.0)
        rots["r_knee"] = (-max(0.0, s) * 1.05 - 0.15, 0.0, 0.0)
        if char_type == "protagonist" and has_flashlight:
            rots["l_shoulder"] = (-s * 0.90, 0.0, 0.12)
            rots["l_elbow"] = (0.85, 0.0, 0.0)
            rots["r_shoulder"] = (0.95 + s * 0.25, math.sin(t * 9.0) * 0.18, -0.10)
            rots["r_elbow"] = (0.62, 0.0, 0.0)
        elif char_type == "protagonist":
            rots["l_shoulder"] = (-s * 0.90, 0.0, 0.12)
            rots["l_elbow"] = (0.85, 0.0, 0.0)
            rots["r_shoulder"] = (s * 0.90, 0.0, -0.12)
            rots["r_elbow"] = (0.85, 0.0, 0.0)
        else:
            # Criatura com braços abertos e garras erguidas atacando!
            rots["l_shoulder"] = (1.15 - s * 0.35, 0.0, 0.24)
            rots["r_shoulder"] = (1.15 + s * 0.35, 0.0, -0.24)
            rots["l_elbow"] = (0.38, 0.0, 0.0)
            rots["r_elbow"] = (0.38, 0.0, 0.0)
            rots["neck"] = (0.24, 0.0, 0.0)
            rots["head"] = (0.08, math.sin(t * 9.0) * 0.10, math.sin(t * 13.0) * 0.10)

    elif anim == "sitting_stare":
        # Sentado rígido no sofá encarando o espectador
        breath = math.sin(t * 1.9 + ph)
        pelvis_off = (0.0, -0.38, 0.04)
        rots["torso"] = (-0.05 + breath * 0.015, 0.0, 0.0)
        rots["neck"] = (0.06, math.sin(t * 0.9) * 0.08, 0.08)
        rots["head"] = (-0.04, math.sin(t * 0.9) * 0.10, 0.14 + math.sin(t * 2.1) * 0.03)
        rots["l_hip"] = (1.45, 0.0, 0.06)
        rots["r_hip"] = (1.45, 0.0, -0.06)
        rots["l_knee"] = (-1.45, 0.0, 0.0)
        rots["r_knee"] = (-1.45, 0.0, 0.0)
        rots["l_shoulder"] = (0.48, 0.0, 0.08)
        rots["r_shoulder"] = (0.48, 0.0, -0.08)
        rots["l_elbow"] = (0.62, 0.0, 0.0)
        rots["r_elbow"] = (0.62, 0.0, 0.0)

    elif anim == "lying_sofa":
        # Figura/mímico esticado sobre o sofá virando a cabeça para encarar a câmera
        breath = math.sin(t * 2.2 + ph)
        u_head = _smoothstep(0.15, 0.72, prog)
        pelvis_off = (0.18, -0.44, 0.02)
        rots["pelvis"] = (0.0, 0.0, -1.48)
        rots["torso"] = (-0.08, 0.0, breath * 0.02)
        rots["neck"] = (0.28 * u_head, 0.0, 0.45 * u_head)
        rots["head"] = (0.48 * u_head, -0.25 * u_head, 0.85 * u_head)
        rots["l_hip"] = (0.12, 0.0, 0.08)
        rots["r_hip"] = (0.22, 0.0, -0.04)
        rots["l_knee"] = (-0.24, 0.0, 0.0)
        rots["r_knee"] = (-0.42, 0.0, 0.0)
        rots["l_shoulder"] = (0.22, 0.0, 0.14)
        rots["r_shoulder"] = (0.35, 0.0, -0.10)
        rots["l_elbow"] = (0.30, 0.0, 0.0)
        rots["r_elbow"] = (0.45, 0.0, 0.0)

    elif anim == "react_door":
        # Personagem tenso diante da porta, leve recuo ao ouvir maçaneta/batida
        recoil = _smoothstep(0.20, 0.55, prog)
        tremor = math.sin(t * 24.0) * 0.010
        pelvis_off = (0.0, -0.02 * recoil, 0.14 * recoil)
        rots["torso"] = (0.08 * recoil, tremor, 0.0)
        rots["neck"] = (0.04, math.sin(t * 1.4) * 0.08, 0.0)
        rots["head"] = (-0.05, math.sin(t * 1.4) * 0.10, tremor * 2.0)
        rots["l_shoulder"] = (0.35 * recoil + 0.12, 0.0, 0.12)
        rots["l_elbow"] = (0.65 * recoil + 0.25, 0.0, 0.0)
        rots["r_shoulder"] = (0.45 * recoil + 0.18, 0.0, -0.10)
        rots["r_elbow"] = (0.72 * recoil + 0.25, 0.0, 0.0)

    elif anim == "look_back":
        # Personagem olhando ansiosamente por cima do ombro no corredor/casa
        u = _smoothstep(0.15, 0.70, prog)
        breath = math.sin(t * 2.6 + ph)
        pelvis_off = (0.0, breath * 0.01, 0.0)
        rots["torso"] = (-0.05, 0.34 * u, 0.0)
        rots["neck"] = (0.04, 0.55 * u, 0.0)
        rots["head"] = (-0.03, 0.75 * u + math.sin(t * 1.6) * 0.06, 0.06 * u)
        rots["l_shoulder"] = (0.10, 0.0, 0.08)
        rots["r_shoulder"] = (0.14, 0.0, -0.08)
        rots["l_elbow"] = (0.28, 0.0, 0.0)
        rots["r_elbow"] = (0.28, 0.0, 0.0)

    return AnimationState(pelvis_offset=pelvis_off, joint_rotations=rots, visible=visible)
