#!/bin/bash
# install_deps.sh - Instalação das dependências do YouTube Dubber (Linux/Mac)
# Execute: bash install_deps.sh
set -e

cd "$(dirname "$0")"

echo "🚀 Instalando dependências do YouTube Video Dubber..."
echo ""

# --- 1. Verifica o Python ---
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 não encontrado. Instale o Python 3.8+ primeiro e rode de novo."
    exit 1
fi
echo "✅ Python encontrado: $(python3 --version)"
echo ""

# --- 2. Instala o ffmpeg conforme o gerenciador de pacotes ---
echo "📦 Instalando o ffmpeg..."
if command -v apt &> /dev/null; then
    sudo apt update && sudo apt install -y ffmpeg
elif command -v dnf &> /dev/null; then
    sudo dnf install -y ffmpeg
elif command -v pacman &> /dev/null; then
    sudo pacman -S ffmpeg --noconfirm
elif command -v brew &> /dev/null; then
    brew install ffmpeg
else
    echo "⚠️ Não foi possível detectar o gerenciador de pacotes."
    echo "   Instale o ffmpeg manualmente."
fi
echo ""

# --- 3. Instala as bibliotecas Python ---
echo "🐍 Instalando as bibliotecas Python..."
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt

echo ""
echo "✅ Instalação concluída!"
echo ""
echo "🎬 Para dublar (interface gráfica):"
echo "   python3 youtube_dubber_gui.py"
echo ""
echo "   Ou pela linha de comando:"
echo '   python3 youtube_dubber.py "https://www.youtube.com/watch?v=SEU_VIDEO"'
echo ""
echo "🎯 (Opcional) Modo diarização (múltiplas vozes preciso):"
echo "   python3 -m pip install -r requirements-diarizacao.txt"
echo "   e configure o token no arquivo .env (veja o .env.example)."
