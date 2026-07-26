"""
Geração da voz dublada (Edge-TTS) e escolha de voz por segmento.
"""
import sys
import subprocess
from pathlib import Path
from typing import Optional, List, Dict

from .config import DEFAULT_VOICE


def montar_vozes_por_segmento(segments: List[Dict], voices: List[str], gap_threshold: float = 0.8) -> List[str]:
    """
    Decide qual voz usar em cada segmento.

    • Com UMA voz: usa sempre a mesma.
    • Com MÚLTIPLAS vozes (modo entrevista): alterna de voz quando há uma
      pausa relevante (silêncio > gap_threshold segundos) entre uma fala e a
      próxima — um indício comum de troca de interlocutor.

    ATENÇÃO: é uma heurística baseada em pausas, NÃO detecção real de quem
    está falando. Funciona razoavelmente em entrevistas com turnos claros
    (pergunta/resposta), mas pode errar quando as pessoas se sobrepõem.
    """
    if not voices:
        voices = [DEFAULT_VOICE]
    if len(voices) == 1:
        return [voices[0]] * len(segments)

    seg_voices = []
    falante = 0
    fim_anterior = None
    for seg in segments:
        if fim_anterior is not None and (seg["start"] - fim_anterior) > gap_threshold:
            falante = (falante + 1) % len(voices)
        seg_voices.append(voices[falante])
        fim_anterior = seg["end"]
    return seg_voices


async def generate_tts_for_segments(segments: List[Dict], seg_voices: List[str], output_dir: str = ".", rate: str = "+0%") -> List[Optional[str]]:
    """
    Gera arquivos de áudio TTS para cada segmento usando Edge-TTS.
    `seg_voices` é a voz a usar em cada segmento (mesmo tamanho de `segments`).
    `rate` controla a velocidade da voz (ex.: "+0%", "+20%", "-10%").
    Retorna lista de caminhos dos áudios (ou None para segmentos vazios/falhos).
    """
    vozes_usadas = ", ".join(sorted(set(seg_voices))) if seg_voices else "-"
    print(f"🔊 Gerando áudio dublado (voz(es): {vozes_usadas} | velocidade: {rate})...")

    try:
        import edge_tts
    except ImportError:
        print("❌ edge-tts não instalado. Instalando...")
        subprocess.run([sys.executable, "-m", "pip", "install", "edge-tts"], check=True)
        import edge_tts

    output_path = Path(output_dir)
    audio_files: List[Optional[str]] = []
    total = len(segments)

    for i, seg in enumerate(segments):
        if i % 10 == 0:
            print(f"   Progresso: {i}/{total} segmentos...")

        texto = seg["text"].strip()

        # Pula segmentos sem texto (edge-tts falha com string vazia)
        if not texto:
            audio_files.append(None)
            continue

        audio_file = output_path / f"tts_segment_{i:04d}.mp3"

        # Voz deste segmento (permite alternar entre falantes)
        voz = seg_voices[i] if i < len(seg_voices) else seg_voices[-1]

        try:
            communicate = edge_tts.Communicate(texto, voz, rate=rate)
            await communicate.save(str(audio_file))
            audio_files.append(str(audio_file))
        except Exception as e:
            print(f"   ⚠️ Falha no TTS do segmento {i}: {e}")
            audio_files.append(None)

    gerados = sum(1 for f in audio_files if f)
    print(f"✅ Áudio gerado! {gerados} arquivos criados.")
    return audio_files
