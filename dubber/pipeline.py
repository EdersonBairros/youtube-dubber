"""
Pipeline principal de dublagem — orquestra todas as etapas.
"""
import json
from pathlib import Path
from typing import Optional, List

from .config import DEFAULT_VOICE, carregar_hf_token
from .utils import sanitize_name, eh_url_youtube
from .download import get_video_metadata, download_video
from .transcribe import transcribe_audio, refinar_timestamps_com_vad
from .translate import translate_segments
from .diarize import diarize_audio, atribuir_falantes, vozes_por_falante
from .tts import montar_vozes_por_segmento, generate_tts_for_segments
from .assemble import adjust_and_concatenate_audio, merge_video_audio


async def dub_video(youtube_url: str, voice: str = DEFAULT_VOICE, keep_original: bool = False,
                    output_dir: str = "./dubbed_output", rate: str = "+0%",
                    voices: Optional[List[str]] = None, bg_volume: float = 0.2,
                    diarize: bool = False, num_speakers: Optional[int] = None,
                    sync_offset_ms: Optional[int] = None):
    """
    Pipeline completo de dublagem.
    `rate`          controla a velocidade da voz (ex.: "+0%", "+20%", "-10%").
    `voices`        lista de vozes; com 2+ ativa o modo múltiplas vozes (entrevista).
    `bg_volume`     volume do áudio original de fundo (0.0–1.0), se keep_original.
    `diarize`       se True, usa diarização real (pyannote) p/ separar os falantes.
    `num_speakers`  (opcional) número de pessoas no vídeo, se você já souber.
    `sync_offset_ms` deslocamento global das falas em ms (negativo adianta).
    """
    # Validação de segurança: só aceita links http(s) do YouTube.
    youtube_url = (youtube_url or "").strip()
    if not eh_url_youtube(youtube_url):
        raise ValueError(
            "URL inválida: informe um link http(s) de um vídeo do YouTube "
            "(youtube.com ou youtu.be)."
        )

    # Se não vier uma lista de vozes, usa a voz única informada
    if not voices:
        voices = [voice]

    print("=" * 60)
    print("🎬 YOUTUBE VIDEO DUBBER - Pipeline de Dublagem Automática")
    print("=" * 60)

    # Descobre a identidade do vídeo para criar uma pasta dedicada a ele.
    # Cada vídeo fica isolado em sua própria subpasta (áudios e textos juntos),
    # facilitando encontrar os arquivos depois.
    print("🔎 Obtendo informações do vídeo...")
    meta = get_video_metadata(youtube_url)
    folder_name = sanitize_name(f"{meta['title']}_{meta['id']}")
    output_path = Path(output_dir) / folder_name
    output_path.mkdir(parents=True, exist_ok=True)
    print(f"📂 Pasta deste vídeo: {output_path}")

    # Etapa 1: Download
    downloaded = download_video(youtube_url, str(output_path))

    # Etapa 2: Transcrição
    segments = transcribe_audio(downloaded["audio"], str(output_path))

    # Etapa 2.5: Corrige os inícios de fala usando VAD (resolve introduções
    # com música, em que o Whisper ancora o 1º segmento em 0.00s).
    segments = refinar_timestamps_com_vad(downloaded["audio"], segments)
    with open(output_path / "transcription.json", "w", encoding="utf-8") as f:
        json.dump(segments, f, ensure_ascii=False, indent=2)

    # Etapa 3: Tradução
    translated = translate_segments(segments, str(output_path))

    # Etapa 4: Define a voz de cada segmento
    if diarize and len(voices) > 1:
        # Modo preciso: detecta quem fala (pyannote) e dá uma voz por pessoa
        hf_token = carregar_hf_token()
        if not hf_token:
            print("⚠️ Token do HuggingFace não encontrado (.env ou HF_TOKEN).")
            print("   Voltando para o modo aproximado (alternância por pausas).")
            seg_voices = montar_vozes_por_segmento(translated, voices)
        else:
            turns = diarize_audio(downloaded["audio"], hf_token, num_speakers)
            atribuir_falantes(translated, turns)
            seg_voices = vozes_por_falante(translated, voices)
    else:
        # Uma voz fixa, ou alternância aproximada por pausas
        seg_voices = montar_vozes_por_segmento(translated, voices)

    # Geração de TTS
    tts_files = await generate_tts_for_segments(translated, seg_voices, str(output_path), rate)

    # Etapa 5: Montagem da trilha (com ajuste fino de sincronia)
    final_audio = str(output_path / "final_dubbed_audio.mp3")
    adjust_and_concatenate_audio(
        translated, tts_files, final_audio, downloaded["duration"], sync_offset_ms
    )

    # Etapa 6: Merge final
    final_video = str(output_path / f"{sanitize_name(downloaded['title'][:50])}_DUBLADO.mp4")
    merge_video_audio(downloaded["video"], final_audio, final_video, keep_original, bg_volume)

    # Limpa arquivos temporários de TTS
    print("\n🧹 Limpando arquivos temporários...")
    for f in tts_files:
        if not f:
            continue
        try:
            Path(f).unlink()
            fast_file = Path(f).parent / f"fast_{Path(f).stem.split('_')[-1]}.mp3"
            if fast_file.exists():
                fast_file.unlink()
        except OSError:
            pass

    print("\n" + "=" * 60)
    print("🎉 DUBLAGEM CONCLUÍDA!")
    print(f"   📁 Arquivo final: {final_video}")
    print("=" * 60)

    return final_video
