"""Motor 3D Procedural Low-Poly / Estilo Terror PS1 em 100% Python (ModernGL + NumPy + Pillow -> FFmpeg).

Inspirado em Fears to Fathom e Chilla's Art:
- Framebuffer interno retrô (640x360 para 16:9 e 360x640 para 9:16) com upscale NEAREST.
- Vertex snapping clássico de PS1 + dithering ordenado Bayer 4x4 + quantização 5-bit.
- Neblina exponencial densa (#07090d) + luz ambiente mínima (0.12) + lanterna POV com atraso orgânico.
- Fábrica procedural `SceneBuilder3D` com 5 ambientes:
  `forest_night`, `empty_road`, `dark_corridor`, `stairwell`, `abandoned_house`.
- Movimentação POV determinística por `t`: `walk_forward`, `look_around`, `creep_zoom`, `panic_run`.
- Entidades na neblina: `none`, `glowing_eyes`, `tall_silhouette`, `both`.
"""

from __future__ import annotations

import hashlib
import math
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import moderngl
import numpy as np
from PIL import Image

from src.config import (
    LONG_CROSSFADE_SEC,
    LONG_VIDEO_FPS,
    LONG_VIDEO_HEIGHT,
    LONG_VIDEO_WIDTH,
    VIDEO_FPS,
    VIDEO_HEIGHT,
    VIDEO_WIDTH,
)
from src.asset_registry import AssetRegistry
from src.entity_factory_3d import EntityFactory3D, evaluate_entity_pose
from src.lowpoly3d_rigs import AnimationState, CharacterRig3D, evaluate_animation_pose
from src.project_manifest import FOREST_OUTDOOR_CONTEXTS, LongSceneSpec, ProjectManifest
from src.prop_factory_3d import (
    ProceduralProp3D,
    PropFactory3D,
    evaluate_prop_transform,
    normalize_prop_action,
)
from src.story_adapter import AdaptedScript
from src.story_director import plan_3d_directives_for_script

FOG_COLOR = (7.0 / 255.0, 9.0 / 255.0, 13.0 / 255.0)

VERTEX_SHADER = """
#version 330 core

in vec3 in_pos;
in vec3 in_normal;
in vec3 in_color;
in float in_emissive;

uniform mat4 u_model;
uniform mat4 u_view;
uniform mat4 u_proj;
uniform vec2 u_snap_res;

out vec3 v_world_pos;
out vec3 v_world_normal;
out vec3 v_color;
out float v_emissive;
out float v_view_dist;

void main() {
    vec4 world_pos = u_model * vec4(in_pos, 1.0);
    vec4 view_pos = u_view * world_pos;
    vec4 clip_pos = u_proj * view_pos;

    // PS1 vertex snapping em coordenadas NDC
    if (abs(clip_pos.w) > 0.0001) {
        vec2 ndc = clip_pos.xy / clip_pos.w;
        ndc = floor(ndc * u_snap_res + 0.5) / u_snap_res;
        clip_pos.xy = ndc * clip_pos.w;
    }

    gl_Position = clip_pos;
    v_world_pos = world_pos.xyz;
    v_world_normal = normalize(mat3(u_model) * in_normal);
    v_color = in_color;
    v_emissive = in_emissive;
    v_view_dist = length(view_pos.xyz);
}
"""

FRAGMENT_SHADER = """
#version 330 core

in vec3 v_world_pos;
in vec3 v_world_normal;
in vec3 v_color;
in float v_emissive;
in float v_view_dist;

uniform vec3 u_fog_color;
uniform float u_fog_density;
uniform float u_ambient;
uniform vec3 u_ambient_tint;
uniform vec3 u_moon_tint;
uniform float u_emissive_mult;

uniform vec3 u_flash_pos;
uniform vec3 u_flash_dir;
uniform float u_flash_intensity;

uniform vec3 u_point0_pos;
uniform vec3 u_point0_color;
uniform float u_point0_intensity;

uniform vec3 u_point1_pos;
uniform vec3 u_point1_color;
uniform float u_point1_intensity;

uniform vec2 u_resolution;

out vec4 frag_color;

float bayer4x4(vec2 pos) {
    int x = int(mod(pos.x, 4.0));
    int y = int(mod(pos.y, 4.0));
    int idx = x + y * 4;
    float m[16] = float[16](
         0.0,  8.0,  2.0, 10.0,
        12.0,  4.0, 14.0,  6.0,
         3.0, 11.0,  1.0,  9.0,
        15.0,  7.0, 13.0,  5.0
    );
    return (m[idx] + 0.5) / 16.0 - 0.5;
}

vec3 eval_point_light(vec3 N, vec3 pos, vec3 l_pos, vec3 l_col, float l_int) {
    if (l_int <= 0.001) {
        return vec3(0.0);
    }
    vec3 to_l = l_pos - pos;
    float d = length(to_l);
    vec3 L = to_l / max(d, 0.0001);
    float atten = 1.0 / (1.0 + 0.14 * d + 0.042 * d * d);
    float diff = max(dot(N, L), 0.14);
    return l_col * (2.55 * l_int) * diff * atten;
}

void main() {
    vec3 N = normalize(v_world_normal);
    vec3 color_lit;

    if (v_emissive > 0.5) {
        color_lit = v_color * u_emissive_mult;
        float fog_em = exp(-v_view_dist * u_fog_density * 0.42);
        color_lit = mix(u_fog_color, color_lit, clamp(fog_em, 0.0, 1.0));
    } else {
        vec3 ambient = v_color * u_ambient * u_ambient_tint;
        vec3 moon_dir = normalize(vec3(0.25, 0.92, 0.30));
        float moon_diff = max(dot(N, moon_dir), 0.0);
        vec3 moonlight = v_color * moon_diff * u_moon_tint;

        // Lanterna em primeira pessoa (SpotLight halógena)
        vec3 to_frag = v_world_pos - u_flash_pos;
        float f_dist = length(to_frag);
        vec3 L_flash = -to_frag / max(f_dist, 0.0001);
        float cos_theta = dot(normalize(to_frag), normalize(u_flash_dir));

        float inner_cos = cos(radians(15.0));
        float outer_cos = cos(radians(30.0));
        float spill_cos = cos(radians(44.0));
        float core_cone = smoothstep(outer_cos, inner_cos, cos_theta);
        float spill_cone = smoothstep(spill_cos, outer_cos, cos_theta) * 0.26;
        float spot_cone = clamp(core_cone + spill_cone, 0.0, 1.0);

        float flash_atten = 1.0 / (1.0 + 0.022 * f_dist + 0.0045 * f_dist * f_dist);
        float flash_diff = max(dot(N, L_flash), 0.22);
        vec3 flash_col = vec3(1.0, 0.94, 0.82) * (4.8 * u_flash_intensity);
        vec3 flashlight = v_color * flash_col * flash_diff * spot_cone * flash_atten;

        vec3 pt0 = v_color * eval_point_light(N, v_world_pos, u_point0_pos, u_point0_color, u_point0_intensity);
        vec3 pt1 = v_color * eval_point_light(N, v_world_pos, u_point1_pos, u_point1_color, u_point1_intensity);

        color_lit = ambient + moonlight + flashlight + pt0 + pt1;

        // Neblina exponencial densa (#07090d)
        float fog_factor = exp(-v_view_dist * u_fog_density);
        color_lit = mix(u_fog_color, color_lit, clamp(fog_factor, 0.0, 1.0));
    }

    // Vinheta sutil
    vec2 uv = gl_FragCoord.xy / u_resolution;
    vec2 centered = uv - 0.5;
    float vig = 1.0 - dot(centered, centered) * 0.68;
    color_lit *= clamp(vig, 0.36, 1.0);

    // Dithering ordenado Bayer 4x4 + quantização PS1 5-bit (32 níveis/canal)
    color_lit = clamp(color_lit, 0.0, 1.0);
    float dither = bayer4x4(gl_FragCoord.xy) / 31.0;
    color_lit = floor(clamp(color_lit + dither, 0.0, 1.0) * 31.0 + 0.5) / 31.0;

    frag_color = vec4(color_lit, 1.0);
}
"""


def _seed_from_text(key: str) -> int:
    return int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:12], 16)


def _normalize(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-8 else v


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    u = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return u * u * (3.0 - 2.0 * u)


def _perspective(fov_deg: float, aspect: float, near: float, far: float) -> np.ndarray:
    f = 1.0 / math.tan(math.radians(fov_deg) * 0.5)
    m = np.zeros((4, 4), dtype=np.float32)
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = (2.0 * far * near) / (near - far)
    m[3, 2] = -1.0
    return m


def _look_at(eye: np.ndarray, target: np.ndarray, up: np.ndarray) -> np.ndarray:
    f = _normalize(target - eye)
    s = _normalize(np.cross(f, up))
    u = np.cross(s, f)
    m = np.eye(4, dtype=np.float32)
    m[0, :3] = s
    m[1, :3] = u
    m[2, :3] = -f
    m[0, 3] = -float(np.dot(s, eye))
    m[1, 3] = -float(np.dot(u, eye))
    m[2, 3] = float(np.dot(f, eye))
    return m


class MeshBuilder:
    """Construtor de malhas flat-shaded low-poly (pos, normal, color, emissive)."""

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
        cap_bottom: bool = False,
        cap_top: bool = True,
        emissive: float = 0.0,
    ) -> None:
        bx, by, bz = base_center
        tx, ty, tz = bx + lean_x, by + height, bz + lean_z
        mid = np.array([(bx + tx) * 0.5, (by + ty) * 0.5, (bz + tz) * 0.5], dtype=np.float32)

        for i in range(sides):
            a0 = (2.0 * math.pi * i) / sides
            a1 = (2.0 * math.pi * (i + 1)) / sides
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)

            b0 = np.array([bx + r_bottom * c0, by, bz + r_bottom * s0], dtype=np.float32)
            b1 = np.array([bx + r_bottom * c1, by, bz + r_bottom * s1], dtype=np.float32)

            if r_top <= 0.005:
                apex = np.array([tx, ty, tz], dtype=np.float32)
                tri_c = (b0 + b1 + apex) / 3.0
                self.add_triangle(b0, apex, b1, color, emissive=emissive, outward_hint=tri_c - mid)
            else:
                t0 = np.array([tx + r_top * c0, ty, tz + r_top * s0], dtype=np.float32)
                t1 = np.array([tx + r_top * c1, ty, tz + r_top * s1], dtype=np.float32)
                q_c = (b0 + b1 + t1 + t0) * 0.25
                self.add_quad(b0, t0, t1, b1, color, emissive=emissive, outward_hint=q_c - mid)

            if cap_bottom:
                bc = np.array([bx, by, bz], dtype=np.float32)
                self.add_triangle(bc, b1, b0, color, emissive=emissive, outward_hint=np.array([0.0, -1.0, 0.0], dtype=np.float32))
            if cap_top and r_top > 0.005:
                tc = np.array([tx, ty, tz], dtype=np.float32)
                t0 = np.array([tx + r_top * c0, ty, tz + r_top * s0], dtype=np.float32)
                t1 = np.array([tx + r_top * c1, ty, tz + r_top * s1], dtype=np.float32)
                self.add_triangle(tc, t0, t1, color, emissive=emissive, outward_hint=np.array([0.0, 1.0, 0.0], dtype=np.float32))

    def build_array(self) -> np.ndarray:
        if not self._verts:
            return np.zeros((0, 10), dtype=np.float32)
        return np.array(self._verts, dtype=np.float32)


@dataclass
class PointLightAnchor:
    pos: np.ndarray
    color: tuple[float, float, float]
    phase: float
    flicker_mode: str  # "sodium", "fluorescent", "emergency", "dim_bulb"


@dataclass
class AnimatedProp3D:
    name: str
    verts: np.ndarray
    pivot: np.ndarray
    supported_actions: tuple[str, ...]
    slide_axis: tuple[float, float, float] = (1.0, 0.0, 0.0)
    is_emissive: bool = False
    base_emissive: float = 0.0
    hinge_angle_deg: float = 38.0


@dataclass
class BuiltScene3D:
    environment_type: str
    static_verts: np.ndarray
    lamp_verts: np.ndarray
    eyes_verts: np.ndarray
    light_anchors: list[PointLightAnchor]
    path_fn: Callable[[float], tuple[float, float]]
    z_start: float
    z_min_bound: float
    entity_target: np.ndarray
    has_entity: bool
    default_fog_density: float
    corridor_half_width: float = 12.0
    prop_anchors: dict[str, np.ndarray] = field(default_factory=dict)
    handle_verts: np.ndarray = field(default_factory=lambda: np.zeros((0, 10), dtype=np.float32))
    handle_pivot: np.ndarray | None = None
    animated_props: list[AnimatedProp3D] = field(default_factory=list)
    scene_props: list[ProceduralProp3D] = field(default_factory=list)
    is_residential: bool = False
    scene_seed: int = 1998


# ==============================================================================
# FÁBRICA DE AMBIENTES 3D PROCEDURAIS (SceneBuilder3D)
# ==============================================================================

def _add_pine_tree(mb: MeshBuilder, x: float, y: float, z: float, scale: float, rng: np.random.Generator) -> None:
    lean_x = float(rng.uniform(-0.14, 0.14))
    lean_z = float(rng.uniform(-0.14, 0.14))
    trunk_h = 2.6 * scale
    bark_col = (
        float(0.16 + rng.uniform(-0.02, 0.02)),
        float(0.11 + rng.uniform(-0.01, 0.01)),
        float(0.08 + rng.uniform(-0.01, 0.01)),
    )
    mb.add_cone_frustum(
        base_center=(x, y - 0.15, z),
        r_bottom=0.22 * scale,
        r_top=0.12 * scale,
        height=trunk_h,
        sides=5,
        color=bark_col,
        lean_x=lean_x * 0.5,
        lean_z=lean_z * 0.5,
        cap_top=False,
    )
    tiers = [
        (0.45, 1.55, 2.35, (0.11, 0.21, 0.14)),
        (0.68, 1.25, 2.10, (0.12, 0.24, 0.16)),
        (0.88, 0.92, 1.85, (0.14, 0.26, 0.18)),
    ]
    for h_frac, rad, tier_h, base_c in tiers:
        ty = y + trunk_h * h_frac
        jitter = float(rng.uniform(-0.015, 0.015))
        col = (base_c[0] + jitter, base_c[1] + jitter, base_c[2] + jitter)
        mb.add_cone_frustum(
            base_center=(x + lean_x * h_frac * 0.5, ty, z + lean_z * h_frac * 0.5),
            r_bottom=rad * scale,
            r_top=0.0,
            height=tier_h * scale,
            sides=6,
            color=col,
            lean_x=lean_x * 0.35,
            lean_z=lean_z * 0.35,
            cap_bottom=True,
        )


def _instantiate_entity(
    static_mb: MeshBuilder,
    eyes_mb: MeshBuilder,
    entity_mode: str,
    x: float,
    y: float,
    z: float,
    look_from_x: float,
    look_from_z: float,
    eye_color: tuple[float, float, float] = (1.0, 0.56, 0.16),
) -> np.ndarray:
    """Instancia `tall_silhouette`, `glowing_eyes` ou `both` retornando o alvo 3D dos olhos."""
    yaw = math.atan2(look_from_x - x, look_from_z - z)
    fwd_x, fwd_z = math.sin(yaw), math.cos(yaw)
    right_x, right_z = math.cos(yaw), -math.sin(yaw)

    if entity_mode in ("tall_silhouette", "both"):
        col = (0.09, 0.10, 0.12)
        static_mb.add_box((x - 0.15, y + 0.62, z), (0.14, 1.24, 0.16), col, yaw=yaw)
        static_mb.add_box((x + 0.15, y + 0.62, z), (0.14, 1.24, 0.16), col, yaw=yaw)
        static_mb.add_box((x, y + 1.62, z), (0.52, 0.86, 0.24), col, yaw=yaw, tilt_x=0.05)
        static_mb.add_box((x - 0.36, y + 1.42, z + 0.03), (0.12, 1.06, 0.13), col, yaw=yaw, tilt_x=0.08)
        static_mb.add_box((x + 0.36, y + 1.42, z + 0.03), (0.12, 1.06, 0.13), col, yaw=yaw, tilt_x=-0.04)
        static_mb.add_box((x, y + 2.13, z), (0.13, 0.18, 0.13), col, yaw=yaw)
        static_mb.add_box((x, y + 2.34, z), (0.25, 0.32, 0.27), col, yaw=yaw, tilt_x=0.06)

    eye_h = 2.36 if entity_mode in ("tall_silhouette", "both") else 1.52
    eye_center = np.array([x + fwd_x * 0.165, y + eye_h, z + fwd_z * 0.165], dtype=np.float32)

    if entity_mode in ("glowing_eyes", "both"):
        for side in (-0.072, 0.072):
            ex = float(eye_center[0] + right_x * side)
            ey = float(eye_center[1])
            ez = float(eye_center[2] + right_z * side)
            eyes_mb.add_box((ex, ey, ez), (0.055, 0.042, 0.05), eye_color, yaw=yaw, emissive=1.0)

    return eye_center


def _compute_camera_end_z(camera_action: str, duration_sec: float, z_start: float, z_min_bound: float) -> float:
    speed_map = {
        "walk_forward": 1.85,
        "look_around": 0.55,
        "creep_zoom": 0.85,
        "panic_run": 3.40,
    }
    spd = speed_map.get(camera_action, 1.85)
    return max(z_min_bound + 10.0, z_start - spd * duration_sec)


