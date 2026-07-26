#!/bin/bash
# Atalho para abrir a interface gráfica do YouTube Dubber no Linux/Mac.
# Torne executável uma vez:  chmod +x dublar.sh
# Depois é só rodar:         ./dublar.sh
cd "$(dirname "$0")"
python3 youtube_dubber_gui.py
