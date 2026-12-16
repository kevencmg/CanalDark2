"""CLI Multi-Canal para os 4 Canais Dark (Padrão: Flat Design 2.5D / flat25d, com suporte a Low-Poly 3D e Lego)."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from src.apocalypse_series import generate_next_apocalypse_episode, list_active_series
from src.brazilian_legends import get_next_brazilian_legend
from src.channels import CHANNELS, get_channel
from src.config import TTS_PROVIDER
from src.image_generator import generate_depth25d_short_scenes, generate_lego_scenes, generate_long_scenes
from src.long_script_generator import (
    build_manifest_from_audio,
    generate_long_draft_script,
    load_long_draft_file,
)
from src.reddit_card import generate_reddit_card
from src.reddit_fetcher import (
    fetch_subreddit_posts,
    mark_post_seen,
    pick_best_story,
    pick_stories_for_long,
)
from src.sound_designer import build_long_sound_design
from src.story_adapter import AdaptedScript, adapt_story, ensure_script_pt_br, load_script_file
from src.dynamic_rig_builder import AssetSyncReport, synthesize_missing_assets, synthesize_missing_assets_for_scenes
from src.story_director import plan_3d_directives_for_script
from src.tts_generator import generate_long_narration_chunks, generate_narration_and_subtitles
from src.video_composer import compose_final_video, compose_long_video, find_ffmpeg_binaries


def _print_pre_render_summary(
    title: str,
    scene_count: int,
    duration_sec: float,
    report: AssetSyncReport,
    channel_name: str = "Historinhas Assombradas",
) -> None:
    """Frente 5: exibe resumo transparente no PowerShell antes do render ModernGL."""
    print("\n---------------- RESUMO PRÉ-RENDER 3D (MODERNGL) ----------------")
    print(f"Canal: {channel_name}")
    print(f"(a) História reimaginada aprovada : '{title}' ({scene_count} cenas | {duration_sec:.1f}s | PT-BR & Noturno OK)")
    reused_all = list(report.reused_native) + [f"{g} [gerado]" for g in report.reused_generated]
    reused_str = ", ".join(reused_all) if reused_all else "nenhum"
    print(f"(b) Ativos reutilizados do catálogo: {reused_str}")
    if report.newly_synthesized:
        print(f"(c) Novas rigs/props sintetizadas automaticamente e validadas ({len(report.newly_synthesized)}):")
        for item in report.newly_synthesized:
            status = "VALIDADA" if item.validation_ok else "FALLBACK"
            print(
                f"    + {item.asset_id} ({item.kind} | modo={item.source_mode} | {status} | "
                f"{item.parts_count} partes, {item.vertex_count} vértices) -> {item.module_path}"
            )
    else:
        print("(c) Novas rigs/props sintetizadas  : 0 (todos os ativos já existiam no catálogo)")
    if report.fallbacks_used:
        for fb in report.fallbacks_used:
            print(f"    ! Fallback aplicado para '{fb['asset_id']}' -> '{fb['fallback_native']}' ({fb['error']})")
    print("-----------------------------------------------------------------\n")


def _slugify(text: str, max_len: int = 38) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "-", text.lower()).strip("-")
    return clean[:max_len].strip("-") or "video"


def run_long_pipeline(
    channel_key: str = "terror",
    visual_style: str = "flat25d",
    subreddit: str | None = None,
    prefer_lang: str = "any",
    topic: str | None = None,
    theme: str = "auto",
    script_file: str | None = None,
    voice_override: str | None = None,
    tts_provider: str = TTS_PROVIDER,
    force_images: bool = False,
    output_folder_name: str | None = None,
    manifest_only: bool = False,
    burn_subtitles: bool = True,
) -> Path:
    """Pipeline completo para vídeos longos 16:9 (8–12 min, 5 capítulos, 3 trilhas, crossfade 0.4s)."""
    profile = get_channel(channel_key)
    ffmpeg_bin, ffprobe_bin = find_ffmpeg_binaries()

    if visual_style == "lowpoly3d":
        style_tag = "3D Low-Poly PS1"
    elif visual_style == "flat25d":
        style_tag = "Flat 2.5D"
    elif visual_style == "depth25d":
        style_tag = "Depth 2.5D (ModernGL)"
    else:
        style_tag = "Ilustração 2D"
    theme_tag = f" | TEMA: {theme.upper()}" if channel_key == "terror" else ""
    print(f"\n=== CANAL: {profile.display_name} ({profile.handle}) | MODO: LONGO 16:9 (8–12 MIN) | ESTILO: {style_tag}{theme_tag} ===")

    stories = None
    if script_file:
        print(f"[1/6] Carregando roteiro longo pronto: {script_file}")
        draft = load_long_draft_file(script_file)
    else:
        print("[1/6] Buscando relatos inéditos e estruturando roteiro em 5 capítulos (1.450–1.650 palavras)...")
        try:
            if subreddit:
                posts = fetch_subreddit_posts(
                    subreddit,
                    sort="top",
                    time_filter="month",
                    limit=35,
                    min_words=180,
                    max_words=1600,
                )
                stories = posts[:3]
            else:
                stories = pick_stories_for_long(
                    count=3,
                    prefer_lang=prefer_lang,
                    category=channel_key,
                    theme=theme,
                )
        except Exception as exc:
            print(f"[Aviso] Reddit indisponível para busca longa ({exc}). Usando antologia interna PT-BR.")
            stories = None

        draft = generate_long_draft_script(stories=stories, topic=topic, channel_key=channel_key)
        if stories:
            for st in stories:
                mark_post_seen(st.post_id)

    print(f"      Roteiro: '{draft.title}' | {draft.total_words()} palavras em {len(draft.chapters)} capítulos")

    folder_slug = output_folder_name or f"long_{draft.story_id}_{_slugify(draft.title)}"
    work_dir = profile.output_dir / folder_slug
    work_dir.mkdir(parents=True, exist_ok=True)
    (work_dir / "long_script.json").write_text(
        json.dumps(draft.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("[2/6] Sintetizando narração em chunks (250–350 palavras/bloco) + legendas 16:9...")
    narration = generate_long_narration_chunks(
        draft=draft,
        work_dir=work_dir,
        ffmpeg_bin=ffmpeg_bin,
        ffprobe_bin=ffprobe_bin,
        provider=tts_provider,
        voice=voice_override or profile.tts_voice,
        rate=profile.long_tts_rate,
        pitch=profile.long_tts_pitch,
        elevenlabs_voice_id=profile.elevenlabs_voice_id,
        highlight_bgr=profile.ass_highlight_bgr,
    )
    print(
        f"      Áudio total: {narration.total_duration:.1f}s ({narration.total_duration / 60:.1f} min) "
        f"| Provider: {narration.provider_used}"
    )

    print("[3/6] Gerando manifesto intermediário `project_manifest.json` (cenas 8–12s, SFX -0.5s, 3 hooks)...")
    manifest = build_manifest_from_audio(
        draft=draft,
        narration=narration,
        work_dir=work_dir,
        channel_key=channel_key,
        burn_subtitles=burn_subtitles,
        visual_style=visual_style,
        horror_theme="" if theme == "auto" else theme,
    )
    manifest_path = work_dir / "project_manifest.json"
    print(
        f"      Cenas planejadas: {len(manifest.scenes)} | "
        f"Hooks p/ Shorts marcados: {[h.scene_id for h in manifest.short_hooks]}"
    )

    if manifest_only:
        print(f"\n[Manifesto salvo] --manifest-only ativo. Arquivo pronto em: {manifest_path}")
        return manifest_path

    if visual_style == "lowpoly3d":
        print("[4/6] Cenas 3D Low-Poly PS1 serão renderizadas proceduralmente em tempo real (640x360 -> 1920x1080 NEAREST)...")
        long_report = synthesize_missing_assets_for_scenes(manifest.scenes)
        _print_pre_render_summary(
            title=draft.title,
            scene_count=len(manifest.scenes),
            duration_sec=narration.total_duration,
            report=long_report,
            channel_name=profile.display_name,
        )
    else:
        print("[4/6] Gerando ilustrações 16:9 (1920x1080) com prefixo visual travado...")
        generate_long_scenes(manifest, scenes_dir=work_dir / "scenes", force=force_images)
    manifest.save(manifest_path)

    print("[5/6] Executando Sound Design em 3 trilhas (-14 LUFS voz | -26 dB ambient/capítulo | SFX -0.5s)...")
    sound_mix = build_long_sound_design(
        manifest=manifest,
        narration_raw_audio=narration.audio_path,
        work_dir=work_dir,
        ffmpeg_bin=ffmpeg_bin,
    )

    print("[6/6] Renderizando vídeo final 1920x1080 (30fps H.264, crossfade 0.4s)...")
    final_video = compose_long_video(
        manifest=manifest,
        narration=narration,
        sound_mix=sound_mix,
        work_dir=work_dir,
        ffmpeg_bin=ffmpeg_bin,
        burn_subtitles=burn_subtitles,
        force_clips=force_images,
        visual_style=visual_style,
    )

    print("\n===========================================================")
    print(f"VÍDEO LONGO PRONTO PARA {profile.display_name.upper()} ({profile.handle})!")
    print(f"Vídeo MP4  : {final_video}")
    print(f"Manifesto  : {manifest_path}")
    print(f"Legendas   : {narration.srt_path}")
    print(f"Copy p/ YT : {work_dir / 'post_copy.txt'}")
    print("===========================================================")
    return final_video


def run_pipeline(
    channel_key: str = "terror",
    visual_style: str = "flat25d",
    mode: str = "short",
    subreddit: str | None = None,
    prefer_lang: str = "any",
    legend_topic: str | None = None,
    apocalypse_type: str = "zumbi",
    planned_parts: int = 8,
    target_part: int | None = None,
    script_file: str | None = None,
    voice_override: str | None = None,
    use_bgm: bool = True,
    force_images: bool = False,
    output_folder_name: str | None = None,
    tts_provider: str = TTS_PROVIDER,
    topic: str | None = None,
    theme: str = "auto",
    manifest_only: bool = False,
    burn_subtitles: bool = True,
) -> Path:
    if mode == "long":
        return run_long_pipeline(
            channel_key=channel_key,
            visual_style=visual_style,
            subreddit=subreddit,
            prefer_lang=prefer_lang,
            topic=topic or legend_topic,
            theme=theme,
            script_file=script_file,
            voice_override=voice_override,
            tts_provider=tts_provider,
            force_images=force_images,
            output_folder_name=output_folder_name,
            manifest_only=manifest_only,
            burn_subtitles=burn_subtitles,
        )

    profile = get_channel(channel_key)
    ffmpeg_bin, ffprobe_bin = find_ffmpeg_binaries()

    if visual_style == "lowpoly3d":
        style_label = "3D Low-Poly / Terror PS1 (OpenGL Procedural)"
    elif visual_style == "flat25d":
        style_label = "Flat Design 2.5D + Puppet Rigging"
    elif visual_style == "depth25d":
        style_label = "Depth 2.5D (Ilustração + Mapa de Profundidade + Paralaxe ModernGL)"
    else:
        style_label = "Lego 3D Brickfilm"
    print(f"\n=== CANAL: {profile.display_name} ({profile.handle}) | ESTILO: {style_label} ===")

    if script_file:
        print(f"[1/5] Carregando roteiro pronto: {script_file}")
        script: AdaptedScript = load_script_file(script_file)
    elif channel_key in ("relatos", "terror"):
        label = "Terror do Reddit" if channel_key == "terror" else "Relatos do Reddit"
        print(f"[1/5] Buscando história inédita ({label})...")
        if subreddit:
            posts = fetch_subreddit_posts(subreddit, sort="top", time_filter="month")
            if not posts:
                raise RuntimeError(f"Nenhum post elegível encontrado em r/{subreddit}.")
            story = posts[0]
        else:
            story = pick_best_story(prefer_lang=prefer_lang, category=channel_key, theme=theme)
        print(
            f"      Selecionado: r/{story.subreddit} | '{story.title[:70]}' "
            f"({story.score} upvotes | tema={story.detected_theme or 'geral'} | hscore={story.horror_score:.1f})"
        )

        print(f"[2/5] Adaptando roteiro para {profile.display_name}...")
        script = adapt_story(
            story,
            channel_key=channel_key,
            theme_override="" if theme == "auto" else theme,
            visual_style=visual_style,
        )
        mark_post_seen(story.post_id)

    elif channel_key == "lendas":
        print("[1/5] Selecionando Lenda Brasileira / Urbana inédita...")
        script = get_next_brazilian_legend(custom_topic=legend_topic)
        print(f"      Lenda selecionada: '{script.hook_title_pt}' ({script.author})")

    elif channel_key == "apocalipse":
        print(f"[1/5] Gerando próximo episódio da Série Apocalipse ({apocalypse_type.upper()})...")
        script = generate_next_apocalypse_episode(
            apocalypse_type=apocalypse_type,
            planned_parts=planned_parts,
            target_part=target_part,
        )
        print(f"      Episódio: {script.subreddit} | '{script.hook_title_pt}'")

    else:
        raise ValueError(f"Canal desconhecido: {channel_key}")

    # Garante que todo roteiro (qualquer canal ou arquivo externo) esteja 100% em PT-BR
    script = ensure_script_pt_br(script)

    # Limpa #lego das hashtags caso o estilo escolhido seja lowpoly3d ou flat25d
    if visual_style == "lowpoly3d":
        tag_rep = "#animacao" if channel_key == "relatos" else "#ps1horror"
        script.hashtags = [tag_rep if t.lower() == "#lego" else t for t in script.hashtags]
        script.youtube_title = script.youtube_title.replace("🧱", "🔦")
    elif visual_style == "flat25d":
        script.hashtags = ["#animacao" if t.lower() == "#lego" else t for t in script.hashtags]
        script.youtube_title = script.youtube_title.replace("🧱", "🎬")
    elif visual_style == "depth25d":
        tag_rep = "#animacao" if channel_key == "relatos" else "#terror"
        script.hashtags = [tag_rep if t.lower() == "#lego" else t for t in script.hashtags]
        script.youtube_title = script.youtube_title.replace("🧱", "🌫️")

    folder_slug = output_folder_name or f"{script.story_id}_{visual_style}_{_slugify(script.hook_title_pt)}"
    work_dir = profile.output_dir / folder_slug
    work_dir.mkdir(parents=True, exist_ok=True)

    (work_dir / "script.json").write_text(
        json.dumps(script.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("[3/5] Gerando Card Temático + Narração Neural + Legendas Dinâmicas...")
    card_path = generate_reddit_card(
        subreddit=script.subreddit,
        author=script.author,
        title=script.hook_title_pt,
        upvotes=script.upvotes_display,
        comments=script.comments_display,
        output_path=work_dir / "reddit_card.png",
        theme=profile.card_theme,
        visual_style=visual_style,
    )
    narration = generate_narration_and_subtitles(
        script=script,
        work_dir=work_dir,
        ffmpeg_bin=ffmpeg_bin,
        ffprobe_bin=ffprobe_bin,
        voice=voice_override or profile.tts_voice,
        rate=profile.tts_rate,
        pitch=profile.tts_pitch,
        highlight_bgr=profile.ass_highlight_bgr,
    )
    print(f"      Duração total do áudio: {narration.total_duration:.1f}s ({len(script.scenes)} cenas)")

    scene_images: list[Path] | None = None
    if visual_style == "lego":
        print("[4/5] Gerando ilustrações 9:16 no estilo Lego 3D...")
        scenes_dir = work_dir / "scenes"
        scene_images = generate_lego_scenes(script, scenes_dir=scenes_dir, force=force_images)
    elif visual_style == "depth25d":
        print("[4/5] Gerando ilustrações 9:16 sob medida para Depth 2.5D (ModernGL)...")
        scenes_dir = work_dir / "scenes"
        scene_images = generate_depth25d_short_scenes(script, scenes_dir=scenes_dir, force=force_images)
    elif visual_style == "lowpoly3d":
        print("[4/5] Preparando motor 3D Low-Poly PS1 (360x640 -> 1080x1920 NEAREST) & sintetizando ativos faltantes...")
        directives = plan_3d_directives_for_script(script, channel_key=channel_key)
        asset_report = synthesize_missing_assets(script, directives=directives)
        for sc, meta in zip(script.scenes, directives):
            cfg = dict(sc.shot_config) if isinstance(sc.shot_config, dict) else {}
            cfg.update(meta)
            sc.shot_config = cfg
        (work_dir / "script.json").write_text(
            json.dumps(script.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        _print_pre_render_summary(
            title=script.hook_title_pt,
            scene_count=len(script.scenes),
            duration_sec=narration.total_duration,
            report=asset_report,
            channel_name=profile.display_name,
        )
    else:
        print("[4/5] Preparando palco 2.5D multi-camadas + bonecos Cut-Out articulados com Lip-Sync...")

    print("[5/5] Renderizando vídeo final 1080x1920 (30fps H.264 + Legendas .ASS + Trilha)...")
    final_video = compose_final_video(
        script=script,
        scene_images=scene_images,
        reddit_card_path=card_path,
        narration=narration,
        work_dir=work_dir,
        ffmpeg_bin=ffmpeg_bin,
        use_bgm=use_bgm,
        bgm_style=profile.bgm_style,
        channel_key=channel_key,
        visual_style=visual_style,
    )

    print("\n===========================================================")
    print(f"VÍDEO PRONTO PARA {profile.display_name.upper()} ({profile.handle})!")
    print(f"Vídeo MP4 : {final_video}")
    print(f"Copy p/ postar : {work_dir / 'post_copy.txt'}")
    print("===========================================================")
    return final_video


def run_daily_batch(
    visual_style: str = "flat25d",
    apocalypse_type: str = "zumbi",
    count_per_channel: int = 1,
) -> list[Path]:
    """Gera automaticamente N vídeos inéditos para cada um dos 4 canais no mesmo lote diário."""
    generated: list[Path] = []
    for ch in ("relatos", "terror", "lendas", "apocalipse"):
        for idx in range(1, count_per_channel + 1):
            print(f"\n>>> Lote diário [{ch.upper()}] — Vídeo {idx}/{count_per_channel} <<<")
            try:
                vid = run_pipeline(
                    channel_key=ch,
                    visual_style=visual_style,
                    apocalypse_type=apocalypse_type,
                )
                generated.append(vid)
            except Exception as exc:
                print(f"[Aviso] Falha ao gerar {ch} #{idx}: {exc}")

    print(f"\n================ RESUMO DO LOTE DIÁRIO ({len(generated)} VÍDEOS) ================")
    for vid in generated:
        print(f" -> {vid}")
    print("==================================================================")
    return generated


def _print_series_status() -> None:
    states = list_active_series()
    if not states:
        print("Nenhuma série iniciada ainda em data/series/. Rode com --channel apocalipse para estrear!")
        return
    print("\n=== STATUS DAS SÉRIES DE APOCALIPSE ===")
    for s in states:
        print(
            f"- {s.series_title} ({s.apocalypse_type}) | "
            f"Última parte gerada: Parte {s.last_completed_part}/{s.planned_parts} | "
            f"Dia {s.current_day} | Local: {s.current_location}"
        )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Estúdio Automatizado de 4 Canais Dark (Flat Design 2.5D + Puppet Rigging & Estilo Lego)"
    )
    parser.add_argument(
        "--channel",
        choices=list(CHANNELS.keys()),
        default="terror",
        help="Canal alvo: terror (padrão: Historinhas Assombradas) | relatos | lendas | apocalipse",
    )
    parser.add_argument(
        "--style",
        choices=["flat25d", "depth25d", "lowpoly3d", "lego"],
        default="flat25d",
        help="Estilo visual de animação (padrão: flat25d; opções: flat25d, depth25d, lowpoly3d, lego)",
    )
    parser.add_argument(
        "--mode",
        choices=["short", "long"],
        default="short",
        help="Modo de geração: short (9:16, padrão) | long (16:9, 8–12 min)",
    )
    parser.add_argument(
        "--tts-provider",
        choices=["auto", "edge", "elevenlabs"],
        default=TTS_PROVIDER,
        help="Provedor TTS para o modo long (padrão: auto)",
    )
    parser.add_argument(
        "--topic",
        type=str,
        default=None,
        help="Tema/conceito opcional para gerar vídeo longo (--mode long)",
    )
    parser.add_argument(
        "--theme",
        choices=["auto", "skinwalker", "assombracao"],
        default="auto",
        help="Foco temático para busca de terror no Reddit: auto (alterna) | skinwalker | assombracao",
    )
    parser.add_argument(
        "--manifest-only",
        action="store_true",
        help="No modo long, gera roteiro, áudio em chunks e project_manifest.json sem renderizar vídeo",
    )
    parser.add_argument(
        "--no-subtitles",
        action="store_true",
        help="No modo long, desativa queima de legendas no MP4 (ainda gera .srt e .ass)",
    )
    parser.add_argument(
        "--daily-all",
        action="store_true",
        help="Gera de uma só vez vídeos novos para cada um dos 4 canais!",
    )
    parser.add_argument(
        "--count-per-channel",
        type=int,
        default=1,
        help="Quantidade de vídeos por canal ao usar --daily-all (padrão: 1)",
    )
    parser.add_argument(
        "--subreddit",
        type=str,
        default=None,
        help="Subreddit específico (para canais 'relatos' ou 'terror')",
    )
    parser.add_argument(
        "--lang",
        choices=["any", "pt", "en"],
        default="any",
        help="Idioma fonte do Reddit (sempre narrado em PT-BR)",
    )
    parser.add_argument(
        "--legend",
        type=str,
        default=None,
        help="Tema específico para o canal 'lendas'",
    )
    parser.add_argument(
        "--apocalypse-type",
        choices=["zumbi", "biblico", "alienigena", "fim_da_vida"],
        default="zumbi",
        help="Subtema da série para o canal 'apocalipse'",
    )
    parser.add_argument(
        "--planned-parts",
        type=int,
        default=8,
        help="Meta de episódios por temporada na série de apocalipse (padrão: 8)",
    )
    parser.add_argument(
        "--part",
        type=int,
        default=None,
        help="Força regerar um episódio específico da série (ex: --part 1)",
    )
    parser.add_argument(
        "--list-series",
        action="store_true",
        help="Lista o progresso atual de todas as séries de apocalipse",
    )
    parser.add_argument(
        "--script",
        type=str,
        default=None,
        help="Caminho para um arquivo JSON de roteiro personalizado",
    )
    parser.add_argument(
        "--voice",
        type=str,
        default=None,
        help="Sobrescreve a voz padrão do canal",
    )
    parser.add_argument(
        "--no-bgm",
        action="store_true",
        help="Desativa a trilha sonora atmosférica de fundo",
    )
    parser.add_argument(
        "--force-images",
        action="store_true",
        help="Regenera as imagens Lego mesmo se já existirem na pasta",
    )
    parser.add_argument(
        "--out-name",
        type=str,
        default=None,
        help="Nome opcional da subpasta de saída",
    )
    parser.add_argument(
        "--upload-youtube",
        action="store_true",
        help="Após gerar o vídeo, faz upload automático para o YouTube Shorts via API oficial",
    )
    parser.add_argument(
        "--upload-only",
        nargs="?",
        const="__LATEST__",
        default=None,
        help="Apenas envia um vídeo já gerado para o YouTube Shorts (passe a pasta/MP4 ou omita para enviar o mais recente do canal)",
    )
    parser.add_argument(
        "--privacy",
        choices=["public", "unlisted", "private"],
        default="public",
        help="Visibilidade do vídeo no YouTube (padrão: public)",
    )
    parser.add_argument(
        "--force-upload",
        action="store_true",
        help="Reenvia o vídeo ao YouTube mesmo se já existir youtube_upload.json na pasta",
    )
    parser.add_argument(
        "--reauth-youtube",
        action="store_true",
        help="Força escolher/autenticar novamente a conta do YouTube para este canal",
    )
    return parser


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()
    if args.list_series:
        _print_series_status()
        return

    if args.upload_only is not None:
        from src.youtube_uploader import upload_short_to_youtube

        target = None if args.upload_only == "__LATEST__" else args.upload_only
        upload_short_to_youtube(
            channel_key=args.channel,
            target_path=target,
            privacy_status=args.privacy,
            force_upload=args.force_upload,
            force_reauth=args.reauth_youtube,
        )
        return

    if args.daily_all:
        vids = run_daily_batch(
            visual_style=args.style,
            apocalypse_type=args.apocalypse_type,
            count_per_channel=max(1, args.count_per_channel),
        )
        if args.upload_youtube:
            from src.youtube_uploader import upload_short_to_youtube

            for vid in vids:
                # Descobre o canal pela pasta pai
                ch_match = next((k for k, p in CHANNELS.items() if p.folder_name in str(vid)), "relatos")
                upload_short_to_youtube(
                    channel_key=ch_match,
                    target_path=vid,
                    privacy_status=args.privacy,
                    force_upload=args.force_upload,
                )
        return

    final_vid = run_pipeline(
        channel_key=args.channel,
        visual_style=args.style,
        mode=args.mode,
        subreddit=args.subreddit,
        prefer_lang=args.lang,
        legend_topic=args.legend,
        apocalypse_type=args.apocalypse_type,
        planned_parts=args.planned_parts,
        target_part=args.part,
        script_file=args.script,
        voice_override=args.voice,
        use_bgm=not args.no_bgm,
        force_images=args.force_images,
        output_folder_name=args.out_name,
        tts_provider=args.tts_provider,
        topic=args.topic,
        theme=args.theme,
        manifest_only=args.manifest_only,
        burn_subtitles=not args.no_subtitles,
    )

    if args.upload_youtube and not args.manifest_only:
        from src.youtube_uploader import upload_short_to_youtube

        upload_short_to_youtube(
            channel_key=args.channel,
            target_path=final_vid,
            privacy_status=args.privacy,
            force_upload=args.force_upload,
            force_reauth=args.reauth_youtube,
        )


if __name__ == "__main__":
    main()