class SceneBuilder3D:
    """Fábrica procedural de cenários 3D low-poly PS1."""

    @staticmethod
    def build(
        environment_type: str,
        entity: str = "none",
        lighting_mood: str = "cold_moonlight",
        camera_action: str = "walk_forward",
        duration_sec: float = 10.0,
        seed: int = 1998,
        characters: list[dict] | None = None,
        location_context: str = "",
        required_props: list[str] | None = None,
        prop_action: str = "",
    ) -> BuiltScene3D:
        has_threat_rig = any(
            (c.get("role") != "protagonist" and c.get("type") not in ("protagonist", "female_casual", "male_casual", "explorer_hiker", "ranger_guard"))
            for c in (characters or [])
            if isinstance(c, dict) and c.get("type")
        )
        eff_entity = "none" if has_threat_rig else entity
        ctx_key = location_context or environment_type
        req_props = list(required_props or [])
        req_prop_set = set(req_props)
        norm_act = normalize_prop_action(prop_action)
        allow_exit_sign = ctx_key in ("commercial_hallway", "night_shift_facility")

        if ctx_key in ("home_hallway", "residential_house"):
            built_scene = SceneBuilder3D._build_home_hallway(eff_entity, lighting_mood, camera_action, duration_sec, seed)
        elif ctx_key in ("living_room", "living_room_cozy"):
            built_scene = SceneBuilder3D._build_living_room(eff_entity, lighting_mood, camera_action, duration_sec, seed)
        elif ctx_key in ("kitchen", "kitchen_dining"):
            built_scene = SceneBuilder3D._build_kitchen(eff_entity, lighting_mood, camera_action, duration_sec, seed, prop_action=prop_action)
        elif ctx_key == "attic_or_storage":
            built_scene = SceneBuilder3D._build_attic_or_storage(eff_entity, lighting_mood, camera_action, duration_sec, seed, prop_action=norm_act)
        elif ctx_key == "backyard_firepit":
            built_scene = SceneBuilder3D._build_backyard_firepit(eff_entity, lighting_mood, camera_action, duration_sec, seed, prop_action=norm_act)
        elif ctx_key == "bedroom_door":
            built_scene = SceneBuilder3D._build_bedroom_door(eff_entity, lighting_mood, camera_action, duration_sec, seed, prop_action=prop_action)
        elif ctx_key in ("bedroom", "bedroom_night"):
            built_scene = SceneBuilder3D._build_bedroom(eff_entity, lighting_mood, camera_action, duration_sec, seed, prop_action=prop_action)
        elif ctx_key in ("bathroom", "bathroom_mirror"):
            built_scene = SceneBuilder3D._build_bathroom(eff_entity, lighting_mood, camera_action, duration_sec, seed)
        elif ctx_key in ("porch_night", "front_porch_night"):
            built_scene = SceneBuilder3D._build_porch_night(eff_entity, lighting_mood, camera_action, duration_sec, seed)
        elif ctx_key in ("campsite_night", "campsite_forest"):
            built_scene = SceneBuilder3D._build_campsite_night(eff_entity, lighting_mood, camera_action, duration_sec, seed, prop_action=prop_action)
        elif ctx_key == "underground_garage":
            built_scene = SceneBuilder3D._build_underground_garage(eff_entity, lighting_mood, camera_action, duration_sec, seed, prop_action=prop_action, allow_exit_sign=allow_exit_sign)
        elif ctx_key in ("security_room", "night_shift_facility"):
            if "car" in req_prop_set or "headlights" in req_prop_set:
                built_scene = SceneBuilder3D._build_underground_garage(eff_entity, lighting_mood, camera_action, duration_sec, seed, prop_action=prop_action, allow_exit_sign=allow_exit_sign)
            else:
                built_scene = SceneBuilder3D._build_security_room(eff_entity, lighting_mood, camera_action, duration_sec, seed, prop_action=prop_action, allow_exit_sign=allow_exit_sign)
        elif ctx_key in ("empty_road", "empty_highway"):
            has_road_car = ("car" in req_prop_set) or ("headlights" in req_prop_set) or (norm_act == "power_on_flicker")
            built_scene = SceneBuilder3D._build_empty_road(eff_entity, lighting_mood, camera_action, duration_sec, seed, has_car=has_road_car)
        elif ctx_key in ("commercial_hallway", "dark_corridor"):
            built_scene = SceneBuilder3D._build_dark_corridor(eff_entity, lighting_mood, camera_action, duration_sec, seed, allow_exit_sign=allow_exit_sign)
        elif ctx_key == "stairwell":
            built_scene = SceneBuilder3D._build_stairwell(eff_entity, lighting_mood, camera_action, duration_sec, seed)
        elif ctx_key == "abandoned_house":
            built_scene = SceneBuilder3D._build_abandoned_house(eff_entity, lighting_mood, camera_action, duration_sec, seed)
        else:
            built_scene = SceneBuilder3D._build_forest_night(
                eff_entity,
                lighting_mood,
                camera_action,
                duration_sec,
                seed,
                characters=characters,
                has_car=("car" in req_prop_set or "headlights" in req_prop_set),
            )

        # Injeta props sintetizados dinamicamente via AssetRegistry respeitando isolamento de bioma
        if req_props:
            reg = AssetRegistry()
            is_forest = ctx_key in FOREST_OUTDOOR_CONTEXTS or built_scene.environment_type in FOREST_OUTDOOR_CONTEXTS
            is_road = ctx_key in ("empty_road", "empty_highway") or built_scene.environment_type in ("empty_road", "empty_highway")
            end_z = _compute_camera_end_z(camera_action, duration_sec, built_scene.z_start, built_scene.z_min_bound)
            existing_types = {sp.prop_type for sp in built_scene.scene_props}
            dyn_idx = 0
            for pid in req_props:
                if pid == "street_lamp" and (is_forest or not is_road):
                    continue
                if pid == "flashlight_beam" and built_scene.is_residential:
                    continue
                if pid in existing_types:
                    continue
                if reg.resolve_source(pid) == "generated_prop":
                    z_anchor = max(
                        built_scene.z_min_bound + 1.4,
                        min(-3.8, end_z - 2.4 - dyn_idx * 1.4),
                    )
                    px_tr, py_tr = built_scene.path_fn(z_anchor)
                    x_off = 0.72 if dyn_idx % 2 == 0 else -0.72
                    if built_scene.corridor_half_width > 4.0:
                        x_off *= 1.4
                    x_anchor = _clamp_x_corridor(px_tr + x_off, built_scene.corridor_half_width, margin=0.55)
                    sp = reg.create_prop(
                        pid,
                        pivot=(x_anchor, py_tr, z_anchor),
                        yaw=0.18 if x_off < 0 else -0.18,
                        scale=1.0,
                        action=norm_act or "idle_subtle",
                        seed=seed + dyn_idx * 17,
                    )
                    built_scene.scene_props.append(sp)
                    built_scene.prop_anchors[pid] = np.array([x_anchor, py_tr + 0.90, z_anchor], dtype=np.float32)
                    dyn_idx += 1

        built_scene.scene_seed = int(seed)
        return built_scene

    @staticmethod
    def _build_forest_night(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
        characters: list[dict] | None = None,
        has_car: bool = False,
    ) -> BuiltScene3D:
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()

        trail_phase = float(rng.uniform(0.0, math.tau))
        trail_amp = float(rng.uniform(0.95, 1.85))
        trail_freq = float(rng.uniform(0.075, 0.11))

        def trail_x(z: float) -> float:
            return trail_amp * math.sin(z * trail_freq + trail_phase)

        def height_at(x: float, z: float) -> float:
            tx = trail_x(z)
            dist_t = abs(x - tx)
            hills = (
                0.58 * math.sin(x * 0.17 + z * 0.11)
                + 0.34 * math.cos(x * 0.33 - z * 0.23)
                + 0.16 * math.sin(x * 0.71 + z * 0.59)
            )
            bank = max(0.0, min(1.0, (dist_t - 1.7) / 4.2))
            rut = -0.14 * math.exp(-((dist_t / 1.45) ** 2))
            return 0.0045 * (-z) + rut + bank * (0.45 + 0.75 * hills)

        def path_fn(z: float) -> tuple[float, float]:
            px = trail_x(z)
            return px, height_at(px, z)

        z_start, z_min_bound = 3.0, -76.0
        end_z = _compute_camera_end_z(camera_action, duration_sec, z_start, z_min_bound)
        ent_z = max(z_min_bound + 4.0, end_z - 8.5)
        ent_x = trail_x(ent_z) + (1.30 if (seed % 2 == 0) else -1.30)
        ent_y = height_at(ent_x, ent_z)

        xs = np.linspace(-34.0, 34.0, 46)
        zs = np.linspace(z_min_bound, 14.0, 58)
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)

        grid = np.zeros((len(zs), len(xs), 3), dtype=np.float32)
        for iz, zv in enumerate(zs):
            for ix, xv in enumerate(xs):
                grid[iz, ix] = [xv, height_at(float(xv), float(zv)), zv]

        for iz in range(len(zs) - 1):
            for ix in range(len(xs) - 1):
                p00, p10 = grid[iz, ix], grid[iz, ix + 1]
                p01, p11 = grid[iz + 1, ix], grid[iz + 1, ix + 1]
                cx = float((p00[0] + p10[0] + p01[0] + p11[0]) * 0.25)
                cz = float((p00[2] + p10[2] + p01[2] + p11[2]) * 0.25)
                shade = float(rng.uniform(-0.012, 0.012))
                if abs(cx - trail_x(cz)) < 1.85:
                    col = (0.22 + shade, 0.17 + shade, 0.13 + shade)
                else:
                    col = (0.11 + shade, 0.16 + shade, 0.10 + shade)
                static_mb.add_triangle(p00, p01, p11, col, outward_hint=up_hint)
                static_mb.add_triangle(p00, p11, p10, col, outward_hint=up_hint)

        # Frente 3: PROIBIDO instanciar postes de luz urbana (`street_lamp`) em floresta/trilha!
        anchors: list[PointLightAnchor] = []

        # Pinheiros low-poly preservando corredor visual
        lurk_spots: list[tuple[float, float]] = []
        for ch in (characters or []):
            if ch.get("anim") == "lurk_peek":
                pos = ch.get("pos")
                if isinstance(pos, (list, tuple)) and len(pos) >= 3:
                    lx, lz = float(pos[0]), float(pos[2])
                else:
                    lz = max(z_min_bound + 4.0, end_z - 6.0)
                    lx = trail_x(lz) + (1.75 if (seed % 2 == 0) else -1.75)
                lurk_spots.append((lx, lz))
                # Árvore de cobertura alta ao lado da criatura (tronco alto deixa a cabeça com galhadas visível abaixo da copa!)
                side_cov = 1.0 if lx >= trail_x(lz) else -1.0
                cov_x = lx + side_cov * 0.56
                cov_z = lz + 0.18
                _add_pine_tree(static_mb, cov_x, height_at(cov_x, cov_z), cov_z, 1.85, rng)

        trees = 0
        attempts = 0
        while trees < 120 and attempts < 1500:
            attempts += 1
            tz = float(rng.uniform(z_min_bound + 2.0, 10.0))
            tx = float(rng.uniform(-28.0, 28.0))
            if abs(tx - trail_x(tz)) < 2.65:
                continue
            if any(math.hypot(tx - a.pos[0], tz - a.pos[2]) < 2.4 for a in anchors):
                continue
            if any(math.hypot(tx - lx, tz - lz) < 2.6 for lx, lz in lurk_spots):
                continue
            if any(lz + 0.2 < tz < z_start + 1.0 and abs(tx - trail_x(tz)) < 3.2 for _, lz in lurk_spots):
                continue
            if entity != "none" and math.hypot(tx - ent_x, tz - ent_z) < 2.2:
                continue
            if entity != "none" and ent_z - 0.5 < tz < end_z + 1.0 and abs(tx - trail_x(tz)) < 3.1:
                continue
            _add_pine_tree(static_mb, tx, height_at(tx, tz), tz, float(rng.uniform(0.95, 1.55)), rng)
            trees += 1

        # Rochas e tocos
        for _ in range(38):
            pz = float(rng.uniform(z_min_bound + 5.0, 7.0))
            side = -1.0 if rng.random() < 0.5 else 1.0
            px = trail_x(pz) + side * float(rng.uniform(1.9, 6.8))
            if entity != "none" and math.hypot(px - ent_x, pz - ent_z) < 1.8:
                continue
            py = height_at(px, pz)
            kind = int(rng.integers(0, 3))
            if kind == 0:
                s = float(rng.uniform(0.35, 0.85))
                static_mb.add_box((px, py + s * 0.3, pz), (s * 1.4, s * 0.8, s * 1.1), (0.16, 0.17, 0.19), yaw=float(rng.uniform(0, math.tau)))
            elif kind == 1:
                static_mb.add_cone_frustum((px, py - 0.05, pz), 0.28, 0.22, float(rng.uniform(0.45, 0.85)), 6, (0.18, 0.13, 0.09))
            else:
                static_mb.add_box((px, py + 0.14, pz), (float(rng.uniform(1.5, 2.6)), 0.26, 0.26), (0.16, 0.11, 0.08), yaw=float(rng.uniform(-0.8, 0.8)))

        has_entity = entity != "none"
        if has_entity:
            eye_target = _instantiate_entity(
                static_mb, eyes_mb, entity, ent_x, ent_y, ent_z, trail_x(end_z), end_z, (1.0, 0.56, 0.16)
            )
        else:
            eye_target = np.array([trail_x(ent_z), height_at(trail_x(ent_z), ent_z) + 1.6, ent_z], dtype=np.float32)

        prop_anchors = {"tree": np.array([trail_x(end_z - 5.0) + 2.8, height_at(trail_x(end_z - 5.0) + 2.8, end_z - 5.0) + 1.4, end_z - 5.0], dtype=np.float32)}
        if has_car:
            cx, cz = trail_x(-8.0) - 2.4, -8.0
            cy = height_at(cx, cz)
            _add_parked_car(static_mb, lamp_mb, cx, cy, cz, yaw=0.15)
            prop_anchors["car"] = np.array([cx, cy + 0.85, cz], dtype=np.float32)

        return BuiltScene3D(
            environment_type="forest_night",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=has_entity,
            default_fog_density=0.062,
            corridor_half_width=12.0,
            prop_anchors=prop_anchors,
        )

    @staticmethod
    def _build_empty_road(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
        has_car: bool = False,
    ) -> BuiltScene3D:
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 4.0, -96.0
        end_z = _compute_camera_end_z(camera_action, duration_sec, z_start, z_min_bound)
        ent_z = max(z_min_bound + 4.0, end_z - 9.0)
        ent_x = 1.65 if (seed % 2 == 0) else -1.65

        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        seg_step = 3.0
        z_vals = np.arange(z_min_bound, 16.0 + seg_step, seg_step)

        for i in range(len(z_vals) - 1):
            z0, z1 = float(z_vals[i]), float(z_vals[i + 1])
            shade = float(rng.uniform(-0.008, 0.008))
            asphalt = (0.12 + shade, 0.13 + shade, 0.15 + shade)
            shoulder = (0.16 + shade, 0.14 + shade, 0.11 + shade)
            grass = (0.07 + shade, 0.11 + shade, 0.08 + shade)

            # Pista de asfalto (-3.6 .. +3.6)
            static_mb.add_quad(
                np.array([-3.6, 0.0, z0]), np.array([3.6, 0.0, z0]),
                np.array([3.6, 0.0, z1]), np.array([-3.6, 0.0, z1]),
                asphalt, outward_hint=up_hint,
            )
            # Acostamento de cascalho
            for sx0, sx1 in ((-6.0, -3.6), (3.6, 6.0)):
                static_mb.add_quad(
                    np.array([sx0, -0.02, z0]), np.array([sx1, -0.02, z0]),
                    np.array([sx1, -0.02, z1]), np.array([sx0, -0.02, z1]),
                    shoulder, outward_hint=up_hint,
                )
            # Margem escura da rodovia
            for gx0, gx1 in ((-22.0, -6.0), (6.0, 22.0)):
                static_mb.add_quad(
                    np.array([gx0, 0.12, z0]), np.array([gx1, 0.12, z0]),
                    np.array([gx1, 0.12, z1]), np.array([gx0, 0.12, z1]),
                    grass, outward_hint=up_hint,
                )

            # Faixa amarela central tracejada e bordas desgastadas
            if i % 2 == 0:
                static_mb.add_quad(
                    np.array([-0.10, 0.015, z0 + 0.3]), np.array([0.10, 0.015, z0 + 0.3]),
                    np.array([0.10, 0.015, z1 - 0.3]), np.array([-0.10, 0.015, z1 - 0.3]),
                    (0.74, 0.56, 0.16), outward_hint=up_hint,
                )
            for edge_x in (-3.25, 3.25):
                static_mb.add_quad(
                    np.array([edge_x - 0.06, 0.012, z0]), np.array([edge_x + 0.06, 0.012, z0]),
                    np.array([edge_x + 0.06, 0.012, z1]), np.array([edge_x - 0.06, 0.012, z1]),
                    (0.45, 0.46, 0.48), outward_hint=up_hint,
                )

        # Postes rodoviários com flicker e árvores nas margens
        anchors: list[PointLightAnchor] = []
        lamp_col = (0.96, 0.24, 0.18) if lighting_mood == "emergency_red" else (1.0, 0.64, 0.24)
        for idx_p, pz in enumerate(np.arange(-88.0, 10.0, 16.0)):
            pz_f = float(pz)
            side = -1.0 if idx_p % 2 == 0 else 1.0
            px = side * 4.25
            static_mb.add_box((px, 2.35, pz_f), (0.18, 4.7, 0.18), (0.17, 0.18, 0.20))
            static_mb.add_box((px - side * 0.65, 4.62, pz_f), (1.4, 0.12, 0.14), (0.17, 0.18, 0.20))
            static_mb.add_box((px - side * 1.25, 4.48, pz_f), (0.34, 0.10, 0.24), (0.11, 0.11, 0.13))
            lamp_mb.add_box((px - side * 1.25, 4.38, pz_f), (0.20, 0.12, 0.18), lamp_col, emissive=1.0)
            anchors.append(
                PointLightAnchor(
                    pos=np.array([px - side * 1.25, 4.20, pz_f], dtype=np.float32),
                    color=lamp_col,
                    phase=idx_p * 1.7,
                    flicker_mode="sodium",
                )
            )

        for _ in range(72):
            tz = float(rng.uniform(z_min_bound + 2.0, 12.0))
            side = -1.0 if rng.random() < 0.5 else 1.0
            tx = side * float(rng.uniform(7.2, 19.0))
            _add_pine_tree(static_mb, tx, 0.10, tz, float(rng.uniform(1.0, 1.6)), rng)

        has_entity = entity != "none"
        if has_entity:
            eye_target = _instantiate_entity(
                static_mb, eyes_mb, entity, ent_x, 0.0, ent_z, 0.0, end_z, (1.0, 0.58, 0.18)
            )
        else:
            eye_target = np.array([0.0, 1.65, ent_z], dtype=np.float32)

        road_props = {"tree": np.array([7.5, 1.8, end_z - 5.0], dtype=np.float32)}
        anim_props: list[AnimatedProp3D] = []
        if has_car:
            _add_parked_car(static_mb, lamp_mb, -2.55, 0.0, -7.5, yaw=math.pi)
            road_props["car"] = np.array([-2.55, 0.85, -7.5], dtype=np.float32)
            road_props["headlights"] = np.array([-2.55, 0.56, -5.42], dtype=np.float32)
            hl_mb = MeshBuilder()
            hl_mb.add_box((-0.62, 0.0, 0.0), (0.36, 0.22, 0.08), (1.0, 0.94, 0.72), emissive=1.0)
            hl_mb.add_box((0.62, 0.0, 0.0), (0.36, 0.22, 0.08), (1.0, 0.94, 0.72), emissive=1.0)
            anim_props.append(
                AnimatedProp3D(
                    name="headlights",
                    verts=hl_mb.build_array(),
                    pivot=np.array([-2.55, 0.54, -5.40], dtype=np.float32),
                    supported_actions=("light_or_screen_flash",),
                    is_emissive=True,
                    base_emissive=0.45,
                )
            )
            anchors.insert(
                0,
                PointLightAnchor(
                    pos=np.array([-2.55, 0.65, -4.4], dtype=np.float32),
                    color=(1.0, 0.92, 0.68),
                    phase=0.3,
                    flicker_mode="sodium",
                ),
            )

        return BuiltScene3D(
            environment_type="empty_road",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=has_entity,
            default_fog_density=0.058,
            corridor_half_width=10.0,
            prop_anchors=road_props,
            animated_props=anim_props,
        )

    @staticmethod
    def _build_dark_corridor(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
        allow_exit_sign: bool = True,
    ) -> BuiltScene3D:
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 3.0, -82.0
        end_z = _compute_camera_end_z(camera_action, duration_sec, z_start, z_min_bound)
        ent_z = max(z_min_bound + 4.0, end_z - 8.5)
        ent_x = 0.45 if (seed % 2 == 0) else -0.45

        half_w, ceil_h = 1.85, 3.25
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        down_hint = np.array([0.0, -1.0, 0.0], dtype=np.float32)

        seg_step = 4.0
        z_vals = np.arange(z_min_bound, 12.0 + seg_step, seg_step)
        for idx_s in range(len(z_vals) - 1):
            z0, z1 = float(z_vals[idx_s]), float(z_vals[idx_s + 1])
            shade = float(rng.uniform(-0.01, 0.01))
            floor_col = (0.19 + shade, 0.20 + shade, 0.22 + shade)
            wall_top = (0.23 + shade, 0.25 + shade, 0.27 + shade)
            wall_bot = (0.14 + shade, 0.16 + shade, 0.18 + shade)
            ceil_col = (0.12 + shade, 0.13 + shade, 0.15 + shade)

            # Piso de concreto
            static_mb.add_quad(
                np.array([-half_w, 0.0, z0]), np.array([half_w, 0.0, z0]),
                np.array([half_w, 0.0, z1]), np.array([-half_w, 0.0, z1]),
                floor_col, outward_hint=up_hint,
            )
            # Teto
            static_mb.add_quad(
                np.array([-half_w, ceil_h, z0]), np.array([half_w, ceil_h, z0]),
                np.array([half_w, ceil_h, z1]), np.array([-half_w, ceil_h, z1]),
                ceil_col, outward_hint=down_hint,
            )
            # Paredes esquerda e direita com faixa inferior
            for sx in (-half_w, half_w):
                hint_x = np.array([1.0 if sx < 0 else -1.0, 0.0, 0.0], dtype=np.float32)
                static_mb.add_quad(
                    np.array([sx, 0.0, z0]), np.array([sx, 1.15, z0]),
                    np.array([sx, 1.15, z1]), np.array([sx, 0.0, z1]),
                    wall_bot, outward_hint=hint_x,
                )
                static_mb.add_quad(
                    np.array([sx, 1.15, z0]), np.array([sx, ceil_h, z0]),
                    np.array([sx, ceil_h, z1]), np.array([sx, 1.15, z1]),
                    wall_top, outward_hint=hint_x,
                )

            # Pilares estruturais e vigas de teto
            static_mb.add_box((-half_w + 0.09, ceil_h * 0.5, z0), (0.18, ceil_h, 0.26), (0.15, 0.16, 0.18))
            static_mb.add_box((half_w - 0.09, ceil_h * 0.5, z0), (0.18, ceil_h, 0.26), (0.15, 0.16, 0.18))
            static_mb.add_box((0.0, ceil_h - 0.10, z0), (half_w * 2.0, 0.20, 0.24), (0.14, 0.15, 0.17))

            # Portas metálicas alternadas nos corredores
            if idx_s % 2 == 0:
                door_side = -1.0 if (idx_s // 2) % 2 == 0 else 1.0
                dx = door_side * (half_w - 0.04)
                dz = (z0 + z1) * 0.5
                static_mb.add_box((dx, 1.12, dz), (0.08, 2.24, 1.05), (0.20, 0.22, 0.25))
                static_mb.add_box((dx - door_side * 0.05, 1.05, dz + 0.34), (0.06, 0.06, 0.14), (0.55, 0.55, 0.58))

            # Caixas/tubos esporádicos no rodapé
            if idx_s % 3 == 1:
                b_side = -1.0 if rng.random() < 0.5 else 1.0
                static_mb.add_box(
                    (b_side * (half_w - 0.34), 0.28, z0 + 1.2),
                    (0.52, 0.56, 0.62),
                    (0.20, 0.18, 0.16),
                    yaw=float(rng.uniform(-0.2, 0.2)),
                )

        # Parede distante com porta metálica entreaberta
        static_mb.add_box((0.0, ceil_h * 0.5, z_min_bound), (half_w * 2.0, ceil_h, 0.3), (0.08, 0.09, 0.11))
        static_mb.add_box((-0.38, 1.12, z_min_bound + 0.25), (0.95, 2.24, 0.08), (0.18, 0.20, 0.23), yaw=0.36)

        # Luminárias de teto (fluorescentes ou emergência vermelha)
        anchors: list[PointLightAnchor] = []
        is_red = lighting_mood == "emergency_red"
        tube_col = (1.0, 0.18, 0.16) if is_red else (0.78, 0.90, 1.0)
        f_mode = "emergency" if is_red else "fluorescent"
        for idx_l, lz in enumerate(np.arange(-74.0, 8.0, 10.0)):
            lz_f = float(lz)
            static_mb.add_box((0.0, ceil_h - 0.06, lz_f), (0.34, 0.10, 1.15), (0.12, 0.13, 0.15))
            lamp_mb.add_box((0.0, ceil_h - 0.11, lz_f), (0.22, 0.05, 1.02), tube_col, emissive=1.0)
            if allow_exit_sign and idx_l % 2 == 0:
                lamp_mb.add_box((0.0, ceil_h - 0.34, lz_f + 0.35), (0.42, 0.14, 0.06), (1.0, 0.20, 0.16), emissive=1.0)
            anchors.append(
                PointLightAnchor(
                    pos=np.array([0.0, ceil_h - 0.26, lz_f], dtype=np.float32),
                    color=tube_col,
                    phase=idx_l * 1.35,
                    flicker_mode=f_mode,
                )
            )

        has_entity = entity != "none"
        eye_col = (1.0, 0.88, 0.72) if is_red else (1.0, 0.45, 0.18)
        if has_entity:
            eye_target = _instantiate_entity(
                static_mb, eyes_mb, entity, ent_x, 0.0, ent_z, 0.0, end_z, eye_col
            )
        else:
            eye_target = np.array([0.0, 1.55, ent_z], dtype=np.float32)

        return BuiltScene3D(
            environment_type="dark_corridor",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=has_entity,
            default_fog_density=0.068,
            corridor_half_width=1.55,
        )

    @staticmethod
    def _build_stairwell(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
    ) -> BuiltScene3D:
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()

        # Escada descendo para z negativo: degraus + patamares planos a cada 12 degraus
        step_run = 0.42
        step_rise = 0.20
        z_start, z_min_bound = 2.5, -62.0

        def stair_y(z: float) -> float:
            if z >= 0.0:
                return 0.0
            dist = -z
            # Ciclo de 12 degraus (5.04m) + 3.0m de patamar = 8.04m
            cycle_len = 12 * step_run + 3.0
            full_cycles = int(dist // cycle_len)
            rem = dist - full_cycles * cycle_len
            slope_len = 12 * step_run
            drop_per_cycle = 12 * step_rise
            if rem <= slope_len:
                return -(full_cycles * drop_per_cycle + (rem / slope_len) * drop_per_cycle)
            return -((full_cycles + 1) * drop_per_cycle)

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, stair_y(z)

        end_z = _compute_camera_end_z(camera_action, duration_sec, z_start, z_min_bound)
        ent_z = max(z_min_bound + 4.0, end_z - 8.0)
        ent_x = 0.35 if (seed % 2 == 0) else -0.35
        ent_y = stair_y(ent_z)

        half_w = 1.75
        wall_h = 3.6
        # Constrói os degraus e paredes acompanhando a descida
        z_cur = 6.0
        while z_cur > z_min_bound:
            z_next = max(z_min_bound, z_cur - step_run)
            y_cur = stair_y(z_cur)
            y_next = stair_y(z_next)
            y_mid = min(y_cur, y_next)

            # Bloco sólido do degrau/piso
            step_col = (0.20, 0.21, 0.23) if int(abs(z_cur) * 2) % 2 == 0 else (0.18, 0.19, 0.21)
            static_mb.add_box(
                (0.0, y_mid - 0.18, (z_cur + z_next) * 0.5),
                (half_w * 2.0, 0.36, abs(z_cur - z_next) + 0.04),
                step_col,
            )
            # Paredes e teto em torno do lance
            wall_col = (0.17, 0.18, 0.20)
            static_mb.add_box((-half_w - 0.12, y_mid + wall_h * 0.5 - 0.2, (z_cur + z_next) * 0.5), (0.24, wall_h + 0.8, step_run + 0.05), wall_col)
            static_mb.add_box((half_w + 0.12, y_mid + wall_h * 0.5 - 0.2, (z_cur + z_next) * 0.5), (0.24, wall_h + 0.8, step_run + 0.05), wall_col)
            static_mb.add_box((0.0, y_mid + wall_h, (z_cur + z_next) * 0.5), (half_w * 2.4, 0.24, step_run + 0.05), (0.11, 0.12, 0.14))

            # Corrimãos tubulares nas laterais
            for side in (-1.0, 1.0):
                rx = side * (half_w - 0.14)
                static_mb.add_box((rx, y_mid + 0.92, (z_cur + z_next) * 0.5), (0.06, 0.06, step_run + 0.06), (0.34, 0.36, 0.40))
            z_cur = z_next

        # Portas corta-fogo e luzes de emergência a cada patamar
        anchors: list[PointLightAnchor] = []
        is_red = lighting_mood in ("emergency_red", "cold_moonlight")
        bulb_col = (1.0, 0.22, 0.16) if is_red else (1.0, 0.68, 0.26)
        cycle_len = 12 * step_run + 3.0
        for c_idx in range(8):
            lz = -(c_idx * cycle_len + 12 * step_run + 1.5)
            if lz < z_min_bound + 2.0:
                break
            ly = stair_y(lz)
            side = -1.0 if c_idx % 2 == 0 else 1.0
            static_mb.add_box((side * (half_w - 0.02), ly + 1.15, lz), (0.08, 2.25, 1.05), (0.26, 0.14, 0.14))
            lamp_x = -side * (half_w - 0.08)
            static_mb.add_box((lamp_x, ly + 2.35, lz), (0.14, 0.24, 0.34), (0.12, 0.12, 0.14))
            lamp_mb.add_box((lamp_x - (-side) * 0.06, ly + 2.35, lz), (0.08, 0.16, 0.26), bulb_col, emissive=1.0)
            anchors.append(
                PointLightAnchor(
                    pos=np.array([lamp_x - (-side) * 0.20, ly + 2.30, lz], dtype=np.float32),
                    color=bulb_col,
                    phase=c_idx * 1.6,
                    flicker_mode="emergency",
                )
            )

        has_entity = entity != "none"
        if has_entity:
            eye_target = _instantiate_entity(
                static_mb, eyes_mb, entity, ent_x, ent_y, ent_z, 0.0, end_z, (1.0, 0.85, 0.65)
            )
        else:
            eye_target = np.array([0.0, ent_y + 1.5, ent_z], dtype=np.float32)

        return BuiltScene3D(
            environment_type="stairwell",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=has_entity,
            default_fog_density=0.065,
            corridor_half_width=1.45,
        )

    @staticmethod
    def _build_abandoned_house(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
    ) -> BuiltScene3D:
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 4.0, -54.0
        end_z = _compute_camera_end_z(camera_action, duration_sec, z_start, z_min_bound)
        ent_z = max(z_min_bound + 4.0, end_z - 8.0)
        ent_x = 0.65 if (seed % 2 == 0) else -0.65

        half_w, ceil_h = 3.2, 3.35
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        down_hint = np.array([0.0, -1.0, 0.0], dtype=np.float32)

        # Tábuas de madeira individuais no assoalho
        plank_w = 0.40
        plank_len = 3.0
        xs_planks = np.arange(-half_w, half_w, plank_w)
        zs_planks = np.arange(z_min_bound, 12.0, plank_len)
        for pz in zs_planks:
            for ix, px in enumerate(xs_planks):
                shade = float(rng.uniform(-0.022, 0.022))
                col = (0.20 + shade, 0.14 + shade * 0.7, 0.10 + shade * 0.5)
                static_mb.add_quad(
                    np.array([px + 0.01, 0.0, pz + 0.01]),
                    np.array([px + plank_w - 0.01, 0.0, pz + 0.01]),
                    np.array([px + plank_w - 0.01, 0.0, pz + plank_len - 0.01]),
                    np.array([px + 0.01, 0.0, pz + plank_len - 0.01]),
                    col,
                    outward_hint=up_hint,
                )

        # Teto de madeira escura e vigas
        static_mb.add_quad(
            np.array([-half_w, ceil_h, z_min_bound]), np.array([half_w, ceil_h, z_min_bound]),
            np.array([half_w, ceil_h, 12.0]), np.array([-half_w, ceil_h, 12.0]),
            (0.11, 0.09, 0.08), outward_hint=down_hint,
        )

        # Paredes, pilares, janelas azuladas e portas entreabertas por trecho
        anchors: list[PointLightAnchor] = []
        for idx_r, rz in enumerate(np.arange(z_min_bound + 4.0, 10.0, 8.0)):
            rz_f = float(rz)
            # Paredes direita e esquerda com vãos de janela à esquerda
            static_mb.add_box((half_w, ceil_h * 0.5, rz_f), (0.20, ceil_h, 8.0), (0.16, 0.14, 0.13))
            # Esquerda: parede inferior + superior + pilares ao redor da janela
            static_mb.add_box((-half_w, 0.50, rz_f), (0.20, 1.0, 8.0), (0.15, 0.13, 0.12))
            static_mb.add_box((-half_w, 2.90, rz_f), (0.20, 0.90, 8.0), (0.15, 0.13, 0.12))
            static_mb.add_box((-half_w, 1.70, rz_f - 2.6), (0.20, 1.50, 2.8), (0.15, 0.13, 0.12))
            static_mb.add_box((-half_w, 1.70, rz_f + 2.6), (0.20, 1.50, 2.8), (0.15, 0.13, 0.12))
            # Vidro azulado de luar na janela + cruzamento de moldura
            lamp_mb.add_box((-half_w - 0.05, 1.72, rz_f), (0.04, 1.38, 2.20), (0.22, 0.34, 0.56), emissive=1.0)
            static_mb.add_box((-half_w + 0.04, 1.72, rz_f), (0.08, 1.42, 0.08), (0.09, 0.07, 0.06))
            static_mb.add_box((-half_w + 0.04, 1.72, rz_f), (0.08, 0.08, 2.24), (0.09, 0.07, 0.06))

            # Pilares e vigas internas
            for px in (-half_w + 0.18, half_w - 0.18):
                static_mb.add_box((px, ceil_h * 0.5, rz_f - 3.8), (0.26, ceil_h, 0.26), (0.13, 0.10, 0.08))
            static_mb.add_box((0.0, ceil_h - 0.12, rz_f - 3.8), (half_w * 2.0, 0.24, 0.26), (0.12, 0.09, 0.07))

            # Batente com porta entreaberta dividindo cômodos
            if idx_r % 2 == 1:
                static_mb.add_box((-2.15, ceil_h * 0.5, rz_f + 3.6), (2.2, ceil_h, 0.20), (0.15, 0.13, 0.12))
                static_mb.add_box((2.15, ceil_h * 0.5, rz_f + 3.6), (2.2, ceil_h, 0.20), (0.15, 0.13, 0.12))
                static_mb.add_box((0.0, 2.75, rz_f + 3.6), (2.2, 1.15, 0.20), (0.15, 0.13, 0.12))
                static_mb.add_box((-0.62, 1.12, rz_f + 3.35), (1.02, 2.24, 0.07), (0.22, 0.16, 0.12), yaw=0.45)

            # Mobília rústica low-poly nas laterais (mesa / sofá / armário tombado)
            if idx_r % 2 == 0:
                static_mb.add_box((2.15, 0.78, rz_f - 0.8), (1.10, 0.08, 1.65), (0.18, 0.13, 0.09))
                for lx, lz_off in ((-0.45, -0.70), (0.45, -0.70), (-0.45, 0.70), (0.45, 0.70)):
                    static_mb.add_box((2.15 + lx, 0.38, rz_f - 0.8 + lz_off), (0.09, 0.76, 0.09), (0.15, 0.10, 0.07))
            else:
                static_mb.add_box((-2.25, 0.42, rz_f + 1.2), (1.05, 0.84, 2.0), (0.16, 0.14, 0.16), yaw=0.08)

            # Luminária pendente fraca no teto
            bulb_col = (1.0, 0.26, 0.20) if lighting_mood == "emergency_red" else (0.95, 0.78, 0.52)
            static_mb.add_box((0.0, ceil_h - 0.35, rz_f), (0.04, 0.70, 0.04), (0.08, 0.08, 0.09))
            lamp_mb.add_box((0.0, ceil_h - 0.74, rz_f), (0.16, 0.16, 0.16), bulb_col, emissive=1.0)
            anchors.append(
                PointLightAnchor(
                    pos=np.array([0.0, ceil_h - 0.85, rz_f], dtype=np.float32),
                    color=bulb_col,
                    phase=idx_r * 1.45,
                    flicker_mode="dim_bulb",
                )
            )

        # Parede final
        static_mb.add_box((0.0, ceil_h * 0.5, z_min_bound), (half_w * 2.0, ceil_h, 0.3), (0.10, 0.09, 0.08))

        has_entity = entity != "none"
        if has_entity:
            eye_target = _instantiate_entity(
                static_mb, eyes_mb, entity, ent_x, 0.0, ent_z, 0.0, end_z, (1.0, 0.62, 0.22)
            )
        else:
            eye_target = np.array([0.0, 1.55, ent_z], dtype=np.float32)

        return BuiltScene3D(
            environment_type="abandoned_house",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=has_entity,
            default_fog_density=0.072,
            corridor_half_width=2.8,
        )

    # ------------------------------------------------------------------
    # CENÁRIOS RESIDENCIAIS & PROPS DOMÉSTICOS (SEM PLACAS DE SAÍDA EXIT)
    # ------------------------------------------------------------------

    @staticmethod
    def _build_home_hallway(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
    ) -> BuiltScene3D:
        """Corredor residencial familiar: assoalho, tapete, quadros, portas de madeira e arandelas quentes."""
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 3.0, -32.0
        half_w, ceil_h = 1.35, 2.95
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        down_hint = np.array([0.0, -1.0, 0.0], dtype=np.float32)

        # Tábuas de madeira no piso + passadeira central
        for pz in np.arange(z_min_bound, 10.0, 2.5):
            for px in np.arange(-half_w, half_w, 0.34):
                sh = float(rng.uniform(-0.015, 0.015))
                static_mb.add_quad(
                    np.array([px + 0.01, 0.0, pz]),
                    np.array([px + 0.33, 0.0, pz]),
                    np.array([px + 0.33, 0.0, pz + 2.48]),
                    np.array([px + 0.01, 0.0, pz + 2.48]),
                    (0.24 + sh, 0.16 + sh * 0.7, 0.10 + sh * 0.5),
                    outward_hint=up_hint,
                )
        static_mb.add_quad(
            np.array([-0.55, 0.012, z_min_bound + 1.0]),
            np.array([0.55, 0.012, z_min_bound + 1.0]),
            np.array([0.55, 0.012, 8.0]),
            np.array([-0.55, 0.012, 8.0]),
            (0.28, 0.14, 0.14),
            outward_hint=up_hint,
        )
        # Teto claro suave
        static_mb.add_quad(
            np.array([-half_w, ceil_h, z_min_bound]),
            np.array([half_w, ceil_h, z_min_bound]),
            np.array([half_w, ceil_h, 10.0]),
            np.array([-half_w, ceil_h, 10.0]),
            (0.24, 0.22, 0.20),
            outward_hint=down_hint,
        )

        # Paredes residenciais com rodapé e quadros
        anchors: list[PointLightAnchor] = []
        for idx_s, z0 in enumerate(np.arange(z_min_bound, 8.0, 4.0)):
            z0_f, z1_f = float(z0), float(z0 + 4.0)
            for sx in (-half_w, half_w):
                hx = np.array([1.0 if sx < 0 else -1.0, 0.0, 0.0], dtype=np.float32)
                static_mb.add_quad(np.array([sx, 0.0, z0_f]), np.array([sx, 0.22, z0_f]), np.array([sx, 0.22, z1_f]), np.array([sx, 0.0, z1_f]), (0.18, 0.13, 0.09), outward_hint=hx)
                static_mb.add_quad(np.array([sx, 0.22, z0_f]), np.array([sx, ceil_h, z0_f]), np.array([sx, ceil_h, z1_f]), np.array([sx, 0.22, z1_f]), (0.28, 0.25, 0.22), outward_hint=hx)

            # Portas de madeira residenciais com maçaneta dourada
            door_side = -1.0 if idx_s % 2 == 0 else 1.0
            dx = door_side * (half_w - 0.04)
            dz = z0_f + 1.8
            static_mb.add_box((dx, 1.08, dz), (0.07, 2.16, 0.96), (0.24, 0.16, 0.10))
            static_mb.add_box((dx - door_side * 0.05, 1.02, dz + 0.34), (0.06, 0.04, 0.12), (0.76, 0.62, 0.26))

            # Quadro decorativo na parede oposta
            px = -door_side * (half_w - 0.03)
            static_mb.add_box((px, 1.65, dz), (0.05, 0.68, 0.54), (0.14, 0.10, 0.07))
            static_mb.add_box((px + door_side * 0.02, 1.65, dz), (0.03, 0.52, 0.38), (0.26, 0.28, 0.30))

            if idx_s % 2 == 1:
                # Arandela doméstica quente (SEM placa de saída!)
                sc_x = door_side * (half_w - 0.09)
                static_mb.add_box((sc_x, 2.18, z0_f + 0.6), (0.12, 0.18, 0.14), (0.20, 0.16, 0.12))
                lamp_mb.add_box((sc_x - door_side * 0.06, 2.18, z0_f + 0.6), (0.10, 0.12, 0.12), (1.0, 0.80, 0.52), emissive=1.0)
                anchors.append(
                    PointLightAnchor(
                        pos=np.array([0.0, 2.25, z0_f + 0.6], dtype=np.float32),
                        color=(1.0, 0.78, 0.50),
                        phase=idx_s * 1.1,
                        flicker_mode="dim_bulb",
                    )
                )

        # Porta ao fundo do corredor
        static_mb.add_box((0.0, ceil_h * 0.5, z_min_bound), (half_w * 2.0, ceil_h, 0.25), (0.24, 0.21, 0.19))
        static_mb.add_box((0.0, 1.08, z_min_bound + 0.14), (1.0, 2.16, 0.08), (0.25, 0.16, 0.10))

        end_z = _compute_camera_end_z(camera_action, duration_sec, z_start, z_min_bound)
        ent_z = max(z_min_bound + 3.0, end_z - 6.0)
        eye_target = np.array([0.0, 1.50, ent_z], dtype=np.float32)
        if entity != "none":
            eye_target = _instantiate_entity(static_mb, eyes_mb, entity, 0.35, 0.0, ent_z, 0.0, end_z, (1.0, 0.70, 0.30))

        return BuiltScene3D(
            environment_type="home_hallway",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=(entity != "none"),
            default_fog_density=0.052,
            corridor_half_width=1.18,
            prop_anchors={
                "door": np.array([-half_w + 0.15, 1.08, -6.2], dtype=np.float32),
                "handle": np.array([-half_w + 0.12, 1.02, -5.86], dtype=np.float32),
            },
            is_residential=True,
        )

    @staticmethod
    def _build_living_room(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
    ) -> BuiltScene3D:
        """Sala de estar residencial: sofá low-poly, mesinha, abajur quente, TV/estante e janela com luar."""
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 3.0, -14.0
        half_w, ceil_h = 3.1, 3.1
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        down_hint = np.array([0.0, -1.0, 0.0], dtype=np.float32)

        # Assoalho + tapete grande da sala
        for pz in np.arange(z_min_bound, 8.0, 2.5):
            for px in np.arange(-half_w, half_w, 0.40):
                sh = float(rng.uniform(-0.014, 0.014))
                static_mb.add_quad(
                    np.array([px + 0.01, 0.0, pz]), np.array([px + 0.39, 0.0, pz]),
                    np.array([px + 0.39, 0.0, pz + 2.48]), np.array([px + 0.01, 0.0, pz + 2.48]),
                    (0.24 + sh, 0.16 + sh * 0.7, 0.10 + sh * 0.5), outward_hint=up_hint,
                )
        static_mb.add_quad(
            np.array([-1.8, 0.015, -7.8]), np.array([1.8, 0.015, -7.8]),
            np.array([1.8, 0.015, -3.4]), np.array([-1.8, 0.015, -3.4]),
            (0.24, 0.18, 0.16), outward_hint=up_hint,
        )
        static_mb.add_quad(
            np.array([-half_w, ceil_h, z_min_bound]), np.array([half_w, ceil_h, z_min_bound]),
            np.array([half_w, ceil_h, 8.0]), np.array([-half_w, ceil_h, 8.0]),
            (0.20, 0.19, 0.18), outward_hint=down_hint,
        )

        # Paredes da sala (fundo, direita, esquerda com janela azulada de luar)
        static_mb.add_box((0.0, ceil_h * 0.5, z_min_bound), (half_w * 2.0, ceil_h, 0.22), (0.26, 0.23, 0.21))
        static_mb.add_box((half_w, ceil_h * 0.5, -3.0), (0.20, ceil_h, 22.0), (0.25, 0.22, 0.20))
        static_mb.add_box((-half_w, 0.45, -3.0), (0.20, 0.90, 22.0), (0.24, 0.21, 0.19))
        static_mb.add_box((-half_w, 2.75, -3.0), (0.20, 0.70, 22.0), (0.24, 0.21, 0.19))
        static_mb.add_box((-half_w, 1.65, -10.8), (0.20, 1.50, 6.4), (0.24, 0.21, 0.19))
        static_mb.add_box((-half_w, 1.65, 2.0), (0.20, 1.50, 11.2), (0.24, 0.21, 0.19))
        # Janela azulada
        lamp_mb.add_box((-half_w - 0.04, 1.65, -5.6), (0.04, 1.40, 2.60), (0.20, 0.34, 0.58), emissive=1.0)
        static_mb.add_box((-half_w + 0.04, 1.65, -5.6), (0.08, 1.44, 0.08), (0.12, 0.09, 0.07))
        static_mb.add_box((-half_w + 0.04, 1.65, -5.6), (0.08, 0.08, 2.64), (0.12, 0.09, 0.07))

        # SOFÁ detalhado em z=-7.0 voltado para +Z (assento em y=0.44m)
        sofa_z = -7.0
        sofa_col = (0.28, 0.24, 0.22)
        cushion_col = (0.34, 0.29, 0.26)
        static_mb.add_box((0.0, 0.22, sofa_z), (2.25, 0.26, 0.92), sofa_col)  # base
        static_mb.add_box((-0.56, 0.40, sofa_z + 0.04), (0.98, 0.14, 0.78), cushion_col)  # assento esq
        static_mb.add_box((0.56, 0.40, sofa_z + 0.04), (0.98, 0.14, 0.78), cushion_col)   # assento dir
        static_mb.add_box((0.0, 0.76, sofa_z - 0.36), (2.25, 0.62, 0.22), sofa_col)  # encosto
        static_mb.add_box((-1.04, 0.52, sofa_z), (0.20, 0.48, 0.92), sofa_col)       # braço esq
        static_mb.add_box((1.04, 0.52, sofa_z), (0.20, 0.48, 0.92), sofa_col)        # braço dir

        # Mesinha de centro diante do sofá
        static_mb.add_box((0.0, 0.42, -5.05), (1.20, 0.07, 0.68), (0.22, 0.15, 0.10))
        for lx, lz_off in ((-0.50, -0.26), (0.50, -0.26), (-0.50, 0.26), (0.50, 0.26)):
            static_mb.add_box((lx, 0.20, -5.05 + lz_off), (0.07, 0.40, 0.07), (0.18, 0.12, 0.08))

        # Criado-mudo + Abajur com luz quente fraca (lado alternado pelo seed da cena)
        lamp_side = 1.0 if (seed % 2 == 0) else -1.0
        lamp_x, lamp_z = 1.65 * lamp_side, -6.95 + float(rng.uniform(-0.25, 0.25))
        static_mb.add_box((lamp_x, 0.32, lamp_z), (0.52, 0.64, 0.52), (0.20, 0.14, 0.09))
        static_mb.add_box((lamp_x, 0.76, lamp_z), (0.06, 0.24, 0.06), (0.14, 0.12, 0.10))
        lamp_mb.add_box((lamp_x, 0.98, lamp_z), (0.32, 0.26, 0.32), (1.0, 0.76, 0.42), emissive=1.0)

        # Rack e TV na parede direita + quadro acima do sofá com variação de composição
        frame_x = float(rng.uniform(-0.40, 0.40))
        static_mb.add_box((2.65, 0.35, -3.2), (0.55, 0.70, 1.85), (0.18, 0.13, 0.09))
        static_mb.add_box((2.70, 1.15, -3.2), (0.08, 0.72, 1.35), (0.07, 0.08, 0.10))
        static_mb.add_box((frame_x, 1.78, sofa_z - 0.56), (1.10, 0.75, 0.06), (0.16, 0.12, 0.09))

        tv_pivot = np.array([2.63, 1.15, -3.2], dtype=np.float32)
        tv_mb = MeshBuilder()
        tv_mb.add_box((0.0, 0.0, 0.0), (0.03, 0.62, 1.22), (0.52, 0.78, 0.95), emissive=1.0)

        cup_x = (-0.24 if (seed % 2 == 0) else 0.24) + float(rng.uniform(-0.08, 0.08))
        cup_pivot = np.array([cup_x, 0.53, -5.05], dtype=np.float32)
        cup_mb = MeshBuilder()
        cup_mb.add_cone_frustum((0.0, -0.07, 0.0), 0.055, 0.065, 0.14, 7, (0.76, 0.78, 0.80))

        anim_props = [
            AnimatedProp3D(
                name="tv",
                verts=tv_mb.build_array(),
                pivot=tv_pivot,
                supported_actions=("light_or_screen_flash",),
                is_emissive=True,
                base_emissive=0.08,
            ),
            AnimatedProp3D(
                name="table_object",
                verts=cup_mb.build_array(),
                pivot=cup_pivot,
                supported_actions=("slide_object", "vibrate_object"),
                slide_axis=(1.0, 0.0, 0.0),
            ),
        ]

        anchors = [
            PointLightAnchor(
                pos=np.array([lamp_x, 1.12, lamp_z], dtype=np.float32),
                color=(1.0, 0.78, 0.46),
                phase=0.4,
                flicker_mode="dim_bulb",
            ),
            PointLightAnchor(
                pos=np.array([-2.2, 1.75, -5.6], dtype=np.float32),
                color=(0.35, 0.52, 0.85),
                phase=2.1,
                flicker_mode="dim_bulb",
            ),
        ]

        sofa_pos = np.array([0.0, 0.0, sofa_z + 0.10], dtype=np.float32)
        eye_target = np.array([0.0, 1.25, sofa_z], dtype=np.float32)
        if entity != "none":
            eye_target = _instantiate_entity(static_mb, eyes_mb, entity, 0.0, 0.0, sofa_z + 0.1, 0.0, -2.5, (1.0, 0.68, 0.28))

        return BuiltScene3D(
            environment_type="living_room",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=(entity != "none"),
            default_fog_density=0.050,
            corridor_half_width=2.65,
            prop_anchors={
                "sofa": sofa_pos,
                "lamp": np.array([lamp_x, 0.98, lamp_z], dtype=np.float32),
                "tv": tv_pivot,
                "table_object": cup_pivot,
                "cup": cup_pivot,
                "window": np.array([-half_w + 0.1, 1.65, -5.6], dtype=np.float32),
                "door": np.array([0.0, 1.10, z_min_bound + 0.2], dtype=np.float32),
            },
            animated_props=anim_props,
            is_residential=True,
        )

    @staticmethod
    def _build_bedroom_door(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
        prop_action: str = "",
    ) -> BuiltScene3D:
        """Corredor residencial com porta de quarto articulada (`vibrate_object`/`handle_shake` ou `door_creak_open`)."""
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()
        handle_mb = MeshBuilder()
        anim_props: list[AnimatedProp3D] = []

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 2.0, -7.2
        half_w, ceil_h = 1.45, 2.95
        door_z = -6.0
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        down_hint = np.array([0.0, -1.0, 0.0], dtype=np.float32)

        for pz in np.arange(-8.0, 6.0, 2.0):
            for px in np.arange(-half_w, half_w, 0.36):
                sh = float(rng.uniform(-0.012, 0.012))
                static_mb.add_quad(
                    np.array([px + 0.01, 0.0, pz]), np.array([px + 0.35, 0.0, pz]),
                    np.array([px + 0.35, 0.0, pz + 1.98]), np.array([px + 0.01, 0.0, pz + 1.98]),
                    (0.24 + sh, 0.16 + sh * 0.7, 0.10 + sh * 0.5), outward_hint=up_hint,
                )
        static_mb.add_quad(
            np.array([-half_w, ceil_h, -8.0]), np.array([half_w, ceil_h, -8.0]),
            np.array([half_w, ceil_h, 6.0]), np.array([-half_w, ceil_h, 6.0]),
            (0.22, 0.20, 0.18), outward_hint=down_hint,
        )

        # Paredes laterais com rodapé
        for sx in (-half_w, half_w):
            hx = np.array([1.0 if sx < 0 else -1.0, 0.0, 0.0], dtype=np.float32)
            static_mb.add_quad(np.array([sx, 0.0, -8.0]), np.array([sx, 0.22, -8.0]), np.array([sx, 0.22, 6.0]), np.array([sx, 0.0, 6.0]), (0.18, 0.13, 0.09), outward_hint=hx)
            static_mb.add_quad(np.array([sx, 0.22, -8.0]), np.array([sx, ceil_h, -8.0]), np.array([sx, ceil_h, 6.0]), np.array([sx, 0.22, 6.0]), (0.28, 0.25, 0.22), outward_hint=hx)

        # Parede frontal ao redor da porta de quarto (z = -6.0) + nicho escuro atrás (para quando a porta abrir)
        static_mb.add_box((-1.02, ceil_h * 0.5, door_z), (0.90, ceil_h, 0.18), (0.27, 0.24, 0.21))
        static_mb.add_box((1.02, ceil_h * 0.5, door_z), (0.90, ceil_h, 0.18), (0.27, 0.24, 0.21))
        static_mb.add_box((0.0, 2.58, door_z), (1.16, 0.76, 0.18), (0.27, 0.24, 0.21))
        static_mb.add_box((0.0, ceil_h * 0.5, door_z - 1.65), (2.9, ceil_h, 0.18), (0.04, 0.04, 0.05))
        # Batente da porta
        static_mb.add_box((-0.55, 1.10, door_z + 0.06), (0.08, 2.22, 0.14), (0.18, 0.12, 0.08))
        static_mb.add_box((0.55, 1.10, door_z + 0.06), (0.08, 2.22, 0.14), (0.18, 0.12, 0.08))
        static_mb.add_box((0.0, 2.18, door_z + 0.06), (1.18, 0.08, 0.14), (0.18, 0.12, 0.08))

        handle_pivot = np.array([0.36, 1.02, door_z + 0.09], dtype=np.float32)
        if prop_action == "door_creak_open":
            # Folha da porta no pivô esquerdo (-0.51) para abrir lentamente numa fresta rumo ao breu (-Z)
            hinge_pivot = np.array([-0.51, 0.0, door_z + 0.03], dtype=np.float32)
            door_mb = MeshBuilder()
            door_mb.add_box((0.51, 1.08, 0.0), (1.02, 2.14, 0.07), (0.28, 0.18, 0.11))
            door_mb.add_box((0.51, 1.56, 0.04), (0.72, 0.68, 0.03), (0.23, 0.14, 0.09))
            door_mb.add_box((0.51, 0.62, 0.04), (0.72, 0.74, 0.03), (0.23, 0.14, 0.09))
            door_mb.add_box((0.85, 1.02, 0.06), (0.16, 0.04, 0.06), (0.90, 0.80, 0.48))
            anim_props.append(
                AnimatedProp3D(
                    name="door",
                    verts=door_mb.build_array(),
                    pivot=hinge_pivot,
                    supported_actions=("door_creak_open",),
                    hinge_angle_deg=34.0,
                )
            )
            # Se não houver entidade explícita, coloca olhos sutis na fresta atrás da porta entreaberta
            if entity == "none":
                eyes_mb.add_box((0.28, 1.62, door_z - 0.55), (0.045, 0.035, 0.04), (1.0, 0.85, 0.65), emissive=1.0)
                eyes_mb.add_box((0.40, 1.62, door_z - 0.55), (0.045, 0.035, 0.04), (1.0, 0.85, 0.65), emissive=1.0)
        else:
            # Folha fixa + maçaneta metálica vibrando
            static_mb.add_box((0.0, 1.08, door_z + 0.03), (1.02, 2.14, 0.07), (0.28, 0.18, 0.11))
            static_mb.add_box((0.0, 1.56, door_z + 0.07), (0.72, 0.68, 0.03), (0.23, 0.14, 0.09))
            static_mb.add_box((0.0, 0.62, door_z + 0.07), (0.72, 0.74, 0.03), (0.23, 0.14, 0.09))
            static_mb.add_box((float(handle_pivot[0]), float(handle_pivot[1]) - 0.03, door_z + 0.075), (0.08, 0.22, 0.025), (0.64, 0.56, 0.34))
            handle_mb.add_box((0.0, 0.0, 0.03), (0.045, 0.045, 0.07), (0.86, 0.78, 0.46))
            handle_mb.add_box((-0.08, 0.0, 0.065), (0.18, 0.036, 0.038), (0.94, 0.86, 0.54))

        # Arandela doméstica próxima à porta
        static_mb.add_box((-half_w + 0.08, 2.12, door_z + 1.8), (0.10, 0.18, 0.14), (0.20, 0.16, 0.12))
        lamp_mb.add_box((-half_w + 0.14, 2.12, door_z + 1.8), (0.10, 0.12, 0.12), (1.0, 0.80, 0.52), emissive=1.0)
        anchors = [
            PointLightAnchor(
                pos=np.array([-0.25, 2.10, door_z + 1.6], dtype=np.float32),
                color=(1.0, 0.80, 0.52),
                phase=0.6,
                flicker_mode="dim_bulb",
            )
        ]

        eye_target = np.array([0.0, 1.35, door_z], dtype=np.float32)
        if entity != "none":
            eye_target = _instantiate_entity(static_mb, eyes_mb, entity, 0.0, 0.0, door_z - 0.55, 0.0, 0.0, (1.0, 0.60, 0.20))

        return BuiltScene3D(
            environment_type="bedroom_door",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=(entity != "none"),
            default_fog_density=0.050,
            corridor_half_width=1.22,
            prop_anchors={
                "handle": handle_pivot,
                "door_handle": handle_pivot,
                "door": np.array([0.0, 1.08, door_z + 0.06], dtype=np.float32),
            },
            handle_verts=handle_mb.build_array(),
            handle_pivot=handle_pivot if prop_action != "door_creak_open" else None,
            animated_props=anim_props,
            is_residential=True,
        )

    @staticmethod
    def _build_bedroom(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
        prop_action: str = "",
    ) -> BuiltScene3D:
        """Quarto doméstico: cama com cobertor e travesseiros, criado-mudo com celular/abajur e janela com luar."""
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 2.5, -12.0
        half_w, ceil_h = 2.6, 3.0
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        down_hint = np.array([0.0, -1.0, 0.0], dtype=np.float32)

        for pz in np.arange(z_min_bound, 6.0, 2.0):
            for px in np.arange(-half_w, half_w, 0.38):
                sh = float(rng.uniform(-0.012, 0.012))
                static_mb.add_quad(
                    np.array([px + 0.01, 0.0, pz]), np.array([px + 0.37, 0.0, pz]),
                    np.array([px + 0.37, 0.0, pz + 1.98]), np.array([px + 0.01, 0.0, pz + 1.98]),
                    (0.24 + sh, 0.16 + sh * 0.7, 0.10 + sh * 0.5), outward_hint=up_hint,
                )
        static_mb.add_quad(
            np.array([-half_w, ceil_h, z_min_bound]), np.array([half_w, ceil_h, z_min_bound]),
            np.array([half_w, ceil_h, 6.0]), np.array([-half_w, ceil_h, 6.0]),
            (0.20, 0.19, 0.18), outward_hint=down_hint,
        )

        # Paredes
        static_mb.add_box((0.0, ceil_h * 0.5, z_min_bound), (half_w * 2.0, ceil_h, 0.22), (0.24, 0.22, 0.22))
        static_mb.add_box((-half_w, ceil_h * 0.5, -3.0), (0.20, ceil_h, 18.0), (0.23, 0.21, 0.20))
        static_mb.add_box((half_w, 0.50, -3.0), (0.20, 1.0, 18.0), (0.23, 0.21, 0.20))
        static_mb.add_box((half_w, 2.65, -3.0), (0.20, 0.70, 18.0), (0.23, 0.21, 0.20))
        static_mb.add_box((half_w, 1.65, -9.2), (0.20, 1.30, 5.6), (0.23, 0.21, 0.20))
        static_mb.add_box((half_w, 1.65, 1.5), (0.20, 1.30, 9.0), (0.23, 0.21, 0.20))
        # Janela azulada
        lamp_mb.add_box((half_w + 0.04, 1.65, -4.7), (0.04, 1.25, 2.2), (0.22, 0.36, 0.62), emissive=1.0)
        static_mb.add_box((half_w - 0.04, 1.65, -4.7), (0.08, 1.28, 0.07), (0.12, 0.09, 0.07))
        static_mb.add_box((half_w - 0.04, 1.65, -4.7), (0.08, 0.07, 2.24), (0.12, 0.09, 0.07))

        # CAMA com cabeceira, colchão, cobertor e travesseiros (posição variada pelo seed)
        bed_x = (-0.35 if (seed % 2 == 0) else 0.35) + float(rng.uniform(-0.10, 0.10))
        bed_z = -6.4 + float(rng.uniform(-0.25, 0.25))
        static_mb.add_box((bed_x, 0.58, bed_z - 1.05), (1.72, 1.16, 0.12), (0.20, 0.13, 0.08))  # cabeceira
        static_mb.add_box((bed_x, 0.28, bed_z), (1.66, 0.34, 2.05), (0.36, 0.34, 0.32))         # colchão
        static_mb.add_box((bed_x, 0.36, bed_z + 0.28), (1.70, 0.24, 1.45), (0.22, 0.26, 0.34))  # cobertor
        static_mb.add_box((bed_x - 0.40, 0.50, bed_z - 0.72), (0.58, 0.12, 0.36), (0.64, 0.64, 0.66))
        static_mb.add_box((bed_x + 0.40, 0.50, bed_z - 0.72), (0.58, 0.12, 0.36), (0.64, 0.64, 0.66))

        # Criado-mudo + abajur + celular vibrando opcional (lado oposto à cama)
        ns_x = 1.05 if bed_x <= 0 else -1.05
        static_mb.add_box((ns_x, 0.30, bed_z - 0.75), (0.52, 0.60, 0.48), (0.20, 0.14, 0.09))
        lamp_mb.add_box((ns_x, 0.84, bed_z - 0.75), (0.24, 0.22, 0.24), (1.0, 0.76, 0.44), emissive=1.0)
        phone_pivot = np.array([ns_x - (0.11 if ns_x > 0 else -0.11), 0.62, bed_z - 0.58], dtype=np.float32)
        phone_mb = MeshBuilder()
        phone_mb.add_box((0.0, 0.0, 0.0), (0.10, 0.02, 0.18), (0.14, 0.16, 0.20))
        phone_mb.add_box((0.0, 0.012, 0.0), (0.08, 0.005, 0.15), (0.45, 0.72, 0.95), emissive=1.0)
        anim_props = [
            AnimatedProp3D(
                name="phone",
                verts=phone_mb.build_array(),
                pivot=phone_pivot,
                supported_actions=("vibrate_object", "light_or_screen_flash"),
                is_emissive=True,
                base_emissive=0.45,
            )
        ]

        anchors = [
            PointLightAnchor(
                pos=np.array([1.05, 1.05, bed_z - 0.75], dtype=np.float32),
                color=(1.0, 0.78, 0.48),
                phase=0.8,
                flicker_mode="dim_bulb",
            ),
            PointLightAnchor(
                pos=np.array([2.0, 1.70, -4.7], dtype=np.float32),
                color=(0.35, 0.52, 0.85),
                phase=1.9,
                flicker_mode="dim_bulb",
            ),
        ]

        eye_target = np.array([half_w - 0.2, 1.65, -4.7], dtype=np.float32)
        if entity != "none":
            eye_target = _instantiate_entity(static_mb, eyes_mb, entity, 1.4, 0.0, -5.0, 0.0, -1.5, (1.0, 0.62, 0.24))

        return BuiltScene3D(
            environment_type="bedroom",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=(entity != "none"),
            default_fog_density=0.052,
            corridor_half_width=2.15,
            prop_anchors={
                "bed": np.array([bed_x, 0.45, bed_z], dtype=np.float32),
                "window": np.array([half_w - 0.1, 1.65, -4.7], dtype=np.float32),
                "lamp": np.array([1.05, 0.84, bed_z - 0.75], dtype=np.float32),
                "phone": phone_pivot,
            },
            animated_props=anim_props,
            is_residential=True,
        )

    @staticmethod
    def _build_bathroom(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
    ) -> BuiltScene3D:
        """Banheiro doméstico: piso quadriculado, gabinete, pia com torneira e espelho com moldura."""
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 2.0, -8.0
        half_w, ceil_h = 1.75, 2.85
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        down_hint = np.array([0.0, -1.0, 0.0], dtype=np.float32)

        # Piso de ladrilho xadrez
        for iz, pz in enumerate(np.arange(z_min_bound, 4.0, 0.50)):
            for ix, px in enumerate(np.arange(-half_w, half_w, 0.50)):
                col = (0.28, 0.30, 0.32) if (ix + iz) % 2 == 0 else (0.16, 0.18, 0.20)
                static_mb.add_quad(
                    np.array([px, 0.0, pz]), np.array([px + 0.49, 0.0, pz]),
                    np.array([px + 0.49, 0.0, pz + 0.49]), np.array([px, 0.0, pz + 0.49]),
                    col, outward_hint=up_hint,
                )
        static_mb.add_quad(
            np.array([-half_w, ceil_h, z_min_bound]), np.array([half_w, ceil_h, z_min_bound]),
            np.array([half_w, ceil_h, 4.0]), np.array([-half_w, ceil_h, 4.0]),
            (0.22, 0.24, 0.26), outward_hint=down_hint,
        )

        # Paredes azulejadas
        wall_z = -5.5
        static_mb.add_box((0.0, ceil_h * 0.5, wall_z), (half_w * 2.0, ceil_h, 0.22), (0.25, 0.28, 0.30))
        static_mb.add_box((-half_w, ceil_h * 0.5, -1.5), (0.20, ceil_h, 13.0), (0.24, 0.27, 0.29))
        static_mb.add_box((half_w, ceil_h * 0.5, -1.5), (0.20, ceil_h, 13.0), (0.24, 0.27, 0.29))

        # Gabinete + Pia branca + Torneira metálica
        sink_z = wall_z + 0.38
        static_mb.add_box((0.0, 0.42, sink_z), (1.15, 0.84, 0.55), (0.20, 0.15, 0.11))
        static_mb.add_box((0.0, 0.86, sink_z), (1.22, 0.07, 0.60), (0.64, 0.66, 0.68))  # tampo
        static_mb.add_box((0.0, 0.94, sink_z + 0.04), (0.56, 0.12, 0.40), (0.72, 0.74, 0.76))  # cuba
        static_mb.add_box((0.0, 1.00, sink_z - 0.16), (0.06, 0.18, 0.08), (0.58, 0.60, 0.64))  # torneira

        # Espelho emoldurado acima da pia + arandela de banheiro
        static_mb.add_box((0.0, 1.62, wall_z + 0.12), (1.06, 0.96, 0.05), (0.14, 0.11, 0.09))
        lamp_mb.add_box((0.0, 1.62, wall_z + 0.15), (0.94, 0.84, 0.02), (0.28, 0.34, 0.42), emissive=1.0)
        lamp_mb.add_box((0.0, 2.24, wall_z + 0.20), (0.72, 0.08, 0.10), (0.86, 0.94, 1.0), emissive=1.0)

        anchors = [
            PointLightAnchor(
                pos=np.array([0.0, 2.15, wall_z + 0.45], dtype=np.float32),
                color=(0.86, 0.92, 1.0),
                phase=1.2,
                flicker_mode="fluorescent",
            )
        ]
        eye_target = np.array([0.0, 1.62, wall_z + 0.25], dtype=np.float32)
        if entity != "none":
            eye_target = _instantiate_entity(static_mb, eyes_mb, entity, 0.45, 0.0, -3.2, 0.0, -0.5, (0.95, 0.95, 1.0))

        return BuiltScene3D(
            environment_type="bathroom",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=(entity != "none"),
            default_fog_density=0.050,
            corridor_half_width=1.40,
            prop_anchors={
                "mirror": np.array([0.0, 1.62, wall_z + 0.16], dtype=np.float32),
                "sink": np.array([0.0, 0.92, sink_z], dtype=np.float32),
            },
            is_residential=True,
        )

    @staticmethod
    def _build_porch_night(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
    ) -> BuiltScene3D:
        """Varanda noturna residencial: deck de madeira, guarda-corpo, luz de varanda e quintal escuro."""
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 2.0, -40.0
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        # Deck da varanda (z de -2.5 até +4.0)
        for px in np.arange(-3.2, 3.2, 0.35):
            static_mb.add_quad(
                np.array([px, 0.0, -2.5]), np.array([px + 0.33, 0.0, -2.5]),
                np.array([px + 0.33, 0.0, 4.0]), np.array([px, 0.0, 4.0]),
                (0.22, 0.15, 0.10), outward_hint=up_hint,
            )
        # Guarda-corpo e pilares da varanda
        for sx in (-2.9, 2.9):
            static_mb.add_box((sx, 1.45, -2.35), (0.16, 2.9, 0.16), (0.28, 0.26, 0.24))
        static_mb.add_box((-1.8, 0.85, -2.35), (2.2, 0.08, 0.10), (0.28, 0.26, 0.24))
        static_mb.add_box((1.8, 0.85, -2.35), (2.2, 0.08, 0.10), (0.28, 0.26, 0.24))
        # Quintal escuro e pinheiros além da varanda
        static_mb.add_quad(
            np.array([-22.0, -0.25, z_min_bound]), np.array([22.0, -0.25, z_min_bound]),
            np.array([22.0, -0.25, -2.5]), np.array([-22.0, -0.25, -2.5]),
            (0.08, 0.12, 0.08), outward_hint=up_hint,
        )
        for _ in range(36):
            tz = float(rng.uniform(-34.0, -5.5))
            tx = float(rng.uniform(-14.0, 14.0))
            if abs(tx) < 2.2 and tz > -16.0:
                continue
            _add_pine_tree(static_mb, tx, -0.25, tz, float(rng.uniform(0.95, 1.45)), rng)

        lamp_mb.add_box((0.0, 2.65, -2.1), (0.18, 0.16, 0.18), (1.0, 0.78, 0.44), emissive=1.0)
        anchors = [
            PointLightAnchor(
                pos=np.array([0.0, 2.50, -2.0], dtype=np.float32),
                color=(1.0, 0.78, 0.46),
                phase=0.5,
                flicker_mode="dim_bulb",
            )
        ]

        ent_z = -10.5
        eye_target = np.array([0.0, 1.65, ent_z], dtype=np.float32)
        if entity != "none":
            eye_target = _instantiate_entity(static_mb, eyes_mb, entity, 1.2, -0.25, ent_z, 0.0, 0.0, (1.0, 0.56, 0.16))

        return BuiltScene3D(
            environment_type="porch_night",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=(entity != "none"),
            default_fog_density=0.056,
            corridor_half_width=2.7,
            prop_anchors={
                "porch": np.array([0.0, 1.0, -2.35], dtype=np.float32),
                "tree": np.array([3.2, 1.5, -10.0], dtype=np.float32),
            },
            is_residential=True,
        )

    @staticmethod
    def _build_kitchen(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
        prop_action: str = "",
    ) -> BuiltScene3D:
        """Cozinha residencial modular: bancada central, banquetas, armários e caneca animada (`slide_object`)."""
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()
        anim_props: list[AnimatedProp3D] = []

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 2.6, -11.0
        half_w, ceil_h = 2.75, 2.95
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        down_hint = np.array([0.0, -1.0, 0.0], dtype=np.float32)

        # Piso de ladrilho xadrez quente
        for iz, pz in enumerate(np.arange(z_min_bound, 6.0, 0.55)):
            for ix, px in enumerate(np.arange(-half_w, half_w, 0.55)):
                sh = float(rng.uniform(-0.01, 0.01))
                col = (0.30 + sh, 0.28 + sh, 0.25 + sh) if (ix + iz) % 2 == 0 else (0.17 + sh, 0.16 + sh, 0.15 + sh)
                static_mb.add_quad(
                    np.array([px, 0.0, pz]), np.array([px + 0.54, 0.0, pz]),
                    np.array([px + 0.54, 0.0, pz + 0.54]), np.array([px, 0.0, pz + 0.54]),
                    col, outward_hint=up_hint,
                )
        static_mb.add_quad(
            np.array([-half_w, ceil_h, z_min_bound]), np.array([half_w, ceil_h, z_min_bound]),
            np.array([half_w, ceil_h, 6.0]), np.array([-half_w, ceil_h, 6.0]),
            (0.22, 0.20, 0.19), outward_hint=down_hint,
        )

        # Paredes + janela azulada à esquerda
        static_mb.add_box((0.0, ceil_h * 0.5, z_min_bound), (half_w * 2.0, ceil_h, 0.22), (0.26, 0.24, 0.22))
        static_mb.add_box((half_w, ceil_h * 0.5, -2.5), (0.20, ceil_h, 17.5), (0.25, 0.23, 0.21))
        static_mb.add_box((-half_w, 0.55, -2.5), (0.20, 1.10, 17.5), (0.24, 0.22, 0.20))
        static_mb.add_box((-half_w, 2.65, -2.5), (0.20, 0.65, 17.5), (0.24, 0.22, 0.20))
        static_mb.add_box((-half_w, 1.72, -9.2), (0.20, 1.25, 4.2), (0.24, 0.22, 0.20))
        static_mb.add_box((-half_w, 1.72, 1.6), (0.20, 1.25, 8.2), (0.24, 0.22, 0.20))
        lamp_mb.add_box((-half_w - 0.04, 1.72, -5.5), (0.04, 1.18, 2.2), (0.20, 0.34, 0.58), emissive=1.0)

        # Armários de fundo + geladeira
        static_mb.add_box((-0.6, 0.45, z_min_bound + 0.45), (3.2, 0.90, 0.72), (0.20, 0.15, 0.11))
        static_mb.add_box((-0.6, 2.25, z_min_bound + 0.32), (3.2, 0.78, 0.45), (0.22, 0.16, 0.12))
        static_mb.add_box((1.75, 1.02, z_min_bound + 0.50), (0.95, 2.04, 0.82), (0.64, 0.66, 0.68))

        # Bancada / Ilha central da cozinha em z = -6.2 (tampo em y = 0.92)
        counter_z = -6.2
        static_mb.add_box((0.0, 0.43, counter_z), (2.40, 0.86, 0.78), (0.24, 0.18, 0.14))
        static_mb.add_box((0.0, 0.89, counter_z), (2.52, 0.07, 0.88), (0.48, 0.46, 0.44))
        for sx in (-0.75, 0.0, 0.75):
            static_mb.add_box((sx, 0.31, counter_z + 0.62), (0.10, 0.62, 0.10), (0.15, 0.13, 0.12))
            static_mb.add_box((sx, 0.63, counter_z + 0.62), (0.36, 0.07, 0.36), (0.26, 0.19, 0.13))

        # Caneca / Copo animado sobre a bancada (`slide_object` ou `vibrate_object`)
        cup_pivot = np.array([-0.24, 1.00, counter_z + 0.10], dtype=np.float32)
        cup_mb = MeshBuilder()
        cup_mb.add_cone_frustum((0.0, -0.075, 0.0), 0.06, 0.072, 0.16, 7, (0.82, 0.80, 0.76))
        cup_mb.add_box((0.075, -0.005, 0.0), (0.04, 0.08, 0.02), (0.82, 0.80, 0.76))
        anim_props.append(
            AnimatedProp3D(
                name="cup",
                verts=cup_mb.build_array(),
                pivot=cup_pivot,
                supported_actions=("slide_object", "vibrate_object"),
                slide_axis=(1.0, 0.0, 0.0),
            )
        )

        # Luminária pendente quente sobre a bancada
        static_mb.add_box((0.0, 2.66, counter_z), (0.04, 0.58, 0.04), (0.14, 0.12, 0.10))
        lamp_mb.add_box((0.0, 2.34, counter_z), (0.38, 0.14, 0.38), (1.0, 0.82, 0.50), emissive=1.0)
        anchors = [
            PointLightAnchor(
                pos=np.array([0.0, 2.22, counter_z], dtype=np.float32),
                color=(1.0, 0.80, 0.52),
                phase=0.5,
                flicker_mode="dim_bulb",
            ),
            PointLightAnchor(
                pos=np.array([-2.1, 1.75, -5.5], dtype=np.float32),
                color=(0.35, 0.52, 0.85),
                phase=1.8,
                flicker_mode="dim_bulb",
            ),
        ]

        eye_target = np.array([0.0, 1.35, -8.5], dtype=np.float32)
        if entity != "none":
            eye_target = _instantiate_entity(static_mb, eyes_mb, entity, -0.8, 0.0, -8.8, 0.0, -2.0, (1.0, 0.65, 0.25))

        return BuiltScene3D(
            environment_type="kitchen",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=(entity != "none"),
            default_fog_density=0.048,
            corridor_half_width=2.35,
            prop_anchors={
                "counter": np.array([0.0, 0.93, counter_z], dtype=np.float32),
                "cup": cup_pivot,
                "table_object": cup_pivot,
                "window": np.array([-half_w + 0.1, 1.72, -5.5], dtype=np.float32),
                "lamp": np.array([0.0, 2.34, counter_z], dtype=np.float32),
            },
            animated_props=anim_props,
            is_residential=True,
        )

    @staticmethod
    def _build_campsite_night(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
        prop_action: str = "",
    ) -> BuiltScene3D:
        """Acampamento noturno na clareira: barraca, fogueira emissiva animada, bancos de tronco e pinheiros ao redor."""
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()
        anim_props: list[AnimatedProp3D] = []

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 3.5, -42.0
        camp_z = -6.2
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)

        xs = np.linspace(-28.0, 28.0, 36)
        zs = np.linspace(z_min_bound, 12.0, 42)
        grid = np.zeros((len(zs), len(xs), 3), dtype=np.float32)
        for iz, zv in enumerate(zs):
            for ix, xv in enumerate(xs):
                dist_c = math.hypot(float(xv), float(zv - camp_z))
                hill = max(0.0, (dist_c - 5.5) * 0.09) * (0.6 + 0.4 * math.sin(float(xv) * 0.25 + float(zv) * 0.18))
                grid[iz, ix] = [xv, hill, zv]

        for iz in range(len(zs) - 1):
            for ix in range(len(xs) - 1):
                p00, p10 = grid[iz, ix], grid[iz, ix + 1]
                p01, p11 = grid[iz + 1, ix], grid[iz + 1, ix + 1]
                cx = float((p00[0] + p10[0] + p01[0] + p11[0]) * 0.25)
                cz = float((p00[2] + p10[2] + p01[2] + p11[2]) * 0.25)
                sh = float(rng.uniform(-0.012, 0.012))
                if math.hypot(cx, cz - camp_z) < 4.5:
                    col = (0.20 + sh, 0.15 + sh, 0.11 + sh)
                else:
                    col = (0.10 + sh, 0.16 + sh, 0.10 + sh)
                static_mb.add_triangle(p00, p01, p11, col, outward_hint=up_hint)
                static_mb.add_triangle(p00, p11, p10, col, outward_hint=up_hint)

        # Barraca triangular low-poly à esquerda
        tent_x, tent_z = -2.35, camp_z - 1.4
        static_mb.add_box((tent_x, 0.65, tent_z), (1.95, 1.30, 2.60), (0.24, 0.34, 0.26), yaw=0.35, tilt_x=0.04)
        static_mb.add_box((tent_x + 0.15, 0.45, tent_z + 1.15), (0.85, 0.82, 0.12), (0.06, 0.06, 0.07), yaw=0.35)
        lamp_mb.add_box((tent_x + 0.12, 0.38, tent_z + 0.85), (0.14, 0.22, 0.14), (1.0, 0.72, 0.32), emissive=1.0)

        # Fogueira central com pedras, toras cruzadas e chamas em `AnimatedProp3D`
        fire_pivot = np.array([0.0, 0.12, camp_z], dtype=np.float32)
        for k in range(8):
            ang = k * (math.tau / 8.0)
            static_mb.add_box((math.cos(ang) * 0.56, 0.10, camp_z + math.sin(ang) * 0.56), (0.22, 0.18, 0.22), (0.24, 0.24, 0.26), yaw=ang)
        static_mb.add_box((0.0, 0.12, camp_z), (0.82, 0.12, 0.14), (0.22, 0.14, 0.09), yaw=0.6)
        static_mb.add_box((0.0, 0.12, camp_z), (0.82, 0.12, 0.14), (0.20, 0.12, 0.08), yaw=-0.6)
        lamp_mb.add_box((0.0, 0.14, camp_z), (0.44, 0.08, 0.44), (1.0, 0.36, 0.08), emissive=1.0)

        flame_mb = MeshBuilder()
        flame_mb.add_cone_frustum((0.0, 0.0, 0.0), 0.24, 0.0, 0.62, 5, (1.0, 0.56, 0.14), emissive=1.0)
        flame_mb.add_cone_frustum((-0.11, 0.0, 0.06), 0.14, 0.0, 0.42, 4, (1.0, 0.78, 0.22), emissive=1.0)
        anim_props.append(
            AnimatedProp3D(
                name="campfire",
                verts=flame_mb.build_array(),
                pivot=fire_pivot,
                supported_actions=("light_or_screen_flash",),
                is_emissive=True,
                base_emissive=1.05,
            )
        )

        # Banco de tronco ao lado da fogueira
        static_mb.add_box((1.95, 0.24, camp_z), (0.42, 0.44, 2.2), (0.22, 0.15, 0.10), yaw=-0.25)

        # Pinheiros densos ao redor da clareira
        trees = 0
        while trees < 95:
            tx = float(rng.uniform(-22.0, 22.0))
            tz = float(rng.uniform(z_min_bound + 2.0, 7.0))
            if math.hypot(tx, tz - camp_z) < 4.7:
                continue
            if abs(tx) < 2.2 and tz > camp_z - 2.0:
                continue
            _add_pine_tree(static_mb, tx, 0.15, tz, float(rng.uniform(0.95, 1.55)), rng)
            trees += 1

        anchors = [
            PointLightAnchor(
                pos=np.array([0.0, 0.78, camp_z], dtype=np.float32),
                color=(1.0, 0.56, 0.22),
                phase=0.2,
                flicker_mode="dim_bulb",
            ),
            PointLightAnchor(
                pos=np.array([tent_x + 0.2, 0.70, tent_z + 1.0], dtype=np.float32),
                color=(1.0, 0.74, 0.36),
                phase=1.3,
                flicker_mode="dim_bulb",
            ),
        ]

        ent_z = camp_z - 6.8
        eye_target = np.array([1.2, 1.75, ent_z], dtype=np.float32)
        if entity != "none":
            eye_target = _instantiate_entity(static_mb, eyes_mb, entity, 1.4, 0.0, ent_z, 0.0, camp_z, (1.0, 0.56, 0.16))

        return BuiltScene3D(
            environment_type="campsite_night",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=(entity != "none"),
            default_fog_density=0.058,
            corridor_half_width=9.5,
            prop_anchors={
                "campfire": fire_pivot,
                "tent": np.array([tent_x, 0.65, tent_z], dtype=np.float32),
                "tree": np.array([4.8, 1.6, camp_z - 5.5], dtype=np.float32),
            },
            animated_props=anim_props,
            is_residential=False,
        )

    @staticmethod
    def _build_underground_garage(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
        prop_action: str = "",
        allow_exit_sign: bool = False,
    ) -> BuiltScene3D:
        """Estacionamento subterrâneo comercial: pilares com faixas de alerta, carros estacionados, faróis piscando e EXIT."""
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()
        anim_props: list[AnimatedProp3D] = []

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 3.5, -42.0
        half_w, ceil_h = 6.2, 3.25
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        down_hint = np.array([0.0, -1.0, 0.0], dtype=np.float32)

        for z0 in np.arange(z_min_bound, 10.0, 4.0):
            z1 = float(z0 + 4.0)
            sh = float(rng.uniform(-0.01, 0.01))
            static_mb.add_quad(
                np.array([-half_w, 0.0, z0]), np.array([half_w, 0.0, z0]),
                np.array([half_w, 0.0, z1]), np.array([-half_w, 0.0, z1]),
                (0.14 + sh, 0.15 + sh, 0.16 + sh), outward_hint=up_hint,
            )
            static_mb.add_quad(
                np.array([-half_w, ceil_h, z0]), np.array([half_w, ceil_h, z0]),
                np.array([half_w, ceil_h, z1]), np.array([-half_w, ceil_h, z1]),
                (0.11, 0.12, 0.14), outward_hint=down_hint,
            )
        static_mb.add_box((-half_w, ceil_h * 0.5, -18.0), (0.25, ceil_h, 54.0), (0.17, 0.18, 0.20))
        static_mb.add_box((half_w, ceil_h * 0.5, -18.0), (0.25, ceil_h, 54.0), (0.17, 0.18, 0.20))
        static_mb.add_box((0.0, ceil_h * 0.5, z_min_bound), (half_w * 2.0, ceil_h, 0.30), (0.16, 0.17, 0.19))

        # Pilares com faixa amarela de garagem + fluorescentes
        anchors: list[PointLightAnchor] = []
        for idx_p, pz in enumerate((-4.0, -13.0, -22.0, -31.0)):
            for sx in (-3.6, 3.6):
                static_mb.add_box((sx, ceil_h * 0.5, pz), (0.65, ceil_h, 0.65), (0.24, 0.25, 0.27))
                static_mb.add_box((sx, 0.85, pz), (0.68, 0.28, 0.68), (0.68, 0.54, 0.12))
            lamp_mb.add_box((0.0, ceil_h - 0.08, pz), (1.95, 0.06, 0.22), (0.86, 0.96, 0.92), emissive=1.0)
            anchors.append(
                PointLightAnchor(
                    pos=np.array([0.0, ceil_h - 0.28, pz], dtype=np.float32),
                    color=(0.82, 0.94, 0.92),
                    phase=idx_p * 1.4,
                    flicker_mode="fluorescent",
                )
            )

        # Placa EXIT permitida somente em commercial_hallway / night_shift_facility
        if allow_exit_sign:
            lamp_mb.add_box((0.0, 2.55, -21.6), (0.66, 0.22, 0.08), (1.0, 0.14, 0.12), emissive=1.0)

        # Carros estacionados + carro principal com faróis animados (`light_or_screen_flash`)
        _add_parked_car(static_mb, lamp_mb, 3.8, 0.0, -18.0, yaw=0.2)
        _add_parked_car(static_mb, lamp_mb, -4.1, 0.0, -27.5, yaw=-0.15)
        car_x, car_z = -2.0, -8.5
        _add_parked_car(static_mb, lamp_mb, car_x, 0.0, car_z, yaw=math.pi)
        hl_pivot = np.array([car_x, 0.54, car_z + 2.08], dtype=np.float32)
        hl_mb = MeshBuilder()
        hl_mb.add_box((-0.62, 0.0, 0.0), (0.36, 0.22, 0.06), (1.0, 0.94, 0.74), emissive=1.0)
        hl_mb.add_box((0.62, 0.0, 0.0), (0.36, 0.22, 0.06), (1.0, 0.94, 0.74), emissive=1.0)
        anim_props.append(
            AnimatedProp3D(
                name="headlights",
                verts=hl_mb.build_array(),
                pivot=hl_pivot,
                supported_actions=("light_or_screen_flash",),
                is_emissive=True,
                base_emissive=0.45,
            )
        )

        eye_target = np.array([2.2, 1.65, -24.0], dtype=np.float32)
        if entity != "none":
            eye_target = _instantiate_entity(static_mb, eyes_mb, entity, 2.2, 0.0, -20.0, 0.0, -2.0, (1.0, 0.40, 0.25))

        return BuiltScene3D(
            environment_type="underground_garage",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=(entity != "none"),
            default_fog_density=0.052,
            corridor_half_width=5.4,
            prop_anchors={
                "car": np.array([car_x, 0.85, car_z], dtype=np.float32),
                "headlights": hl_pivot,
            },
            animated_props=anim_props,
            is_residential=False,
        )

    @staticmethod
    def _build_security_room(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
        prop_action: str = "",
        allow_exit_sign: bool = True,
    ) -> BuiltScene3D:
        """Sala de vigilância noturna: mesa metálica, 3 monitores CFTV (`light_or_screen_flash`) e telefone (`vibrate_object`)."""
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()
        anim_props: list[AnimatedProp3D] = []

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 2.4, -8.5
        half_w, ceil_h = 2.65, 2.85
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        down_hint = np.array([0.0, -1.0, 0.0], dtype=np.float32)

        for iz, pz in enumerate(np.arange(z_min_bound, 5.0, 0.65)):
            for ix, px in enumerate(np.arange(-half_w, half_w, 0.65)):
                col = (0.16, 0.17, 0.19) if (ix + iz) % 2 == 0 else (0.12, 0.13, 0.15)
                static_mb.add_quad(
                    np.array([px, 0.0, pz]), np.array([px + 0.64, 0.0, pz]),
                    np.array([px + 0.64, 0.0, pz + 0.64]), np.array([px, 0.0, pz + 0.64]),
                    col, outward_hint=up_hint,
                )
        static_mb.add_quad(
            np.array([-half_w, ceil_h, z_min_bound]), np.array([half_w, ceil_h, z_min_bound]),
            np.array([half_w, ceil_h, 5.0]), np.array([-half_w, ceil_h, 5.0]),
            (0.14, 0.15, 0.17), outward_hint=down_hint,
        )

        # Paredes + janela de vidro de guarita à esquerda + placa EXIT na porta direita
        static_mb.add_box((0.0, ceil_h * 0.5, z_min_bound), (half_w * 2.0, ceil_h, 0.22), (0.18, 0.19, 0.21))
        static_mb.add_box((half_w, ceil_h * 0.5, -2.0), (0.20, ceil_h, 15.0), (0.18, 0.19, 0.21))
        static_mb.add_box((-half_w, 0.50, -2.0), (0.20, 1.0, 15.0), (0.18, 0.19, 0.21))
        static_mb.add_box((-half_w, 2.55, -2.0), (0.20, 0.60, 15.0), (0.18, 0.19, 0.21))
        lamp_mb.add_box((-half_w + 0.02, 1.62, -5.2), (0.04, 1.24, 3.2), (0.08, 0.14, 0.18), emissive=0.45)
        if allow_exit_sign:
            lamp_mb.add_box((half_w - 0.12, 2.38, -5.5), (0.06, 0.18, 0.52), (1.0, 0.14, 0.12), emissive=1.0)

        # Mesa longa de monitoramento (z = -6.2)
        desk_z = -6.2
        static_mb.add_box((0.0, 0.37, desk_z), (2.75, 0.74, 0.85), (0.15, 0.16, 0.18))
        static_mb.add_box((0.0, 0.76, desk_z), (2.82, 0.06, 0.92), (0.22, 0.24, 0.26))
        static_mb.add_box((0.0, 0.35, desk_z + 1.05), (0.55, 0.65, 0.55), (0.10, 0.11, 0.13))

        # 3 Monitores CFTV + Telas emissivas em `AnimatedProp3D` (`light_or_screen_flash`)
        mon_mb = MeshBuilder()
        for mx in (-0.78, 0.0, 0.78):
            static_mb.add_box((mx, 1.05, desk_z - 0.16), (0.64, 0.48, 0.34), (0.12, 0.13, 0.15))
            mon_mb.add_box((mx, 0.0, 0.0), (0.54, 0.38, 0.03), (0.48, 0.88, 0.92), emissive=1.0)
        mon_pivot = np.array([0.0, 1.05, desk_z + 0.02], dtype=np.float32)
        anim_props.append(
            AnimatedProp3D(
                name="monitor",
                verts=mon_mb.build_array(),
                pivot=mon_pivot,
                supported_actions=("light_or_screen_flash",),
                is_emissive=True,
                base_emissive=0.72,
            )
        )

        # Telefone na mesa (`vibrate_object`)
        phone_pivot = np.array([1.10, 0.83, desk_z + 0.14], dtype=np.float32)
        ph_mb = MeshBuilder()
        ph_mb.add_box((0.0, 0.0, 0.0), (0.22, 0.08, 0.24), (0.10, 0.10, 0.12))
        anim_props.append(
            AnimatedProp3D(
                name="phone",
                verts=ph_mb.build_array(),
                pivot=phone_pivot,
                supported_actions=("vibrate_object",),
            )
        )

        anchors = [
            PointLightAnchor(
                pos=np.array([0.0, 1.25, desk_z + 0.35], dtype=np.float32),
                color=(0.45, 0.85, 0.92),
                phase=0.4,
                flicker_mode="fluorescent",
            ),
            PointLightAnchor(
                pos=np.array([0.0, 2.55, -3.2], dtype=np.float32),
                color=(0.80, 0.92, 0.88),
                phase=1.9,
                flicker_mode="fluorescent",
            ),
        ]

        eye_target = np.array([-half_w - 0.4, 1.65, -5.2], dtype=np.float32)
        if entity != "none":
            eye_target = _instantiate_entity(static_mb, eyes_mb, entity, -2.0, 0.0, -5.2, 0.0, -2.0, (1.0, 0.56, 0.20))

        return BuiltScene3D(
            environment_type="security_room",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=(entity != "none"),
            default_fog_density=0.048,
            corridor_half_width=2.20,
            prop_anchors={
                "monitor": mon_pivot,
                "desk": np.array([0.0, 0.80, desk_z], dtype=np.float32),
                "phone": phone_pivot,
                "window": np.array([-half_w + 0.1, 1.62, -5.2], dtype=np.float32),
            },
            animated_props=anim_props,
            is_residential=False,
        )

    @staticmethod
    def _build_attic_or_storage(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
        prop_action: str = "",
    ) -> BuiltScene3D:
        """Sótão/depósito residencial: caibros inclinados, lâmpada pendente oscilando, pilha de caixas e cadeira de balanço."""
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 2.6, -10.5
        half_w, ceil_h = 2.65, 2.85
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        down_hint = np.array([0.0, -1.0, 0.0], dtype=np.float32)

        for pz in np.arange(z_min_bound, 5.0, 2.0):
            for px in np.arange(-half_w, half_w, 0.36):
                sh = float(rng.uniform(-0.015, 0.015))
                static_mb.add_quad(
                    np.array([px + 0.01, 0.0, pz]), np.array([px + 0.35, 0.0, pz]),
                    np.array([px + 0.35, 0.0, pz + 1.98]), np.array([px + 0.01, 0.0, pz + 1.98]),
                    (0.20 + sh, 0.14 + sh * 0.7, 0.09 + sh * 0.5), outward_hint=up_hint,
                )
        static_mb.add_quad(
            np.array([-half_w, ceil_h, z_min_bound]), np.array([half_w, ceil_h, z_min_bound]),
            np.array([half_w, ceil_h, 5.0]), np.array([-half_w, ceil_h, 5.0]),
            (0.14, 0.11, 0.09), outward_hint=down_hint,
        )
        # Paredes baixas + caibros transversais de sótão
        static_mb.add_box((0.0, ceil_h * 0.5, z_min_bound), (half_w * 2.0, ceil_h, 0.22), (0.18, 0.14, 0.11))
        static_mb.add_box((-half_w, ceil_h * 0.5, -2.5), (0.20, ceil_h, 16.0), (0.17, 0.13, 0.10))
        static_mb.add_box((half_w, ceil_h * 0.5, -2.5), (0.20, ceil_h, 16.0), (0.17, 0.13, 0.10))
        for rz in (-2.0, -5.0, -8.0):
            static_mb.add_box((0.0, ceil_h - 0.12, rz), (half_w * 2.0, 0.16, 0.16), (0.14, 0.10, 0.07))

        # Props modulares via PropFactory3D
        bulb_act = prop_action if prop_action == "swing_or_rock" else "swing_or_rock"
        box_act = prop_action if prop_action in ("topple_fall", "vibrate_shake") else "idle_subtle"
        chair_act = prop_action if prop_action == "swing_or_rock" else "idle_subtle"

        bulb_prop = PropFactory3D.create("ceiling_pull_bulb", pivot=(0.0, ceil_h - 0.02, -5.0), action=bulb_act, seed=seed)
        box_prop = PropFactory3D.create("cardboard_box_stack", pivot=(-0.95, 0.0, -6.2), action=box_act, seed=seed + 1)
        chair_prop = PropFactory3D.create("rocking_chair", pivot=(1.25, 0.0, -6.6), yaw=-0.4, action=chair_act, seed=seed + 2)

        anchors = [
            PointLightAnchor(
                pos=np.array([0.0, 1.95, -5.0], dtype=np.float32),
                color=(1.0, 0.78, 0.44),
                phase=0.3,
                flicker_mode="dim_bulb",
            )
        ]

        eye_target = np.array([1.2, 1.95, -7.8], dtype=np.float32)
        if entity != "none":
            eye_target = _instantiate_entity(static_mb, eyes_mb, entity, 1.0, 0.0, -7.8, 0.0, -2.0, (1.0, 0.65, 0.25))

        return BuiltScene3D(
            environment_type="attic_or_storage",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=(entity != "none"),
            default_fog_density=0.056,
            corridor_half_width=2.25,
            prop_anchors={
                "boxes": np.array([-0.95, 0.55, -6.2], dtype=np.float32),
                "bulb": np.array([0.0, 2.05, -5.0], dtype=np.float32),
                "chair": np.array([1.25, 0.65, -6.6], dtype=np.float32),
            },
            scene_props=[bulb_prop, box_prop, chair_prop],
            is_residential=True,
        )

    @staticmethod
    def _build_backyard_firepit(
        entity: str,
        lighting_mood: str,
        camera_action: str,
        duration_sec: float,
        seed: int,
        prop_action: str = "",
    ) -> BuiltScene3D:
        """Quintal noturno cercado com fogueira, cerca de madeira, tronco e árvores ao fundo."""
        rng = np.random.default_rng(seed)
        static_mb = MeshBuilder()
        lamp_mb = MeshBuilder()
        eyes_mb = MeshBuilder()

        def path_fn(z: float) -> tuple[float, float]:
            return 0.0, 0.0

        z_start, z_min_bound = 3.2, -30.0
        pit_z = -6.0
        up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        static_mb.add_quad(
            np.array([-16.0, 0.0, z_min_bound]), np.array([16.0, 0.0, z_min_bound]),
            np.array([16.0, 0.0, 8.0]), np.array([-16.0, 0.0, 8.0]),
            (0.10, 0.14, 0.09), outward_hint=up_hint,
        )

        fence_l = PropFactory3D.create("wooden_fence", pivot=(-3.4, 0.0, -7.5), yaw=0.25)
        fence_r = PropFactory3D.create("wooden_fence", pivot=(3.4, 0.0, -7.5), yaw=-0.25)
        fire_prop = PropFactory3D.create("campfire", pivot=(0.0, 0.0, pit_z), action=prop_action or "idle_subtle")
        log_prop = PropFactory3D.create("fallen_log", pivot=(1.8, 0.0, pit_z + 0.3), yaw=1.15)

        for _ in range(28):
            tx = float(rng.uniform(-13.0, 13.0))
            tz = float(rng.uniform(z_min_bound + 2.0, -10.5))
            _add_pine_tree(static_mb, tx, 0.0, tz, float(rng.uniform(0.95, 1.45)), rng)

        anchors = [
            PointLightAnchor(
                pos=np.array([0.0, 0.85, pit_z], dtype=np.float32),
                color=(1.0, 0.56, 0.22),
                phase=0.4,
                flicker_mode="dim_bulb",
            )
        ]

        eye_target = np.array([1.2, 1.65, -12.0], dtype=np.float32)
        if entity != "none":
            eye_target = _instantiate_entity(static_mb, eyes_mb, entity, 1.4, 0.0, -12.0, 0.0, pit_z, (1.0, 0.58, 0.18))

        return BuiltScene3D(
            environment_type="backyard_firepit",
            static_verts=static_mb.build_array(),
            lamp_verts=lamp_mb.build_array(),
            eyes_verts=eyes_mb.build_array(),
            light_anchors=anchors,
            path_fn=path_fn,
            z_start=z_start,
            z_min_bound=z_min_bound,
            entity_target=eye_target,
            has_entity=(entity != "none"),
            default_fog_density=0.055,
            corridor_half_width=5.5,
            prop_anchors={
                "campfire": np.array([0.0, 0.35, pit_z], dtype=np.float32),
                "fence": np.array([0.0, 0.75, -8.5], dtype=np.float32),
            },
            scene_props=[fence_l, fence_r, fire_prop, log_prop],
            is_residential=True,
        )


def _add_parked_car(static_mb: MeshBuilder, lamp_mb: MeshBuilder, x: float, y: float, z: float, yaw: float = 0.0) -> None:
    """Instancia um sedã low-poly estacionado à margem da estrada/mata, respeitando `yaw` nas luzes/rodas."""
    body_col = (0.16, 0.18, 0.22)
    glass_col = (0.08, 0.10, 0.14)
    wheel_col = (0.06, 0.06, 0.07)
    cy, sy = math.cos(yaw), math.sin(yaw)

    def _wpos(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        return (x + lx * cy + lz * sy, y + ly, z - lx * sy + lz * cy)

    static_mb.add_box(_wpos(0.0, 0.52, 0.0), (1.76, 0.62, 4.10), body_col, yaw=yaw)
    static_mb.add_box(_wpos(0.0, 1.04, 0.15), (1.48, 0.52, 2.05), glass_col, yaw=yaw)
    for wx in (-0.82, 0.82):
        for wz in (-1.28, 1.28):
            static_mb.add_box(_wpos(wx, 0.26, wz), (0.22, 0.52, 0.52), wheel_col, yaw=yaw)
    # Lanternas traseiras vermelhas (+2.06) e faróis âmbar (-2.06)
    lamp_mb.add_box(_wpos(-0.62, 0.56, 2.06), (0.28, 0.14, 0.04), (0.95, 0.16, 0.14), yaw=yaw, emissive=1.0)
    lamp_mb.add_box(_wpos(0.62, 0.56, 2.06), (0.28, 0.14, 0.04), (0.95, 0.16, 0.14), yaw=yaw, emissive=1.0)
    lamp_mb.add_box(_wpos(-0.62, 0.54, -2.06), (0.28, 0.16, 0.04), (1.0, 0.88, 0.64), yaw=yaw, emissive=1.0)
    lamp_mb.add_box(_wpos(0.62, 0.54, -2.06), (0.28, 0.16, 0.04), (1.0, 0.88, 0.64), yaw=yaw, emissive=1.0)


# ==============================================================================
# CÂMERA POV DETERMINÍSTICA & ILUMINAÇÃO
# ==============================================================================

def _evaluate_camera_pose(
    t: float,
    duration_sec: float,
    scene: BuiltScene3D,
    camera_action: str,
    base_fov: float,
) -> dict[str, object]:
    """Calcula câmera POV determinística exclusivamente a partir do tempo `t`."""
    dur = max(0.5, duration_sec)
    prog = max(0.0, min(1.0, t / dur))

    end_z = _compute_camera_end_z(camera_action, dur, scene.z_start, scene.z_min_bound)
    if camera_action == "walk_forward":
        z_pos = scene.z_start + (end_z - scene.z_start) * prog
        step_freq, bob_amp, roll_amp = 7.2, 0.060, 0.018
    elif camera_action == "panic_run":
        z_pos = scene.z_start + (end_z - scene.z_start) * prog
        step_freq, bob_amp, roll_amp = 13.5, 0.105, 0.045
    elif camera_action == "creep_zoom":
        eased = _smoothstep(0.0, 1.0, prog)
        z_pos = scene.z_start + (end_z - scene.z_start) * eased
        step_freq, bob_amp, roll_amp = 4.4, 0.025, 0.008
    else:  # look_around
        z_pos = scene.z_start + (end_z - scene.z_start) * _smoothstep(0.0, 0.85, prog)
        step_freq, bob_amp, roll_amp = 4.8, 0.028 * (1.0 - prog), 0.010

    px, gy = scene.path_fn(z_pos)
    bob_y = abs(math.sin(t * step_freq)) * bob_amp + math.sin(t * 1.9) * 0.010
    bob_x = math.cos(t * step_freq * 0.5) * (bob_amp * 0.48)
    roll = math.sin(t * step_freq * 0.5) * roll_amp

    if camera_action == "panic_run":
        roll += math.sin(t * 27.0) * 0.022

    eye = np.array([px + bob_x, gy + 1.66 + bob_y, z_pos], dtype=np.float32)

    look_z = z_pos - 6.0
    lx, ly = scene.path_fn(look_z)
    ahead_vec = np.array([lx, ly + 1.50, look_z], dtype=np.float32) - eye
    base_yaw = math.atan2(-float(ahead_vec[0]), -float(ahead_vec[2]))
    base_pitch = math.atan2(float(ahead_vec[1]), max(0.1, math.hypot(float(ahead_vec[0]), float(ahead_vec[2]))))

    to_ent = scene.entity_target - eye
    ent_yaw = math.atan2(-float(to_ent[0]), -float(to_ent[2]))
    ent_pitch = math.atan2(float(to_ent[1]), max(0.1, math.hypot(float(to_ent[0]), float(to_ent[2]))))

    fov = base_fov
    yaw = base_yaw
    pitch = base_pitch

    if camera_action == "walk_forward":
        yaw += math.sin(t * 0.95) * 0.09
        pitch += math.sin(t * 0.72) * 0.03
    elif camera_action == "look_around":
        # Varredura tensa: direção alternada pelo seed da cena -> trava na entidade/frente
        scan_dir = 1.0 if (getattr(scene, "scene_seed", 0) % 2 == 0) else -1.0
        if prog < 0.38:
            u = _smoothstep(0.0, 0.38, prog)
            yaw = base_yaw + scan_dir * 0.52 * math.sin(u * math.pi * 0.85)
            pitch = base_pitch - 0.03 * u
        elif prog < 0.74:
            u = _smoothstep(0.38, 0.74, prog)
            y_left = base_yaw + scan_dir * 0.52 * math.sin(math.pi * 0.85)
            y_right = base_yaw - scan_dir * 0.44
            yaw = y_left + (y_right - y_left) * u
            pitch = (base_pitch - 0.03) + 0.04 * u
        else:
            u = _smoothstep(0.74, 1.0, prog)
            y_right = base_yaw - scan_dir * 0.44
            target_y = ent_yaw if scene.has_entity else base_yaw
            target_p = ent_pitch if scene.has_entity else base_pitch
            yaw = y_right + (target_y - y_right) * u
            pitch = (base_pitch + 0.01) + (target_p - (base_pitch + 0.01)) * u
    elif camera_action == "creep_zoom":
        u = _smoothstep(0.0, 1.0, prog)
        target_y = ent_yaw if scene.has_entity else base_yaw
        target_p = ent_pitch if scene.has_entity else base_pitch
        yaw = base_yaw + (target_y - base_yaw) * min(1.0, u * 1.4) + math.sin(t * 21.0) * 0.004
        pitch = base_pitch + (target_p - base_pitch) * min(1.0, u * 1.4) + math.cos(t * 17.0) * 0.003
        fov = base_fov - 14.0 * u
    elif camera_action == "panic_run":
        fov = base_fov + 6.0
        yaw = base_yaw + math.sin(t * 11.0) * 0.055 + math.sin(t * 29.0) * 0.018
        pitch = base_pitch + math.cos(t * 13.5) * 0.042 + 0.03

    fwd = _normalize(
        np.array(
            [
                -math.sin(yaw) * math.cos(pitch),
                math.sin(pitch),
                -math.cos(yaw) * math.cos(pitch),
            ],
            dtype=np.float32,
        )
    )
    right = _normalize(np.cross(fwd, np.array([0.0, 1.0, 0.0], dtype=np.float32)))
    up = np.cross(right, fwd)
    up = _normalize(up * math.cos(roll) + right * math.sin(roll))

    return {
        "eye": eye,
        "fwd": fwd,
        "right": right,
        "up": up,
        "fov": fov,
    }


def _evaluate_flashlight(
    t: float,
    duration_sec: float,
    scene: BuiltScene3D,
    camera_action: str,
    lighting_mood: str,
    base_fov: float,
) -> tuple[np.ndarray, np.ndarray, float]:
    cam_now = _evaluate_camera_pose(t, duration_sec, scene, camera_action, base_fov)
    cam_lag = _evaluate_camera_pose(max(0.0, t - 0.14), duration_sec, scene, camera_action, base_fov)

    eye = cam_now["eye"]
    right = cam_now["right"]
    up = cam_now["up"]

    flash_pos = eye + right * 0.22 - up * 0.20 + cam_now["fwd"] * 0.12
    sway_amp = 0.065 if camera_action == "panic_run" else 0.026
    sway = right * (math.sin(t * 2.6) * sway_amp) + up * (math.cos(t * 2.1) * sway_amp * 0.8)
    flash_dir = _normalize(cam_lag["fwd"] + sway)

    intensity = 0.78 if lighting_mood == "pitch_dark" else 1.0
    intensity += 0.03 * math.sin(t * 13.0)
    if camera_action in ("panic_run", "creep_zoom") or lighting_mood == "pitch_dark":
        burst = math.sin(t * 27.0) * math.cos(t * 17.0)
        if burst > 0.72:
            intensity *= 0.28

    return flash_pos.astype(np.float32), flash_dir.astype(np.float32), float(intensity)


def _flicker_value(t: float, phase: float, mode: str) -> float:
    x = t + phase
    if mode == "emergency":
        return 0.25 + 0.95 * max(0.0, math.sin(x * 4.2))
    if mode == "fluorescent":
        burst = math.sin(x * 37.0) * math.sin(x * 19.0)
        return 0.18 if burst > 0.48 else (0.85 + 0.15 * math.sin(x * 3.1))
    if mode == "dim_bulb":
        burst = math.sin(x * 23.0) * math.cos(x * 13.0)
        return 0.22 if burst > 0.62 else 0.65
    # sodium
    burst = math.sin(x * 31.0) * math.sin(x * 17.0)
    if burst > 0.54:
        return 0.15
    return max(0.22, 0.78 + 0.18 * math.sin(x * 3.5))


def _mood_params(lighting_mood: str, default_fog: float) -> dict[str, object]:
    if lighting_mood == "warm_domestic":
        return {
            "fog_density": min(0.052, default_fog),
            "ambient": 0.22,
            "ambient_tint": (1.06, 0.94, 0.80),
            "moon_tint": (0.14, 0.14, 0.18),
        }
    if lighting_mood == "emergency_red":
        return {
            "fog_density": min(0.09, default_fog + 0.008),
            "ambient": 0.12,
            "ambient_tint": (1.15, 0.68, 0.72),
            "moon_tint": (0.14, 0.05, 0.06),
        }
    if lighting_mood == "fluorescent_flicker":
        return {
            "fog_density": default_fog,
            "ambient": 0.12,
            "ambient_tint": (0.82, 0.96, 1.05),
            "moon_tint": (0.09, 0.13, 0.16),
        }
    if lighting_mood == "sodium_amber":
        return {
            "fog_density": max(0.05, default_fog - 0.004),
            "ambient": 0.12,
            "ambient_tint": (1.02, 0.90, 0.78),
            "moon_tint": (0.10, 0.13, 0.20),
        }
    if lighting_mood == "pitch_dark":
        return {
            "fog_density": min(0.09, default_fog + 0.016),
            "ambient": 0.12,
            "ambient_tint": (0.62, 0.68, 0.85),
            "moon_tint": (0.04, 0.06, 0.10),
        }
    return {
        "fog_density": default_fog,
        "ambient": 0.12,
        "ambient_tint": (0.84, 0.92, 1.12),
        "moon_tint": (0.12, 0.16, 0.24),
    }


@dataclass
class CharacterInstance:
    spec: dict
    rig: CharacterRig3D
    seed: int


def _clamp_x_corridor(x: float, half_w: float, margin: float = 0.32) -> float:
    lim = max(0.25, half_w - margin)
    return max(-lim, min(lim, x))


_PROTAGONIST_TYPES = frozenset({"protagonist", "female_casual", "male_casual", "explorer_hiker", "ranger_guard"})
_NPC_TYPES = frozenset({"human_npc", "partner_or_friend", "child_or_elderly"})


def _is_protagonist_inst(inst: CharacterInstance) -> bool:
    return inst.spec.get("role") == "protagonist" or inst.rig.char_type in _PROTAGONIST_TYPES


def _evaluate_character_world_state(
    inst: CharacterInstance,
    t: float,
    duration_sec: float,
    scene: BuiltScene3D,
    camera_action: str,
    protagonist_pos: np.ndarray | None,
    light_flicker: float,
    camera_mode: str,
    npc_index: int = 0,
    npc_total: int = 1,
    focus_world_pt: np.ndarray | None = None,
) -> tuple[np.ndarray, float, AnimationState, dict[str, np.ndarray]]:
    """Calcula posição, orientação, pose procedural e matrizes do esqueleto no instante `t`."""
    dur = max(0.5, duration_sec)
    prog = max(0.0, min(1.0, t / dur))
    ctype = inst.rig.char_type
    anim = str(inst.spec.get("anim", "walk"))
    explicit_pos = inst.spec.get("pos")

    if _is_protagonist_inst(inst):
        if anim in ("lying_bed", "lying_sofa"):
            if scene.environment_type in ("bedroom", "bedroom_night") and "bed" in scene.prop_anchors:
                bed_pt = scene.prop_anchors["bed"]
                root_pos = np.array([float(bed_pt[0]), 0.48, float(bed_pt[2])], dtype=np.float32)
                yaw = math.pi
            else:
                # Nunca deitar no chão fora da cama: converte para pose vertical segura
                anim = "idle_nervous"
                pz = scene.z_start - 1.2
                px, py = scene.path_fn(pz)
                lx, _ = scene.path_fn(pz - 2.5)
                yaw = math.atan2(-(lx - px), -(-2.5))
                root_pos = np.array([_clamp_x_corridor(px, scene.corridor_half_width), py, pz], dtype=np.float32)
        elif anim in ("sitting_couch", "sitting_stare"):
            if "sofa" in scene.prop_anchors:
                sofa_pt = scene.prop_anchors["sofa"]
                root_pos = np.array([float(sofa_pt[0]), 0.0, float(sofa_pt[2]) + 0.12], dtype=np.float32)
                yaw = math.pi
            else:
                anim = "idle_nervous"
                pz = scene.z_start - 1.2
                px, py = scene.path_fn(pz)
                lx, _ = scene.path_fn(pz - 2.5)
                yaw = math.atan2(-(lx - px), -(-2.5))
                root_pos = np.array([_clamp_x_corridor(px, scene.corridor_half_width), py, pz], dtype=np.float32)
        elif explicit_pos and len(explicit_pos) >= 3:
            pz = float(explicit_pos[2])
            px, py = float(explicit_pos[0]), float(explicit_pos[1])
            if abs(py) < 1e-4:
                _, py = scene.path_fn(pz)
            lx, _ = scene.path_fn(pz - 2.5)
            yaw = math.atan2(-(lx - px), -(-2.5))
            root_pos = np.array([_clamp_x_corridor(px, scene.corridor_half_width), py, pz], dtype=np.float32)
        else:
            prot_act = "panic_run" if anim in ("sprint_charge", "panic_run") else (
                "look_around" if anim in ("idle_nervous", "holding_phone") else camera_action
            )
            end_z = _compute_camera_end_z(prot_act, dur, scene.z_start, scene.z_min_bound)
            pz = scene.z_start + (end_z - scene.z_start) * prog
            px, py = scene.path_fn(pz)
            lx, _ = scene.path_fn(pz - 2.5)
            yaw = math.atan2(-(lx - px), -(-2.5))
            root_pos = np.array([_clamp_x_corridor(px, scene.corridor_half_width), py, pz], dtype=np.float32)

        pose = evaluate_entity_pose(
            entity_type=ctype,
            anim=anim,
            t=t,
            duration_sec=dur,
            seed=inst.seed,
            root_pos=root_pos,
            root_yaw=yaw,
            light_flicker=light_flicker,
            has_flashlight=inst.rig.has_flashlight,
        )
        mats = inst.rig.compute_world_transforms(root_pos, yaw, pose)
        return root_pos, yaw, pose, mats

    # Ameaças e NPCs (criptídeos, vilões, aparições, amigos)
    prot_end_z = _compute_camera_end_z(camera_action, dur, scene.z_start, scene.z_min_bound)
    if explicit_pos and len(explicit_pos) >= 3:
        tx, ty, tz = float(explicit_pos[0]), float(explicit_pos[1]), float(explicit_pos[2])
        if abs(ty) < 1e-4:
            _, ty = scene.path_fn(tz)
    elif ctype == "ceiling_corner_entity":
        tx = min(2.0, scene.corridor_half_width - 0.35) * (1.0 if inst.seed % 2 == 0 else -1.0)
        ty = 1.95
        tz = max(scene.z_min_bound + 1.8, prot_end_z - 5.2)
    elif ctype == "mirror_reflection_entity":
        m_pt = scene.prop_anchors.get("mirror")
        if m_pt is None:
            m_pt = scene.prop_anchors.get("window")
        if m_pt is not None:
            tx, ty, tz = float(m_pt[0]), 0.15, float(m_pt[2]) + 0.35
        else:
            tx, ty, tz = 0.0, 0.10, -5.0
    elif ctype in _NPC_TYPES and npc_total >= 2:
        # Distribui grupo de 2..4 NPCs atrás/ao redor do ponto de foco sem obstruir a câmera (+Z)
        ref_pt = focus_world_pt
        if ref_pt is None and scene.prop_anchors:
            ref_pt = next(iter(scene.prop_anchors.values()))
        base_x = float(ref_pt[0]) if ref_pt is not None else 0.0
        base_z = float(ref_pt[2]) if ref_pt is not None else -6.2
        spread_x = min(1.85, max(0.85, scene.corridor_half_width * 0.55))
        if npc_total == 2:
            x_slots = [-spread_x * 0.75, spread_x * 0.75]
            z_slots = [-0.85, -0.70]
        elif npc_total == 3:
            x_slots = [-spread_x, 0.0, spread_x]
            z_slots = [-0.55, -1.35, -0.65]
        else:
            x_slots = [-spread_x, -spread_x * 0.38, spread_x * 0.38, spread_x]
            z_slots = [-0.45, -1.35, -1.25, -0.55]
        tx = base_x + x_slots[npc_index % len(x_slots)]
        tz = max(scene.z_min_bound + 1.5, base_z + z_slots[npc_index % len(z_slots)])
        _, ty = scene.path_fn(tz)
    elif anim in ("lying_sofa", "sitting_stare", "sitting_couch", "lying_bed") and "sofa" in scene.prop_anchors:
        sofa_pt = scene.prop_anchors["sofa"]
        tx, ty, tz = float(sofa_pt[0]), float(sofa_pt[1]), float(sofa_pt[2])
    elif anim == "lurk_peek":
        tz = max(scene.z_min_bound + 4.0, prot_end_z - 6.0)
        px_tr, py_tr = scene.path_fn(tz)
        side_off = 1.75 if (inst.seed % 2 == 0) else -1.75
        if scene.corridor_half_width < 4.0:
            side_off = min(1.05, scene.corridor_half_width - 0.42) * (1.0 if inst.seed % 2 == 0 else -1.0)
        tx, ty = px_tr + side_off, py_tr
    elif anim in ("stalk_crawl", "sprint_charge"):
        start_z = max(scene.z_min_bound + 4.0, prot_end_z - 12.5)
        stop_z = (protagonist_pos[2] - 2.3) if protagonist_pos is not None else (scene.z_start - 2.2)
        tz = start_z + (stop_z - start_z) * (prog ** 1.15)
        px_tr, py_tr = scene.path_fn(tz)
        tx = px_tr + (0.35 if inst.seed % 2 == 0 else -0.35)
        ty = py_tr
    elif camera_mode == "third_person_side" and protagonist_pos is not None:
        tz = float(protagonist_pos[2]) - 0.8 + 1.4 * prog
        px_tr, py_tr = scene.path_fn(tz)
        lat = -2.4 if scene.corridor_half_width > 4.0 else -(scene.corridor_half_width - 0.45)
        tx, ty = px_tr + lat, py_tr
    else:
        tz = max(scene.z_min_bound + 4.0, prot_end_z - 6.5)
        px_tr, py_tr = scene.path_fn(tz)
        off = 0.55 if (inst.seed % 2 == 0) else -0.55
        if scene.environment_type in ("bedroom", "bedroom_night") and "bed" in scene.prop_anchors:
            # Posiciona aparição ao lado da cama / próxima à janela iluminada pelo luar sem atravessar o colchão
            tx, tz = 1.25, -4.95
            ty = py_tr
        else:
            if camera_mode in ("establishing_threat", "jumpscare_zoom", "entity_reveal"):
                off = 0.0
            tx, ty = px_tr + off, py_tr

    tx = _clamp_x_corridor(tx, scene.corridor_half_width)
    root_pos = np.array([tx, ty, tz], dtype=np.float32)

    if anim == "turn_head_slow":
        # Costas viradas para o espectador (frente em -Z) para girar só o pescoço 160°
        yaw = 0.0
    elif anim in ("lying_sofa", "sitting_stare", "sitting_couch", "lying_bed"):
        yaw = math.pi
    elif ctype in _NPC_TYPES and npc_total >= 2 and focus_world_pt is not None:
        to_f = focus_world_pt - root_pos
        yaw = math.atan2(-float(to_f[0]), -float(to_f[2]))
    elif protagonist_pos is not None:
        to_p = protagonist_pos - root_pos
        yaw = math.atan2(-float(to_p[0]), -float(to_p[2]))
    else:
        yaw = math.pi  # voltado para +Z (câmera)

    path_cx, _ = scene.path_fn(tz)
    peek_side = -1.0 if tx >= path_cx else 1.0
    if inst.rig.dynamic_rig is not None:
        pose = AnimationState(visible=True)
        upd = inst.rig.dynamic_rig.update(t, anim)
        if isinstance(upd, dict):
            off = upd.get("pos")
            if off and len(off) == 3:
                pose.pelvis_offset = (float(off[0]), float(off[1]), float(off[2]))
            pt_map = upd.get("part_transforms") or {}
            if isinstance(pt_map, dict):
                for pname, tr in pt_map.items():
                    if isinstance(tr, dict) and tr.get("rot") and len(tr["rot"]) == 3:
                        r = tr["rot"]
                        pose.joint_rotations[str(pname)] = (float(r[0]), float(r[1]), float(r[2]))
    else:
        pose = evaluate_entity_pose(
            entity_type=ctype,
            anim=anim,
            t=t,
            duration_sec=dur,
            seed=inst.seed,
            target_world_pos=protagonist_pos,
            root_pos=root_pos,
            root_yaw=yaw,
            light_flicker=light_flicker,
            peek_side=peek_side,
            has_flashlight=inst.rig.has_flashlight,
        )
    mats = inst.rig.compute_world_transforms(root_pos, yaw, pose)
    return root_pos, yaw, pose, mats


def _resolve_scene_focus_point(scene: BuiltScene3D, focus_prop: str = "") -> np.ndarray | None:
    key = focus_prop or ""
    if key == "door_handle" and "door_handle" not in scene.prop_anchors and "handle" in scene.prop_anchors:
        key = "handle"
    if key and key in scene.prop_anchors:
        return scene.prop_anchors[key]
    for ap in scene.animated_props:
        if key and ap.name == key:
            return ap.pivot
    for sp in scene.scene_props:
        if key and sp.prop_type == key:
            return sp.pivot
    if scene.prop_anchors:
        return next(iter(scene.prop_anchors.values()))
    if scene.animated_props:
        return scene.animated_props[0].pivot
    if scene.scene_props:
        return scene.scene_props[0].pivot
    return None


def _evaluate_framed_camera(
    t: float,
    duration_sec: float,
    scene: BuiltScene3D,
    camera_mode: str,
    camera_action: str,
    lighting_mood: str,
    base_fov: float,
    char_states: list[tuple[CharacterInstance, np.ndarray, float, AnimationState, dict[str, np.ndarray]]],
    camera_shot: str = "",
    focus_prop: str = "",
) -> tuple[dict[str, object], np.ndarray, np.ndarray, float]:
    """Calcula câmera e lanterna para `action_focus`, `mirror_or_window_view`, `medium_character`, `over_shoulder` e `entity_reveal`."""
    dur = max(0.5, duration_sec)
    prog = max(0.0, min(1.0, t / dur))

    prot_entry = next((e for e in char_states if _is_protagonist_inst(e[0])), None)
    threat_entry = next((e for e in char_states if not _is_protagonist_inst(e[0])), None)

    # Variação determinística de composição e enquadramento a partir do seed único da cena
    s_seed = int(getattr(scene, "scene_seed", 1998))
    seed_rng = np.random.default_rng(s_seed)
    ots_side = 1.0 if (s_seed % 2 == 0) else -1.0
    lat_sign = 1.0 if (s_seed % 3 != 0) else -1.0
    dist_mult = float(seed_rng.uniform(0.88, 1.14))
    fov_delta = float(seed_rng.uniform(-4.0, 4.0))
    height_delta = float(seed_rng.uniform(-0.07, 0.09))

    eff_mode = (
        camera_shot
        if camera_shot in (
            "action_focus",
            "medium_character",
            "prop_closeup",
            "over_shoulder",
            "mirror_or_window_view",
            "entity_reveal",
            "creature_detail",
            "pov_look",
        )
        else camera_mode
    )

    if eff_mode == "pov_look":
        cam = _evaluate_camera_pose(t, dur, scene, "look_around", base_fov)
        flash_pos, flash_dir, flash_int = _evaluate_flashlight(t, dur, scene, "look_around", lighting_mood, base_fov)
        if scene.is_residential and (prot_entry is None or not prot_entry[0].rig.has_flashlight):
            flash_int = 0.0
        return cam, flash_pos, flash_dir, flash_int

    if eff_mode == "creature_detail":
        if threat_entry is not None:
            t_inst, t_pos, _, _, t_mats = threat_entry
            t_head = t_inst.rig.get_head_world_pos(t_mats)
            focus = t_head * 0.72 + (t_pos + np.array([0.0, 1.15, 0.0], dtype=np.float32)) * 0.28
        elif focus_prop and focus_prop in scene.prop_anchors:
            t_pos = scene.prop_anchors[focus_prop]
            t_head = t_pos + np.array([0.0, 0.35, 0.0], dtype=np.float32)
            focus = t_head
        elif scene.has_entity:
            t_pos = scene.entity_target - np.array([0.0, 2.0, 0.0], dtype=np.float32)
            t_head = scene.entity_target
            focus = t_head
        else:
            t_pos = np.array([0.0, 0.0, -5.5], dtype=np.float32)
            focus = np.array([0.0, 1.45, -5.5], dtype=np.float32)

        dist = (2.05 - 0.32 * _smoothstep(0.0, 1.0, prog)) * dist_mult
        fov = (base_fov - 16.0 - 4.0 * prog) + fov_delta * 0.5
        shake_x = math.sin(t * 2.6) * 0.016
        shake_y = math.cos(t * 2.1) * 0.012
        cam_z = float(t_pos[2]) + dist
        path_x, path_y = scene.path_fn(cam_z)
        cam_x = _clamp_x_corridor(float(t_pos[0]) * 0.70 + path_x * 0.30 + 0.22 * ots_side + shake_x, scene.corridor_half_width, margin=0.22)
        cam_eye = np.array([cam_x, max(path_y, float(t_pos[1])) + 1.48 + height_delta + shake_y, cam_z], dtype=np.float32)
        c_fwd = _normalize(focus - cam_eye)
        c_right = _normalize(np.cross(c_fwd, np.array([0.0, 1.0, 0.0], dtype=np.float32)))
        c_up = _normalize(np.cross(c_right, c_fwd))
        if prot_entry is not None and prot_entry[0].rig.has_flashlight:
            beam = prot_entry[0].rig.get_flashlight_beam(prot_entry[4])
            flash_pos, flash_dir = beam if beam is not None else (cam_eye, c_fwd)
            flash_int = 0.92
        else:
            flash_pos = cam_eye + c_right * 0.18 - c_up * 0.10
            flash_dir = c_fwd
            flash_int = 0.28 if scene.is_residential else 0.78
        return {"eye": cam_eye, "fwd": c_fwd, "right": c_right, "up": c_up, "fov": fov}, flash_pos, flash_dir, flash_int

    if eff_mode == "mirror_or_window_view":
        m_pt = scene.prop_anchors.get("mirror")
        if m_pt is None:
            m_pt = scene.prop_anchors.get("window")
        if m_pt is None:
            m_pt = _resolve_scene_focus_point(scene, focus_prop)
        if m_pt is None:
            m_pt = np.array([0.0, 1.58, -5.2], dtype=np.float32)
        if float(abs(m_pt[0])) > scene.corridor_half_width * 0.75:
            # Janela em parede lateral X = ±half_w
            sign_x = 1.0 if float(m_pt[0]) < 0 else -1.0
            cam_eye = np.array([float(m_pt[0]) + sign_x * 2.15, float(m_pt[1]) + 0.05, float(m_pt[2]) + 0.45], dtype=np.float32)
            target_pt = m_pt
        else:
            cam_eye = np.array([_clamp_x_corridor(float(m_pt[0]) + 0.14, scene.corridor_half_width, margin=0.22), float(m_pt[1]) + 0.04, float(m_pt[2]) + (2.05 - 0.25 * prog)], dtype=np.float32)
            target_pt = m_pt
        c_fwd = _normalize(target_pt - cam_eye)
        c_right = _normalize(np.cross(c_fwd, np.array([0.0, 1.0, 0.0], dtype=np.float32)))
        c_up = _normalize(np.cross(c_right, c_fwd))
        return {"eye": cam_eye, "fwd": c_fwd, "right": c_right, "up": c_up, "fov": 48.0}, cam_eye + c_right * 0.12, c_fwd, (0.35 if scene.is_residential else 0.75)

    if eff_mode in ("prop_closeup", "action_focus"):
        prop_pt = _resolve_scene_focus_point(scene, focus_prop)
        if prop_pt is None:
            prop_pt = np.array([0.0, 1.15, -5.5], dtype=np.float32)

        fk = focus_prop or ""
        has_group = len([c for c in char_states if c[0].rig.char_type in _NPC_TYPES]) >= 2
        if fk in ("handle", "door_handle", "phone", "landline_phone", "smartphone_glow", "baby_monitor"):
            close_dist = 1.18
            fov = 45.0
        elif fk in ("cup", "table_object", "glass_or_mug"):
            close_dist = 2.55 if has_group else 1.25
            fov = 52.0 if has_group else 45.0
        elif fk in ("tv", "crt_tv", "monitor", "security_monitors", "mirror", "wall_mirror", "sink", "door", "door_with_handle", "window", "window_with_glass", "counter", "kitchen_counter", "desk", "boxes", "cardboard_box_stack", "bulb", "ceiling_pull_bulb", "chair", "rocking_chair"):
            close_dist = 2.45
            fov = 52.0
        elif fk in ("car", "sedan_car", "pickup_truck", "headlights", "campfire", "tent", "camping_tent", "sofa", "sofa_couch", "bed", "bed_with_blanket"):
            close_dist = 4.65 if has_group else 3.85
            fov = 58.0 if has_group else 56.0
        else:
            close_dist = 2.85
            fov = 54.0

        dist = (close_dist - 0.22 * _smoothstep(0.0, 1.0, prog)) * dist_mult
        shake_x = math.sin(t * 21.0) * 0.008
        shake_y = math.cos(t * 17.0) * 0.006

        if fk in ("tv", "crt_tv"):
            cam_eye = np.array([-0.55 + 0.12 * ots_side + shake_x, float(prop_pt[1]) + 0.10 + height_delta + shake_y, float(prop_pt[2]) + 1.65 * dist_mult], dtype=np.float32)
            target_pt = prop_pt
        elif fk in ("cup", "table_object", "glass_or_mug", "phone", "landline_phone", "smartphone_glow", "baby_monitor"):
            cam_eye = np.array(
                [_clamp_x_corridor(float(prop_pt[0]) + 0.28 * ots_side + shake_x, scene.corridor_half_width, margin=0.25), float(prop_pt[1]) + (0.68 if has_group else 0.42) + height_delta + shake_y, float(prop_pt[2]) + dist],
                dtype=np.float32,
            )
            target_pt = prop_pt + np.array([0.12, 0.22 if has_group else -0.02, -0.35 if has_group else 0.0], dtype=np.float32)
        else:
            x_bias = (-0.14 if fk in ("handle", "door_handle") else 0.35) * ots_side
            cam_x = _clamp_x_corridor(float(prop_pt[0]) + x_bias + shake_x, scene.corridor_half_width, margin=0.25)
            cam_y = float(prop_pt[1]) + (0.08 if fk in ("handle", "door_handle") else (0.15 if fk in ("bulb", "ceiling_pull_bulb") else 0.42)) + height_delta + shake_y
            cam_z = float(prop_pt[2]) + dist
            cam_eye = np.array([cam_x, cam_y, cam_z], dtype=np.float32)
            target_pt = np.array(
                [float(prop_pt[0]) - (0.04 if fk in ("handle", "door_handle") else 0.0), float(prop_pt[1]) - (0.25 if fk in ("bulb", "ceiling_pull_bulb") else 0.0), float(prop_pt[2])],
                dtype=np.float32,
            )

        c_fwd = _normalize(target_pt - cam_eye)
        c_right = _normalize(np.cross(c_fwd, np.array([0.0, 1.0, 0.0], dtype=np.float32)))
        c_up = _normalize(np.cross(c_right, c_fwd))

        flash_pos = cam_eye + c_right * 0.18 + c_up * 0.14
        flash_dir = c_fwd
        flash_int = 0.42 if scene.is_residential else 0.82
        return {"eye": cam_eye, "fwd": c_fwd, "right": c_right, "up": c_up, "fov": fov + fov_delta * 0.6}, flash_pos, flash_dir, flash_int

    if eff_mode == "medium_character" and (prot_entry is not None or threat_entry is not None):
        target_entry = prot_entry or threat_entry
        t_inst, t_pos, t_yaw, _, t_mats = target_entry
        fwd = _normalize(np.array([-math.sin(t_yaw), 0.0, -math.cos(t_yaw)], dtype=np.float32))
        right = _normalize(np.cross(fwd, np.array([0.0, 1.0, 0.0], dtype=np.float32)))

        # Em ambientes com parede focal ao fundo (ex: `bedroom_door`), mantém enquadramento por trás-lateral para mostrar a porta aberta
        if scene.environment_type == "bedroom_door" and "door" in scene.prop_anchors:
            door_pt = scene.prop_anchors["door"]
            cam_eye = np.array([_clamp_x_corridor(float(t_pos[0]) + 0.42 * lat_sign, scene.corridor_half_width, margin=0.22), 1.48 + height_delta, float(t_pos[2]) + 1.85 * dist_mult], dtype=np.float32)
            look_pt = (t_pos + np.array([0.0, 1.25, 0.0], dtype=np.float32)) * 0.55 + door_pt * 0.45
        else:
            lat = min(0.58, max(0.28, scene.corridor_half_width * 0.38)) * lat_sign
            cam_eye = t_pos + fwd * (2.25 * dist_mult - 0.35 * prog) + right * lat + np.array([0.0, 1.44 + height_delta + math.sin(t * 2.2) * 0.015, 0.0], dtype=np.float32)
            cam_eye[0] = _clamp_x_corridor(float(cam_eye[0]), scene.corridor_half_width, margin=0.22)
            t_head = t_inst.rig.get_head_world_pos(t_mats)
            look_pt = t_head * 0.55 + (t_pos + np.array([0.0, 1.18, 0.0], dtype=np.float32)) * 0.45

        c_fwd = _normalize(look_pt - cam_eye)
        c_right = _normalize(np.cross(c_fwd, np.array([0.0, 1.0, 0.0], dtype=np.float32)))
        c_up = _normalize(np.cross(c_right, c_fwd))

        if t_inst.rig.has_flashlight:
            beam = t_inst.rig.get_flashlight_beam(t_mats)
            flash_pos, flash_dir = beam if beam is not None else (cam_eye, c_fwd)
            flash_int = 0.85
        else:
            flash_pos = cam_eye + c_right * 0.15 + c_up * 0.25
            flash_dir = c_fwd
            flash_int = 0.28 if scene.is_residential else 0.72
        return {"eye": cam_eye, "fwd": c_fwd, "right": c_right, "up": c_up, "fov": (base_fov - 4.0) + fov_delta * 0.7}, flash_pos, flash_dir, flash_int

    if eff_mode == "over_shoulder" and prot_entry is not None:
        p_inst, p_pos, p_yaw, _, p_mats = prot_entry
        fwd = _normalize(np.array([-math.sin(p_yaw), 0.0, -math.cos(p_yaw)], dtype=np.float32))
        right = _normalize(np.cross(fwd, np.array([0.0, 1.0, 0.0], dtype=np.float32)))

        bob = math.sin(t * 6.2) * 0.020
        cam_eye = p_pos + right * (0.46 * ots_side) + np.array([0.0, 1.56 + height_delta + bob, 0.0], dtype=np.float32) - fwd * (1.62 * dist_mult)
        cam_eye[0] = _clamp_x_corridor(float(cam_eye[0]), scene.corridor_half_width, margin=0.22)

        look_target = p_pos + fwd * 9.0 + np.array([0.0, 1.44, 0.0], dtype=np.float32)
        if threat_entry is not None:
            t_head = threat_entry[0].rig.get_head_world_pos(threat_entry[4])
            if float(np.dot(t_head - p_pos, fwd)) > 1.2:
                look_target = look_target * 0.58 + t_head * 0.42
        elif scene.has_entity:
            look_target = look_target * 0.65 + scene.entity_target * 0.35

        c_fwd = _normalize(look_target - cam_eye)
        c_right = _normalize(np.cross(c_fwd, np.array([0.0, 1.0, 0.0], dtype=np.float32)))
        c_up = _normalize(np.cross(c_right, c_fwd))

        if p_inst.rig.has_flashlight:
            beam = p_inst.rig.get_flashlight_beam(p_mats)
            flash_pos, flash_dir = beam if beam is not None else (cam_eye, c_fwd)
            flash_int = 1.08 + 0.04 * math.sin(t * 13.0)
        else:
            flash_pos = cam_eye + c_right * 0.15
            flash_dir = c_fwd
            flash_int = 0.0 if scene.is_residential else 0.75
        return {"eye": cam_eye, "fwd": c_fwd, "right": c_right, "up": c_up, "fov": base_fov + fov_delta * 0.75}, flash_pos, flash_dir, flash_int

    if eff_mode == "third_person_side" and prot_entry is not None:
        p_inst, p_pos, p_yaw, _, p_mats = prot_entry
        fwd = _normalize(np.array([-math.sin(p_yaw), 0.0, -math.cos(p_yaw)], dtype=np.float32))
        lat_dist = 2.85 if scene.corridor_half_width > 4.0 else max(0.95, scene.corridor_half_width - 0.25)
        cam_eye = np.array(
            [
                _clamp_x_corridor(float(p_pos[0]) + lat_dist, scene.corridor_half_width, margin=0.20),
                float(p_pos[1]) + 1.54 + math.sin(t * 2.5) * 0.02,
                float(p_pos[2]) + 1.35,
            ],
            dtype=np.float32,
        )
        target = p_pos + fwd * 2.0 + np.array([0.0, 1.22, 0.0], dtype=np.float32)
        if threat_entry is not None:
            t_head = threat_entry[0].rig.get_head_world_pos(threat_entry[4])
            target = target * 0.62 + t_head * 0.38

        c_fwd = _normalize(target - cam_eye)
        c_right = _normalize(np.cross(c_fwd, np.array([0.0, 1.0, 0.0], dtype=np.float32)))
        c_up = _normalize(np.cross(c_right, c_fwd))
        if p_inst.rig.has_flashlight:
            beam = p_inst.rig.get_flashlight_beam(p_mats)
            flash_pos, flash_dir = beam if beam is not None else (cam_eye, c_fwd)
            flash_int = 1.05
        else:
            flash_pos, flash_dir, flash_int = cam_eye, c_fwd, (0.0 if scene.is_residential else 0.70)
        return {"eye": cam_eye, "fwd": c_fwd, "right": c_right, "up": c_up, "fov": base_fov + 2.0}, flash_pos, flash_dir, flash_int

    if eff_mode in ("entity_reveal", "establishing_threat", "jumpscare_zoom") and (
        threat_entry is not None or scene.has_entity or (focus_prop and focus_prop in scene.prop_anchors)
    ):
        if threat_entry is not None:
            t_inst, t_pos, _, _, t_mats = threat_entry
            t_head = t_inst.rig.get_head_world_pos(t_mats)
            focus = t_head * 0.68 + (t_pos + np.array([0.0, 1.15, 0.0], dtype=np.float32)) * 0.32
        elif focus_prop and focus_prop in scene.prop_anchors:
            t_pos = scene.prop_anchors[focus_prop]
            t_head = t_pos + np.array([0.0, 0.85, 0.0], dtype=np.float32)
            focus = t_head
        else:
            t_pos = scene.entity_target - np.array([0.0, 2.2, 0.0], dtype=np.float32)
            t_head = scene.entity_target
            focus = t_head

        if eff_mode == "jumpscare_zoom":
            zoom_u = _smoothstep(0.0, 0.88, prog)
            dist = 4.6 - 2.85 * zoom_u
            fov = base_fov - 24.0 * zoom_u
            shake_x = math.sin(t * 41.0) * 0.045
            shake_y = math.cos(t * 37.0) * 0.035
            flash_int = 0.62 if math.sin(t * 33.0) > -0.65 else 0.22
            target_pt = t_head
        elif eff_mode == "entity_reveal":
            dist = 3.55 - 0.75 * _smoothstep(0.0, 1.0, prog)
            fov = base_fov - 10.0 * prog
            shake_x = math.sin(t * 2.4) * 0.020
            shake_y = math.cos(t * 1.9) * 0.015
            flash_int = 0.24 if scene.is_residential else 0.72
            target_pt = focus
        else:
            dist = 4.8 - 1.15 * prog
            fov = base_fov - 8.0 * prog
            shake_x = math.sin(t * 2.1) * 0.025
            shake_y = math.cos(t * 1.7) * 0.020
            flash_int = 0.68
            target_pt = focus

        cam_z = float(t_pos[2]) + dist
        path_x, path_y = scene.path_fn(cam_z)
        cam_x = _clamp_x_corridor(float(t_pos[0]) * 0.45 + path_x * 0.55 + shake_x + (0.35 if eff_mode == "entity_reveal" else 0.0), scene.corridor_half_width, margin=0.25)
        cam_eye = np.array([cam_x, max(path_y, float(t_pos[1])) + (1.36 if eff_mode == "entity_reveal" else 1.56) + shake_y, cam_z], dtype=np.float32)

        c_fwd = _normalize(target_pt - cam_eye)
        c_right = _normalize(np.cross(c_fwd, np.array([0.0, 1.0, 0.0], dtype=np.float32)))
        c_up = _normalize(np.cross(c_right, c_fwd))

        if prot_entry is not None and prot_entry[0].rig.has_flashlight:
            beam = prot_entry[0].rig.get_flashlight_beam(prot_entry[4])
            flash_pos, flash_dir = beam if beam is not None else (cam_eye, c_fwd)
        else:
            flash_pos = cam_eye + c_right * 0.20 - c_up * 0.16
            flash_dir = c_fwd
        return {"eye": cam_eye, "fwd": c_fwd, "right": c_right, "up": c_up, "fov": fov}, flash_pos, flash_dir, flash_int

    # Fallback / modo POV
    cam = _evaluate_camera_pose(t, dur, scene, camera_action, base_fov)
    flash_pos, flash_dir, flash_int = _evaluate_flashlight(t, dur, scene, camera_action, lighting_mood, base_fov)
    if scene.is_residential and (prot_entry is None or not prot_entry[0].rig.has_flashlight):
        flash_int = 0.0
    return cam, flash_pos, flash_dir, flash_int


# ==============================================================================
# RENDERIZADOR OPENGL HEADLESS REUTILIZÁVEL -> PIPE FFMPEG
# ==============================================================================

class LowPoly3DRenderer:
    """Contexto ModernGL standalone headless reutilizado entre todas as cenas do vídeo."""

    def __init__(self, width: int = LONG_VIDEO_WIDTH, height: int = LONG_VIDEO_HEIGHT, fps: int = LONG_VIDEO_FPS) -> None:
        self.output_w = int(width)
        self.output_h = int(height)
        self.fps = int(fps)

        if self.output_w >= self.output_h:
            self.internal_w, self.internal_h = 640, 360
            self.snap_res = (220.0, 124.0)
            self.base_fov = 62.0
        else:
            self.internal_w, self.internal_h = 360, 640
            self.snap_res = (124.0, 220.0)
            self.base_fov = 68.0

        self.ctx = moderngl.create_standalone_context(require=330)
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.prog = self.ctx.program(vertex_shader=VERTEX_SHADER, fragment_shader=FRAGMENT_SHADER)
        self.color_tex = self.ctx.texture((self.internal_w, self.internal_h), 3)
        self.depth_rb = self.ctx.depth_renderbuffer((self.internal_w, self.internal_h))
        self.fbo = self.ctx.framebuffer(color_attachments=[self.color_tex], depth_attachment=self.depth_rb)

        self.prog["u_fog_color"].value = FOG_COLOR
        self.prog["u_snap_res"].value = self.snap_res
        self.prog["u_resolution"].value = (float(self.internal_w), float(self.internal_h))
        identity = np.eye(4, dtype=np.float32)
        self.prog["u_model"].write(identity.T.astype("f4").tobytes())

    def __enter__(self) -> "LowPoly3DRenderer":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        for obj_name in ("fbo", "color_tex", "depth_rb", "prog", "ctx"):
            obj = getattr(self, obj_name, None)
            if obj is not None:
                try:
                    obj.release()
                except Exception:
                    pass
                setattr(self, obj_name, None)

    def _upload(self, verts: np.ndarray) -> tuple[moderngl.Buffer | None, moderngl.VertexArray | None, int]:
        if len(verts) == 0:
            return None, None, 0
        vbo = self.ctx.buffer(verts.tobytes())
        vao = self.prog and self.ctx.vertex_array(
            self.prog,
            [(vbo, "3f 3f 3f 1f", "in_pos", "in_normal", "in_color", "in_emissive")],
        )
        return vbo, vao, len(verts)

    def render_frame_image(
        self,
        scene: BuiltScene3D,
        camera_action: str,
        lighting_mood: str,
        t: float,
        duration_sec: float,
        buffers: tuple,
        global_t: float = 0.0,
        camera_mode: str = "pov",
        char_instances: list[CharacterInstance] | None = None,
        camera_shot: str = "",
        focus_prop: str = "",
        prop_action: str = "",
    ) -> Image.Image:
        static_vao, static_cnt, lamp_vao, lamp_cnt, eyes_vao, eyes_cnt, handle_vao, handle_cnt, prop_vaos, scene_prop_vaos = buffers
        aspect = self.internal_w / self.internal_h

        # Estima flicker local para sincronia de aparição espectral
        ref_anchor = scene.light_anchors[0] if scene.light_anchors else None
        est_flicker = (
            _flicker_value(global_t + t, ref_anchor.phase, ref_anchor.flicker_mode)
            if ref_anchor is not None
            else 1.0
        )

        # Ponto de foco para orientar NPCs em grupo
        focus_world_pt = _resolve_scene_focus_point(scene, focus_prop)

        # Avalia protagonista primeiro (qualquer arquétipo humano principal) para guiar NPCs/ameaças
        instances = char_instances or []
        prot_first = [c for c in instances if _is_protagonist_inst(c)]
        human_npcs = [c for c in instances if c.rig.char_type in _NPC_TYPES]
        threats = [c for c in instances if not _is_protagonist_inst(c) and c.rig.char_type not in _NPC_TYPES]

        char_states: list[tuple[CharacterInstance, np.ndarray, float, AnimationState, dict[str, np.ndarray]]] = []
        protagonist_pos: np.ndarray | None = None
        for inst in prot_first:
            r_pos, r_yaw, pose, mats = _evaluate_character_world_state(
                inst, t, duration_sec, scene, camera_action, None, est_flicker, camera_mode
            )
            protagonist_pos = r_pos
            char_states.append((inst, r_pos, r_yaw, pose, mats))

        n_npcs = len(human_npcs)
        for npc_i, inst in enumerate(human_npcs):
            r_pos, r_yaw, pose, mats = _evaluate_character_world_state(
                inst,
                t,
                duration_sec,
                scene,
                camera_action,
                protagonist_pos,
                est_flicker,
                camera_mode,
                npc_index=npc_i,
                npc_total=n_npcs,
                focus_world_pt=focus_world_pt,
            )
            char_states.append((inst, r_pos, r_yaw, pose, mats))

        for inst in threats:
            r_pos, r_yaw, pose, mats = _evaluate_character_world_state(
                inst, t, duration_sec, scene, camera_action, protagonist_pos, est_flicker, camera_mode
            )
            char_states.append((inst, r_pos, r_yaw, pose, mats))

        cam, flash_pos, flash_dir, flash_int = _evaluate_framed_camera(
            t=t,
            duration_sec=duration_sec,
            scene=scene,
            camera_mode=camera_mode,
            camera_action=camera_action,
            lighting_mood=lighting_mood,
            base_fov=self.base_fov,
            char_states=char_states,
            camera_shot=camera_shot,
            focus_prop=focus_prop,
        )
        eff_mood = "warm_domestic" if (scene.is_residential and lighting_mood == "cold_moonlight") else lighting_mood
        mood = _mood_params(eff_mood, scene.default_fog_density)

        proj = _perspective(cam["fov"], aspect, 0.12, 95.0)
        view = _look_at(cam["eye"], cam["eye"] + cam["fwd"], cam["up"])

        self.prog["u_proj"].write(proj.T.astype("f4").tobytes())
        self.prog["u_view"].write(view.T.astype("f4").tobytes())
        self.prog["u_fog_density"].value = mood["fog_density"]
        self.prog["u_ambient"].value = mood["ambient"]
        self.prog["u_ambient_tint"].value = mood["ambient_tint"]
        self.prog["u_moon_tint"].value = mood["moon_tint"]
        self.prog["u_flash_pos"].value = tuple(float(v) for v in flash_pos)
        self.prog["u_flash_dir"].value = tuple(float(v) for v in flash_dir)
        self.prog["u_flash_intensity"].value = flash_int

        # Seleciona até 2 luminárias mais próximas da câmera
        cam_z = float(cam["eye"][2])
        sorted_anchors = sorted(scene.light_anchors, key=lambda a: abs(float(a.pos[2]) - (cam_z - 5.0)))
        a0 = sorted_anchors[0] if len(sorted_anchors) >= 1 else None
        a1 = sorted_anchors[1] if len(sorted_anchors) >= 2 else None

        if a0 is not None:
            int0 = _flicker_value(global_t + t, a0.phase, a0.flicker_mode)
            if prop_action == "light_or_screen_flash":
                flash_pulse = 0.25 if math.sin(t * 21.0 + math.sin(t * 7.0)) < -0.1 else 1.55
                int0 = max(int0, flash_pulse)
            self.prog["u_point0_pos"].value = tuple(float(v) for v in a0.pos)
            self.prog["u_point0_color"].value = a0.color
            self.prog["u_point0_intensity"].value = int0
        else:
            int0 = 0.0
            self.prog["u_point0_pos"].value = (0.0, 0.0, 0.0)
            self.prog["u_point0_color"].value = (1.0, 1.0, 1.0)
            self.prog["u_point0_intensity"].value = 0.0

        if a1 is not None:
            int1 = _flicker_value(global_t + t, a1.phase, a1.flicker_mode)
            self.prog["u_point1_pos"].value = tuple(float(v) for v in a1.pos)
            self.prog["u_point1_color"].value = a1.color
            self.prog["u_point1_intensity"].value = int1
        else:
            self.prog["u_point1_pos"].value = (0.0, 0.0, 0.0)
            self.prog["u_point1_color"].value = (1.0, 1.0, 1.0)
            self.prog["u_point1_intensity"].value = 0.0

        self.fbo.use()
        self.ctx.clear(FOG_COLOR[0], FOG_COLOR[1], FOG_COLOR[2], 1.0)

        identity = np.eye(4, dtype=np.float32)
        self.prog["u_model"].write(identity.T.astype("f4").tobytes())

        if static_vao is not None:
            self.prog["u_emissive_mult"].value = 1.0
            static_vao.render(moderngl.TRIANGLES, vertices=static_cnt)
        if lamp_vao is not None:
            self.prog["u_emissive_mult"].value = max(0.20, int0 if a0 is not None else 0.8)
            lamp_vao.render(moderngl.TRIANGLES, vertices=lamp_cnt)
        if eyes_vao is not None:
            blink = 0.06 if (4.42 <= (t % 6.0) <= 4.52) else 1.25
            self.prog["u_emissive_mult"].value = blink
            eyes_vao.render(moderngl.TRIANGLES, vertices=eyes_cnt)
        if handle_vao is not None and scene.handle_pivot is not None:
            from src.lowpoly3d_rigs import _mat_rot_z, _mat_translate

            shake_ang = 0.0
            if prop_action in ("handle_shake", "vibrate_object"):
                # Rajadas tensas de vibração e giro na maçaneta metálica
                burst = max(0.0, math.sin(t * 2.8) + 0.35)
                shake_ang = math.sin(t * 36.0) * 0.28 * min(1.0, burst)
            hp = scene.handle_pivot
            h_mat = _mat_translate(float(hp[0]), float(hp[1]), float(hp[2])) @ _mat_rot_z(shake_ang)
            self.prog["u_model"].write(h_mat.T.astype("f4").tobytes())
            self.prog["u_emissive_mult"].value = 1.0
            handle_vao.render(moderngl.TRIANGLES, vertices=handle_cnt)

        # Renderiza props animados modulares (`slide_object`/`slide_across`, `vibrate_object`/`vibrate_shake`, `power_on_flicker`, `creak_open`)
        if prop_vaos:
            from src.lowpoly3d_rigs import _mat_rot_y, _mat_rot_z, _mat_translate

            legacy_map = {
                "handle_shake": "vibrate_object",
                "vibrate_shake": "vibrate_object",
                "slide_across": "slide_object",
                "power_on_flicker": "light_or_screen_flash",
                "creak_open": "door_creak_open",
            }
            norm_action = legacy_map.get(prop_action, prop_action)
            prog_p = max(0.0, min(1.0, t / max(0.5, duration_sec)))
            for prop_spec, p_vao, p_cnt in prop_vaos:
                pv = prop_spec.pivot
                base_tr = _mat_translate(float(pv[0]), float(pv[1]), float(pv[2]))
                emissive_v = prop_spec.base_emissive if prop_spec.is_emissive else 1.0
                if norm_action and norm_action in prop_spec.supported_actions:
                    if norm_action == "slide_object":
                        disp = 0.42 * _smoothstep(0.12, 0.88, prog_p) + 0.02 * math.sin(t * 6.0)
                        ax = prop_spec.slide_axis
                        p_mat = _mat_translate(
                            float(pv[0] + ax[0] * disp),
                            float(pv[1] + ax[1] * disp),
                            float(pv[2] + ax[2] * disp),
                        )
                    elif norm_action == "vibrate_object":
                        burst = max(0.0, math.sin(t * 2.8) + 0.35)
                        jx = math.sin(t * 42.0) * 0.022 * min(1.0, burst)
                        jz = math.cos(t * 37.0) * 0.018 * min(1.0, burst)
                        ang_z = math.sin(t * 36.0) * 0.14 * min(1.0, burst)
                        p_mat = _mat_translate(float(pv[0] + jx), float(pv[1]), float(pv[2] + jz)) @ _mat_rot_z(ang_z)
                    elif norm_action == "light_or_screen_flash":
                        p_mat = base_tr
                        strobe = 0.14 if math.sin(t * 21.0 + math.sin(t * 7.0)) < -0.1 else 1.85
                        emissive_v = strobe
                    elif norm_action == "door_creak_open":
                        open_rad = math.radians(prop_spec.hinge_angle_deg) * _smoothstep(0.08, 0.90, prog_p)
                        p_mat = base_tr @ _mat_rot_y(open_rad)
                    else:
                        p_mat = base_tr
                else:
                    p_mat = base_tr
                    if prop_spec.name == "campfire":
                        emissive_v = 0.90 + 0.30 * math.sin(t * 14.0 + math.cos(t * 9.0))
                self.prog["u_model"].write(p_mat.T.astype("f4").tobytes())
                self.prog["u_emissive_mult"].value = float(emissive_v)
                p_vao.render(moderngl.TRIANGLES, vertices=p_cnt)

        # Renderiza props da `PropFactory3D` e rigs dinâmicos gerados (`dynamic_rig`)
        for sp_spec, sp_vao, sp_cnt in scene_prop_vaos:
            if sp_spec.dynamic_rig is not None and isinstance(sp_vao, dict):
                from src.lowpoly3d_rigs import _mat_euler, _mat_rot_y, _mat_translate

                upd = sp_spec.dynamic_rig.update(t, sp_spec.action)
                root_off = upd.get("pos", (0.0, 0.0, 0.0)) if isinstance(upd, dict) else (0.0, 0.0, 0.0)
                root_rot = upd.get("rot", (0.0, 0.0, 0.0)) if isinstance(upd, dict) else (0.0, 0.0, 0.0)
                root_em = float(upd.get("emissive_mult", sp_spec.base_emissive)) if isinstance(upd, dict) else sp_spec.base_emissive
                part_trs = upd.get("part_transforms", {}) if isinstance(upd, dict) else {}

                px, py, pz = float(sp_spec.pivot[0]), float(sp_spec.pivot[1]), float(sp_spec.pivot[2])
                root_mat = (
                    _mat_translate(px + float(root_off[0]), py + float(root_off[1]), pz + float(root_off[2]))
                    @ _mat_rot_y(sp_spec.yaw)
                    @ _mat_euler(float(root_rot[0]), float(root_rot[1]), float(root_rot[2]))
                )
                world_part_mats: dict[str, np.ndarray] = {}
                for p_name, p_info in sp_vao.items():
                    piv, parent, p_vao_obj, p_cnt, p_em_flag = p_info
                    p_tr = part_trs.get(p_name, {}) if isinstance(part_trs, dict) else {}
                    dpos = p_tr.get("pos", (0.0, 0.0, 0.0))
                    drot = p_tr.get("rot", (0.0, 0.0, 0.0))
                    parent_mat = root_mat if (not parent or parent not in world_part_mats) else world_part_mats[parent]
                    local_mat = _mat_translate(
                        float(piv[0]) + float(dpos[0]),
                        float(piv[1]) + float(dpos[1]),
                        float(piv[2]) + float(dpos[2]),
                    ) @ _mat_euler(float(drot[0]), float(drot[1]), float(drot[2]))
                    w_mat = parent_mat @ local_mat
                    world_part_mats[p_name] = w_mat
                    p_em = float(p_tr.get("emissive_mult", root_em)) if p_em_flag else 1.0
                    self.prog["u_model"].write(w_mat.T.astype("f4").tobytes())
                    self.prog["u_emissive_mult"].value = p_em
                    p_vao_obj.render(moderngl.TRIANGLES, vertices=p_cnt)
            else:
                sp_mat, sp_em = evaluate_prop_transform(sp_spec, t, duration_sec)
                self.prog["u_model"].write(sp_mat.T.astype("f4").tobytes())
                self.prog["u_emissive_mult"].value = float(sp_em)
                sp_vao.render(moderngl.TRIANGLES, vertices=sp_cnt)

        # Renderiza personagens e criaturas articulados
        eye_mult = 0.08 if (4.42 <= (t % 6.0) <= 4.52) else 1.30
        for inst, _, _, pose, mats in char_states:
            inst.rig.render(
                self.prog,
                mats,
                emissive_mult=max(0.45, flash_int),
                eye_mult=eye_mult,
                visible=pose.visible,
            )

        raw = self.fbo.read(components=3)
        arr = np.frombuffer(raw, dtype=np.uint8).reshape((self.internal_h, self.internal_w, 3))[::-1]
        return Image.fromarray(arr, mode="RGB").resize(
            (self.output_w, self.output_h),
            resample=Image.Resampling.NEAREST,
        )

    def prepare_scene(
        self,
        environment_type: str,
        camera_action: str,
        lighting_mood: str,
        entity: str,
        duration_sec: float,
        seed: int,
        characters: list[dict] | None = None,
        location_context: str = "",
        character_outfit: str = "explorer_night",
        required_props: list[str] | None = None,
        prop_action: str = "",
        npc_count: int = 0,
        group_mode: bool = False,
        protagonist_profile: dict | None = None,
    ) -> tuple[BuiltScene3D, list[object], tuple, list[CharacterInstance]]:
        scene = SceneBuilder3D.build(
            environment_type=environment_type,
            entity=entity,
            lighting_mood=lighting_mood,
            camera_action=camera_action,
            duration_sec=duration_sec,
            seed=seed,
            characters=characters,
            location_context=location_context,
            required_props=required_props,
            prop_action=prop_action,
        )
        s_vbo, s_vao, s_cnt = self._upload(scene.static_verts)
        l_vbo, l_vao, l_cnt = self._upload(scene.lamp_verts)
        e_vbo, e_vao, e_cnt = self._upload(scene.eyes_verts)
        h_vbo, h_vao, h_cnt = self._upload(scene.handle_verts)
        gpu_objs: list[object] = [v for v in (s_vbo, l_vbo, e_vbo, h_vbo, s_vao, l_vao, e_vao, h_vao) if v is not None]
        prop_vaos: list[tuple[AnimatedProp3D, object, int]] = []
        for ap in scene.animated_props:
            pvbo, pvao, pcnt = self._upload(ap.verts)
            if pvbo is not None and pvao is not None:
                gpu_objs.extend([pvbo, pvao])
                prop_vaos.append((ap, pvao, pcnt))
        scene_prop_vaos: list[tuple[ProceduralProp3D, object, int]] = []
        for sp in scene.scene_props:
            if sp.dynamic_rig is not None and isinstance(getattr(sp.dynamic_rig, "parts", None), dict):
                part_vaos: dict[str, tuple[tuple[float, float, float], str | None, object, int, bool]] = {}
                for p_name, p_data in sp.dynamic_rig.parts.items():
                    if not isinstance(p_data, dict):
                        continue
                    p_verts = np.asarray(p_data.get("verts", np.zeros((0, 10), dtype=np.float32)), dtype=np.float32)
                    pvbo, pvao, pcnt = self._upload(p_verts)
                    if pvbo is not None and pvao is not None:
                        gpu_objs.extend([pvbo, pvao])
                        piv = tuple(float(v) for v in p_data.get("pivot", (0.0, 0.0, 0.0)))
                        parent = p_data.get("parent")
                        is_em_p = bool(p_data.get("is_emissive", False)) or bool(sp.is_emissive)
                        part_vaos[str(p_name)] = (piv, str(parent) if parent else None, pvao, pcnt, is_em_p)
                if part_vaos:
                    scene_prop_vaos.append((sp, part_vaos, 0))
            else:
                svbo, svao, scnt = self._upload(sp.verts)
                if svbo is not None and svao is not None:
                    gpu_objs.extend([svbo, svao])
                    scene_prop_vaos.append((sp, svao, scnt))

        prof = protagonist_profile or {}
        char_specs = [dict(s) for s in (characters or [])]
        if group_mode or npc_count >= 2:
            target_npcs = min(4, max(2, int(npc_count or 2)))
            cur_npcs = sum(1 for c in char_specs if c.get("type") in _NPC_TYPES)
            while cur_npcs < target_npcs:
                char_specs.append(
                    {
                        "type": "partner_or_friend",
                        "anim": "idle_nervous" if cur_npcs % 2 == 0 else "look_back",
                        "outfit": "casual_home" if scene.is_residential else character_outfit,
                        "has_backpack": False if scene.is_residential else (cur_npcs == 0),
                    }
                )
                cur_npcs += 1

        char_instances: list[CharacterInstance] = []
        for idx_c, spec in enumerate(char_specs):
            ctype = str(spec.get("type", "partner_or_friend"))
            is_prot = spec.get("role") == "protagonist" or ctype in _PROTAGONIST_TYPES
            if is_prot and prof:
                if ctype == "protagonist" and prof.get("character_type"):
                    ctype = str(prof["character_type"])
                c_hair = str(spec.get("hair", prof.get("hair", "short")))
            else:
                c_hair = str(spec.get("hair", "long" if ctype in ("female_casual", "pale_woman_ghost") else "short"))

            has_antlers = bool(
                spec.get(
                    "has_antlers",
                    environment_type in ("forest_night", "forest_trail_night", "empty_road", "empty_highway", "campsite_night", "campsite_forest"),
                )
            )
            c_outfit = str(spec.get("outfit", "casual_home" if scene.is_residential else character_outfit))
            c_bp = spec.get("has_backpack")
            c_fl = spec.get("has_flashlight")
            if scene.is_residential:
                c_outfit = "casual_home"
                c_bp = False
                c_fl = False
            c_seed = seed + idx_c * 37
            rig = AssetRegistry().create_entity(
                ctype,
                seed=c_seed,
                outfit=c_outfit,
                has_backpack=c_bp,
                has_flashlight=c_fl,
                hair_style=c_hair,
                has_antlers=has_antlers,
            )
            rig.upload(self.ctx, self.prog)
            char_instances.append(CharacterInstance(spec=dict(spec), rig=rig, seed=c_seed))
            gpu_objs.append(rig)

        return scene, gpu_objs, (s_vao, s_cnt, l_vao, l_cnt, e_vao, e_cnt, h_vao, h_cnt, prop_vaos, scene_prop_vaos), char_instances

    def stream_scene_frames(
        self,
        environment_type: str,
        camera_action: str,
        lighting_mood: str,
        entity: str,
        duration_sec: float,
        n_frames: int,
        stdin_pipe,
        seed: int,
        global_t_offset: float = 0.0,
        camera_mode: str = "pov",
        characters: list[dict] | None = None,
        location_context: str = "",
        character_outfit: str = "explorer_night",
        camera_shot: str = "",
        focus_prop: str = "",
        required_props: list[str] | None = None,
        prop_action: str = "",
        npc_count: int = 0,
        group_mode: bool = False,
        protagonist_profile: dict | None = None,
    ) -> None:
        scene, gpu_objs, buffers, char_instances = self.prepare_scene(
            environment_type=environment_type,
            camera_action=camera_action,
            lighting_mood=lighting_mood,
            entity=entity,
            duration_sec=duration_sec,
            seed=seed,
            characters=characters,
            location_context=location_context,
            character_outfit=character_outfit,
            required_props=required_props,
            prop_action=prop_action,
            npc_count=npc_count,
            group_mode=group_mode,
            protagonist_profile=protagonist_profile,
        )
        dt = 1.0 / self.fps
        try:
            for lf in range(n_frames):
                t = lf * dt
                img = self.render_frame_image(
                    scene=scene,
                    camera_action=camera_action,
                    lighting_mood=lighting_mood,
                    t=t,
                    duration_sec=duration_sec,
                    buffers=buffers,
                    global_t=global_t_offset,
                    camera_mode=camera_mode,
                    char_instances=char_instances,
                    camera_shot=camera_shot,
                    focus_prop=focus_prop,
                    prop_action=prop_action,
                )
                stdin_pipe.write(img.tobytes())
        finally:
            for obj in gpu_objs:
                try:
                    obj.release()
                except Exception:
                    pass


# ==============================================================================
# INTERFACE PÚBLICA COMPATÍVEL COM video_composer.py (SHORTS 9:16 & LONGO 16:9)
# ==============================================================================

def _open_ffmpeg_raw_pipe(ffmpeg_bin: str, width: int, height: int, fps: int, out_mp4: Path) -> subprocess.Popen:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_bin,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-an",
        str(out_mp4),
    ]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)


