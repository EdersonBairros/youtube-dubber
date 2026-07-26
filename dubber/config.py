"""
Configurações e leitura de credenciais do YouTube Video Dubber.
"""
import os
from pathlib import Path
from typing import Optional, Dict

# Raiz do projeto (pasta que contém o pacote 'dubber', o .env, etc.)
RAIZ_PROJETO = Path(__file__).resolve().parent.parent

# Voz padrão (Edge-TTS, português do Brasil)
DEFAULT_VOICE = "pt-BR-AntonioNeural"

# ------------------------------------------------------------
# 🎚️ AJUSTE FINO DE SINCRONIA (padrão global)
# ------------------------------------------------------------
# Deslocamento (em milissegundos) aplicado a TODAS as falas dubladas.
#   • Valor NEGATIVO  -> ADIANTA a voz  (use se a dublagem estiver ATRASADA)
#   • Valor POSITIVO  -> ATRASA a voz   (use se a dublagem estiver ADIANTADA)
# Na interface gráfica há um campo que sobrepõe este valor por execução.
AJUSTE_SINCRONIA_MS = 0


def _ler_arquivo_env(path: Path) -> Dict[str, str]:
    """Lê um arquivo .env simples (linhas no formato CHAVE=valor)."""
    valores = {}
    try:
        for linha in path.read_text(encoding="utf-8").splitlines():
            linha = linha.strip()
            if not linha or linha.startswith("#") or "=" not in linha:
                continue
            chave, _, valor = linha.partition("=")
            valores[chave.strip()] = valor.strip().strip('"').strip("'")
    except OSError:
        pass
    return valores


def carregar_hf_token() -> Optional[str]:
    """
    Obtém o token do HuggingFace, necessário para a diarização.
    Procura, nesta ordem:
      1. variável de ambiente HF_TOKEN / HUGGINGFACE_TOKEN
      2. arquivo .env (HF_TOKEN=...)          <- forma recomendada
      3. arquivo hf_token.txt (compatibilidade)
    Nunca deixe o token escrito dentro do código.
    """
    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_TOKEN")
    if token:
        return token.strip()

    env_file = RAIZ_PROJETO / ".env"
    if env_file.exists():
        valores = _ler_arquivo_env(env_file)
        token = valores.get("HF_TOKEN") or valores.get("HUGGINGFACE_TOKEN")
        if token:
            return token.strip()

    token_file = RAIZ_PROJETO / "hf_token.txt"
    if token_file.exists():
        conteudo = token_file.read_text(encoding="utf-8").strip()
        if conteudo:
            return conteudo

    return None
