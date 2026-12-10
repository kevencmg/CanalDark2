"""Validação rápida das 3 correções:
(a) `main.py` sem flags usa canal padrão `terror` -> `output/canal_2_terror_reddit/`;
(b) Protagonista nunca aparece deitado no chão (`lying_bed` só no quarto e sobre o colchão y=0.48m);
(c) `plan_visual_storyboard_with_gemini` desbloqueado mesmo quando há `shot_config` preliminar de regex.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import numpy as np

import main as app_main
import src.story_director as sd
from src.channels import get_channel
from src.entity_factory_3d import EntityFactory3D
from src.lowpoly3d_animator import CharacterInstance, SceneBuilder3D, _evaluate_character_world_state
from src.story_adapter import AdaptedScript, SceneSpec, assign_3d_scene_metadata


def test_default_channel() -> None:
    parser = app_main.build_arg_parser()
    args_default = parser.parse_args([])
    assert args_default.channel == "terror", f"Esperado 'terror', obtido {args_default.channel!r}"
    out_dir = get_channel(args_default.channel).output_dir
    assert out_dir.name == "canal_2_terror_reddit", f"Esperado 'canal_2_terror_reddit', obtido {out_dir}"

    args_relatos = parser.parse_args(["--channel", "relatos"])
    assert args_relatos.channel == "relatos"
    print(f"[Fix 1 OK] Canal padrão='{args_default.channel}' -> {out_dir} | '--channel relatos' preservado.")


def test_never_lying_on_floor() -> None:
    # Caso A: História residencial no quarto/sala SEM texto explícito de estar deitado -> PROIBIDO lying_bed/lying_sofa
    script_res = AdaptedScript(
        story_id="fix2_no_lying",
        subreddit="nosleep",
        author="u/teste",
        upvotes_display="1.2k",
        comments_display="90",
        hook_title_pt="Ouvi passos no quarto à noite",
        protagonist_lego="casual person",
        scenes=[
            SceneSpec(1, "Eu estava no meu quarto à noite quando ouvi um barulho perto da cama.", "", {"scene_template": "protagonist_in_bed_hearing_noise"}),
            SceneSpec(2, "Fui até a sala e vi a TV piscando no escuro.", "", {"scene_template": "tv_static_living_room"}),
            SceneSpec(3, "Olhei pela janela do quarto para o quintal.", "", {"scene_template": "looking_out_window_at_yard"}),
            SceneSpec(4, "A maçaneta da porta começou a tremer sem parar.", "", {"scene_template": "door_handle_shaking_hallway"}),
        ],
        youtube_title="Passos no quarto",
        caption_text="Comente!",
        hashtags=["#terror"],
        protagonist_gender="male",
        horror_theme="assombracao",
    )
    assign_3d_scene_metadata(script_res, channel_key="terror")
    for sc in script_res.scenes:
        for ch in (sc.shot_config or {}).get("characters") or []:
            assert ch.get("anim") not in ("lying_bed", "lying_sofa"), (
                f"Protagonista não deveria deitar sem menção explícita (cena {sc.index}: {ch})"
            )

    # Caso B: Quarto COM menção explícita "deitado na cama" -> posiciona exatamente sobre o colchão y=0.48m
    bed_scene = SceneBuilder3D.build("bedroom", entity="none", duration_sec=5.0, seed=1998)
    bed_pt = bed_scene.prop_anchors["bed"]
    prot_rig = EntityFactory3D.create("male_casual", outfit="casual_home", has_backpack=False, has_flashlight=False)
    inst_bed = CharacterInstance(spec={"type": "male_casual", "role": "protagonist", "anim": "lying_bed"}, rig=prot_rig, seed=1)
    r_pos, _, pose_bed, _ = _evaluate_character_world_state(
        inst_bed, t=1.0, duration_sec=5.0, scene=bed_scene,
        camera_action="look_around", protagonist_pos=None, light_flicker=1.0, camera_mode="medium_character",
    )
    assert abs(float(r_pos[1]) - 0.48) < 1e-4, f"Esperado y=0.48m sobre o colchão, obtido {r_pos[1]}"
    assert abs(float(r_pos[0]) - float(bed_pt[0])) < 1e-4 and abs(float(r_pos[2]) - float(bed_pt[2])) < 1e-4
    assert abs(pose_bed.joint_rotations.get("pelvis", (0.0,))[0] - 1.48) < 1e-3

    # Caso C: Mesmo forçando lying_bed numa floresta ou sala, o animador impede deitar no chão!
    forest_scene = SceneBuilder3D.build("forest_night", entity="none", duration_sec=5.0, seed=1998)
    inst_bad = CharacterInstance(spec={"type": "explorer_hiker", "role": "protagonist", "anim": "lying_bed"}, rig=prot_rig, seed=1)
    _, _, pose_bad, _ = _evaluate_character_world_state(
        inst_bad, t=1.0, duration_sec=5.0, scene=forest_scene,
        camera_action="walk_forward", protagonist_pos=None, light_flicker=1.0, camera_mode="over_shoulder",
    )
    assert "pelvis" not in pose_bad.joint_rotations or abs(pose_bad.joint_rotations["pelvis"][0]) < 0.4, (
        f"Protagonista apareceu deitado no chão da floresta! rot={pose_bad.joint_rotations}"
    )
    print("[Fix 2 OK] Protagonista nunca deita no chão; quando deitado na cama, posiciona exatamente sobre o colchão (y=0.48m).")


def test_gemini_visual_director_unlocked() -> None:
    # Simula roteiro cujos `shot_config` já vieram preenchidos por regex prévia (ex: `_adapt_without_api_key`)
    script = AdaptedScript(
        story_id="fix3_gemini",
        subreddit="nosleep",
        author="u/teste",
        upvotes_display="900",
        comments_display="45",
        hook_title_pt="O turno da madrugada na clínica",
        protagonist_lego="guard",
        scenes=[
            SceneSpec(1, "Entrei na recepção escura para meu turno.", "", {"environment_type": "bedroom_night", "camera_shot": "over_shoulder", "scene_template": "protagonist_in_bed_hearing_noise"}),
            SceneSpec(2, "Os monitores começaram a piscar na sala de vigilância.", "", {"environment_type": "bedroom_night", "camera_shot": "over_shoulder"}),
            SceneSpec(3, "Uma figura encapuzada apareceu no corredor.", "", {"environment_type": "bedroom_night", "camera_shot": "over_shoulder"}),
            SceneSpec(4, "Corri para a garagem subterrânea tentando escapar.", "", {"environment_type": "bedroom_night", "camera_shot": "over_shoulder"}),
        ],
        youtube_title="Turno na clínica",
        caption_text="Comente!",
        hashtags=["#terror"],
        protagonist_gender="male",
        horror_theme="assombracao",
    )

    mock_storyboard = [
        {"index": 1, "environment_type": "commercial_hallway", "location_context": "commercial_hallway", "camera_shot": "over_shoulder", "camera_action": "walk_forward", "required_props": ["door"], "focus_prop": "door", "prop_action": "creak_open", "characters": [{"type": "ranger_guard", "role": "protagonist", "anim": "walk_cautious"}]},
        {"index": 2, "environment_type": "night_shift_facility", "location_context": "night_shift_facility", "camera_shot": "action_focus", "camera_action": "look_around", "required_props": ["monitor"], "focus_prop": "monitor", "prop_action": "power_on_flicker", "characters": [{"type": "ranger_guard", "role": "protagonist", "anim": "holding_phone"}]},
        {"index": 3, "environment_type": "commercial_hallway", "location_context": "commercial_hallway", "camera_shot": "creature_detail", "camera_action": "creep_zoom", "required_props": ["door"], "focus_prop": "door", "prop_action": "idle_subtle", "characters": [{"type": "ranger_guard", "role": "protagonist", "anim": "recoil_fear"}, {"type": "hooded_stalker", "anim": "lurk_peek"}]},
        {"index": 4, "environment_type": "underground_garage", "location_context": "underground_garage", "camera_shot": "medium_character", "camera_action": "panic_run", "required_props": ["car"], "focus_prop": "car", "prop_action": "power_on_flicker", "characters": [{"type": "ranger_guard", "role": "protagonist", "anim": "panic_run"}]},
    ]

    calls = {"n": 0}

    def _fake_gemini(scenes, horror_theme="", protagonist_profile=None, available_assets=None):
        calls["n"] += 1
        return mock_storyboard

    with patch.object(sd, "plan_visual_storyboard_with_gemini", side_effect=_fake_gemini):
        assign_3d_scene_metadata(script, channel_key="terror")
        assert calls["n"] == 1, f"Gemini deveria ter sido chamado 1 vez (não pulado por already_planned!), chamadas={calls['n']}"
        assert all((sc.shot_config or {}).get("storyboard_source") == "gemini" for sc in script.scenes)

        # Verifica que o storyboard do Gemini prevaleceu sobre o regex prévio (`bedroom_night` -> `commercial_hallway`/`night_shift_facility`/`underground_garage`)
        envs = [sc.shot_config["environment_type"] for sc in script.scenes]
        shots = [sc.shot_config["camera_shot"] for sc in script.scenes]
        actions = [sc.shot_config["camera_action"] for sc in script.scenes]
        assert "bedroom_night" not in envs, f"Storyboard do Gemini foi ignorado: {envs}"
        assert all(shots[i] != shots[i - 1] for i in range(1, len(shots))), f"camera_shot repetido: {shots}"
        assert all(actions[i] != actions[i - 1] for i in range(1, len(actions))), f"camera_action repetido: {actions}"

        # Chamada subsequente no renderizador reutiliza `storyboard_source == 'gemini'` sem re-chamar API
        sd.plan_3d_directives_for_script(script, channel_key="terror")
        assert calls["n"] == 1, "Chamada subsequente no renderizador não deveria duplicar chamada ao Gemini"

    print(f"[Fix 3 OK] Gemini Visual Director desbloqueado! envs={envs} | shots={shots} | actions={actions}")


def main() -> None:
    test_default_channel()
    test_never_lying_on_floor()
    test_gemini_visual_director_unlocked()
    print("\nALL_THREE_FIXES_VERIFIED_OK")


if __name__ == "__main__":
    main()