def render_lowpoly3d_slideshow(
    script: AdaptedScript,
    scene_durations: list[float],
    audio_path: Path,
    out_slideshow_mp4: Path,
    ffmpeg_bin: str,
    channel_key: str = "terror",
    width: int = VIDEO_WIDTH,
    height: int = VIDEO_HEIGHT,
    fps: int = VIDEO_FPS,
) -> Path:
    """Renderiza cenas 3D Low-Poly PS1 em 9:16 (ou 16:9) mantendo a assinatura de `render_flat25d_slideshow`."""
    directives = plan_3d_directives_for_script(script, channel_key=channel_key)
    base_seed = _seed_from_text(f"{script.story_id}|{channel_key}")

    proc = _open_ffmpeg_raw_pipe(ffmpeg_bin, width, height, fps, out_slideshow_mp4)
    assert proc.stdin is not None
    global_t = 0.0

    try:
        with LowPoly3DRenderer(width=width, height=height, fps=fps) as renderer:
            for s_idx, (scene, dur, meta) in enumerate(zip(script.scenes, scene_durations, directives), start=1):
                n_frames = max(12, int(round(dur * fps)))
                chars = meta.get("characters", [])
                cam_mode = meta.get("camera_mode", "pov")
                cam_shot = meta.get("camera_shot", "")
                loc_ctx = meta.get("location_context", "")
                outfit = meta.get("character_outfit", "explorer_night")
                focus_prop = meta.get("focus_prop", "")
                req_props = meta.get("required_props", [])
                prop_action = meta.get("prop_action", "")
                c_names = [c.get("type", "?") for c in chars]
                label = (
                    f"{loc_ctx or meta['environment_type']} | {cam_shot or cam_mode} | {outfit} | "
                    f"props={req_props} | chars={c_names}"
                )
                print(f"  -> Renderizando Cena 3D PS1 {s_idx}/{len(script.scenes)} [{label}] ({dur:.1f}s)...")
                scene_seed = _seed_from_text(f"{script.story_id}|{channel_key}|{s_idx}|{scene.narration[:48]}")
                renderer.stream_scene_frames(
                    environment_type=meta["environment_type"],
                    camera_action=meta["camera_action"],
                    lighting_mood=meta["lighting_mood"],
                    entity=meta["entity"],
                    duration_sec=dur,
                    n_frames=n_frames,
                    stdin_pipe=proc.stdin,
                    seed=scene_seed,
                    global_t_offset=global_t,
                    camera_mode=cam_mode,
                    characters=chars,
                    location_context=loc_ctx,
                    character_outfit=outfit,
                    camera_shot=cam_shot,
                    focus_prop=focus_prop,
                    required_props=req_props,
                    prop_action=prop_action,
                    npc_count=int(meta.get("npc_count", 0) or 0),
                    group_mode=bool(meta.get("group_mode", False)),
                    protagonist_profile=getattr(script, "protagonist_profile", {}) or {},
                )
                global_t += dur
    finally:
        proc.stdin.close()
        stderr_data = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"Erro no pipe LowPoly3D -> FFmpeg (exit code {ret}): {stderr_data}")

    return out_slideshow_mp4


