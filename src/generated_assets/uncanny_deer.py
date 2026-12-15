import math
import numpy as np
from src.prop_factory_3d import PropMeshBuilder

ASSET_ID = 'uncanny_deer'
ASSET_KIND = 'entity'
FALLBACK_NATIVE = 'skinwalker_creature'


class GeneratedAsset:
    def __init__(self, scale: float = 1.0, seed: int = 0):
        self.scale = scale
        self.seed = seed
        self.is_emissive = True
        self.light_color = (0.95, 0.90, 0.65)

        self.parts = {}
        self._build_mesh()

    def _build_mesh(self):
        s = self.scale

        # Color palette: Patchy dark fur, exposed pale bone, dark hooves, uncanny glowing eyes
        c_dark_fur = (0.13, 0.11, 0.10)
        c_patch_fur = (0.20, 0.16, 0.12)
        c_bone = (0.42, 0.38, 0.32)
        c_hoof = (0.05, 0.04, 0.04)
        c_eye_glow = (1.0, 0.94, 0.65)
        c_pupil = (0.02, 0.01, 0.01)

        # ------------------------------------------------------------------
        # 1. PELVIS (Root part at y ~ 0.88m)
        # ------------------------------------------------------------------
        mb = PropMeshBuilder()
        # Asymmetric hip block
        mb.add_box((0.01 * s, 0.0, 0.0), (0.22 * s, 0.16 * s, 0.28 * s), c_dark_fur)
        mb.add_box((0.03 * s, 0.02 * s, 0.04 * s), (0.18 * s, 0.14 * s, 0.22 * s), c_patch_fur)
        # Exposed spine base segment protruding backward
        mb.add_box((0.01 * s, 0.06 * s, 0.10 * s), (0.06 * s, 0.06 * s, 0.14 * s), c_bone)
        self.parts['pelvis'] = {
            'verts': mb.build_array(),
            'pivot': (0.0, 0.88 * s, 0.10 * s),
            'parent': None,
            'is_emissive': False,
            'is_eye': False
        }

        # ------------------------------------------------------------------
        # 2. TORSO (Twisted spine & patchy ribcage)
        # ------------------------------------------------------------------
        mb = PropMeshBuilder()
        # Lower spine / abdomen (twisted slightly left)
        mb.add_box((-0.01 * s, 0.10 * s, -0.16 * s), (0.20 * s, 0.18 * s, 0.28 * s), c_dark_fur)
        # Upper twisted ribcage (shifted right and tilted)
        mb.add_box((0.02 * s, 0.24 * s, -0.32 * s), (0.24 * s, 0.22 * s, 0.30 * s), c_patch_fur)
        # Exposed protruding ribs (asymmetric bone spikes)
        mb.add_box((-0.13 * s, 0.22 * s, -0.30 * s), (0.04 * s, 0.03 * s, 0.18 * s), c_bone)
        mb.add_box((0.14 * s, 0.26 * s, -0.34 * s), (0.04 * s, 0.03 * s, 0.14 * s), c_bone)
        # Vertebrae ridge along back
        for i in range(4):
            mb.add_box((0.01 * s + i * 0.005 * s, 0.33 * s + i * 0.02 * s, -0.12 * s - i * 0.08 * s),
                       (0.05 * s, 0.05 * s, 0.06 * s), c_bone)
        self.parts['torso'] = {
            'verts': mb.build_array(),
            'pivot': (0.0, 0.08 * s, -0.05 * s),
            'parent': 'pelvis',
            'is_emissive': False,
            'is_eye': False
        }

        # ------------------------------------------------------------------
        # 3. NECK (Unnervingly long and thin)
        # ------------------------------------------------------------------
        mb = PropMeshBuilder()
        # Long neck segment tilted forward and slightly off-center
        mb.add_box((0.015 * s, 0.16 * s, -0.06 * s), (0.11 * s, 0.34 * s, 0.12 * s), c_dark_fur)
        mb.add_box((0.01 * s, 0.22 * s, -0.04 * s), (0.09 * s, 0.26 * s, 0.10 * s), c_patch_fur)
        # Vertebrae bumps
        for j in range(3):
            mb.add_box((0.01 * s, 0.10 * s + j * 0.10 * s, 0.01 * s),
                       (0.04 * s, 0.04 * s, 0.04 * s), c_bone)
        self.parts['neck'] = {
            'verts': mb.build_array(),
            'pivot': (0.01 * s, 0.32 * s, -0.42 * s),
            'parent': 'torso',
            'is_emissive': False,
            'is_eye': False
        }

        # ------------------------------------------------------------------
        # 4. HEAD (Wide staring eyes, flat human-like demeanor, asymmetric antlers)
        # ------------------------------------------------------------------
        mb = PropMeshBuilder()
        # Head base / skull - uncanny hybrid shape
        mb.add_box((0.0, 0.08 * s, -0.10 * s), (0.18 * s, 0.16 * s, 0.22 * s), c_dark_fur)
        # Elongated snout (thin deer muzzle)
        mb.add_box((0.0, 0.05 * s, -0.24 * s), (0.11 * s, 0.09 * s, 0.16 * s), c_patch_fur)
        # Wide flat human-like forehead ridge
        mb.add_box((0.0, 0.14 * s, -0.12 * s), (0.19 * s, 0.06 * s, 0.12 * s), c_bone)
        # Slit mouth line
        mb.add_box((0.0, 0.02 * s, -0.25 * s), (0.10 * s, 0.015 * s, 0.12 * s), (0.04, 0.02, 0.02))

        # Wide unblinking glowing eyes staring unnaturally forward
        # Left Eye
        mb.add_box((-0.075 * s, 0.09 * s, -0.19 * s), (0.04 * s, 0.04 * s, 0.02 * s), c_eye_glow, emissive=1.0)
        mb.add_box((-0.075 * s, 0.09 * s, -0.201 * s), (0.015 * s, 0.025 * s, 0.01 * s), c_pupil)
        # Right Eye (slightly higher to enhance asymmetry)
        mb.add_box((0.075 * s, 0.105 * s, -0.19 * s), (0.04 * s, 0.04 * s, 0.02 * s), c_eye_glow, emissive=1.0)
        mb.add_box((0.075 * s, 0.105 * s, -0.201 * s), (0.015 * s, 0.025 * s, 0.01 * s), c_pupil)

        # Twisted Asymmetric Antlers
        # Left antler - tall, jagged branch
        mb.add_box((-0.06 * s, 0.24 * s, -0.06 * s), (0.03 * s, 0.20 * s, 0.03 * s), c_bone)
        mb.add_box((-0.10 * s, 0.32 * s, -0.09 * s), (0.025 * s, 0.12 * s, 0.025 * s), c_bone)
        mb.add_box((-0.04 * s, 0.38 * s, -0.04 * s), (0.02 * s, 0.14 * s, 0.02 * s), c_bone)
        # Right antler - gnarled, broken stump with a lateral prong
        mb.add_box((0.06 * s, 0.20 * s, -0.06 * s), (0.035 * s, 0.10 * s, 0.035 * s), c_bone)
        mb.add_box((0.11 * s, 0.23 * s, -0.04 * s), (0.08 * s, 0.025 * s, 0.025 * s), c_bone)

        self.parts['head'] = {
            'verts': mb.build_array(),
            'pivot': (0.01 * s, 0.30 * s, -0.08 * s),
            'parent': 'neck',
            'is_emissive': True,
            'is_eye': True
        }

        # ------------------------------------------------------------------
        # 5. HIND LEGS (Elongated, thin, creepy proportions)
        # ------------------------------------------------------------------
        # Left Hind Upper Leg (l_hip)
        mb = PropMeshBuilder()
        mb.add_box((0.0, -0.21 * s, 0.0), (0.08 * s, 0.42 * s, 0.09 * s), c_dark_fur)
        mb.add_box((0.01 * s, -0.20 * s, 0.01 * s), (0.06 * s, 0.36 * s, 0.07 * s), c_bone)
        self.parts['l_hip'] = {
            'verts': mb.build_array(),
            'pivot': (-0.11 * s, -0.02 * s, 0.06 * s),
            'parent': 'pelvis',
            'is_emissive': False,
            'is_eye': False
        }

        # Left Hind Lower Leg (l_knee)
        mb = PropMeshBuilder()
        mb.add_box((0.0, -0.22 * s, 0.0), (0.05 * s, 0.44 * s, 0.05 * s), c_bone)
        mb.add_box((0.0, -0.42 * s, 0.01 * s), (0.06 * s, 0.07 * s, 0.08 * s), c_hoof)
        self.parts['l_knee'] = {
            'verts': mb.build_array(),
            'pivot': (0.0, -0.42 * s, 0.0),
            'parent': 'l_hip',
            'is_emissive': False,
            'is_eye': False
        }

        # Right Hind Upper Leg (r_hip)
        mb = PropMeshBuilder()
        mb.add_box((0.0, -0.21 * s, 0.0), (0.08 * s, 0.42 * s, 0.09 * s), c_dark_fur)
        mb.add_box((-0.01 * s, -0.18 * s, -0.01 * s), (0.06 * s, 0.36 * s, 0.07 * s), c_patch_fur)
        self.parts['r_hip'] = {
            'verts': mb.build_array(),
            'pivot': (0.13 * s, -0.02 * s, 0.06 * s),
            'parent': 'pelvis',
            'is_emissive': False,
            'is_eye': False
        }

        # Right Hind Lower Leg (r_knee)
        mb = PropMeshBuilder()
        mb.add_box((0.0, -0.22 * s, 0.0), (0.05 * s, 0.44 * s, 0.05 * s), c_bone)
        mb.add_box((0.0, -0.42 * s, 0.01 * s), (0.06 * s, 0.07 * s, 0.08 * s), c_hoof)
        self.parts['r_knee'] = {
            'verts': mb.build_array(),
            'pivot': (0.0, -0.42 * s, 0.0),
            'parent': 'r_hip',
            'is_emissive': False,
            'is_eye': False
        }

        # ------------------------------------------------------------------
        # 6. FORELEGS (Elongated thin front legs)
        # ------------------------------------------------------------------
        # Left Fore Shoulder (l_shoulder)
        mb = PropMeshBuilder()
        mb.add_box((0.0, -0.20 * s, 0.0), (0.07 * s, 0.40 * s, 0.08 * s), c_dark_fur)
        mb.add_box((0.0, -0.18 * s, 0.0), (0.05 * s, 0.34 * s, 0.06 * s), c_bone)
        self.parts['l_shoulder'] = {
            'verts': mb.build_array(),
            'pivot': (-0.12 * s, 0.16 * s, -0.32 * s),
            'parent': 'torso',
            'is_emissive': False,
            'is_eye': False
        }

        # Left Fore Elbow (l_elbow)
        mb = PropMeshBuilder()
        mb.add_box((0.0, -0.22 * s, 0.0), (0.045 * s, 0.44 * s, 0.045 * s), c_bone)
        mb.add_box((0.0, -0.42 * s, -0.01 * s), (0.055 * s, 0.07 * s, 0.075 * s), c_hoof)
        self.parts['l_elbow'] = {
            'verts': mb.build_array(),
            'pivot': (0.0, -0.40 * s, 0.0),
            'parent': 'l_shoulder',
            'is_emissive': False,
            'is_eye': False
        }

        # Right Fore Shoulder (r_shoulder)
        mb = PropMeshBuilder()
        mb.add_box((0.0, -0.20 * s, 0.0), (0.07 * s, 0.40 * s, 0.08 * s), c_patch_fur)
        mb.add_box((0.0, -0.18 * s, 0.0), (0.05 * s, 0.34 * s, 0.06 * s), c_bone)
        self.parts['r_shoulder'] = {
            'verts': mb.build_array(),
            'pivot': (0.14 * s, 0.16 * s, -0.32 * s),
            'parent': 'torso',
            'is_emissive': False,
            'is_eye': False
        }

        # Right Fore Elbow (r_elbow)
        mb = PropMeshBuilder()
        mb.add_box((0.0, -0.22 * s, 0.0), (0.045 * s, 0.44 * s, 0.045 * s), c_bone)
        mb.add_box((0.0, -0.42 * s, -0.01 * s), (0.055 * s, 0.07 * s, 0.075 * s), c_hoof)
        self.parts['r_elbow'] = {
            'verts': mb.build_array(),
            'pivot': (0.0, -0.40 * s, 0.0),
            'parent': 'r_shoulder',
            'is_emissive': False,
            'is_eye': False
        }

    def update(self, t: float, action: str = 'idle') -> dict:
        part_transforms = {}

        # Creepy unnatural idle swaying and twitching
        freq = 1.2 if action == 'idle' else 3.5
        amplitude = 1.0 if action == 'idle' else 2.0

        # Uncanny twitch pulse
        twitch = 0.0
        if math.sin(t * 3.7) > 0.88:
            twitch = (math.sin(t * 45.0) * 0.12)

        # Spine sway (torso)
        torso_rx = math.sin(t * freq) * 0.04 * amplitude
        torso_rz = math.cos(t * freq * 0.7) * 0.06 * amplitude + twitch * 0.5
        part_transforms['torso'] = {'pos': (0.0, 0.0, 0.0), 'rot': (torso_rx, 0.0, torso_rz), 'emissive_mult': 1.0}

        # Neck posture (leaning awkwardly)
        neck_rx = math.sin(t * freq * 1.1) * 0.05
        neck_ry = math.sin(t * freq * 0.5) * 0.10 + twitch
        part_transforms['neck'] = {'pos': (0.0, 0.0, 0.0), 'rot': (neck_rx, neck_ry, 0.0), 'emissive_mult': 1.0}

        # Head unnatural staring tilt
        head_rx = -0.08 + math.sin(t * freq * 0.8) * 0.04
        head_rz = 0.08 + twitch * 1.5  # Asymmetric head cocking
        part_transforms['head'] = {
            'pos': (0.0, 0.0, 0.0),
            'rot': (head_rx, 0.0, head_rz),
            'emissive_mult': 1.0 + (math.sin(t * 5.0) * 0.15 if twitch != 0 else 0.0)
        }

        # Legs subtle unnatural twitch / stance offset
        leg_phase = math.sin(t * freq * 0.9) * 0.06 * amplitude
        part_transforms['l_hip'] = {'pos': (0.0, 0.0, 0.0), 'rot': (leg_phase, 0.0, 0.03), 'emissive_mult': 1.0}
        part_transforms['l_knee'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-leg_phase * 0.5, 0.0, 0.0), 'emissive_mult': 1.0}

        part_transforms['r_hip'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-leg_phase, 0.0, -0.03), 'emissive_mult': 1.0}
        part_transforms['r_knee'] = {'pos': (0.0, 0.0, 0.0), 'rot': (leg_phase * 0.5, 0.0, 0.0), 'emissive_mult': 1.0}

        part_transforms['l_shoulder'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-leg_phase * 0.8, 0.0, 0.0), 'emissive_mult': 1.0}
        part_transforms['l_elbow'] = {'pos': (0.0, 0.0, 0.0), 'rot': (leg_phase * 0.4, 0.0, 0.0), 'emissive_mult': 1.0}

        part_transforms['r_shoulder'] = {'pos': (0.0, 0.0, 0.0), 'rot': (leg_phase * 0.8, 0.0, 0.0), 'emissive_mult': 1.0}
        part_transforms['r_elbow'] = {'pos': (0.0, 0.0, 0.0), 'rot': (-leg_phase * 0.4, 0.0, 0.0), 'emissive_mult': 1.0}

        part_transforms['pelvis'] = {'pos': (0.0, math.sin(t * freq) * 0.02, 0.0), 'rot': (0.0, 0.0, 0.0), 'emissive_mult': 1.0}

        return {
            'pos': (0.0, 0.0, 0.0),
            'rot': (0.0, 0.0, 0.0),
            'emissive_mult': 1.0,
            'part_transforms': part_transforms
        }