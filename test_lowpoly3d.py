"""Protótipo de validação 3D Low-Poly / Terror PS1 em 100% Python (Over-the-Shoulder + Rigs Articulados).

Renderiza um clipe de 6 segundos (1920x1080, 30fps) em `forest_night`:
- Câmera `over_shoulder` atrás do ombro direito do `protagonist` (com mochila e lanterna na mão).
- Lanterna real (`SpotLight`) presa ao antebraço direito, balançando junto com o ciclo `walk`.
- Criatura `skinwalker_creature` com galhadas em `lurk_peek` atrás de um pinheiro à frente,
  inclinando o corpo e girando a cabeça + olhos brilhantes conforme o feixe da lanterna passa.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from src.lowpoly3d_animator import LowPoly3DRenderer, _open_ffmpeg_raw_pipe

OUTPUT_W, OUTPUT_H = 1920, 1080
FPS = 30
DURATION_SEC = 6.0
TOTAL_FRAMES = int(round(DURATION_SEC * FPS))


def _find_ffmpeg() -> str:
    try:
        from src.video_composer import find_ffmpeg_binaries

        ffmpeg_bin, _ = find_ffmpeg_binaries()
        return ffmpeg_bin
    except Exception:
        found = shutil.which("ffmpeg")
        if found:
            return found
        raise FileNotFoundError("FFmpeg não encontrado no PATH.")


def render_test_clip(out_path: Path) -> Path:
    ffmpeg_bin = _find_ffmpeg()
    characters = [
        {"type": "protagonist", "anim": "walk"},
        {
            "type": "skinwalker_creature",
            "anim": "lurk_peek",
            "has_antlers": True,
            "pos": [1.85, 0.0, -13.2],
        },
    ]

    proc = _open_ffmpeg_raw_pipe(ffmpeg_bin, OUTPUT_W, OUTPUT_H, FPS, out_path)
    assert proc.stdin is not None

    try:
        with LowPoly3DRenderer(width=OUTPUT_W, height=OUTPUT_H, fps=FPS) as renderer:
            renderer.stream_scene_frames(
                environment_type="forest_night",
                camera_action="walk_forward",
                lighting_mood="cold_moonlight",
                entity="none",
                duration_sec=DURATION_SEC,
                n_frames=TOTAL_FRAMES,
                stdin_pipe=proc.stdin,
                seed=1998,
                global_t_offset=0.0,
                camera_mode="over_shoulder",
                characters=characters,
            )
    finally:
        proc.stdin.close()
        stderr_data = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg falhou (code {ret}): {stderr_data}")

    return out_path


def main() -> None:
    out_file = Path("output/test_lowpoly3d_forest_night.mp4")
    print(
        f"Renderizando teste 3D PS1 Over-the-Shoulder: {OUTPUT_W}x{OUTPUT_H} @ {FPS}fps ({DURATION_SEC:.1f}s)..."
    )
    render_test_clip(out_file)
    print(f"Concluído: {out_file.resolve()}")


if __name__ == "__main__":
    main()