def render_lowpoly3d_long_scene(
    scene: LongSceneSpec,
    duration_sec: float,
    out_clip: Path,
    ffmpeg_bin: str,
    width: int = LONG_VIDEO_WIDTH,
    height: int = LONG_VIDEO_HEIGHT,
    fps: int = LONG_VIDEO_FPS,
    seed: int = 1998,
    renderer: LowPoly3DRenderer | None = None,
    protagonist_profile: dict | None = None,
) -> Path:
    """Renderiza um único clipe 16:9 3D PS1 para uma `LongSceneSpec`."""
    n_frames = max(15, int(round(duration_sec * fps)))
    proc = _open_ffmpeg_raw_pipe(ffmpeg_bin, width, height, fps, out_clip)
    assert proc.stdin is not None

    owns_renderer = renderer is None
    active_renderer = renderer or LowPoly3DRenderer(width=width, height=height, fps=fps)
    try:
        active_renderer.stream_scene_frames(
            environment_type=scene.environment_type,
            camera_action=scene.camera_action,
            lighting_mood=scene.lighting_mood,
            entity=scene.entity,
            duration_sec=duration_sec,
            n_frames=n_frames,
            stdin_pipe=proc.stdin,
            seed=seed,
            global_t_offset=scene.start_sec,
            camera_mode=getattr(scene, "camera_mode", "over_shoulder"),
            characters=getattr(scene, "characters", []) or [],
            location_context=getattr(scene, "location_context", ""),
            character_outfit=getattr(scene, "character_outfit", "explorer_night"),
            camera_shot=getattr(scene, "camera_shot", ""),
            focus_prop=getattr(scene, "focus_prop", ""),
            required_props=getattr(scene, "required_props", []) or [],
            prop_action=getattr(scene, "prop_action", ""),
            npc_count=int(getattr(scene, "npc_count", 0) or 0),
            group_mode=bool(getattr(scene, "group_mode", False)),
            protagonist_profile=protagonist_profile or {},
        )
    finally:
        proc.stdin.close()
        stderr_data = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        ret = proc.wait()
        if owns_renderer:
            active_renderer.close()
        if ret != 0:
            raise RuntimeError(
                f"Erro ao renderizar cena longa 3D {scene.scene_id} (code {ret}): {stderr_data}"
            )
    return out_clip


