"""Schema intermediário (project_manifest.json) para vídeos longos 16:9 e extração de Shorts derivados."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from src.config import (
    LONG_AMBIENT_DB,
    LONG_CROSSFADE_SEC,
    LONG_HORROR_STYLE_PREFIX,
    LONG_VIDEO_FPS,
    LONG_VIDEO_HEIGHT,
    LONG_VIDEO_WIDTH,
    LONG_VOICE_TARGET_LUFS,
)

ALLOWED_CAMERA_MOTIONS = {
    "slow_zoom_in",
    "slow_zoom_out",
    "pan_horizontal",
    "pan_left",
    "pan_right",
    "drift_up_zoom",
    "drift_down_zoom",
}
ALLOWED_ENVIRONMENTS = {
    # 12 Ambientes Canônicos
    "attic_or_storage",
    "bedroom_night",
    "living_room_cozy",
    "kitchen_dining",
    "bathroom_mirror",
    "front_porch_night",
    "backyard_firepit",
    "home_hallway",
    "forest_trail_night",
    "campsite_forest",
    "empty_highway",
    "night_shift_facility",
    # Aliases legados compatíveis
    "forest_night",
    "campsite_night",
    "empty_road",
    "dark_corridor",
    "stairwell",
    "abandoned_house",
    "residential_house",
    "living_room",
    "kitchen",
    "bedroom_door",
    "bedroom",
    "bathroom",
    "porch_night",
    "forest_trail",
    "commercial_hallway",
    "underground_garage",
    "security_room",
}
ALLOWED_LOCATION_CONTEXTS = set(ALLOWED_ENVIRONMENTS)
RESIDENTIAL_CONTEXTS = {
    "attic_or_storage",
    "bedroom_night",
    "living_room_cozy",
    "kitchen_dining",
    "bathroom_mirror",
    "front_porch_night",
    "backyard_firepit",
    "home_hallway",
    "residential_house",
    "bedroom_door",
    "living_room",
    "kitchen",
    "bathroom",
    "bedroom",
    "porch_night",
}
HALLWAY_CONTEXTS = {"home_hallway", "commercial_hallway", "dark_corridor"}
FOREST_OUTDOOR_CONTEXTS = {
    "forest_trail_night",
    "forest_night",
    "forest_trail",
    "campsite_forest",
    "campsite_night",
}
EXIT_SIGN_ALLOWED_CONTEXTS = {"commercial_hallway", "night_shift_facility", "security_room", "dark_corridor"}
ALLOWED_OUTFITS = {"casual_home", "explorer_night"}
ALLOWED_CAMERA_SHOTS = {
    "action_focus",
    "medium_character",
    "prop_closeup",
    "over_shoulder",
    "mirror_or_window_view",
    "entity_reveal",
    "creature_detail",
    "pov_look",
}
ALLOWED_PROP_ACTIONS = {
    "",
    "idle_subtle",
    "vibrate_shake",
    "slide_across",
    "swing_or_rock",
    "power_on_flicker",
    "topple_fall",
    "creak_open",
    # Aliases legados
    "slide_object",
    "vibrate_object",
    "light_or_screen_flash",
    "door_creak_open",
    "handle_shake",
}
ALLOWED_CAMERA_ACTIONS = {"walk_forward", "look_around", "creep_zoom", "panic_run"}
ALLOWED_LIGHTING_MOODS = {"cold_moonlight", "fluorescent_flicker", "emergency_red", "sodium_amber", "pitch_dark", "warm_domestic"}
ALLOWED_ENTITIES = {"none", "glowing_eyes", "tall_silhouette", "both"}
ALLOWED_CAMERA_MODES = {
    "pov",
    "over_shoulder",
    "third_person_side",
    "establishing_threat",
    "jumpscare_zoom",
    "medium_character",
    "prop_closeup",
    "action_focus",
    "mirror_or_window_view",
    "entity_reveal",
    "creature_detail",
    "pov_look",
}
ALLOWED_CHARACTER_TYPES = {
    "protagonist",
    "human_npc",
    "skinwalker_creature",
    "ghost_apparition",
    "female_casual",
    "male_casual",
    "explorer_hiker",
    "ranger_guard",
    "partner_or_friend",
    "child_or_elderly",
    "skinwalker_biped",
    "crawler_quadruped",
    "mimic_doppleganger",
    "glowing_eyes_swarm",
    "hooded_stalker",
    "masked_intruder",
    "creepy_stranger",
    "shadow_person",
    "pale_woman_ghost",
    "mirror_reflection_entity",
    "ceiling_corner_entity",
}
ALLOWED_ANIM_STATES = {
    "walk",
    "walk_cautious",
    "sneak",
    "idle_nervous",
    "sitting_couch",
    "lying_bed",
    "holding_phone",
    "looking_out_window",
    "turn_head_slow",
    "recoil_fear",
    "lurk_peek",
    "stalk_crawl",
    "twitch_neck",
    "sprint_charge",
    "panic_run",
    "stand_staring",
    "knock_window_door",
    "slow_approach",
    "hide_behind_cover",
    "flicker_phase",
    "float_hover",
    "peek_doorway",
    "vanish_on_light",
    "lying_sofa",
    "sitting_stare",
    "react_door",
    "look_back",
}


@dataclass
class VideoConfig:
    mode: str = "long"
    aspect_ratio: str = "16:9"
    width: int = LONG_VIDEO_WIDTH
    height: int = LONG_VIDEO_HEIGHT
    fps: int = LONG_VIDEO_FPS
    channel_key: str = "terror"
    channel_name: str = "Historinhas Assombradas"
    tts_provider: str = "edge"
    voice: str = "pt-BR-AntonioNeural"
    target_lufs: float = LONG_VOICE_TARGET_LUFS
    ambient_db: float = LONG_AMBIENT_DB
    crossfade_sec: float = LONG_CROSSFADE_SEC
    style_prefix: str = LONG_HORROR_STYLE_PREFIX
    visual_style: str = "lowpoly3d"
    burn_subtitles: bool = True
    total_words: int = 0
    total_duration_sec: float = 0.0
    youtube_title: str = ""
    caption_text: str = ""
    hashtags: list[str] = field(default_factory=list)


@dataclass
class AudioChunkMeta:
    chunk_index: int
    chapter_index: int
    audio_path: str
    text: str
    word_count: int
    start_sec: float
    end_sec: float
    duration_sec: float


@dataclass
class ChapterSpec:
    chapter_index: int
    chapter_id: str
    title: str
    role: str
    ambient_profile: str
    narration_text: str
    word_count: int
    start_sec: float
    end_sec: float
    duration_sec: float
    chunks: list[AudioChunkMeta] = field(default_factory=list)


@dataclass
class SfxCue:
    type: str
    cue_text: str
    action_offset_sec: float
    offset_sec: float


@dataclass
class LongSceneSpec:
    scene_id: int
    chapter_index: int
    start_sec: float
    end_sec: float
    duration_sec: float
    narration: str
    visual_prompt: str
    camera_motion: str
    sfx: list[SfxCue] = field(default_factory=list)
    tension_score: float = 0.0
    is_short_hook: bool = False
    image_path: str = ""
    environment_type: str = "dark_corridor"
    camera_action: str = "walk_forward"
    lighting_mood: str = "cold_moonlight"
    entity: str = "none"
    camera_mode: str = "over_shoulder"
    characters: list[dict[str, Any]] = field(default_factory=list)
    location_context: str = "residential_house"
    character_outfit: str = "casual_home"
    camera_shot: str = "over_shoulder"
    focus_prop: str = ""
    required_props: list[str] = field(default_factory=list)
    prop_action: str = ""
    has_backpack: bool = False
    has_exit_sign: bool = False
    npc_count: int = 0
    group_mode: bool = False
    scene_template: str = ""


@dataclass
class ShortHookRef:
    scene_id: int
    chapter_index: int
    start_sec: float
    end_sec: float
    duration_sec: float
    tension_score: float
    narration: str
    visual_prompt: str


@dataclass
class ProjectManifest:
    story_id: str
    title: str
    video_config: VideoConfig
    chapters: list[ChapterSpec]
    scenes: list[LongSceneSpec]
    short_hooks: list[ShortHookRef] = field(default_factory=list)
    protagonist_profile: dict[str, Any] = field(default_factory=dict)
    schema_version: str = "1.0"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProjectManifest":
        vc_data = dict(data.get("video_config", {}))
        video_config = VideoConfig(**vc_data)

        chapters: list[ChapterSpec] = []
        for ch in data.get("chapters", []):
            ch_copy = dict(ch)
            ch_copy["chunks"] = [AudioChunkMeta(**c) for c in ch_copy.get("chunks", [])]
            chapters.append(ChapterSpec(**ch_copy))

        scenes: list[LongSceneSpec] = []
        for sc in data.get("scenes", []):
            sc_copy = dict(sc)
            sc_copy["sfx"] = [SfxCue(**s) for s in sc_copy.get("sfx", [])]
            scenes.append(LongSceneSpec(**sc_copy))

        short_hooks = [ShortHookRef(**h) for h in data.get("short_hooks", [])]

        return cls(
            schema_version=str(data.get("schema_version", "1.0")),
            story_id=str(data.get("story_id", "")),
            title=str(data.get("title", "")),
            video_config=video_config,
            chapters=chapters,
            scenes=scenes,
            short_hooks=short_hooks,
            protagonist_profile=dict(data.get("protagonist_profile") or {}),
        )

    def validate(self) -> None:
        """Valida integridade estrutural do manifesto antes da renderização."""
        if len(self.chapters) != 5:
            raise ValueError(f"Manifesto deve conter exatamente 5 capítulos (0..4); encontrados {len(self.chapters)}.")
        expected_indices = [0, 1, 2, 3, 4]
        actual_indices = [c.chapter_index for c in self.chapters]
        if actual_indices != expected_indices:
            raise ValueError(f"Índices de capítulos inválidos: {actual_indices} (esperado {expected_indices}).")

        if not self.scenes:
            raise ValueError("Manifesto não possui cenas.")

        prefix = self.video_config.style_prefix.strip()
        for sc in self.scenes:
            if not sc.visual_prompt.strip().startswith(prefix):
                raise ValueError(
                    f"Cena {sc.scene_id} não inicia com o prefixo visual travado."
                )
            if sc.camera_motion not in ALLOWED_CAMERA_MOTIONS:
                raise ValueError(
                    f"Cena {sc.scene_id} possui camera_motion inválido: {sc.camera_motion}"
                )
            if sc.duration_sec <= 0:
                raise ValueError(f"Cena {sc.scene_id} possui duration_sec <= 0: {sc.duration_sec}")
            if sc.environment_type not in ALLOWED_ENVIRONMENTS:
                raise ValueError(
                    f"Cena {sc.scene_id} possui environment_type inválido: {sc.environment_type}"
                )
            if sc.camera_action not in ALLOWED_CAMERA_ACTIONS:
                raise ValueError(
                    f"Cena {sc.scene_id} possui camera_action inválido: {sc.camera_action}"
                )
            if sc.lighting_mood not in ALLOWED_LIGHTING_MOODS:
                raise ValueError(
                    f"Cena {sc.scene_id} possui lighting_mood inválido: {sc.lighting_mood}"
                )
            if sc.entity not in ALLOWED_ENTITIES:
                raise ValueError(
                    f"Cena {sc.scene_id} possui entity inválido: {sc.entity}"
                )
            if sc.camera_mode not in ALLOWED_CAMERA_MODES:
                raise ValueError(
                    f"Cena {sc.scene_id} possui camera_mode inválido: {sc.camera_mode}"
                )
            if sc.location_context not in ALLOWED_LOCATION_CONTEXTS:
                raise ValueError(
                    f"Cena {sc.scene_id} possui location_context inválido: {sc.location_context}"
                )
            if sc.character_outfit not in ALLOWED_OUTFITS:
                raise ValueError(
                    f"Cena {sc.scene_id} possui character_outfit inválido: {sc.character_outfit}"
                )
            if sc.camera_shot not in ALLOWED_CAMERA_SHOTS:
                raise ValueError(
                    f"Cena {sc.scene_id} possui camera_shot inválido: {sc.camera_shot}"
                )
            if sc.prop_action not in ALLOWED_PROP_ACTIONS:
                raise ValueError(
                    f"Cena {sc.scene_id} possui prop_action inválido: {sc.prop_action}"
                )
            if re.search(
                r"(?:postagem\s+cruzada|cross[\s-]?post|\bedit\s*:|\bupdate\s*:|\btl\s*;?\s*dr\s*:|\br/[a-z0-9_]+|\*\*|[\\/])",
                sc.narration or "",
                re.I,
            ):
                raise ValueError(
                    f"Cena {sc.scene_id} contém símbolo ou metadado cru do Reddit na narração: {sc.narration[:90]!r}"
                )
            if sc.location_context in RESIDENTIAL_CONTEXTS:
                if sc.has_backpack:
                    raise ValueError(
                        f"Cena {sc.scene_id} residencial ({sc.location_context}) não pode ter has_backpack=True."
                    )
                if sc.has_exit_sign:
                    raise ValueError(
                        f"Cena {sc.scene_id} residencial ({sc.location_context}) não pode ter has_exit_sign=True."
                    )
            for c_idx, ch in enumerate(sc.characters):
                if not isinstance(ch, dict):
                    raise ValueError(f"Cena {sc.scene_id} personagem #{c_idx} deve ser dict.")
                if ch.get("type") not in ALLOWED_CHARACTER_TYPES:
                    raise ValueError(
                        f"Cena {sc.scene_id} personagem #{c_idx} tipo inválido: {ch.get('type')}"
                    )
                if ch.get("anim") not in ALLOWED_ANIM_STATES:
                    raise ValueError(
                        f"Cena {sc.scene_id} personagem #{c_idx} anim inválida: {ch.get('anim')}"
                    )

        if len(self.scenes) >= 2:
            for prev_sc, cur_sc in zip(self.scenes[:-1], self.scenes[1:]):
                if prev_sc.camera_shot == cur_sc.camera_shot:
                    raise ValueError(
                        f"Cenas consecutivas {prev_sc.scene_id} e {cur_sc.scene_id} repetem camera_shot={cur_sc.camera_shot}."
                    )

        hallway_count = sum(
            1
            for sc in self.scenes
            if sc.location_context in HALLWAY_CONTEXTS or sc.environment_type in HALLWAY_CONTEXTS
        )
        if len(self.scenes) >= 7 and (hallway_count / len(self.scenes)) > 0.15 + 1e-9:
            raise ValueError(
                f"Excesso de cenas em corredor ({hallway_count}/{len(self.scenes)} > 15%)."
            )
        if 3 <= len(self.scenes) <= 6 and hallway_count > 1:
            raise ValueError(
                f"Excesso de cenas em corredor ({hallway_count}/{len(self.scenes)} > 1)."
            )

        hook_scenes = [sc for sc in self.scenes if sc.is_short_hook]
        if len(self.scenes) >= 3 and len(hook_scenes) != 3:
            raise ValueError(
                f"Manifesto deve marcar exatamente 3 cenas com is_short_hook=True; encontradas {len(hook_scenes)}."
            )
        hook_ids = [sc.scene_id for sc in hook_scenes]
        ref_ids = [h.scene_id for h in self.short_hooks]
        if hook_ids != ref_ids:
            raise ValueError(
                f"short_hooks ({ref_ids}) diverge das cenas marcadas com is_short_hook ({hook_ids})."
            )

    def format_youtube_chapters(self) -> str:
        """Formata timestamps de capítulos para descrição no YouTube (iniciando em 00:00)."""
        lines: list[str] = []
        for ch in self.chapters:
            sec = max(0, int(round(ch.start_sec)))
            if ch.chapter_index == 0:
                sec = 0
            mins, rem = divmod(sec, 60)
            hours, mins = divmod(mins, 60)
            ts = f"{hours}:{mins:02d}:{rem:02d}" if hours > 0 else f"{mins:02d}:{rem:02d}"
            lines.append(f"{ts} {ch.title}")
        return "\n".join(lines)

    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: Path) -> "ProjectManifest":
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls.from_dict(data)
