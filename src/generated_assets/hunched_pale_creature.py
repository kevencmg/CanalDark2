import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'hunched_pale_creature'
ASSET_KIND = 'entity'
FALLBACK_NATIVE = 'skinwalker_biped'


def _get_mesh(mb: PropMeshBuilder) -> np.ndarray:
    if hasattr(mb, 'get_vertex_data'):
        return mb.get_vertex_data()
    elif hasattr(mb, 'build_array'):
        return mb.build_array()
    elif hasattr(mb, 'to_array'):
        return mb.to_array()
    elif hasattr(mb, 'build'):
        return mb.build()
    return np.zeros((0, 10), dtype=np.float32)


class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        s = scale
        self.is_emissive = True
        self.light_color = (0.95, 0.95, 0.65)

        # Palette definition (sickly pale translucent skin, prominent bone, dark hollows)
        skin_pale = (0.78, 0.77, 0.72)
        skin_shaded = (0.56, 0.54, 0.50)
        spine_bone = (0.88, 0.86, 0.80)
        eye_glow = (0.95, 0.95, 0.65)
        mouth_dark = (0.12, 0.08, 0.08)

        self.parts = {}

        # ---------------------------------------------------------------------
        # 1. PELVIS (Root offset)
        # ---------------------------------------------------------------------
        mb = PropMeshBuilder()
        mb.add_box((0.0, 0.0, 0.0), (0.24 * s, 0.16 * s, 0.18 * s), skin_shaded)
        mb.add_box((-0.12 * s, 0.0, 0.0), (0.06 * s, 0.14 * s, 0.14 * s), skin_pale)
        mb.add_box((0.12 * s, 0.0, 0.0), (0.06 * s, 0.14 * s, 0.14 * s), skin_pale)
        mb.add_box((0.0, 0.05 * s, 0.08 * s), (0.06 * s, 0.08 * s, 0.06 * s), spine_bone)

        self.parts['pelvis'] = {
            'verts': _get_mesh(mb),
            'pivot': (0.0, 1.15 * s, 0.0),
            'parent': None,
            'is_emissive': False,
            'is_eye': False
        }

        # ---------------------------------------------------------------------
        # 2. TORSO (Severely hunched forward ribcage + protruding spine)
        # ---------------------------------------------------------------------
        mb = PropMeshBuilder()
        # Sunken lower abdomen
        mb.add_box((0.0, 0.10 * s, -0.04 * s), (0.20 * s, 0.22 * s, 0.16 * s), skin_shaded)
        # Upper chest hunched forward
        mb.add_box((0.0, 0.30 * s, -0.14 * s), (0.32 * s, 0.30 * s, 0.22 * s), skin_pale)
        # Rib contours on sides
        for i in range(4):
            ry = (0.22 + i * 0.05) * s
            mb.add_box((-0.15 * s, ry, -0.14 * s), (0.03 * s, 0.025 * s, 0.20 * s), spine_bone)
            mb.add_box((0.15 * s, ry, -0.14 * s), (0.03 * s, 0.025 * s, 0.20 * s), spine_bone)

        # Prominently protruding spine vertebrae along back
        for i in range(7):
            sy = (0.04 + i * 0.06) * s
            sz = (0.09 - i * 0.022) * s
            mb.add_box((0.0, sy, sz), (0.05 * s, 0.045 * s, 0.07 * s), spine_bone)
            mb.add_box((0.0, sy, sz + 0.04 * s), (0.025 * s, 0.03 * s, 0.04 * s), spine_bone)

        self.parts['torso'] = {
            'verts': _get_mesh(mb),
            'pivot': (0.0, 1.15 * s, 0.0),
            'parent': 'pelvis',
            'is_emissive': False,
            'is_eye': False
        }

        # ---------------------------------------------------------------------
        # 3. NECK (Long, thin, extending forward)
        # ---------------------------------------------------------------------
        mb = PropMeshBuilder()
        mb.add_box((0.0, 0.10 * s, -0.05 * s), (0.09 * s, 0.24 * s, 0.09 * s), skin_pale)
        # Cervical spine knobs
        for i in range(3):
            mb.add_box((0.0, (0.04 + i * 0.07) * s, 0.0), (0.04 * s, 0.04 * s, 0.04 * s), spine_bone)

        self.parts['neck'] = {
            'verts': _get_mesh(mb),
            'pivot': (0.0, 1.65 * s, -0.28 * s),
            'parent': 'torso',
            'is_emissive': False,
            'is_eye': False
        }

        # ---------------------------------------------------------------------
        # 4. HEAD (Emaciated skull, dark sockets, glowing pale eyes)
        # ---------------------------------------------------------------------
        mb = PropMeshBuilder()
        # Cranium
        mb.add_box((0.0, 0.12 * s, -0.02 * s), (0.18 * s, 0.20 * s, 0.22 * s), skin_pale)
        # Forehead brow
        mb.add_box((0.0, 0.18 * s, -0.08 * s), (0.19 * s, 0.05 * s, 0.10 * s), spine_bone)
        # Dark sunken eye sockets
        mb.add_box((-0.05 * s, 0.12 * s, -0.11 * s), (0.05 * s, 0.04 * s, 0.03 * s), mouth_dark)
        mb.add_box((0.05 * s, 0.12 * s, -0.11 * s), (0.05 * s, 0.04 * s, 0.03 * s), mouth_dark)
        # Emissive glowing eyes
        mb.add_box((-0.05 * s, 0.12 * s, -0.125 * s), (0.03 * s, 0.025 * s, 0.02 * s), eye_glow, emissive=1.0)
        mb.add_box((0.05 * s, 0.12 * s, -0.125 * s), (0.03 * s, 0.025 * s, 0.02 * s), eye_glow, emissive=1.0)
        # Sunken, distended jaw cavity
        mb.add_box((0.0, 0.03 * s, -0.05 * s), (0.13 * s, 0.09 * s, 0.16 * s), skin_shaded)
        mb.add_box((0.0, 0.05 * s, -0.11 * s), (0.10 * s, 0.04 * s, 0.04 * s), mouth_dark)

        self.parts['head'] = {
            'verts': _get_mesh(mb),
            'pivot': (0.0, 1.85 * s, -0.40 * s),
            'parent': 'neck',
            'is_emissive': True,
            'is_eye': True
        }

        # ---------------------------------------------------------------------
        # 5. SHOULDERS & ARMS (Unnaturally long emaciated limbs)
        # ---------------------------------------------------------------------
        for side, s_prefix, px in ((-1.0, 'l', -0.18), (1.0, 'r', 0.18)):
            # Shoulder / Upper Arm
            mb = PropMeshBuilder()
            mb.add_box((0.0, 0.0, 0.0), (0.10 * s, 0.10 * s, 0.10 * s), spine_bone)
            mb.add_box((0.0, -0.26 * s, 0.0), (0.07 * s, 0.52 * s, 0.07 * s), skin_pale)

            self.parts[f'{s_prefix}_shoulder'] = {
                'verts': _get_mesh(mb),
                'pivot': (px * s, 1.58 * s, -0.24 * s),
                'parent': 'torso',
                'is_emissive': False,
                'is_eye': False
            }

            # Elbow / Forearm & Spindly Claws
            mb = PropMeshBuilder()
            mb.add_box((0.0, -0.28 * s, 0.0), (0.06 * s, 0.56 * s, 0.06 * s), skin_pale)
            mb.add_box((0.0, -0.60 * s, 0.02 * s), (0.08 * s, 0.08 * s, 0.06 * s), skin_shaded)

            # 4 elongated claw-like fingers
            for f_idx, fx in enumerate((-0.03, -0.01, 0.01, 0.03)):
                mb.add_box((fx * s, -0.72 * s, 0.02 * s), (0.015 * s, 0.16 * s, 0.015 * s), spine_bone)

            self.parts[f'{s_prefix}_elbow'] = {
                'verts': _get_mesh(mb),
                'pivot': (px * s, 1.06 * s, -0.24 * s),
                'parent': f'{s_prefix}_shoulder',
                'is_emissive': False,
                'is_eye': False
            }

        # ---------------------------------------------------------------------
        # 6. HIPS & LEGS
        # ---------------------------------------------------------------------
        for side, s_prefix, px in ((-1.0, 'l', -0.10), (1.0, 'r', 0.10)):
            # Thigh
            mb = PropMeshBuilder()
            mb.add_box((0.0, -0.28 * s, 0.0), (0.10 * s, 0.56 * s, 0.10 * s), skin_pale)

            self.parts[f'{s_prefix}_hip'] = {
                'verts': _get_mesh(mb),
                'pivot': (px * s, 1.15 * s, 0.0),
                'parent': 'pelvis',
                'is_emissive': False,
                'is_eye': False
            }

            # Knee / Shin / Foot
            mb = PropMeshBuilder()
            mb.add_box((0.0, 0.0, -0.04 * s), (0.07 * s, 0.08 * s, 0.04 * s), spine_bone)
            mb.add_box((0.0, -0.28 * s, 0.0), (0.08 * s, 0.56 * s, 0.08 * s), skin_pale)
            mb.add_box((0.0, -0.57 * s, -0.10 * s), (0.08 * s, 0.05 * s, 0.24 * s), skin_shaded)

            self.parts[f'{s_prefix}_knee'] = {
                'verts': _get_mesh(mb),
                'pivot': (px * s, 0.59 * s, 0.0),
                'parent': f'{s_prefix}_hip',
                'is_emissive': False,
                'is_eye': False
            }

    def update(self, t: float, action: str = 'idle') -> dict:
        part_transforms = {}

        if action in ('walk', 'run'):
            speed = 7.0 if action == 'walk' else 11.0
            stride = math.sin(t * speed)

            part_transforms['pelvis'] = {
                'pos': (0.0, math.abs(math.sin(t * speed * 2.0)) * 0.04, 0.0),
                'rot': (0.1, math.sin(t * speed) * 0.08, 0.0),
                'emissive_mult': 1.0
            }
            part_transforms['torso'] = {
                'pos': (0.0, 0.0, 0.0),
                'rot': (0.05 + math.sin(t * speed * 2.0) * 0.03, 0.0, 0.0),
                'emissive_mult': 1.0
            }
            part_transforms['neck'] = {
                'pos': (0.0, 0.0, 0.0),
                'rot': (-0.05 + math.cos(t * speed * 2.0) * 0.05, 0.0, 0.0),
                'emissive_mult': 1.0
            }
            part_transforms['head'] = {
                'pos': (0.0, 0.0, 0.0),
                'rot': (math.sin(t * speed * 4.0) * 0.06, math.sin(t * speed) * 0.12, 0.0),
                'emissive_mult': 1.0
            }

            # Legs alternating stride
            part_transforms['l_hip'] = {'pos': (0.0, 0.0, 0.0), 'rot': (stride * 0.45, 0.0, 0.0), 'emissive_mult': 1.0}
            part_transforms['r_hip'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-stride * 0.45, 0.0, 0.0), 'emissive_mult': 1.0}
            part_transforms['l_knee'] = {'pos': (0.0, 0.0, 0.0), 'rot': (max(0.0, -stride * 0.4), 0.0, 0.0), 'emissive_mult': 1.0}
            part_transforms['r_knee'] = {'pos': (0.0, 0.0, 0.0), 'rot': (max(0.0, stride * 0.4), 0.0, 0.0), 'emissive_mult': 1.0}

            # Long swinging arms
            part_transforms['l_shoulder'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-stride * 0.35, 0.0, 0.1), 'emissive_mult': 1.0}
            part_transforms['r_shoulder'] = {'pos': (0.0, 0.0, 0.0), 'rot': (stride * 0.35, 0.0, -0.1), 'emissive_mult': 1.0}
            part_transforms['l_elbow'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-0.2, 0.0, 0.0), 'emissive_mult': 1.0}
            part_transforms['r_elbow'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-0.2, 0.0, 0.0), 'emissive_mult': 1.0}

        elif action == 'attack':
            # Aggressive forward lunge
            lunge = math.sin(t * 12.0)
            part_transforms['pelvis'] = {'pos': (0.0, -0.08, -0.1), 'rot': (0.2, 0.0, 0.0), 'emissive_mult': 1.2}
            part_transforms['torso'] = {'pos': (0.0, 0.0, 0.0), 'rot': (0.15, 0.0, 0.0), 'emissive_mult': 1.0}
            part_transforms['head'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-0.2, lunge * 0.25, 0.0), 'emissive_mult': 1.5}
            part_transforms['l_shoulder'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-0.8 + lunge * 0.4, 0.2, 0.0), 'emissive_mult': 1.0}
            part_transforms['r_shoulder'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-0.8 - lunge * 0.4, -0.2, 0.0), 'emissive_mult': 1.0}
            part_transforms['l_elbow'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-0.5, 0.0, 0.0), 'emissive_mult': 1.0}
            part_transforms['r_elbow'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-0.5, 0.0, 0.0), 'emissive_mult': 1.0}

        else:
            # Idle eerie breathing + sudden twitch
            breath = math.sin(t * 1.8) * 0.03
            twitch = 0.12 if (math.sin(t * 4.2) > 0.85) else 0.0

            part_transforms['pelvis'] = {'pos': (0.0, breath * 0.5, 0.0), 'rot': (0.0, 0.0, 0.0), 'emissive_mult': 1.0}
            part_transforms['torso'] = {'pos': (0.0, 0.0, 0.0), 'rot': (breath, 0.0, 0.0), 'emissive_mult': 1.0}
            part_transforms['neck'] = {'pos': (0.0, 0.0, 0.0), 'rot': (breath * 0.5, 0.0, 0.0), 'emissive_mult': 1.0}
            part_transforms['head'] = {'pos': (0.0, 0.0, 0.0), 'rot': (twitch, twitch * 1.5, 0.0), 'emissive_mult': 1.0}
            part_transforms['l_shoulder'] = {'pos': (0.0, 0.0, 0.0), 'rot': (0.05, 0.0, 0.05 + breath), 'emissive_mult': 1.0}
            part_transforms['r_shoulder'] = {'pos': (0.0, 0.0, 0.0), 'rot': (0.05, 0.0, -0.05 - breath), 'emissive_mult': 1.0}
            part_transforms['l_elbow'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-0.1, 0.0, 0.0), 'emissive_mult': 1.0}
            part_transforms['r_elbow'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-0.1, 0.0, 0.0), 'emissive_mult': 1.0}

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': 1.0,
            'part_transforms': part_transforms
        }