def render_lowpoly3d_long_clips(
    manifest: ProjectManifest,
    clips_dir: Path,
    ffmpeg_bin: str,
    force_clips: bool = False,
) -> tuple[list[Path], list[float]]:
    """Renderiza todas as cenas 16:9 do `ProjectManifest` reutilizando um único contexto OpenGL."""
    clips_dir.mkdir(parents=True, exist_ok=True)
    width = manifest.video_config.width or LONG_VIDEO_WIDTH
    height = manifest.video_config.height or LONG_VIDEO_HEIGHT
    fps = manifest.video_config.fps or LONG_VIDEO_FPS
    xfade_sec = manifest.video_config.crossfade_sec or LONG_CROSSFADE_SEC

    n_scenes = len(manifest.scenes)
    base_seed = _seed_from_text(f"{manifest.story_id}|{manifest.video_config.channel_key}")

    clip_paths: list[Path] = []
    display_durations: list[float] = []

    with LowPoly3DRenderer(width=width, height=height, fps=fps) as renderer:
        for idx, sc in enumerate(manifest.scenes):
            extra_tail = xfade_sec if (n_scenes > 1 and idx < n_scenes - 1) else 0.0
            render_dur = round(sc.duration_sec + extra_tail, 3)
            clip_out = clips_dir / f"clip_{sc.scene_id:03d}.mp4"

            if not clip_out.exists() or force_clips:
                c_mode = getattr(sc, "camera_mode", "over_shoulder")
                c_names = [c.get("type", "?") for c in (getattr(sc, "characters", []) or [])]
                print(
                    f"  -> Renderizando cena 3D PS1 {sc.scene_id}/{n_scenes} "
                    f"({sc.duration_sec:.1f}s | {sc.environment_type} | {c_mode} | chars={c_names})..."
                )
                render_lowpoly3d_long_scene(
                    scene=sc,
                    duration_sec=render_dur,
                    out_clip=clip_out,
                    ffmpeg_bin=ffmpeg_bin,
                    width=width,
                    height=height,
                    fps=fps,
                    seed=_seed_from_text(f"{manifest.story_id}|{manifest.video_config.channel_key}|{sc.scene_id}|{sc.narration[:48]}"),
                    renderer=renderer,
                    protagonist_profile=getattr(manifest, "protagonist_profile", {}) or {},
                )
            clip_paths.append(clip_out)
            display_durations.append(sc.duration_sec)

    return clip_paths, display_durations
