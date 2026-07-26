"""
Tradução dos segmentos (EN -> PT-BR) via deep_translator (Google, gratuito).
"""
import sys
import json
import time
import subprocess
from pathlib import Path
from typing import List, Dict


def translate_segments(segments: List[Dict], output_dir: str = ".") -> List[Dict]:
    """
    Traduz os segmentos do inglês para o português brasileiro.
    Usa deep_translator (gratuito, sem API key), com novas tentativas
    automáticas para contornar falhas intermitentes da API gratuita.
    """
    print("🌐 Traduzindo para português...")

    try:
        from deep_translator import GoogleTranslator
    except ImportError:
        print("❌ deep_translator não instalado. Instalando...")
        subprocess.run([sys.executable, "-m", "pip", "install", "deep-translator"], check=True)
        from deep_translator import GoogleTranslator

    translator = GoogleTranslator(source='en', target='pt')

    translated = []
    total = len(segments)
    falhas = 0

    for i, seg in enumerate(segments):
        if i % 10 == 0:
            print(f"   Progresso: {i}/{total} segmentos...")

        texto = seg["text"].strip()

        # Segmento sem texto: nada a traduzir
        if not texto:
            translated.append({
                "start": seg["start"],
                "end": seg["end"],
                "text_original": seg["text"],
                "text": "",
            })
            continue

        # Traduz com até 3 tentativas e espera progressiva (backoff).
        translated_text = None
        for tentativa in range(3):
            try:
                translated_text = translator.translate(texto)
                if translated_text:
                    break
            except Exception as e:
                if tentativa < 2:
                    time.sleep(1.5 * (tentativa + 1))  # 1.5s, depois 3s
                else:
                    print(f"   ⚠️ Segmento {i} falhou após 3 tentativas ({e}); mantendo original.")

        if not translated_text:
            translated_text = texto  # Fallback: mantém o texto original
            falhas += 1

        translated.append({
            "start": seg["start"],
            "end": seg["end"],
            "text_original": seg["text"],
            "text": translated_text,
        })

    if falhas:
        print(f"   ⚠️ {falhas} de {total} segmento(s) mantiveram o texto em inglês (tradução falhou).")

    translation_file = Path(output_dir) / "translation.json"
    with open(translation_file, "w", encoding="utf-8") as f:
        json.dump(translated, f, ensure_ascii=False, indent=2)

    print(f"✅ Tradução completa!")
    print(f"   Salvo em: {translation_file}")

    return translated
