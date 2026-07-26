"""
YouTube Video Dubber — pacote com o motor de dublagem.

Estrutura (responsabilidades separadas):
    config.py     -> constantes e leitura do token (.env)
    utils.py      -> utilidades (nomes de arquivo seguros)
    download.py   -> download do vídeo + extração do áudio (yt-dlp/ffmpeg)
    transcribe.py -> transcrição (Whisper) + correção de tempo (VAD)
    translate.py  -> tradução EN -> PT-BR (deep_translator)
    diarize.py    -> diarização "quem fala e quando" (pyannote)
    tts.py        -> geração da voz dublada (Edge-TTS)
    assemble.py   -> montagem da trilha + merge com o vídeo
    pipeline.py   -> orquestra tudo (dub_video)
"""
from .config import DEFAULT_VOICE, AJUSTE_SINCRONIA_MS, carregar_hf_token
from .pipeline import dub_video

__all__ = [
    "DEFAULT_VOICE", "AJUSTE_SINCRONIA_MS",
    "carregar_hf_token", "dub_video",
]
