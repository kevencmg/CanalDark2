"""Testes unitários e de integração do estilo visual `depth25d` (Depth Map + ModernGL + Prompts + Áudio)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import main as app_main
import src.config as cfg
import src.depth25d_animator as d25
import src.image_generator as ig
import src.project_manifest as pm
import src.sound_designer as sd
import src.story_adapter as sa
import src.video_composer as vc
from src.reddit_fetcher import RedditStory


def _make_sample_image(path: Path, width: int, height: int) -> Path:
    im = Image.new("RGB", (width, height), (18, 26, 38))
    draw = ImageDraw.Draw(im)
    draw.rectangle((0, int(height * 0.62), width, height), fill=(12, 16, 22))
    draw.ellipse(
        (int(width * 0.35), int(height * 0.30), int(width * 0.65), int(height * 0.58)),
        fill=(210, 125, 52),
    )
    im.save(path, "PNG")
    return path


def test_estimate_depth_map_and_cache() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        img_p = _make_sample_image(tmp_p / "scene.png", 480, 270)
        depth_p = tmp_p / "depth.png"

        out1 = d25.estimate_depth_map(img_p, depth_p, force=False)
        assert out1 == depth_p and depth_p.exists()
        with Image.open(depth_p) as dm:
            assert dm.size == (480, 270)
            assert dm.mode == "L"
            arr = np.asarray(dm, dtype=np.uint8)
            assert int(arr.max()) > int(arr.min())

        # Garante que a 2ª chamada reutiliza o cache sem reprocessar o pipeline
        mtime_before = depth_p.stat().st_mtime_ns
        with patch("src.depth25d_animator._get_depth_pipeline", side_effect=AssertionError("Não deveria reexecutar")):
            out2 = d25.estimate_depth_map(img_p, depth_p, force=False)
        assert out2 == depth_p
        assert depth_p.stat().st_mtime_ns == mtime_before

    print("[1/5 OK] estimate_depth_map gera PNG grayscale no tamanho esperado e reutiliza cache.")


def test_render_depth25d_clip_9_16_and_16_9() -> None:
    ff_bin, fp_bin = vc.find_ffmpeg_binaries()

    # Garante escolha de movimentos sem repetição consecutiva e overscan >= 1.09
    prev = ""
    for i in range(1, 10):
        m = d25.choose_depth_camera_motion(i, prev_motion=prev)
        assert m in d25.DEPTH_CAMERA_MOTIONS and m != prev
        prev = m
        _, _, z0 = d25.compute_depth25d_camera_state(m, 0.0, scene_idx=i)
        _, _, z1 = d25.compute_depth25d_camera_state(m, 1.0, scene_idx=i)
        assert z0 >= 1.09 and z1 >= 1.09

    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)

        # 1) 9:16 (1080x1920)
        img_v = _make_sample_image(tmp_p / "v.png", 540, 960)
        dep_v = d25.estimate_depth_map(img_v, tmp_p / "v_depth.png")
        clip_v = tmp_p / "clip_9_16.mp4"
        d25.render_depth25d_clip(
            ffmpeg_bin=ff_bin,
            image_path=img_v,
            depth_path=dep_v,
            duration_sec=0.6,
            camera_motion="orbit_right",
            scene_idx=1,
            out_clip=clip_v,
            width=1080,
            height=1920,
            fps=30,
            is_horror=True,
        )
        assert clip_v.exists() and clip_v.stat().st_size > 1000
        st_v = json.loads(
            subprocess.run(
                [fp_bin, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,pix_fmt", "-of", "json", str(clip_v)],
                capture_output=True, text=True, check=True,
            ).stdout
        )["streams"][0]
        assert st_v["width"] == 1080 and st_v["height"] == 1920 and st_v["pix_fmt"] == "yuv420p", st_v

        # 2) 16:9 (1920x1080)
        img_h = _make_sample_image(tmp_p / "h.png", 640, 360)
        dep_h = d25.estimate_depth_map(img_h, tmp_p / "h_depth.png")
        clip_h = tmp_p / "clip_16_9.mp4"
        d25.render_depth25d_clip(
            ffmpeg_bin=ff_bin,
            image_path=img_h,
            depth_path=dep_h,
            duration_sec=0.6,
            camera_motion="dolly_in",
            scene_idx=2,
            out_clip=clip_h,
            width=1920,
            height=1080,
            fps=30,
            is_horror=True,
        )
        assert clip_h.exists() and clip_h.stat().st_size > 1000
        st_h = json.loads(
            subprocess.run(
                [fp_bin, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,pix_fmt", "-of", "json", str(clip_h)],
                capture_output=True, text=True, check=True,
            ).stdout
        )["streams"][0]
        assert st_h["width"] == 1920 and st_h["height"] == 1080 and st_h["pix_fmt"] == "yuv420p", st_h

        # 3) Fallback NumPy/PIL caso ModernGL falhe
        clip_fb = tmp_p / "clip_fb.mp4"
        with patch("src.depth25d_animator._stream_depth25d_moderngl", side_effect=RuntimeError("no gl")):
            d25.render_depth25d_clip(
                ffmpeg_bin=ff_bin,
                image_path=img_h,
                depth_path=dep_h,
                duration_sec=0.5,
                camera_motion="drift_up",
                scene_idx=3,
                out_clip=clip_fb,
                width=640,
                height=360,
                fps=30,
                is_horror=True,
            )
        assert clip_fb.exists() and clip_fb.stat().st_size > 800

    print("[2/5 OK] render_depth25d_clip (9:16 1080x1920, 16:9 1920x1080 e fallback NumPy/PIL) validado.")


def test_generate_scenes_reuse_last_valid_image() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        real_v = Image.new("RGB", (416, 736), (22, 34, 52))
        real_v.putpixel((80, 120), (220, 140, 60))
        real_h = Image.new("RGB", (640, 360), (20, 30, 46))
        real_h.putpixel((120, 90), (220, 140, 60))

        # 1) Shorts depth25d: cena 1 válida, cenas 2 e 3 falham -> reutiliza cena 1 sem fallback LEGO/procedural
        short_script = sa.AdaptedScript(
            story_id="depth_short_reuse",
            subreddit="nosleep",
            author="u/teste",
            upvotes_display="500",
            comments_display="20",
            hook_title_pt="Tarde de outono na sala",
            protagonist_lego="protagonist",
            scenes=[
                sa.SceneSpec(1, "Era uma tarde fria de outono na sala de casa.", "living room autumn afternoon"),
                sa.SceneSpec(2, "Um vulto apareceu perto da janela.", "window silhouette"),
                sa.SceneSpec(3, "Corri para a porta da frente.", "front door"),
            ],
            youtube_title="Tarde de outono",
            caption_text="Comente!",
            hashtags=["#terror"],
        )
        pol_short = iter([real_v, None, None, None, None])
        with (
            patch("src.image_generator._generate_with_gemini_imagen", return_value=None),
            patch("src.image_generator._generate_with_pollinations", side_effect=lambda *a, **k: next(pol_short, None)),
            patch("src.image_generator.time.sleep", return_value=None),
            patch("src.image_generator._render_procedural_horror_16_9_fallback") as mock_proc_short,
            patch("src.image_generator._render_procedural_lego_fallback") as mock_lego_short,
        ):
            out_short = ig.generate_depth25d_short_scenes(short_script, tmp_p / "short_scenes", force=True)
            assert mock_proc_short.call_count == 0
            assert mock_lego_short.call_count == 0
            assert len(out_short) == 3 and all(p.exists() for p in out_short)
            with Image.open(out_short[1]) as im2:
                assert im2.size == (cfg.VIDEO_WIDTH, cfg.VIDEO_HEIGHT)

        # 2) Long 16:9: cena 1 válida, cenas 2 e 3 falham -> reutiliza cena 1 sem fallback procedural
        manifest = pm.ProjectManifest(
            story_id="depth_long_reuse",
            title="Teste Long Reuse",
            video_config=pm.VideoConfig(),
            chapters=[],
            scenes=[
                pm.LongSceneSpec(1, 0, 0.0, 9.0, 9.0, "Cena 1", "woods", "slow_zoom_in"),
                pm.LongSceneSpec(2, 0, 9.0, 18.0, 9.0, "Cena 2", "road", "pan_right"),
                pm.LongSceneSpec(3, 0, 18.0, 27.0, 9.0, "Cena 3", "window", "slow_zoom_out"),
            ],
        )
        pol_long = iter([real_h, None, None, None, None])
        with (
            patch("src.image_generator._generate_with_gemini_imagen", return_value=None),
            patch("src.image_generator._generate_with_pollinations", side_effect=lambda *a, **k: next(pol_long, None)),
            patch("src.image_generator.time.sleep", return_value=None),
            patch("src.image_generator._render_procedural_horror_16_9_fallback") as mock_proc_long,
        ):
            out_long = ig.generate_long_scenes(manifest, tmp_p / "long_scenes", force=True)
            assert mock_proc_long.call_count == 0
            assert len(out_long) == 3 and all(p.exists() for p in out_long)

    print("[3/5 OK] Reutilização da última imagem válida (9:16 e 16:9) sem fallback procedural no meio validada.")


def test_sound_designer_default_silent_sfx() -> None:
    ff_bin, _ = vc.find_ffmpeg_binaries()
    with tempfile.TemporaryDirectory() as tmp:
        out_wav = Path(tmp) / "track_3_sfx.wav"
        manifest = pm.ProjectManifest(
            story_id="sfx_default_test",
            title="Teste SFX",
            video_config=pm.VideoConfig(total_duration_sec=1.5),
            chapters=[],
            scenes=[
                pm.LongSceneSpec(
                    scene_id=1,
                    chapter_index=0,
                    start_sec=0.0,
                    end_sec=1.5,
                    duration_sec=1.5,
                    narration="Bateram forte na porta.",
                    visual_prompt="door",
                    camera_motion="slow_zoom_in",
                    sfx=[pm.SfxCue(type="knock", cue_text="Bateram", action_offset_sec=0.6, offset_sec=0.1)],
                )
            ],
        )
        sd.build_sfx_track(manifest, out_wav, ff_bin)
        assert out_wav.exists()
        with wave.open(str(out_wav), "rb") as wf:
            pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        assert int(np.max(np.abs(pcm))) == 0, "build_sfx_track deveria gerar áudio silencioso por padrão"

    print("[4/5 OK] build_sfx_track silencioso por padrão (enable_sfx=False) validado.")


def test_story_adapter_depth25d_no_lego_and_preserves_setting() -> None:
    parser = app_main.build_arg_parser()
    args = parser.parse_args(["--style", "depth25d"])
    assert args.style == "depth25d"

    story = RedditStory(
        post_id="depth_test_autumn",
        subreddit="Paranormal",
        author="u/relator",
        title="Algo estranho na minha sala numa tarde de outono",
        selftext=(
            "Era uma tarde tranquila de outono e eu estava na sala da minha casa olhando as folhas secas pela janela. "
            "De repente uma sombra passou pelo corredor enquanto o sol ainda batia fraco na cortina. "
            "Eu levantei devagar, fui até a cozinha e encontrei a porta dos fundos entreaberta sem ninguém lá fora. "
            "Quando olhei para o espelho do banheiro antes de trancar tudo, vi uma figura imóvel atrás de mim."
        ),
        score=800,
        num_comments=40,
        url="https://reddit.com/r/Paranormal/depth_test_autumn",
        created_utc=1700000000.0,
        lang="pt",
    )

    with patch.object(cfg, "GEMINI_API_KEY", ""):
        script_off = sa.adapt_story(story, channel_key="terror", visual_style="depth25d")

    assert "lego" not in script_off.protagonist_lego.lower()
    assert "tarde" in script_off.full_narration().lower(), "Horário real da tarde deveria ser preservado em depth25d"
    for sc in script_off.scenes:
        lp = sc.lego_prompt.lower()
        assert "lego" not in lp and "minifigure" not in lp and "brickfilm" not in lp, sc.lego_prompt
        assert lp.startswith(cfg.SHORT_HORROR_DEPTH_STYLE_PREFIX.lower()), sc.lego_prompt
        if "sala" in sc.narration.lower() or "casa" in sc.narration.lower():
            assert "house interior" in lp and "forest" not in lp, sc.lego_prompt

    fake_gemini = json.dumps(
        {
            "hook_title_pt": "Vi algo na sala numa tarde de outono",
            "protagonist_lego": "young man in autumn sweater",
            "scenes": [
                {
                    "index": 1,
                    "narration": "Era uma tarde de outono quando olhei pela janela da sala.",
                    "scene_template": "living_room_couch",
                    "lego_prompt": "man looking out living room window at autumn leaves",
                },
                {
                    "index": 2,
                    "narration": "Uma sombra rápida cruzou o corredor iluminado pelo entardecer.",
                    "scene_template": "dark_hallway_door",
                    "lego_prompt": "shadow crossing residential hallway",
                },
            ],
            "youtube_title": "Sombra na tarde de outono",
            "caption_text": "Comente!",
            "hashtags": ["#terror"],
        }
    )
    with (
        patch.object(cfg, "GEMINI_API_KEY", "fake-key"),
        patch("src.gemini_client._call_gemini_with_retry", return_value=SimpleNamespace(text=fake_gemini)),
    ):
        script_gem = sa.adapt_story(story, channel_key="terror", visual_style="depth25d")

    assert "tarde" in script_gem.scenes[0].narration.lower()
    for sc in script_gem.scenes:
        lp = sc.lego_prompt.lower()
        assert "lego" not in lp and "minifigure" not in lp
        assert lp.startswith(cfg.SHORT_HORROR_DEPTH_STYLE_PREFIX.lower())

    print("[5/5 OK] story_adapter (depth25d sem LEGO e preservando horário/cenário real) e --style depth25d validados.")


def main() -> None:
    test_estimate_depth_map_and_cache()
    test_render_depth25d_clip_9_16_and_16_9()
    test_generate_scenes_reuse_last_valid_image()
    test_sound_designer_default_silent_sfx()
    test_story_adapter_depth25d_no_lego_and_preserves_setting()
    print("\nALL_DEPTH25D_ANIMATOR_TESTS_OK")


if __name__ == "__main__":
    main()
