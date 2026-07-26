#!/usr/bin/env python3
"""
🎬 YouTube Video Dubber - Interface Gráfica
============================================
Uma telinha simples (tkinter) para dublar vídeos do YouTube sem precisar
usar o terminal. Basta colar a URL, escolher as opções e clicar em "Dublar".

Execute com:
    python youtube_dubber_gui.py
"""

import os
import sys
import queue
import shutil
import asyncio
import threading
import subprocess
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# Importa o pipeline de dublagem do pacote 'dubber'
from dubber.pipeline import dub_video
from dubber.config import DEFAULT_VOICE, AJUSTE_SINCRONIA_MS, carregar_hf_token
from dubber.utils import eh_url_youtube, suprimir_janelas_console


# ============================================================
# Garante que o ffmpeg esteja acessível (resolve o problema do PATH)
# ============================================================

def garantir_ffmpeg() -> bool:
    """
    Verifica se o ffmpeg está no PATH. Se não estiver, procura na pasta
    padrão de instalação do winget e adiciona ao PATH desta execução.
    Retorna True se o ffmpeg ficou disponível.
    """
    if shutil.which("ffmpeg"):
        return True

    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if base.exists():
        for exe in base.rglob("ffmpeg.exe"):
            os.environ["PATH"] = str(exe.parent) + os.pathsep + os.environ.get("PATH", "")
            if shutil.which("ffmpeg"):
                return True

    return shutil.which("ffmpeg") is not None


# ============================================================
# Lista de vozes do Edge-TTS (todas gratuitas)
# ============================================================

GENERO_PT = {"Male": "Masculino", "Female": "Feminino"}

# Idioma das vozes exibidas na lista (somente vozes brasileiras)
LOCALE_VOZES = "pt-BR"

# Vozes de reserva, usadas caso não haja internet para buscar a lista
VOZES_FALLBACK = {
    "Antonio (Masculino)": "pt-BR-AntonioNeural",
    "Francisca (Feminino)": "pt-BR-FranciscaNeural",
    "Thalita (Feminino)": "pt-BR-ThalitaMultilingualNeural",
}


def _nome_curto(short_name: str) -> str:
    """Extrai um nome legível a partir do ShortName (ex.: pt-BR-AntonioNeural -> Antonio)."""
    nome = short_name.split("-")[-1]
    return nome.replace("Multilingual", "").replace("Neural", "")


def listar_vozes_brasileiras() -> dict:
    """
    Retorna {rótulo amigável -> id da voz} apenas com as vozes brasileiras
    (pt-BR) do Edge-TTS, buscadas dinamicamente (todas gratuitas).
    Se não conseguir buscar online, usa a lista de reserva.
    """
    try:
        import edge_tts
        vozes = asyncio.run(edge_tts.list_voices())
    except Exception:
        return dict(VOZES_FALLBACK)

    # Mantém só as vozes brasileiras
    vozes = [v for v in vozes if v.get("Locale") == LOCALE_VOZES]
    if not vozes:
        return dict(VOZES_FALLBACK)

    vozes.sort(key=lambda v: v["ShortName"])
    mapa = {}
    for v in vozes:
        genero = GENERO_PT.get(v.get("Gender", ""), v.get("Gender", ""))
        rotulo = f"{_nome_curto(v['ShortName'])} ({genero})"
        if rotulo in mapa:
            rotulo = f"{rotulo} [{v['ShortName']}]"
        mapa[rotulo] = v["ShortName"]
    return mapa


# Velocidade da voz (rótulo amigável -> valor do parâmetro rate do Edge-TTS)
VELOCIDADES = {
    "Bem mais lenta (-25%)": "-25%",
    "Um pouco mais lenta (-10%)": "-10%",
    "Normal (padrão)": "+0%",
    "Um pouco mais rápida (+10%)": "+10%",
    "Mais rápida (+25%)": "+25%",
    "Bem mais rápida (+50%)": "+50%",
}


# ============================================================
# Redireciona os prints do pipeline para a caixa de log da tela
# ============================================================

class RedirecionadorTexto:
    """Captura tudo que for escrito em stdout/stderr e joga numa fila."""

    def __init__(self, fila: queue.Queue):
        self.fila = fila

    def write(self, texto):
        if texto:
            self.fila.put(texto)

    def flush(self):
        pass


# ============================================================
# Janela principal
# ============================================================

class DubberGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.fila_log = queue.Queue()
        self.rodando = False
        self.pasta_saida_final = None

        # Busca a lista de vozes brasileiras (pode levar ~1s por causa da internet)
        self.mapa_vozes = listar_vozes_brasileiras()
        self.rotulos_vozes = list(self.mapa_vozes.keys())

        root.title("YouTube Video Dubber")
        root.geometry("760x760")
        root.minsize(680, 680)
        self._definir_icone(root)

        self._montar_widgets()

        # Verifica ffmpeg logo ao abrir
        if garantir_ffmpeg():
            self._log(f"✅ ffmpeg encontrado. {len(self.mapa_vozes)} vozes disponíveis. Tudo pronto!\n")
        else:
            self._log("⚠️ ffmpeg NÃO encontrado! Instale com: winget install Gyan.FFmpeg\n")

        self.root.after(100, self._processar_fila)

    # --------------------------------------------------------
    def _definir_icone(self, root):
        """Define o ícone da janela (barra de tarefas e título)."""
        pasta = Path(__file__).parent / "assets"
        ico = pasta / "icone.ico"
        png = pasta / "icone.png"
        try:
            if sys.platform.startswith("win") and ico.exists():
                root.iconbitmap(default=str(ico))
            elif png.exists():
                self._icone_png = tk.PhotoImage(file=str(png))  # mantém referência
                root.iconphoto(True, self._icone_png)
        except Exception:
            pass  # se falhar, apenas segue com o ícone padrão

        # No Windows, define os ícones NATIVOS da barra de tarefas via Win32.
        # O tkinter costuma usar só o ícone de 16px e a barra o estica (borrado);
        # aqui carregamos 16px e 32px nativos direto do .ico, sem redimensionar.
        if sys.platform.startswith("win") and ico.exists():
            root.after(200, lambda: self._icone_win32_taskbar(str(ico)))

    def _icone_win32_taskbar(self, ico_path):
        try:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            user32.LoadImageW.restype = wintypes.HANDLE
            user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR,
                                          wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
            IMAGE_ICON, LR_LOADFROMFILE = 1, 0x0010
            WM_SETICON, ICON_SMALL, ICON_BIG = 0x0080, 0, 1

            self.root.update_idletasks()
            # wm_frame() devolve a janela externa (a dona do botão na barra de
            # tarefas) — mais correta que GetParent para o WM_SETICON.
            try:
                hwnd = int(self.root.wm_frame(), 16)
            except Exception:
                hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()

            # Mantém referências aos HICON para não serem liberados
            self._hicon_small = user32.LoadImageW(0, ico_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
            self._hicon_big = user32.LoadImageW(0, ico_path, IMAGE_ICON, 32, 32, LR_LOADFROMFILE)
            if self._hicon_small:
                user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, self._hicon_small)
            if self._hicon_big:
                user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, self._hicon_big)
        except Exception:
            pass

    # --------------------------------------------------------
    def _montar_widgets(self):
        pad = {"padx": 10, "pady": 5}
        frm = ttk.Frame(self.root, padding=12)
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(1, weight=1)

        linha = 0

        ttk.Label(
            frm, text="Dublador Automático de Vídeos do YouTube",
            font=("Segoe UI", 14, "bold")
        ).grid(row=linha, column=0, columnspan=3, sticky="w", pady=(0, 10))
        linha += 1

        # URL
        ttk.Label(frm, text="URL do vídeo:").grid(row=linha, column=0, sticky="w", **pad)
        self.entry_url = ttk.Entry(frm, width=50)
        self.entry_url.grid(row=linha, column=1, columnspan=2, sticky="ew", **pad)
        linha += 1

        # Modo de voz (uma voz x múltiplas vozes)
        ttk.Label(frm, text="Modo de voz:").grid(row=linha, column=0, sticky="w", **pad)
        frm_modo = ttk.Frame(frm)
        frm_modo.grid(row=linha, column=1, columnspan=2, sticky="w", **pad)
        self.var_modo = tk.StringVar(value="single")
        ttk.Radiobutton(frm_modo, text="Uma voz", value="single",
                        variable=self.var_modo, command=self._atualizar_modo).pack(side="left")
        ttk.Radiobutton(frm_modo, text="Múltiplas — aproximado", value="multi",
                        variable=self.var_modo, command=self._atualizar_modo).pack(side="left", padx=12)
        ttk.Radiobutton(frm_modo, text="Múltiplas — preciso (diarização)", value="diarize",
                        variable=self.var_modo, command=self._atualizar_modo).pack(side="left")
        linha += 1

        # Voz principal (Voz A)
        self.lbl_voz1 = ttk.Label(frm, text="Voz:")
        self.lbl_voz1.grid(row=linha, column=0, sticky="w", **pad)
        self.combo_voz = ttk.Combobox(frm, values=self.rotulos_vozes, state="readonly")
        self._selecionar_voz(self.combo_voz, DEFAULT_VOICE)
        self.combo_voz.grid(row=linha, column=1, columnspan=2, sticky="ew", **pad)
        linha += 1

        # Segunda voz (Voz B) — só usada no modo múltiplas vozes
        self.lbl_voz2 = ttk.Label(frm, text="Voz 2 (interlocutor):")
        self.lbl_voz2.grid(row=linha, column=0, sticky="w", **pad)
        self.combo_voz2 = ttk.Combobox(frm, values=self.rotulos_vozes, state="disabled")
        self._selecionar_voz(self.combo_voz2, "pt-BR-FranciscaNeural")
        self.combo_voz2.grid(row=linha, column=1, columnspan=2, sticky="ew", **pad)
        linha += 1

        # Aviso sobre o modo múltiplas vozes
        self.lbl_aviso_multi = ttk.Label(
            frm,
            text="ℹ️ As vozes alternam nas pausas entre falas (aproximado, ideal p/ entrevistas).",
            foreground="#888888", font=("Segoe UI", 8),
        )
        self.lbl_aviso_multi.grid(row=linha, column=1, columnspan=2, sticky="w", padx=10)
        self.lbl_aviso_multi.grid_remove()  # oculto até ativar o modo
        linha += 1

        # Velocidade da voz
        ttk.Label(frm, text="Velocidade da voz:").grid(row=linha, column=0, sticky="w", **pad)
        self.combo_vel = ttk.Combobox(frm, values=list(VELOCIDADES.keys()), state="readonly")
        self.combo_vel.current(list(VELOCIDADES.values()).index("+0%"))
        self.combo_vel.grid(row=linha, column=1, columnspan=2, sticky="ew", **pad)
        linha += 1

        # Ajuste de sincronia (ms) — desloca todas as falas
        ttk.Label(frm, text="Ajuste de sincronia:").grid(row=linha, column=0, sticky="w", **pad)
        frm_sync = ttk.Frame(frm)
        frm_sync.grid(row=linha, column=1, columnspan=2, sticky="w", **pad)
        self.var_sync = tk.IntVar(value=int(AJUSTE_SINCRONIA_MS))
        self.spin_sync = tk.Spinbox(frm_sync, from_=-3000, to=3000, increment=50,
                                    textvariable=self.var_sync, width=8)
        self.spin_sync.pack(side="left")
        ttk.Label(frm_sync, text="ms  (0 = normal · negativo = adianta · positivo = atrasa)",
                  foreground="#888888", font=("Segoe UI", 8)).pack(side="left", padx=8)
        linha += 1

        # Pasta de saída
        ttk.Label(frm, text="Pasta de saída:").grid(row=linha, column=0, sticky="w", **pad)
        self.var_saida = tk.StringVar(value=str(Path("./dubbed_output").resolve()))
        self.entry_saida = ttk.Entry(frm, textvariable=self.var_saida)
        self.entry_saida.grid(row=linha, column=1, sticky="ew", **pad)
        ttk.Button(frm, text="Escolher...", command=self._escolher_pasta).grid(
            row=linha, column=2, sticky="e", **pad)
        linha += 1

        # Manter áudio original de fundo + volume
        self.var_keep = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            frm, text="Manter áudio original de fundo",
            variable=self.var_keep, command=self._atualizar_volume
        ).grid(row=linha, column=0, sticky="w", **pad)

        frm_vol = ttk.Frame(frm)
        frm_vol.grid(row=linha, column=1, columnspan=2, sticky="ew", **pad)
        frm_vol.columnconfigure(0, weight=1)
        self.var_vol = tk.IntVar(value=20)
        self.scale_vol = ttk.Scale(
            frm_vol, from_=0, to=100, orient="horizontal",
            command=self._on_scale_vol
        )
        self.scale_vol.set(20)
        self.scale_vol.grid(row=0, column=0, sticky="ew")
        self.lbl_vol = ttk.Label(frm_vol, text="20%", width=5)
        self.lbl_vol.grid(row=0, column=1, padx=(8, 0))
        self.scale_vol.state(["disabled"])  # só habilita com o checkbox marcado
        linha += 1

        # Botões de ação
        frm_botoes = ttk.Frame(frm)
        frm_botoes.grid(row=linha, column=0, columnspan=3, sticky="ew", pady=(6, 8))
        self.btn_dublar = ttk.Button(frm_botoes, text="🎬 Dublar", command=self._iniciar)
        self.btn_dublar.pack(side="left")
        self.btn_abrir = ttk.Button(
            frm_botoes, text="📂 Abrir pasta do resultado",
            command=self._abrir_pasta, state="disabled")
        self.btn_abrir.pack(side="left", padx=8)
        linha += 1

        # Status
        self.var_status = tk.StringVar(value="Pronto.")
        ttk.Label(frm, textvariable=self.var_status, foreground="#2b6cb0").grid(
            row=linha, column=0, columnspan=3, sticky="w", **pad)
        linha += 1

        # Barra de progresso
        self.progress = ttk.Progressbar(frm, mode="indeterminate")
        self.progress.grid(row=linha, column=0, columnspan=3, sticky="ew", **pad)
        linha += 1

        # Área de log
        ttk.Label(frm, text="Progresso:").grid(row=linha, column=0, sticky="w", padx=10)
        linha += 1
        frm.rowconfigure(linha, weight=1)
        cont = ttk.Frame(frm)
        cont.grid(row=linha, column=0, columnspan=3, sticky="nsew", padx=10, pady=(0, 8))
        cont.rowconfigure(0, weight=1)
        cont.columnconfigure(0, weight=1)
        self.txt_log = tk.Text(cont, height=11, wrap="word", bg="#1e1e1e", fg="#d4d4d4",
                               insertbackground="#d4d4d4", font=("Consolas", 9))
        self.txt_log.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(cont, command=self.txt_log.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.txt_log.configure(yscrollcommand=scroll.set)

    # --------------------------------------------------------
    def _selecionar_voz(self, combo: ttk.Combobox, short_name: str):
        """Seleciona no combo o rótulo cuja voz corresponde ao short_name."""
        for rotulo, sn in self.mapa_vozes.items():
            if sn == short_name:
                combo.set(rotulo)
                return
        if self.rotulos_vozes:
            combo.set(self.rotulos_vozes[0])

    # --------------------------------------------------------
    def _atualizar_modo(self):
        """Ajusta os campos conforme o modo de voz escolhido."""
        modo = self.var_modo.get()
        if modo in ("multi", "diarize"):
            self.combo_voz2.config(state="readonly")
            self.lbl_voz1.config(text="Voz 1 (principal):")
        else:
            self.combo_voz2.config(state="disabled")
            self.lbl_voz1.config(text="Voz:")

        if modo == "multi":
            self.lbl_aviso_multi.config(
                text="ℹ️ Aproximado: alterna vozes nas pausas entre falas (ideal p/ entrevistas).")
            self.lbl_aviso_multi.grid()
        elif modo == "diarize":
            self.lbl_aviso_multi.config(
                text="🎯 Preciso: detecta quem fala (requer token no .env; mais lento na CPU).")
            self.lbl_aviso_multi.grid()
        else:
            self.lbl_aviso_multi.grid_remove()

    # --------------------------------------------------------
    def _atualizar_volume(self):
        """Habilita/desabilita o slider de volume conforme o checkbox."""
        if self.var_keep.get():
            self.scale_vol.state(["!disabled"])
        else:
            self.scale_vol.state(["disabled"])

    def _on_scale_vol(self, valor):
        v = int(float(valor))
        self.var_vol.set(v)
        self.lbl_vol.config(text=f"{v}%")

    # --------------------------------------------------------
    def _escolher_pasta(self):
        pasta = filedialog.askdirectory(initialdir=self.var_saida.get() or ".")
        if pasta:
            self.var_saida.set(pasta)

    # --------------------------------------------------------
    def _log(self, texto: str):
        """Escreve na caixa de log tratando \\r das barras de progresso."""
        if "\r" in texto:
            texto = texto.split("\r")[-1]
            ultima = self.txt_log.index("end-1c")
            linha = ultima.split(".")[0]
            self.txt_log.delete(f"{linha}.0", "end-1c")
        self.txt_log.insert("end", texto)
        self.txt_log.see("end")

    # --------------------------------------------------------
    def _processar_fila(self):
        try:
            while True:
                texto = self.fila_log.get_nowait()
                self._log(texto)
        except queue.Empty:
            pass
        self.root.after(100, self._processar_fila)

    # --------------------------------------------------------
    def _iniciar(self):
        if self.rodando:
            return

        url = self.entry_url.get().strip()
        if not url:
            messagebox.showwarning("URL vazia", "Cole a URL de um vídeo do YouTube.")
            return

        if not eh_url_youtube(url):
            messagebox.showerror(
                "Link inválido",
                "Isso não parece ser um link de vídeo do YouTube.\n\n"
                "Cole um endereço começando com https:// de youtube.com ou youtu.be.\n"
                "Exemplo: https://www.youtube.com/watch?v=XXXXXXXXXXX"
            )
            return

        if not garantir_ffmpeg():
            messagebox.showerror(
                "ffmpeg não encontrado",
                "O ffmpeg é necessário. Instale com:\n\nwinget install Gyan.FFmpeg\n\n"
                "Depois reabra este programa."
            )
            return

        # Monta a lista de vozes conforme o modo
        modo = self.var_modo.get()
        voz_a = self.mapa_vozes[self.combo_voz.get()]
        if modo in ("multi", "diarize"):
            voz_b = self.mapa_vozes[self.combo_voz2.get()]
            voices = [voz_a, voz_b]
        else:
            voices = [voz_a]

        diarize = (modo == "diarize")
        # O modo preciso exige o token do HuggingFace
        if diarize and not carregar_hf_token():
            messagebox.showerror(
                "Token do HuggingFace faltando",
                "O modo preciso (diarização) precisa de um token do HuggingFace.\n\n"
                "1. Copie o arquivo '.env.example' para '.env'\n"
                "2. Cole o seu token na linha HF_TOKEN\n\n"
                "As instruções de como obter o token estão no '.env.example' e no README."
            )
            return

        rate = VELOCIDADES[self.combo_vel.get()]
        keep = self.var_keep.get()
        bg_volume = self.var_vol.get() / 100.0
        try:
            sync_offset = int(self.var_sync.get())
        except (tk.TclError, ValueError):
            sync_offset = 0
        saida = self.var_saida.get().strip() or "./dubbed_output"

        # Prepara a interface
        self.rodando = True
        self.btn_dublar.config(state="disabled")
        self.btn_abrir.config(state="disabled")
        self.progress.start(12)
        self.var_status.set("Processando... isso pode levar alguns minutos.")
        self.txt_log.delete("1.0", "end")
        self._log(f"▶️ Iniciando dublagem de: {url}\n")

        t = threading.Thread(
            target=self._executar_pipeline,
            args=(url, voices, keep, saida, rate, bg_volume, diarize, sync_offset),
            daemon=True,
        )
        t.start()

    # --------------------------------------------------------
    def _executar_pipeline(self, url, voices, keep, saida, rate, bg_volume, diarize, sync_offset):
        """Roda em thread separada. Captura os prints e devolve o resultado."""
        stdout_original, stderr_original = sys.stdout, sys.stderr
        redirecionador = RedirecionadorTexto(self.fila_log)
        sys.stdout = redirecionador
        sys.stderr = redirecionador
        erro = None
        resultado = None
        try:
            resultado = asyncio.run(dub_video(
                url, voices[0], keep, saida, rate, voices, bg_volume, diarize,
                None, sync_offset,
            ))
        except Exception as e:
            erro = e
        finally:
            sys.stdout, sys.stderr = stdout_original, stderr_original
            self.root.after(0, self._finalizar, resultado, erro)

    # --------------------------------------------------------
    def _finalizar(self, resultado, erro):
        self.rodando = False
        self.progress.stop()
        self.btn_dublar.config(state="normal")

        if erro:
            self.var_status.set("❌ Erro durante a dublagem.")
            self._log(f"\n❌ ERRO: {erro}\n")
            messagebox.showerror("Erro", f"Ocorreu um erro:\n\n{erro}")
            return

        self.pasta_saida_final = str(Path(resultado).parent) if resultado else None
        self.var_status.set("🎉 Dublagem concluída!")
        if self.pasta_saida_final:
            self.btn_abrir.config(state="normal")
        messagebox.showinfo("Concluído", f"Vídeo dublado gerado com sucesso!\n\n{resultado}")

    # --------------------------------------------------------
    def _abrir_pasta(self):
        if not (self.pasta_saida_final and Path(self.pasta_saida_final).exists()):
            return
        pasta = self.pasta_saida_final
        try:
            if sys.platform.startswith("win"):
                os.startfile(pasta)  # type: ignore[attr-defined]  # Windows
            elif sys.platform == "darwin":
                subprocess.run(["open", pasta])                     # macOS
            else:
                subprocess.run(["xdg-open", pasta])                 # Linux
        except Exception as e:
            self._log(f"(Não consegui abrir a pasta automaticamente: {e})\n")


# ============================================================
def main():
    # Impede janelas de console piscando (inclui o ffmpeg chamado pelo pydub).
    suprimir_janelas_console()

    # No Windows, define um ID de aplicativo próprio para que a barra de
    # tarefas mostre o ícone do programa (e não o do Python).
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "aerofoto.youtube.dubber"
            )
        except Exception:
            pass

    root = tk.Tk()
    DubberGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
