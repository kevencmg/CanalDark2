"""Validação comparativa de 2 histórias distintas + síntese automática no fluxo real + render 3D de amostra."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from src.asset_registry import GENERATED_ASSETS_DIR, REGISTRY_FILE, AssetRegistry
from src.lowpoly3d_animator import LowPoly3DRenderer, _open_ffmpeg_raw_pipe, _seed_from_text
from src.reddit_fetcher import RedditStory
from src.story_adapter import adapt_story
from src.story_director import _canonical_env_group
from src.video_composer import find_ffmpeg_binaries


def _reset_comparative_assets() -> None:
    for fname in ("rusty_wheelchair.py", "deer_skull_totem.py"):
        p = GENERATED_ASSETS_DIR / fname
        if p.exists():
            p.unlink()
    if REGISTRY_FILE.exists():
        data = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
        assets = data.get("assets", {})
        assets.pop("rusty_wheelchair", None)
        assets.pop("deer_skull_totem", None)
        REGISTRY_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _print_table(title: str, script) -> None:
    print(f"\n=== {title} ({len(script.scenes)} cenas) ===")
    print(f"{'Cena':<5} | {'environment_type':<22} | {'camera_shot':<21} | {'prop_action':<17} | {'characters'}")
    print("-" * 105)
    for sc in script.scenes:
        cfg = sc.shot_config or {}
        env = str(cfg.get("environment_type", ""))
        shot = str(cfg.get("camera_shot", ""))
        pact = str(cfg.get("prop_action", "-") or "-")
        chars = [f"{c.get('type')}({c.get('anim')})" for c in (cfg.get("characters") or [])]
        print(f"{sc.index:<5} | {env:<22} | {shot:<21} | {pact:<17} | {', '.join(chars) or '-'}")


def _assert_storyboard_variety(label: str, script) -> None:
    prev_canon = ""
    env_run = 0
    prev_shot = ""
    prev_prot_anim = ""
    for sc in script.scenes:
        cfg = sc.shot_config or {}
        canon = _canonical_env_group(str(cfg.get("environment_type", "")))
        env_run = (env_run + 1) if canon == prev_canon else 1
        assert env_run <= 2, f"[{label}] Ambiente repetido >2 cenas seguidas: {canon} na cena {sc.index}"
        prev_canon = canon

        shot = str(cfg.get("camera_shot", ""))
        assert shot != prev_shot, f"[{label}] camera_shot repetido consecutivo: {shot} na cena {sc.index}"
        prev_shot = shot

        for ch in cfg.get("characters") or []:
            if ch.get("role") == "protagonist" or ch.get("type") in ("protagonist", "explorer_hiker", "ranger_guard", "male_casual", "female_casual"):
                anim = str(ch.get("anim", ""))
                assert anim != prev_prot_anim, f"[{label}] Animação do protagonista repetida consecutivamente: {anim} na cena {sc.index}"
                prev_prot_anim = anim
                break


def main() -> None:
    _reset_comparative_assets()

    # História A: Turno Noturno / Invasor (vigia + monitores + cadeira de rodas + garagem + invasor mascarado)
    story_a = RedditStory(
        post_id="comp_nightshift_01",
        subreddit="CreepyEncounters",
        title="O Turno da Madrugada na Ala Fechada",
        author="u/vigia_ala_b",
        selftext=(
            "Assumi o turno da madrugada na guarita de segurança observando os monitores CFTV piscando na tela. "
            "De repente o telefone na mesa começou a vibrar sem parar na sala de monitoramento. "
            "Saí pelo corredor comercial escuro e encontrei uma cadeira de rodas enferrujada parada sob a placa de saída. "
            "Quando cheguei à garagem subterrânea, os faróis de um carro acenderam sozinhos piscando na minha direção. "
            "Pelo vidro da guarita vi um invasor mascarado batendo na janela com um sorriso imóvel. "
            "Corri pela escada de emergência tentando escapar antes que a porta se fechasse."
        ),
        score=1890,
        num_comments=144,
        url="https://reddit.com/r/CreepyEncounters/comments/comp_nightshift_01",
        created_utc=1733850000.0,
        lang="pt",
        detected_theme="assombracao",
    )

    # História B: Floresta / Criptídeo (trilha + acampamento + totem de crânio + skinwalker + rodovia)
    story_b = RedditStory(
        post_id="comp_forest_02",
        subreddit="Skinwalkers",
        title="Assobios Atrás das Árvores na Trilha",
        author="u/trilheiro_sul",
        selftext=(
            "Caminhava pela trilha da floresta à noite entre pinheiros altos iluminando a mata fechada. "
            "Cheguei a um acampamento silencioso onde a fogueira oscilava perto da barraca abandonada. "
            "Ao lado da clareira havia um totem de crânio de cervo com galhadas apontando para a mata. "
            "Então vi uma criatura skinwalker espreitando atrás da árvore com galhadas enormes e olhos brilhantes. "
            "Corri até a rodovia deserta onde meu carro esperava com o farol ligado no acostamento. "
            "Olhei pelo espelho retrovisor enquanto a silhueta alta da criatura avançava na neblina da estrada."
        ),
        score=2710,
        num_comments=219,
        url="https://reddit.com/r/Skinwalkers/comments/comp_forest_02",
        created_utc=1733860000.0,
        lang="pt",
        detected_theme="skinwalker",
    )

    script_a = adapt_story(story_a, channel_key="terror")
    script_b = adapt_story(story_b, channel_key="terror")

    _print_table("HISTÓRIA A: TURNO NOTURNO / INVASOR", script_a)
    _print_table("HISTÓRIA B: FLORESTA / CRIPTÍDEO", script_b)

    _assert_storyboard_variety("História A", script_a)
    _assert_storyboard_variety("História B", script_b)

    envs_a = {sc.shot_config["environment_type"] for sc in script_a.scenes}
    envs_b = {sc.shot_config["environment_type"] for sc in script_b.scenes}
    assert envs_a != envs_b and len(envs_a - envs_b) >= 2, f"Ambientes muito parecidos: A={envs_a} B={envs_b}"

    # Verifica que adapt_story já acionou synthesize_missing_assets automaticamente!
    reg = AssetRegistry()
    assert reg.resolve_source("rusty_wheelchair") == "generated_prop", "rusty_wheelchair deveria ter sido sintetizado no adapt_story!"
    assert reg.resolve_source("deer_skull_totem") == "generated_prop", "deer_skull_totem deveria ter sido sintetizado no adapt_story!"
    print("\n[Síntese Automática OK] rusty_wheelchair e deer_skull_totem criados e validados automaticamente durante adapt_story().")

    # Render curto de amostra (1 cena de cada história = 5.0s total) para validar composição 3D por seed
    sample_mp4 = Path("output/test_comparative_sample.mp4")
    ffmpeg_bin, ffprobe_bin = find_ffmpeg_binaries()
    sample_scenes = [
        (script_a.story_id, script_a.scenes[min(2, len(script_a.scenes) - 1)], script_a.protagonist_profile),
        (script_b.story_id, script_b.scenes[min(2, len(script_b.scenes) - 1)], script_b.protagonist_profile),
    ]
    proc = _open_ffmpeg_raw_pipe(ffmpeg_bin, 1080, 1920, 30, sample_mp4)
    assert proc.stdin is not None
    try:
        with LowPoly3DRenderer(width=1080, height=1920, fps=30) as renderer:
            for idx_s, (sid, sc, p_prof) in enumerate(sample_scenes, start=1):
                meta = sc.shot_config
                renderer.stream_scene_frames(
                    environment_type=meta["environment_type"],
                    camera_action=meta["camera_action"],
                    lighting_mood=meta["lighting_mood"],
                    entity=meta["entity"],
                    duration_sec=2.5,
                    n_frames=75,
                    stdin_pipe=proc.stdin,
                    seed=_seed_from_text(f"{sid}|{idx_s}|{sc.narration[:48]}"),
                    global_t_offset=(idx_s - 1) * 2.5,
                    camera_mode=meta["camera_mode"],
                    characters=meta.get("characters", []),
                    location_context=meta["location_context"],
                    character_outfit=meta["character_outfit"],
                    camera_shot=meta["camera_shot"],
                    focus_prop=meta.get("focus_prop", ""),
                    required_props=meta.get("required_props", []),
                    prop_action=meta.get("prop_action", ""),
                    protagonist_profile=p_prof,
                )
    finally:
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg sample failed ({ret}): {err}")

    probe = subprocess.run(
        [ffprobe_bin, "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height", "-of", "json", str(sample_mp4)],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(probe.stdout)
    print(f"[Render Amostra OK] {sample_mp4} | duration={float(info['format']['duration']):.2f}s | stream={info['streams'][0]}")


if __name__ == "__main__":
    main()
