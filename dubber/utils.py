"""
Utilidades genéricas do YouTube Video Dubber.
"""
import re
import sys
import subprocess
from urllib.parse import urlparse

# No Windows, impede que cada chamada de processo (ffmpeg) abra uma janela
# de console piscando na tela e roubando o foco. 0x08000000 = CREATE_NO_WINDOW.
_CREATE_NO_WINDOW = 0x08000000 if sys.platform.startswith("win") else 0


def run_quiet(cmd, **kwargs):
    """
    Executa um comando externo (ex.: ffmpeg) SEM abrir janela de console no
    Windows e capturando a saída por padrão. Use no lugar de subprocess.run
    para todas as chamadas de ffmpeg.
    """
    kwargs.setdefault("stdout", subprocess.PIPE)
    kwargs.setdefault("stderr", subprocess.PIPE)
    if _CREATE_NO_WINDOW:
        kwargs.setdefault("creationflags", _CREATE_NO_WINDOW)
    return subprocess.run(cmd, **kwargs)


def suprimir_janelas_console():
    """
    No Windows, impede que QUALQUER subprocesso do programa abra uma janela de
    console piscando na tela. Isso cobre também bibliotecas que chamam o ffmpeg
    internamente (como o pydub, que o invoca ao ler/exportar cada .mp3).

    Faz isso injetando CREATE_NO_WINDOW no subprocess.Popen do processo atual.
    Chame uma vez, no início do programa (interface gráfica).
    """
    if not _CREATE_NO_WINDOW:
        return
    if getattr(subprocess.Popen, "_no_window_aplicado", False):
        return

    _init_original = subprocess.Popen.__init__

    def _init(self, *args, **kwargs):
        flags = kwargs.get("creationflags", 0)
        kwargs["creationflags"] = flags | _CREATE_NO_WINDOW
        _init_original(self, *args, **kwargs)

    subprocess.Popen.__init__ = _init
    subprocess.Popen._no_window_aplicado = True

# Domínios aceitos (somente YouTube). Restringir os domínios e o esquema
# (http/https) evita que o programa seja apontado para 'file://', 'ftp://'
# ou sites arbitrários — protegendo o sistema do usuário.
DOMINIOS_YOUTUBE = {
    "youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "youtube-nocookie.com",
}


def eh_url_youtube(url: str) -> bool:
    """
    Valida se a URL é um link http(s) de um domínio do YouTube.
    Retorna False para qualquer outra coisa (esquemas perigosos como
    file://, links de outros sites, texto solto, etc.).
    """
    url = (url or "").strip()
    if not url or len(url) > 2000:  # limite de sanidade
        return False
    try:
        p = urlparse(url)
    except ValueError:
        return False
    if p.scheme not in ("http", "https"):
        return False
    host = (p.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    # Precisa ter algo além do domínio (id do vídeo, caminho, etc.)
    if host in ("youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com"):
        return bool(p.query) or len(p.path.strip("/")) > 0
    if host == "youtu.be":
        return len(p.path.strip("/")) > 0
    return False


def sanitize_name(name: str) -> str:
    """
    Transforma um texto em um nome de pasta/arquivo seguro para
    Windows e Linux (remove caracteres inválidos e limita o tamanho).
    """
    # Remove caracteres proibidos em nomes de arquivo/pasta no Windows
    name = re.sub(r'[<>:"/\\|?*]', '', name)
    # Colapsa espaços em branco em underscores
    name = re.sub(r'\s+', '_', name.strip())
    # Evita nome vazio e limita o tamanho
    return name[:80] or "video"
