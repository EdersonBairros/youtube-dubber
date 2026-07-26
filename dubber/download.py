"""
Download do vídeo do YouTube e extração do áudio (yt-dlp + ffmpeg).
"""
import sys
import subprocess
from pathlib import Path
from typing import Dict

from .utils import run_quiet


def get_video_metadata(youtube_url: str) -> Dict[str, str]:
    """
    Obtém id e título do vídeo SEM baixá-lo, para nomear a pasta de saída.
    """
    try:
        import yt_dlp
    except ImportError:
        print("❌ yt-dlp não instalado. Instalando...")
        subprocess.run([sys.executable, "-m", "pip", "install", "yt-dlp"], check=True)
        import yt_dlp

    ydl_opts = {'quiet': True, 'no_warnings': True, 'skip_download': True}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(youtube_url, download=False)

    return {
        "id": info.get("id", "video"),
        "title": info.get("title", "unknown"),
    }


def download_video(youtube_url: str, output_dir: str = ".") -> Dict[str, str]:
    """
    Baixa o vídeo do YouTube usando yt-dlp.
    Retorna dict com caminhos do vídeo e do áudio original.
    """
    print("📥 Baixando vídeo do YouTube...")

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    base_name = "video_dubbing"
    audio_file = output_path / f"{base_name}_original_audio.mp3"

    try:
        import yt_dlp
    except ImportError:
        print("❌ yt-dlp não instalado. Instalando...")
        subprocess.run([sys.executable, "-m", "pip", "install", "yt-dlp"], check=True)
        import yt_dlp

    ydl_opts = {
        'format': 'bestvideo[height<=1080]+bestaudio/best',
        'outtmpl': str(output_path / f'{base_name}.%(ext)s'),
        'merge_output_format': 'mp4',
        'quiet': False,
        'no_warnings': False,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(youtube_url, download=True)
        downloaded_file = output_path / f"{base_name}.mp4"

    print("🔊 Extraindo áudio original...")
    extract_audio(str(downloaded_file), str(audio_file))

    print(f"✅ Vídeo baixado: {downloaded_file}")
    print(f"✅ Áudio extraído: {audio_file}")

    return {
        "video": str(downloaded_file),
        "audio": str(audio_file),
        "title": info.get('title', 'unknown'),
        "duration": info.get('duration', 0),
    }


def extract_audio(video_path: str, audio_output: str):
    """Extrai áudio de um vídeo usando ffmpeg."""
    cmd = [
        "ffmpeg", "-y", "-i", video_path,
        "-vn", "-acodec", "libmp3lame", "-q:a", "2",
        audio_output
    ]
    run_quiet(cmd, check=True)
