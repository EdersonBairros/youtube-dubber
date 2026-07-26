"""
Montagem da trilha de áudio dublada e merge final com o vídeo (pydub + ffmpeg).
"""
import sys
import subprocess
from pathlib import Path
from typing import Optional, List, Dict

from .config import AJUSTE_SINCRONIA_MS
from .utils import run_quiet


def adjust_and_concatenate_audio(
    segments: List[Dict],
    tts_files: List[Optional[str]],
    output_path: str,
    target_duration: float = None,
    sync_offset_ms: Optional[int] = None,
) -> str:
    """
    Monta a trilha de áudio dublada ANCORANDO cada fala no seu tempo original.

    Em vez de emendar os áudios em sequência (o que acumula atraso ao longo do
    vídeo e destrói o sincronismo), criamos uma trilha de silêncio do tamanho
    total do vídeo e sobrepomos ("overlay") cada fala exatamente na posição
    original (seg["start"]). Assim:
      • introduções/trechos sem fala ficam em silêncio no lugar certo;
      • cada fala começa sincronizada com o vídeo, sem acúmulo de desvio.

    `sync_offset_ms` desloca TODAS as falas (negativo adianta, positivo atrasa).
    Se None, usa o padrão de config.AJUSTE_SINCRONIA_MS.
    """
    if sync_offset_ms is None:
        sync_offset_ms = AJUSTE_SINCRONIA_MS

    print("⏱️ Ajustando timing e montando a trilha de áudio (ancorada ao vídeo)...")
    if sync_offset_ms:
        print(f"   (ajuste de sincronia: {sync_offset_ms:+d} ms)")

    try:
        from pydub import AudioSegment
    except ImportError:
        print("❌ pydub não instalado. Instalando...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pydub"], check=True)
        from pydub import AudioSegment

    # Duração total da trilha: usa a duração do vídeo (se fornecida) ou o fim
    # do último segmento, o que for maior. Margem de 0,5s no fim.
    fim_ultimo = max((seg["end"] for seg in segments), default=0.0)
    total_seg = max(target_duration or 0.0, fim_ultimo)
    total_ms = int(total_seg * 1000) + 500

    base = AudioSegment.silent(duration=total_ms)

    for i, (seg, tts_file) in enumerate(zip(segments, tts_files)):
        # Segmentos sem áudio (vazios ou que falharam no TTS) são ignorados
        if not tts_file or not Path(tts_file).exists():
            continue

        tts_audio = AudioSegment.from_mp3(tts_file)
        # Posição da fala + ajuste fino global de sincronia (nunca antes de 0)
        start_ms = max(int(seg["start"] * 1000) + sync_offset_ms, 0)

        # Janela disponível até o início do próximo segmento (evita invadir
        # a próxima fala). Se for o último, usa a duração do próprio segmento.
        if i + 1 < len(segments):
            next_start_ms = int(segments[i + 1]["start"] * 1000)
        else:
            next_start_ms = int(seg["end"] * 1000)
        janela_ms = max(next_start_ms - start_ms, 0)

        # Se a fala dublada é mais longa que a janela, acelera para caber (até 2x).
        if janela_ms > 0 and len(tts_audio) > janela_ms:
            speed_factor = min(len(tts_audio) / janela_ms, 2.0)
            temp_fast = Path(tts_file).parent / f"fast_{i:04d}.mp3"
            cmd = [
                "ffmpeg", "-y", "-i", tts_file,
                "-filter:a", f"atempo={speed_factor:.3f}",
                "-vn", str(temp_fast)
            ]
            run_quiet(cmd, check=True)
            tts_audio = AudioSegment.from_mp3(str(temp_fast))

        base = base.overlay(tts_audio, position=start_ms)

    base.export(output_path, format="mp3", bitrate="192k")
    print(f"✅ Trilha de áudio final montada: {output_path}")
    print(f"   Duração total: {len(base)/1000:.1f}s")

    return output_path


def merge_video_audio(video_path: str, audio_path: str, output_path: str, keep_original: bool = False, bg_volume: float = 0.2):
    """
    Mescla o vídeo original com o novo áudio dublado.
    Se keep_original=True, mantém o áudio original ao fundo no volume `bg_volume`
    (0.0 a 1.0).
    """
    print("🎬 Mesclando vídeo com áudio dublado...")

    if keep_original:
        bg = max(0.0, min(bg_volume, 1.0))  # garante faixa 0.0–1.0
        print(f"   (áudio original de fundo em {int(bg * 100)}%)")
        cmd = [
            "ffmpeg", "-y",
            "-i", video_path,
            "-i", audio_path,
            "-filter_complex",
            f"[0:a]volume={bg:.3f}[original];[1:a]volume=1.0[dub];[original][dub]amix=inputs=2:duration=first[aout]",
            "-map", "0:v",
            "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            output_path
        ]
    else:
        cmd = [
            "ffmpeg", "-y",
            "-i", video_path,
            "-i", audio_path,
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            output_path
        ]

    run_quiet(cmd, check=True)

    print(f"✅ Vídeo dublado finalizado!")
    print(f"   📁 Salvo em: {output_path}")

    return output_path
