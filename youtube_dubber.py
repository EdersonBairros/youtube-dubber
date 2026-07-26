#!/usr/bin/env python3
"""
🎬 YouTube Video Dubber - Dublador Automático de Vídeos do YouTube (CLI)
=======================================================================
Pipeline: Download → Transcrição (Whisper) → VAD → Tradução → TTS → Merge.

O código do motor foi organizado no pacote 'dubber/' (uma responsabilidade
por arquivo). Este arquivo é apenas a interface de linha de comando.

Uso:
    python youtube_dubber.py <URL> [--voice VOZ] [--voice2 VOZ2] [--rate +0%]
                             [--keep-original] [--bg-volume 20] [--diarize]
                             [--speakers N] [--sync-offset MS] [--output DIR]
"""
import sys
import asyncio
import argparse
import subprocess

# Garante saída em UTF-8 (evita erro com emojis no console padrão do Windows)
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

from dubber.config import DEFAULT_VOICE
from dubber.pipeline import dub_video
from dubber.utils import eh_url_youtube, suprimir_janelas_console


def main():
    parser = argparse.ArgumentParser(
        description="Dublador automático de vídeos do YouTube",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos de uso:
  python youtube_dubber.py "https://www.youtube.com/watch?v=..."
  python youtube_dubber.py "URL" --voice pt-BR-FranciscaNeural
  python youtube_dubber.py "URL" --rate "+20%"
  python youtube_dubber.py "URL" --voice2 pt-BR-FranciscaNeural --diarize
  python youtube_dubber.py "URL" --keep-original --bg-volume 40
  python youtube_dubber.py "URL" --sync-offset -300   # adianta a voz 0,3s

Para listar TODAS as vozes disponíveis:
  edge-tts --list-voices
        """
    )
    parser.add_argument("url", help="URL do vídeo do YouTube")
    parser.add_argument("--voice", default=DEFAULT_VOICE, help="Voz do Edge-TTS (padrão: pt-BR-AntonioNeural)")
    parser.add_argument("--keep-original", action="store_true", help="Mantém áudio original ao fundo")
    parser.add_argument("--output", default="./dubbed_output", help="Diretório de saída")
    parser.add_argument("--rate", default="+0%", help="Velocidade da voz do Edge-TTS (ex.: +0%%, +20%%, -10%%)")
    parser.add_argument("--voice2", default=None, help="Segunda voz: ativa o modo múltiplas vozes (entrevista)")
    parser.add_argument("--bg-volume", type=int, default=20, help="Volume do áudio de fundo em %% (com --keep-original). Padrão: 20")
    parser.add_argument("--diarize", action="store_true", help="Detecção precisa de falantes (pyannote + token HuggingFace)")
    parser.add_argument("--speakers", type=int, default=None, help="Número de pessoas no vídeo (opcional, ajuda a diarização)")
    parser.add_argument("--sync-offset", type=int, default=None,
                        help="Ajuste de sincronia em ms (negativo adianta a voz, positivo atrasa)")

    args = parser.parse_args()

    # Evita janelas de console piscando (ffmpeg chamado pelo pydub, etc.)
    suprimir_janelas_console()

    # Valida a URL (segurança: só http(s) do YouTube)
    if not eh_url_youtube(args.url):
        print("❌ URL inválida.")
        print("   Informe um link http(s) de um vídeo do YouTube (youtube.com ou youtu.be).")
        sys.exit(1)

    # Verifica se ffmpeg está instalado
    try:
        subprocess.run(["ffmpeg", "-version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("❌ ERRO: ffmpeg não encontrado!")
        print("   Windows: winget install Gyan.FFmpeg  |  Linux: sudo apt install ffmpeg")
        sys.exit(1)

    # Monta a lista de vozes (2+ ativa o modo múltiplas vozes)
    voices = [args.voice] + ([args.voice2] if args.voice2 else [])

    asyncio.run(dub_video(
        args.url, args.voice, args.keep_original, args.output, args.rate,
        voices, args.bg_volume / 100.0, args.diarize, args.speakers, args.sync_offset,
    ))


if __name__ == "__main__":
    main()
