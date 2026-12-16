"""Testes unitários para coerência de cenários, câmera variada, repetição entre capítulos e limpeza pré-TTS/ASS."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import src.config as cfg
import src.long_script_generator as lsg
import src.project_manifest as pm
import src.story_adapter as sa
import src.tts_generator as tg
import src.video_composer as vc
from src.reddit_fetcher import RedditStory


def test_outdoor_chapter_context_and_no_unexpected_cars() -> None:
    prefix = cfg.LONG_HORROR_STYLE_PREFIX

    park_chapter = (
        "Caminhávamos pelo parque municipal à noite, atravessando o gramado escuro perto do bosque "
        "enquanto a neblina baixa cobria os bancos vazios."
    )
    # Frase neutra dentro de capítulo de parque não deve cair em corredor/quarto/carro
    p_neutral = lsg._build_scene_visual_prompt(
        narration="Congelamos no mesmo instante ao ouvir um estalo seco atrás de nós.",
        scene_id=2,
        chapter_role="act_2",
        style_prefix=prefix,
        chapter_text=park_chapter,
    ).lower()
    assert "park" in p_neutral and "corridor" not in p_neutral and "bedroom" not in p_neutral, p_neutral
    assert "car" not in p_neutral and "headlights" not in p_neutral, p_neutral

    forest_chapter = "Seguimos pela trilha fechada da floresta sob as árvores altas da mata."
    p_forest = lsg._build_scene_visual_prompt(
        narration="Olhei em volta tentando entender de onde vinha aquela respiração.",
        scene_id=3,
        chapter_role="act_1",
        style_prefix=prefix,
        chapter_text=forest_chapter,
    ).lower()
    assert ("woodland" in p_forest or "trail" in p_forest or "pine" in p_forest), p_forest
    assert "corridor" not in p_forest and "bedroom" not in p_forest and "car" not in p_forest, p_forest

    road_chapter = "Andávamos pela estrada de terra deserta sob garoa fria longe da cidade."
    p_road = lsg._build_scene_visual_prompt(
        narration="Uma silhueta imóvel apareceu bem diante de nós na escuridão.",
        scene_id=4,
        chapter_role="act_2",
        style_prefix=prefix,
        chapter_text=road_chapter,
    ).lower()
    assert "road" in p_road and "corridor" not in p_road and "headlights" not in p_road, p_road

    # Quando a cena menciona explicitamente um cômodo fechado, respeita o cômodo
    p_room = lsg._build_scene_visual_prompt(
        narration="Mais tarde entrei no meu quarto e olhei pela janela antes de dormir.",
        scene_id=5,
        chapter_role="act_3",
        style_prefix=prefix,
        chapter_text=park_chapter,
    ).lower()
    assert "bedroom" in p_room, p_room

    # _maybe_enrich_visual_prompts_with_gemini rejeita retorno alucinado de corredor ou carro fora de contexto
    sc_park = pm.LongSceneSpec(
        scene_id=1,
        chapter_index=1,
        start_sec=0.0,
        end_sec=6.0,
        duration_sec=6.0,
        narration="Parados ali, sentimos o vento gelar.",
        visual_prompt=lsg._build_scene_visual_prompt(
            "Parados ali, sentimos o vento gelar.", 1, "act_2", prefix, chapter_text=park_chapter
        ),
        camera_motion="slow_zoom_in",
    )
    sc_park_ok = pm.LongSceneSpec(
        scene_id=2,
        chapter_index=1,
        start_sec=6.0,
        end_sec=12.0,
        duration_sec=6.0,
        narration="As árvores balançavam no escuro.",
        visual_prompt=lsg._build_scene_visual_prompt(
            "As árvores balançavam no escuro.", 2, "act_2", prefix, chapter_text=park_chapter
        ),
        camera_motion="pan_right",
    )
    mock_gemini = json.dumps(
        {
            "items": [
                {"scene_id": 1, "scene_desc": "abandoned hospital corridor with glowing red door and car headlights"},
                {"scene_id": 2, "scene_desc": "misty dark park lawn with lone silhouette under pale amber lamp"},
            ]
        }
    )
    with patch.object(cfg, "GEMINI_API_KEY", "fake-key"), patch.object(lsg, "GEMINI_API_KEY", "fake-key"), patch(
        "src.gemini_client._call_gemini_with_retry", return_value=SimpleNamespace(text=mock_gemini)
    ):
        lsg._maybe_enrich_visual_prompts_with_gemini(
            [sc_park, sc_park_ok],
            style_prefix=prefix,
            chapter_texts={1: park_chapter},
        )
    assert "corridor" not in sc_park.visual_prompt.lower() and "headlights" not in sc_park.visual_prompt.lower(), sc_park.visual_prompt
    assert "park" in sc_park.visual_prompt.lower(), sc_park.visual_prompt
    assert "misty dark park lawn" in sc_park_ok.visual_prompt.lower(), sc_park_ok.visual_prompt

    print("[1/4 OK] Coerência externo vs. interno e bloqueio de carro/corredor inesperado validados.")


def test_long_camera_variety_and_zoompan_exprs() -> None:
    # 1) Nenhuma repetição consecutiva de movimento ou direção de pan
    chosen: list[str] = []
    prev = ""
    for i in range(1, 13):
        m = lsg._choose_long_camera_motion(i, prev_motion=prev, tension_score=(7.0 if i == 4 else 1.5), chapter_role=("cta" if i == 12 else "act_2"))
        assert m in pm.ALLOWED_CAMERA_MOTIONS, m
        assert m != prev, f"Repetiu movimento consecutivo na cena {i}: {m}"
        chosen.append(m)
        prev = m
    assert len(set(chosen)) >= 5, f"Pouca variedade nos 12 planos: {chosen}"

    # 2) Todos os movimentos em ALLOWED_CAMERA_MOTIONS produzem expressões balanceadas sem vírgulas soltas
    for idx, motion in enumerate(sorted(pm.ALLOWED_CAMERA_MOTIONS), start=1):
        z_expr, x_expr, y_expr = vc.build_long_camera_zoompan_exprs(motion, frames=150, scene_idx=idx)
        for expr in (z_expr, x_expr, y_expr):
            assert expr and "," not in expr, (motion, expr)
            assert expr.count("(") == expr.count(")"), (motion, expr)
        if motion in ("slow_zoom_in", "slow_zoom_out", "pan_right", "pan_left", "drift_up_zoom", "drift_down_zoom"):
            assert "(on/149)*(on/149)*(3-2*(on/149))" in f"{z_expr} {x_expr} {y_expr}", (motion, z_expr, x_expr, y_expr)

    # 3) Teste opcional com FFmpeg real (1 segundo em resolução reduzida) se instalado no ambiente
    try:
        ff_bin, _ = vc.find_ffmpeg_binaries()
    except FileNotFoundError:
        ff_bin = ""
    if ff_bin:
        import cairo

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            png_in = tmp_p / "scene.png"
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 320, 180)
            c = cairo.Context(surf)
            c.set_source_rgb(0.08, 0.10, 0.14)
            c.rectangle(0, 0, 320, 180)
            c.fill()
            surf.write_to_png(str(png_in))
            for idx, m in enumerate(("drift_up_zoom", "pan_right"), start=1):
                out_mp4 = tmp_p / f"clip_{m}.mp4"
                vc.render_long_scene_clip(
                    ffmpeg_bin=ff_bin,
                    image_path=png_in,
                    duration_sec=1.0,
                    camera_motion=m,
                    scene_idx=idx,
                    out_clip=out_mp4,
                    width=320,
                    height=180,
                    fps=15,
                )
                assert out_mp4.exists() and out_mp4.stat().st_size > 1000, out_mp4

    print("[2/4 OK] Variedade de câmera 16:9 e expressões smoothstep no FFmpeg validadas.")


def test_no_bridge_repetition_across_chapters() -> None:
    def _pad_outdoor_story(seed_sentence: str, n_words: int = 230) -> str:
        filler = (
            "Caminhamos em silêncio pela trilha do parque enquanto as copas escuras das árvores balançavam sob a "
            "neblina fria e o gramado molhado refletia apenas um brilho fraco do poste distante. "
        )
        txt = seed_sentence + " "
        while len(txt.split()) < n_words:
            txt += filler
        return txt.strip()

    short_park_stories = [
        RedditStory(
            post_id="pk1",
            subreddit="nosleep",
            author="caminhante1",
            title="A trilha do parque vazio",
            selftext=_pad_outdoor_story(
                "Caminhamos pelo parque escuro e vimos uma sombra parada perto das árvores do gramado.",
                n_words=310,
            ),
            score=500,
            num_comments=30,
            url="https://reddit.com/r/nosleep/pk1",
            created_utc=1700000000.0,
            lang="pt",
        ),
        RedditStory(
            post_id="pk2",
            subreddit="nosleep",
            author="caminhante2",
            title="O bosque depois da meia-noite",
            selftext=_pad_outdoor_story(
                "Corremos pela mata fechada debaixo de neblina enquanto passos pesados seguiam atrás na trilha.",
                n_words=450,
            ),
            score=600,
            num_comments=40,
            url="https://reddit.com/r/nosleep/pk2",
            created_utc=1700000100.0,
            lang="pt",
        ),
        RedditStory(
            post_id="pk3",
            subreddit="nosleep",
            author="caminhante3",
            title="Sombra no campo aberto",
            selftext=_pad_outdoor_story(
                "Ficamos parados no gramado do parque observando a silhueta alta sob o poste distante.",
                n_words=330,
            ),
            score=700,
            num_comments=50,
            url="https://reddit.com/r/nosleep/pk3",
            created_utc=1700000200.0,
            lang="pt",
        ),
    ]
    draft = lsg._generate_long_draft_fallback(stories=short_park_stories, topic=None, channel_key="terror")
    assert len(draft.chapters) == 5

    # Nenhuma ponte sensorial aparece repetida entre capítulos
    all_bridges = (
        lsg._INDOOR_SENSORY_BRIDGES + lsg._OUTDOOR_SENSORY_BRIDGES + lsg._VEHICLE_SENSORY_BRIDGES
    )
    for bridge in all_bridges:
        chapters_with_bridge = [ch.chapter_index for ch in draft.chapters if bridge in ch.narration_text]
        assert len(chapters_with_bridge) <= 1, f"Ponte repetida nos capítulos {chapters_with_bridge}: {bridge[:50]}"

    # Relatos externos de parque/mata não devem receber pontes de cômodo/corredor interno
    for ch in draft.chapters[1:4]:
        for indoor_bridge in lsg._INDOOR_SENSORY_BRIDGES:
            assert indoor_bridge not in ch.narration_text, f"Ponte interna vazou para capítulo externo {ch.chapter_index}"

    print("[3/4 OK] Ausência de repetição atmosférica entre capítulos e coerência de pontes validadas.")


def test_text_and_ass_noise_sanitization() -> None:
    noisy = (
        "Naquela noite em São\u00a0Paulo\u200b, atravessamos o Parque\u0007 Ibirapuera "
        "com João D'Ávila\ufffd... <noise>e\u041f\u0440 algo\u4e2d surgia(),, rápido!!\x1b"
    )
    clean_narr = sa._sanitize_narration_text(noisy)
    assert "\ufffd" not in clean_narr and "\u200b" not in clean_narr and "\x07" not in clean_narr and "\x1b" not in clean_narr, clean_narr
    assert "\u041f" not in clean_narr and "\u4e2d" not in clean_narr and "<noise>" not in clean_narr and "()" not in clean_narr, clean_narr
    assert "São Paulo" in clean_narr and "Parque Ibirapuera" in clean_narr and "João D'Ávila" in clean_narr, clean_narr

    tts_out = tg.clean_text_for_tts(noisy + " Vi um skinwalker.")
    assert "\ufffd" not in tts_out and "\u041f" not in tts_out and "\u4e2d" not in tts_out, tts_out
    assert "São Paulo" in tts_out and "Parque Ibirapuera" in tts_out and "João D'Ávila" in tts_out, tts_out
    assert "skin-uólker" in tts_out, tts_out

    with tempfile.TemporaryDirectory() as tmp:
        ass_p = Path(tmp) / "captions.ass"
        ass_p.write_text(
            "[Script Info]\nScriptType: v4.00+\n[V4+ Styles]\n"
            "Style: Default,Arial,60,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,0,2,20,20,40,1\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            "Dialogue: 0,0:00:00.00,0:00:02.00,Default,,0,0,0,,{\\1c&H00FFFF&}São\\NPaulo\u200b\ufffd \u041f {\1c&HFFFFFF&}João\n",
            encoding="utf-8",
        )
        vc.sanitize_ass_file(ass_p)
        content = ass_p.read_text(encoding="utf-8-sig")
        assert "\u200b" not in content and "\ufffd" not in content and "\u041f" not in content, content
        assert "São" in content and "João" in content, content

    print("[4/4 OK] Sanitização pré-TTS e .ASS preservando nomes próprios e removendo ruídos validada.")


def test_long_sound_design_default_silent_sfx() -> None:
    import math
    import struct
    import wave
    import numpy as np
    import src.sound_designer as sdes

    ff_bin, _ = vc.find_ffmpeg_binaries()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        narration_wav = tmp_p / "narration.wav"
        n_samples = sdes.SR * 2
        buf = bytearray(n_samples * 2)
        for i in range(n_samples):
            val = 0.25 * math.sin(math.tau * 220.0 * (i / sdes.SR))
            struct.pack_into("<h", buf, i * 2, int(val * 32767))
        with wave.open(str(narration_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sdes.SR)
            wf.writeframes(buf)

        manifest = pm.ProjectManifest(
            story_id="test_sfx_silent",
            title="Teste Audio Longo",
            video_config=pm.VideoConfig(
                total_duration_sec=2.0,
                target_lufs=-14.0,
                ambient_db=-26.0,
            ),
            chapters=[
                pm.ChapterSpec(
                    chapter_index=0,
                    chapter_id="cold_open",
                    title="Cold Open",
                    role="cold_open",
                    ambient_profile="cold_open_dread",
                    narration_text="Bateram na porta no escuro.",
                    word_count=5,
                    start_sec=0.0,
                    end_sec=2.0,
                    duration_sec=2.0,
                )
            ],
            scenes=[
                pm.LongSceneSpec(
                    scene_id=1,
                    chapter_index=0,
                    start_sec=0.0,
                    end_sec=2.0,
                    duration_sec=2.0,
                    narration="Bateram na porta no escuro.",
                    visual_prompt="dark door",
                    camera_motion="slow_zoom_in",
                    sfx=[pm.SfxCue(type="knock", cue_text="Bateram", action_offset_sec=0.8, offset_sec=0.3)],
                )
            ],
        )

        # 1) Padrão enable_sfx=False -> track_3_sfx.wav totalmente silencioso
        res = sdes.build_long_sound_design(
            manifest=manifest,
            narration_raw_audio=narration_wav,
            work_dir=tmp_p,
            ffmpeg_bin=ff_bin,
        )
        assert res.sfx_track.exists() and res.master_audio.exists()
        with wave.open(str(res.sfx_track), "rb") as wf:
            assert wf.getnchannels() == 2
            assert wf.getframerate() == sdes.SR
            assert wf.getnframes() == n_samples
            sfx_pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        assert int(np.max(np.abs(sfx_pcm))) == 0, "track_3_sfx.wav deveria ser 100% silencioso por padrão"

        with wave.open(str(res.voice_track), "rb") as wf:
            v_pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        with wave.open(str(res.ambient_track), "rb") as wf:
            a_pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        assert int(np.max(np.abs(v_pcm))) > 1000
        assert int(np.max(np.abs(a_pcm))) > 50

        # 2) Com enable_sfx=True continua gerando SFX normalmente
        sfx_on = tmp_p / "sfx_enabled.wav"
        sdes.build_sfx_track(manifest, sfx_on, ff_bin, enable_sfx=True)
        with wave.open(str(sfx_on), "rb") as wf:
            on_pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        assert int(np.max(np.abs(on_pcm))) > 100

    print("[5/8 OK] build_sfx_track/build_long_sound_design silenciosos por padrão (enable_sfx=False) validados.")


def test_long_subpixel_camera_render_1080p() -> None:
    import subprocess
    from PIL import Image, ImageDraw

    # 1) Helper puro retorna floats subpixel suaves sem saltos
    for motion in sorted(pm.ALLOWED_CAMERA_MOTIONS):
        b0 = vc.compute_long_camera_frame_box(motion, 0.0, 1280, 720, 1920, 1080, scene_idx=1)
        b1 = vc.compute_long_camera_frame_box(motion, 0.01, 1280, 720, 1920, 1080, scene_idx=1)
        b_end = vc.compute_long_camera_frame_box(motion, 1.0, 1280, 720, 1920, 1080, scene_idx=1)
        assert all(isinstance(v, float) for v in b0 + b1 + b_end)
        assert b0 != b1 and b1 != b_end, (motion, b0, b1, b_end)
        for bx0, by0, bx1, by1 in (b0, b1, b_end):
            assert 0.0 <= bx0 < bx1 <= 1280.0
            assert 0.0 <= by0 < by1 <= 720.0

    ff_bin, fp_bin = vc.find_ffmpeg_binaries()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        img_in = tmp_p / "src_16_9.png"
        im = Image.new("RGB", (1280, 720), (16, 22, 34))
        draw = ImageDraw.Draw(im)
        draw.rectangle((320, 140, 960, 580), fill=(40, 56, 78))
        draw.ellipse((580, 260, 700, 380), fill=(210, 130, 55))
        im.save(img_in, "PNG")

        for idx, motion in enumerate(("slow_zoom_in", "pan_right", "drift_up_zoom"), start=1):
            out_mp4 = tmp_p / f"long_{motion}.mp4"
            vc.render_long_scene_clip(
                ffmpeg_bin=ff_bin,
                image_path=img_in,
                duration_sec=0.6,
                camera_motion=motion,
                scene_idx=idx,
                out_clip=out_mp4,
                width=1920,
                height=1080,
                fps=30,
            )
            assert out_mp4.exists() and out_mp4.stat().st_size > 1000
            probe = subprocess.run(
                [
                    fp_bin,
                    "-v",
                    "error",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=width,height,pix_fmt",
                    "-of",
                    "json",
                    str(out_mp4),
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            st = json.loads(probe.stdout)["streams"][0]
            assert st["width"] == 1920 and st["height"] == 1080 and st["pix_fmt"] == "yuv420p", st

    print("[6/8 OK] Renderização subpixel 1920x1080 em ponto flutuante (FFmpeg pipe) validada.")


def test_generate_long_scenes_reuses_last_valid_image() -> None:
    from PIL import Image
    import src.image_generator as ig

    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        scenes_dir = tmp_p / "scenes"
        real_img = Image.new("RGB", (640, 360), (24, 48, 72))
        real_img.putpixel((100, 100), (220, 140, 60))

        manifest = pm.ProjectManifest(
            story_id="test_reuse_img",
            title="Teste Reuso",
            video_config=pm.VideoConfig(),
            chapters=[],
            scenes=[
                pm.LongSceneSpec(1, 0, 0.0, 9.0, 9.0, "Cena 1", "woods", "slow_zoom_in"),
                pm.LongSceneSpec(2, 0, 9.0, 18.0, 9.0, "Cena 2", "road", "pan_right"),
                pm.LongSceneSpec(3, 0, 18.0, 27.0, 9.0, "Cena 3", "window", "slow_zoom_out"),
            ],
        )

        # Cena 1 vem da API; Cenas 2 e 3 falham -> NÃO pode usar fallback procedural
        pol_results = iter([real_img, None, None, None, None])
        with (
            patch("src.image_generator._generate_with_gemini_imagen", return_value=None),
            patch("src.image_generator._generate_with_pollinations", side_effect=lambda *a, **k: next(pol_results, None)),
            patch("src.image_generator.time.sleep", return_value=None),
            patch("src.image_generator._render_procedural_horror_16_9_fallback") as mock_proc,
        ):
            out_paths = ig.generate_long_scenes(manifest, scenes_dir, force=True, skip_remote_api=False)
            assert mock_proc.call_count == 0, "Não deveria usar fallback procedural após imagem real válida!"
            assert len(out_paths) == 3 and all(p.exists() for p in out_paths)

        # Se nenhuma imagem real válida existir na sequência, recorre ao fallback procedural
        scenes_dir2 = tmp_p / "scenes_empty"
        with (
            patch("src.image_generator._generate_with_gemini_imagen", return_value=None),
            patch("src.image_generator._generate_with_pollinations", return_value=None),
            patch("src.image_generator.time.sleep", return_value=None),
            patch(
                "src.image_generator._render_procedural_horror_16_9_fallback",
                wraps=ig._render_procedural_horror_16_9_fallback,
            ) as mock_proc2,
        ):
            out_paths2 = ig.generate_long_scenes(manifest, scenes_dir2, force=True, skip_remote_api=False)
            assert mock_proc2.call_count == 3, f"Fallback procedural esperado sem imagem real válida, obtido {mock_proc2.call_count}"
            assert len(out_paths2) == 3

    print("[7/8 OK] Reutilização da última imagem real válida (sem fallback Paint no meio do vídeo) validada.")


def test_long_config_scene_durations_style_and_meta_cleanup() -> None:
    assert cfg.LONG_SCENE_MIN_SEC == 8.0, cfg.LONG_SCENE_MIN_SEC
    assert cfg.LONG_SCENE_MAX_SEC == 12.0, cfg.LONG_SCENE_MAX_SEC
    assert cfg.LONG_HORROR_STYLE_PREFIX.startswith("Dark atmospheric horror digital painting, widescreen 16:9")

    # Variedade de composições vehicle por scene_id
    veh_chap = "Eu dirigia meu carro pela rodovia vazia na neblina."
    v1 = lsg._build_scene_visual_prompt("Segurei o volante na pista escura.", 1, "act_1", cfg.LONG_HORROR_STYLE_PREFIX, chapter_text=veh_chap)
    v2 = lsg._build_scene_visual_prompt("Continuei dirigindo pela noite.", 2, "act_1", cfg.LONG_HORROR_STYLE_PREFIX, chapter_text=veh_chap)
    v3 = lsg._build_scene_visual_prompt("Olhei pelo retrovisor no escuro.", 3, "act_1", cfg.LONG_HORROR_STYLE_PREFIX, chapter_text=veh_chap)
    assert len({v1, v2, v3}) == 3, (v1, v2, v3)
    assert "rearview mirror" in v3.lower()

    # Novos padrões de _VISUAL_ACTION_MAP
    p_cabin = lsg._build_scene_visual_prompt("Havia uma cabana isolada na mata fechada.", 4, "act_2", cfg.LONG_HORROR_STYLE_PREFIX)
    p_deer = lsg._build_scene_visual_prompt("Um cervo estranho ficou imóvel na neblina.", 5, "act_2", cfg.LONG_HORROR_STYLE_PREFIX)
    p_win = lsg._build_scene_visual_prompt("Vi uma silhueta parada na janela do quarto.", 6, "act_2", cfg.LONG_HORROR_STYLE_PREFIX)
    assert "wooden cabin" in p_cabin.lower(), p_cabin
    assert "animal silhouette" in p_deer.lower(), p_deer
    assert "outside a dark window" in p_win.lower(), p_win

    # Limpeza de meta-texto do Reddit nos capítulos longos
    dirty = (
        "Postei isso primeiro em outro lugar. Espreitador de longa data, nunca comenta, mas hoje preciso contar. "
        "Long time lurker, first time poster on mobile so sorry. Throwaway account for obvious reasons.\n\n"
        "Naquela madrugada ouvi passos pesados no corredor escuro."
    )
    cleaned = lsg._sanitize_chapter_paragraphs(dirty)
    low_c = cleaned.lower()
    for forbidden in ("postei isso primeiro", "espreitador de longa data", "long time lurker", "throwaway"):
        assert forbidden not in low_c, cleaned
    assert "madrugada ouvi passos pesados" in low_c, cleaned

    print("[8/8 OK] Durações 8-12s, estilo digital painting, variedade vehicle/ações e limpeza meta Reddit validados.")


def main() -> None:
    test_outdoor_chapter_context_and_no_unexpected_cars()
    test_long_camera_variety_and_zoompan_exprs()
    test_no_bridge_repetition_across_chapters()
    test_text_and_ass_noise_sanitization()
    test_long_sound_design_default_silent_sfx()
    test_long_subpixel_camera_render_1080p()
    test_generate_long_scenes_reuses_last_valid_image()
    test_long_config_scene_durations_style_and_meta_cleanup()
    print("\nALL_LONG_PIPELINE_IMPROVEMENTS_TESTS_OK")


if __name__ == "__main__":
    main()
