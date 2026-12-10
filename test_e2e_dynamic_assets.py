"""Teste completo ponta a ponta das 5 frentes (Storytelling PT-BR, Pré-TTS, Síntese de Rigs 3D, Coesão, Ritmo e Render MP4)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from src.asset_registry import GENERATED_ASSETS_DIR, REGISTRY_FILE, AssetRegistry
from src.dynamic_rig_builder import (
    find_missing_assets,
    validate_generated_asset_code,
)
from src.lowpoly3d_animator import SceneBuilder3D
from src.project_manifest import FOREST_OUTDOOR_CONTEXTS, RESIDENTIAL_CONTEXTS
from src.reddit_fetcher import RedditStory
from src.story_adapter import adapt_story
from src.story_director import plan_3d_directives_for_script
from src.tts_generator import clean_text_for_tts
from src.video_composer import find_ffmpeg_binaries


def _reset_test_generated_assets() -> None:
    """Garante estado limpo para validar geração sob demanda dos 2 ativos inéditos."""
    for name in ("grandfather_clock.py", "mothman_winged.py"):
        p = GENERATED_ASSETS_DIR / name
        if p.exists():
            p.unlink()
    if REGISTRY_FILE.exists():
        data = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
        assets = data.get("assets", {})
        assets.pop("grandfather_clock", None)
        assets.pop("mothman_winged", None)
        REGISTRY_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    print("=== INICIANDO TESTE PONTA A PONTA (5 FRENTES + 2 RIGS INÉDITAS) ===")
    _reset_test_generated_assets()

    # 1. Roteiro inédito bruto simulando post com traducionês, marcas de fórum, horário diurno e 2 ativos inéditos
    raw_story = RedditStory(
        post_id="e2e_clock_moth_01",
        subreddit="nosleep",
        title="Crosspost from r/nosleep: O Relógio de Pêndulo e o Homem-Mariposa na Trilha (ARG / Skinwalker)",
        author="u/vigia_noturno_99",
        selftext=(
            "Crossposted from r/Paranormal. Edit: atualizando o caso depois de tudo. "
            "É importante observar isso por causa de eventos posteriores: às 11 horas da manhã com sol forte, "
            "meu agora marido viajou sete estados de distância e me deixou sozinha na sala de estar.\n"
            "De repente, o antigo relógio de pêndulo começou a badalar sozinho sem ninguém por perto na sala.\n"
            "Resumindo... saí para a trilha da floresta procurando sinal porque achei que fosse um ARG ou uma creepypasta boba.\n"
            "Quando o silêncio tomou conta entre os pinheiros, ouvi passos pesados e um assobio estranho na escuridão.\n"
            "Então ergui o olhar e vi um homem-mariposa gigante atrás da árvore: tinha dois metros de altura, "
            "enormes asas negras abertas e dois olhos vermelhos acesos me encarando sem piscar.\n"
            "TL;DR: Nunca siga assobios na mata à noite."
        ),
        score=2450,
        num_comments=312,
        url="https://reddit.com/r/nosleep/comments/e2e_clock_moth_01",
        created_utc=1733800000.0,
        lang="pt",
        detected_theme="skinwalker",
    )

    # 2. Frente 1: Reimaginação narrativa + remoção de ruído + sincronia noturna
    script = adapt_story(raw_story, channel_key="terror")
    full_pt = script.full_narration()
    print(f"[Frente 1] Título adaptado: {script.hook_title_pt!r} | Cenas: {len(script.scenes)}")

    for forbidden_meta in ("Crosspost", "Crossposted", "Edit:", "TL;DR", "11 horas da manhã", "sol forte", "meu agora marido", "sete estados de distância", "importante observar isso"):
        assert forbidden_meta.lower() not in full_pt.lower(), f"Metadado/calque/horário proibido encontrado: {forbidden_meta}"

    # Verifica clean_text_for_tts preservando grafia original de card/metadados
    tts_sample = clean_text_for_tts("Assistindo um ARG sobre Skinwalker e creepypasta com mãe/pai [Update]")
    assert "mistério na internet" in tts_sample.lower(), f"Glossário ARG falhou: {tts_sample}"
    assert "skin-uólker" in tts_sample.lower(), f"Glossário Skinwalker falhou: {tts_sample}"
    assert "relato de terror" in tts_sample.lower(), f"Glossário creepypasta falhou: {tts_sample}"
    assert "/" not in tts_sample and "[" not in tts_sample, f"Símbolo residual no TTS: {tts_sample}"
    assert "ARG" in raw_story.title and "Skinwalker" in raw_story.title, "Card original deve preservar grafia original"
    print(f"[Frente 1] clean_text_for_tts OK -> {tts_sample!r}")

    # 3. Frente 2: Verifica que adapt_story() já acionou synthesize_missing_assets() automaticamente
    reg_post_adapt = AssetRegistry()
    assert reg_post_adapt.resolve_source("grandfather_clock") == "generated_prop", "adapt_story deveria ter sintetizado grandfather_clock"
    assert reg_post_adapt.resolve_source("mothman_winged") == "generated_entity", "adapt_story deveria ter sintetizado mothman_winged"
    print("[Frente 2] adapt_story() sintetizou automaticamente: ['grandfather_clock', 'mothman_winged']")

    # Também testa detecção direta após reset + bloqueio de código inseguro no sandbox
    _reset_test_generated_assets()
    directives_pre = plan_3d_directives_for_script(script, channel_key="terror")
    missing = find_missing_assets(script, directives=directives_pre)
    missing_ids = {m.asset_id for m in missing}
    print(f"[Frente 2] Ativos ausentes detectados pós-reset: {sorted(missing_ids)}")
    assert {"grandfather_clock", "mothman_winged"}.issubset(missing_ids), f"Esperado 2 ativos faltantes, obtido {missing_ids}"

    bad_ok, _, bad_err = validate_generated_asset_code("import os\nos.system('echo oops')", "bad_test")
    assert not bad_ok and "SecurityError" in bad_err, "Sandbox deveria bloquear import os!"
    print("[Frente 2] Sandbox bloqueou código inseguro corretamente.")

    # 4. Salva script em disco e executa o pipeline COMPLETO via main.run_pipeline (Frentes 2, 3, 4, 5 + Render MP4)
    tmp_script = Path("data/stories/test_e2e_dynamic_script.json")
    tmp_script.parent.mkdir(parents=True, exist_ok=True)
    tmp_script.write_text(json.dumps(script.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    from src.channels import get_channel
    import main as app_main

    out_dir = get_channel("terror").output_dir / "test_e2e_dynamic_assets"
    if out_dir.exists():
        shutil.rmtree(out_dir, ignore_errors=True)

    final_mp4 = app_main.run_pipeline(
        channel_key="terror",
        visual_style="lowpoly3d",
        mode="short",
        script_file=str(tmp_script),
        output_folder_name="test_e2e_dynamic_assets",
        use_bgm=True,
    )
    out_dir = final_mp4.parent
    assert final_mp4.exists() and final_mp4.stat().st_size > 100_000, f"MP4 inválido: {final_mp4}"

    # 5. Valida registro persistido, módulos gerados, coesão ambiental e ritmo pós-síntese
    reg = AssetRegistry()
    assert reg.resolve_source("grandfather_clock") == "generated_prop"
    assert reg.resolve_source("mothman_winged") == "generated_entity"

    final_script_data = json.loads((out_dir / "script.json").read_text(encoding="utf-8"))
    final_scenes = final_script_data["scenes"]
    prev_shot = ""
    for sc in final_scenes:
        cfg = sc["shot_config"]
        loc = cfg["location_context"]
        env = cfg["environment_type"]
        shot = cfg["camera_shot"]
        req_props = cfg.get("required_props") or []

        if loc in FOREST_OUTDOOR_CONTEXTS or env in FOREST_OUTDOOR_CONTEXTS:
            assert "street_lamp" not in req_props, f"street_lamp vazou na floresta cena {sc['index']}"
            assert not cfg.get("has_exit_sign"), f"EXIT vazou na floresta cena {sc['index']}"
        if loc in RESIDENTIAL_CONTEXTS:
            assert not cfg.get("has_backpack"), f"Mochila vazou em residência cena {sc['index']}"
            assert not cfg.get("has_flashlight"), f"Lanterna vazou em residência cena {sc['index']}"
            assert not cfg.get("has_exit_sign"), f"EXIT vazou em residência cena {sc['index']}"
            for ch in cfg.get("characters") or []:
                assert not ch.get("has_backpack") and not ch.get("has_flashlight"), f"Equipamento vazou em personagem residencial cena {sc['index']}"
        if loc not in ("commercial_hallway", "night_shift_facility"):
            assert not cfg.get("has_exit_sign"), f"EXIT fora de commercial_hallway/night_shift_facility cena {sc['index']}"
        if prev_shot:
            assert shot != prev_shot, f"camera_shot repetido consecutivamente na cena {sc['index']}: {shot}"
        prev_shot = shot

    # Verifica SceneBuilder3D direto na floresta sem postes urbanos
    forest_built = SceneBuilder3D.build("forest_night", entity="none", duration_sec=5.0, seed=1998)
    assert len(forest_built.light_anchors) == 0, f"Floresta ainda possui postes/âncoras de rua: {len(forest_built.light_anchors)}"

    # Verifica stream de vídeo e áudio do MP4 final via ffprobe
    _, ffprobe_bin = find_ffmpeg_binaries()
    probe = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,width,height",
            "-of",
            "json",
            str(final_mp4),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    probe_json = json.loads(probe.stdout)
    streams = {s["codec_type"]: s for s in probe_json.get("streams", [])}
    dur_s = float(probe_json["format"]["duration"])
    assert "video" in streams and "audio" in streams, f"Streams inválidos: {streams}"
    assert streams["video"]["width"] == 1080 and streams["video"]["height"] == 1920
    assert dur_s > 10.0, f"Duração muito curta: {dur_s}s"

    print(f"\n[E2E OK] MP4 validado via ffprobe: {final_mp4} | {dur_s:.2f}s | {streams['video']['width']}x{streams['video']['height']} | {final_mp4.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
