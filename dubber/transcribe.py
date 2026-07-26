"""
Transcrição (Whisper) e correção de timestamps com VAD (silero-vad).
"""
import sys
import json
import subprocess
from pathlib import Path
from typing import Optional, List, Dict

from .utils import run_quiet


def transcribe_audio(audio_path: str, output_dir: str = ".") -> List[Dict]:
    """
    Transcreve o áudio usando Whisper local (openai-whisper).
    Retorna lista de segmentos com texto e timestamps.
    """
    print("🎙️ Transcrevendo áudio com Whisper...")
    print("   (Isso pode demorar alguns minutos dependendo do hardware)")

    try:
        import whisper
    except ImportError:
        print("❌ openai-whisper não instalado. Instalando...")
        subprocess.run([sys.executable, "-m", "pip", "install", "-U", "openai-whisper"], check=True)
        import whisper

    # Carrega o modelo (base é um bom equilíbrio entre velocidade e qualidade)
    # Opções: tiny, base, small, medium, large
    print("   Carregando modelo Whisper 'base'...")
    model = whisper.load_model("base")

    result = model.transcribe(audio_path, language="en", verbose=False)

    segments = []
    for seg in result["segments"]:
        segments.append({
            "start": seg["start"],
            "end": seg["end"],
            "text": seg["text"].strip(),
        })

    transcript_file = Path(output_dir) / "transcription.json"
    with open(transcript_file, "w", encoding="utf-8") as f:
        json.dump(segments, f, ensure_ascii=False, indent=2)

    print(f"✅ Transcrição completa! {len(segments)} segmentos encontrados.")
    print(f"   Salvo em: {transcript_file}")

    return segments


def refinar_timestamps_com_vad(audio_path: str, segments: List[Dict]) -> List[Dict]:
    """
    Corrige os inícios de segmento que o Whisper ancorou em trechos SEM fala
    (introduções com música, silêncios longos), movendo-os para o início real
    da fala, detectado por um VAD (silero-vad).

    Resolve a dessincronia típica de vídeos com introdução: o Whisper costuma
    "esticar" o primeiro segmento até 0.00s, ignorando a música inicial.

    Se o silero-vad não estiver instalado ou falhar, os timestamps são
    mantidos como vieram do Whisper (o pipeline continua normalmente).
    """
    try:
        import numpy as np
        import torch
        import scipy.io.wavfile as wavfile
        from silero_vad import load_silero_vad, get_speech_timestamps
    except ImportError:
        print("   (silero-vad indisponível — timestamps mantidos como vieram do Whisper)")
        return segments

    print("🎯 Ajustando o início das falas com detecção de voz (VAD)...")

    wav_path = Path(audio_path).with_suffix(".vad.wav")
    try:
        run_quiet(
            ["ffmpeg", "-y", "-i", audio_path, "-ar", "16000", "-ac", "1",
             "-c:a", "pcm_s16le", str(wav_path)],
            check=True,
        )
        sr, data = wavfile.read(str(wav_path))
        if data.ndim > 1:
            data = data.mean(axis=1)
        data = data.astype(np.float32) / 32768.0
        tensor = torch.from_numpy(data)

        model = load_silero_vad()
        fala = get_speech_timestamps(tensor, model, sampling_rate=16000, return_seconds=True)
    except Exception as e:
        print(f"   ⚠️ VAD falhou ({e}); mantendo os timestamps originais.")
        return segments
    finally:
        try:
            wav_path.unlink()
        except OSError:
            pass

    if not fala:
        print("   (VAD não encontrou fala; timestamps mantidos)")
        return segments

    def dentro_de_fala(t: float) -> bool:
        return any(r["start"] - 0.2 <= t <= r["end"] for r in fala)

    def proximo_onset(t: float) -> Optional[float]:
        for r in fala:
            if r["start"] >= t - 0.2:
                return r["start"]
        return None

    corrigidos = 0
    for i, seg in enumerate(segments):
        # Só corrige quando o início cai FORA de qualquer fala (música/silêncio)
        if dentro_de_fala(seg["start"]):
            continue
        onset = proximo_onset(seg["start"])
        if onset is None:
            continue
        # Não deixa invadir o fim do próprio segmento nem o próximo
        limite = seg["end"] - 0.1
        if i + 1 < len(segments):
            limite = min(limite, segments[i + 1]["start"] - 0.05)
        novo = onset if limite <= seg["start"] else min(onset, limite)
        # Só adianta para frente (nunca recua) e ignora ajustes minúsculos
        if novo > seg["start"] + 0.3:
            seg["start"] = round(novo, 3)
            corrigidos += 1

    print(f"✅ VAD: {corrigidos} início(s) de fala corrigido(s) (ex.: introdução).")
    return segments
