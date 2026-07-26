"""
Diarização — "quem fala e quando" (opcional, pyannote.audio).
"""
import os
import sys
import contextlib
import subprocess
from pathlib import Path
from typing import Optional, List, Dict

from .config import DEFAULT_VOICE
from .utils import run_quiet


@contextlib.contextmanager
def _silenciar_stderr():
    """
    Silencia temporariamente o stderr (Python e nível de sistema operacional).
    Usado para esconder o aviso inofensivo do 'torchcodec' — que nós nem
    utilizamos, pois entregamos o áudio já decodificado ao pyannote.
    Erros reais continuam sendo levantados como exceções (não são escondidos).
    """
    stderr_py = sys.stderr
    devnull = open(os.devnull, "w")
    fd_salvo = None
    try:
        try:
            fd_salvo = os.dup(2)
            os.dup2(devnull.fileno(), 2)
        except (OSError, ValueError, AttributeError):
            fd_salvo = None
        sys.stderr = devnull
        yield
    finally:
        sys.stderr = stderr_py
        if fd_salvo is not None:
            try:
                os.dup2(fd_salvo, 2)
                os.close(fd_salvo)
            except OSError:
                pass
        devnull.close()


def diarize_audio(audio_path: str, hf_token: str, num_speakers: Optional[int] = None) -> List[Dict]:
    """
    Identifica os trechos de fala de cada pessoa ("diarização") usando o
    pyannote.audio. Retorna uma lista de {start, end, speaker}.

    Roda na CPU (mais lento, mas funciona sem GPU NVIDIA).
    `num_speakers` é opcional: informe se você já sabe quantas pessoas falam.
    """
    print("🧑‍🤝‍🧑 Detectando os falantes (diarização)...")
    print("   (Na primeira vez, baixa o modelo; na CPU pode demorar alguns minutos)")

    # Garante que o token esteja disponível para TODOS os downloads internos
    # do HuggingFace (o pipeline baixa vários submodelos).
    os.environ["HF_TOKEN"] = hf_token
    os.environ["HUGGINGFACE_TOKEN"] = hf_token

    try:
        from pyannote.audio import Pipeline
        import torch
    except ImportError:
        print("❌ pyannote.audio não instalado. Instalando...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyannote.audio"], check=True)
        from pyannote.audio import Pipeline
        import torch

    import numpy as np
    import scipy.io.wavfile as wavfile

    # Converte para WAV mono 16kHz (PCM 16 bits)
    wav_path = Path(audio_path).with_suffix(".diar.wav")
    run_quiet(
        ["ffmpeg", "-y", "-i", audio_path, "-ar", "16000", "-ac", "1",
         "-c:a", "pcm_s16le", str(wav_path)],
        check=True,
    )

    try:
        # Carrega o áudio nós mesmos e entregamos a forma de onda pronta ao
        # pyannote. Assim evitamos o torchcodec, que no Windows depende das
        # DLLs compartilhadas do ffmpeg (a build do winget não as inclui).
        sr, data = wavfile.read(str(wav_path))
        if data.ndim > 1:
            data = data.mean(axis=1)
        data = data.astype(np.float32) / 32768.0
        waveform = torch.from_numpy(data).unsqueeze(0)  # (1, tempo)

        kwargs = {}
        if num_speakers and num_speakers > 0:
            kwargs["num_speakers"] = num_speakers

        # Silencia o ruído inofensivo do torchcodec durante o carregamento
        # e a execução do modelo (erros reais ainda viram exceções).
        with _silenciar_stderr():
            pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-3.1", token=hf_token
            )
            pipeline.to(torch.device("cpu"))
            diarizacao = pipeline({"waveform": waveform, "sample_rate": sr}, **kwargs)

        # pyannote 3.x devolve um Annotation (com .itertracks); a 4.x devolve
        # um DiarizeOutput, cujo Annotation fica em .speaker_diarization.
        anotacao = diarizacao
        if not hasattr(anotacao, "itertracks"):
            anotacao = (getattr(diarizacao, "speaker_diarization", None)
                        or getattr(diarizacao, "diarization", None))
        if anotacao is None or not hasattr(anotacao, "itertracks"):
            attrs = [a for a in dir(diarizacao) if not a.startswith("_")]
            raise RuntimeError(
                f"Formato de diarização inesperado: {type(diarizacao).__name__}; "
                f"atributos disponíveis: {attrs}"
            )

        turns = []
        for turn, _, speaker in anotacao.itertracks(yield_label=True):
            turns.append({"start": turn.start, "end": turn.end, "speaker": speaker})
    finally:
        try:
            wav_path.unlink()
        except OSError:
            pass

    n_falantes = len({t["speaker"] for t in turns})
    print(f"✅ Diarização concluída: {n_falantes} falante(s), {len(turns)} trechos.")
    return turns


def atribuir_falantes(segments: List[Dict], turns: List[Dict]) -> List[Dict]:
    """
    Para cada segmento de fala transcrito, descobre qual falante estava
    falando (o que tem maior sobreposição de tempo com o segmento).
    Adiciona a chave "speaker" em cada segmento.
    """
    for seg in segments:
        melhor_falante = None
        maior_overlap = 0.0
        for t in turns:
            overlap = min(seg["end"], t["end"]) - max(seg["start"], t["start"])
            if overlap > maior_overlap:
                maior_overlap = overlap
                melhor_falante = t["speaker"]
        seg["speaker"] = melhor_falante or "SPEAKER_00"
    return segments


def vozes_por_falante(segments: List[Dict], voices: List[str]) -> List[str]:
    """
    Mapeia cada falante detectado a uma voz (na ordem em que aparecem no
    vídeo) e retorna a voz de cada segmento. Se houver mais falantes que
    vozes, as vozes se repetem em ciclo.
    """
    if not voices:
        voices = [DEFAULT_VOICE]

    ordem_falantes = []
    for seg in segments:
        spk = seg.get("speaker")
        if spk and spk not in ordem_falantes:
            ordem_falantes.append(spk)

    mapa = {spk: voices[i % len(voices)] for i, spk in enumerate(ordem_falantes)}
    return [mapa.get(seg.get("speaker"), voices[0]) for seg in segments]
