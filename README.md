# 🎬 YouTube Video Dubber

Dublador automático de vídeos do YouTube para português, feito 100% em Python e **totalmente gratuito**. Funciona por uma **interface gráfica simples** (recomendado) ou pela **linha de comando**.

---

## ✨ O que faz?

1. **Baixa** o vídeo do YouTube
2. **Transcreve** o áudio em inglês usando Whisper (IA local)
3. **Traduz** o texto para português (com novas tentativas automáticas em caso de falha)
4. **Gera** a dublagem com voz neural do Microsoft Edge TTS
5. **Sincroniza** o áudio novo com o vídeo original, ancorando cada fala no seu tempo exato
6. **Exporta** o vídeo final dublado, em uma **pasta separada para cada vídeo**

---

## 🆕 Recursos

- 🖥️ **Interface gráfica** (`youtube_dubber_gui.py`) — sem precisar de terminal
- 🗂️ **Uma subpasta por vídeo** — os arquivos nunca mais se misturam
- 🎙️ **Vozes brasileiras do Edge-TTS** (pt-BR, buscadas automaticamente)
- 🎚️ **Controle de velocidade da voz** (de -25% a +50%)
- 👥 **Modo múltiplas vozes** (entrevistas) — aproximado (por pausas) ou **preciso (diarização)**
- 🎯 **Detecção real de falantes** (diarização com pyannote.audio) — uma voz por pessoa
- 🔊 **Áudio original de fundo com volume ajustável** (mix)
- 🔁 **Tradução tolerante a falhas** — tenta de novo automaticamente
- 🎯 **Sincronia estável** mesmo em vídeos longos
- 🎬 **Correção de introdução (VAD)** — detecta o início real da fala, então vídeos com abertura musical/silêncio ficam sincronizados
- 🔒 **Validação de link** — só aceita URLs http(s) do YouTube (recusa links perigosos ou de outros sites)

---

## 🛠️ Requisitos

- Python 3.8+ (testado no **Python 3.13**)
- ffmpeg instalado no sistema
- ~2 GB de espaço em disco (modelo Whisper + vídeo)
- Conexão com a internet (download do vídeo, tradução e TTS)

---

## 📦 Instalação

> ⚠️ **Pré-requisito que nenhum script instala por você: o Python.**
> Instale o **Python 3.8+** primeiro (no Windows, marque **"Add Python to PATH"**).
> Baixe em https://www.python.org/downloads/ e confirme com `python --version`.
> Depois disso, os instaladores abaixo cuidam do **ffmpeg** e das **bibliotecas**.

### 🪟 Windows — instalador automático

Com o Python já instalado, dê um **duplo-clique em `install_deps.bat`** (ou rode no Prompt de Comando). Ele instala o ffmpeg (via winget) e todas as bibliotecas Python.

### 🐧 Linux / Mac — instalador automático

Com o Python já instalado:

```bash
bash install_deps.sh
```

Instala o ffmpeg (apt/dnf/pacman/brew) e as bibliotecas Python.

### 🔧 Instalação manual (se preferir)

```bash
# 1. ffmpeg
#    Windows:  winget install Gyan.FFmpeg
#    Ubuntu :  sudo apt install ffmpeg      (Fedora: dnf | Arch: pacman | Mac: brew)

# 2. Bibliotecas Python
pip install -r requirements.txt

# 3. (Opcional) Extras da diarização — modo "múltiplas vozes preciso"
pip install -r requirements-diarizacao.txt
```

> 💡 O `requirements.txt` já inclui o **`audioop-lts`** (necessário no **Python 3.13+**, onde o módulo `audioop` do `pydub` foi removido; em versões anteriores ele é ignorado automaticamente).

> ⚠️ **Atenção ao PATH do ffmpeg (Windows):** depois de instalar o ffmpeg, **abra um terminal novo** (ou reinicie o PC uma vez) — terminais já abertos não o enxergam. Pela **interface gráfica** isso não importa: ela localiza o ffmpeg sozinha.

---

## 🚀 Uso

### 🖥️ Opção 1 — Interface gráfica (recomendado)

- **Windows:** dê um duplo-clique em **`Dublar Videos.bat`**
- **Linux/Mac:** execute **`./dublar.sh`** (rode `chmod +x dublar.sh` na primeira vez)
- Ou, em qualquer sistema:

```bash
python youtube_dubber_gui.py
```

> 🐧 No Linux, o tkinter pode exigir o pacote do sistema: `sudo apt install python3-tk`.

Na janela você cola a URL, escolhe a voz, a velocidade, o modo (1 ou múltiplas vozes), a pasta de saída e se quer manter o áudio original de fundo (com volume ajustável). O progresso aparece em tempo real e, ao final, há um botão para abrir a pasta do resultado.

### ⌨️ Opção 2 — Linha de comando

```bash
# Básico
python youtube_dubber.py "https://www.youtube.com/watch?v=SEU_VIDEO"

# Voz feminina
python youtube_dubber.py "URL" --voice pt-BR-FranciscaNeural

# Velocidade da voz (ex.: 20% mais rápida)
python youtube_dubber.py "URL" --rate "+20%"

# Modo múltiplas vozes (entrevista): informe uma segunda voz
python youtube_dubber.py "URL" --voice pt-BR-AntonioNeural --voice2 pt-BR-FranciscaNeural

# Manter áudio original de fundo a 40%
python youtube_dubber.py "URL" --keep-original --bg-volume 40

# Mudar a pasta de saída
python youtube_dubber.py "URL" --output ./meus_videos_dublados
```

#### Opções da linha de comando

| Opção | Descrição | Padrão |
|-------|-----------|--------|
| `url` | URL do vídeo do YouTube (obrigatório) | — |
| `--voice` | Voz principal do Edge-TTS | `pt-BR-AntonioNeural` |
| `--voice2` | Segunda voz — **ativa o modo múltiplas vozes** | (nenhuma) |
| `--rate` | Velocidade da voz (ex.: `+0%`, `+20%`, `-10%`) | `+0%` |
| `--keep-original` | Mantém o áudio original ao fundo | desligado |
| `--bg-volume` | Volume do áudio de fundo em % (com `--keep-original`) | `20` |
| `--diarize` | Detecção precisa de falantes (requer configuração do HuggingFace) | desligado |
| `--speakers` | Número de pessoas no vídeo (opcional, ajuda a diarização) | auto |
| `--output` | Diretório de saída | `./dubbed_output` |

Para ver **todas** as vozes disponíveis:

```bash
edge-tts --list-voices
```

---

## 📁 Estrutura de saída

Cada vídeo ganha uma **subpasta própria** (nome = título + ID do vídeo), evitando que os arquivos se misturem:

```
dubbed_output/
└── Titulo_Do_Video_ID/
    ├── video_dubbing.mp4                 # Vídeo original baixado
    ├── video_dubbing_original_audio.mp3  # Áudio original extraído
    ├── transcription.json                # Transcrição em inglês
    ├── translation.json                  # Tradução para PT-BR
    ├── final_dubbed_audio.mp3            # Áudio dublado final
    └── NOME_DO_VIDEO_DUBLADO.mp4         # 🎉 RESULTADO FINAL
```

---

## 🎙️ Vozes

O programa usa as vozes neurais gratuitas do **Microsoft Edge TTS**. A interface gráfica lista **as vozes brasileiras (pt-BR)**, buscadas automaticamente:

| Voz | Descrição |
|-----|-----------|
| `pt-BR-AntonioNeural` | Masculina (padrão) |
| `pt-BR-FranciscaNeural` | Feminina |
| `pt-BR-ThalitaMultilingualNeural` | Feminina |

> Pela linha de comando (`--voice`) você pode usar qualquer voz do Edge-TTS, inclusive de outros idiomas. Para ver a lista completa: `edge-tts --list-voices`.

### 👥 Modo múltiplas vozes (entrevistas)

Quando um vídeo tem mais de uma pessoa falando (entrevistas, podcasts), você pode usar duas vozes. Há **dois modos**:

**1. Aproximado** (não precisa de configuração)
Alterna entre as duas vozes **nas pausas entre as falas**. Funciona bem em entrevistas com turnos claros (pergunta/resposta).
- Interface: opção "Múltiplas — aproximado"
- Linha de comando: informe `--voice2`

> ⚠️ É uma heurística por pausa, não sabe *quem* fala; pode errar quando as pessoas se sobrepõem.

**2. Preciso — diarização** (requer configuração inicial, veja abaixo)
Usa IA (`pyannote.audio`) para **identificar de fato quem está falando** e dá uma voz fixa para cada pessoa.
- Interface: opção "Múltiplas — preciso (diarização)"
- Linha de comando: adicione `--diarize` (e opcionalmente `--speakers N`)

---

## 🎯 Modo preciso (diarização) — configuração

A diarização é gratuita, mas exige uma conta no HuggingFace e a instalação de um componente extra.

### Passo 1 — Instalar o pyannote.audio

```bash
pip install -r requirements-diarizacao.txt
```

### Passo 2 — Criar a conta e o token (gratuito)

1. Crie uma conta em https://huggingface.co/join
2. Gere um token em https://huggingface.co/settings/tokens → **New token** → tipo **Read** → **Create**
3. Copie o token (começa com `hf_...`)

### Passo 3 — Aceitar os termos dos modelos (um clique em cada)

Logado, acesse e clique em **Agree/Accept** nestes repositórios:

- https://huggingface.co/pyannote/speaker-diarization-community-1
- https://huggingface.co/pyannote/speaker-diarization-3.1
- https://huggingface.co/pyannote/segmentation-3.0

### Passo 4 — Guardar o token no arquivo `.env`

1. Na pasta do programa, **copie** o arquivo `.env.example` e renomeie a cópia para **`.env`**:

   ```bash
   # Windows
   copy .env.example .env

   # Linux / Mac
   cp .env.example .env
   ```

2. Abra o `.env` e cole o seu token na linha `HF_TOKEN`:

   ```
   HF_TOKEN=hf_seu_token_aqui
   ```

3. Salve. O programa lê o token automaticamente.

> 🔒 **Nunca** compartilhe o `.env` nem o coloque dentro dos arquivos `.py`. Ele já está protegido no `.gitignore` — não vai para o GitHub. O `.env.example` (sem segredos) **pode** ser versionado, para orientar outros usuários.

> 🔁 Alternativa: em vez do `.env`, você pode definir a variável de ambiente `HF_TOKEN`.

> 💻 **Sem GPU NVIDIA?** Sem problema — roda na CPU, só um pouco mais lento (alguns minutos em vídeos longos).

---

## 🗂️ Estrutura do projeto

O motor é organizado em um pacote `dubber/`, com **uma responsabilidade por arquivo** (fácil de manter):

```
youtube_dubber.py       # CLI (linha de comando)
youtube_dubber_gui.py   # Interface gráfica (tkinter)
dubber/
├── config.py           # constantes + leitura do token (.env)
├── utils.py            # nomes de arquivo seguros
├── download.py         # download do vídeo + extração do áudio (yt-dlp/ffmpeg)
├── transcribe.py       # transcrição (Whisper) + correção de tempo (VAD)
├── translate.py        # tradução EN → PT-BR (deep_translator)
├── diarize.py          # diarização "quem fala e quando" (pyannote)
├── tts.py              # geração da voz dublada (Edge-TTS)
├── assemble.py         # montagem da trilha + merge com o vídeo
└── pipeline.py         # orquestra tudo (a função dub_video)
```

Cada vídeo dublado é salvo em sua **própria subpasta** dentro de `dubbed_output/`, mantendo áudios e textos juntos.

## ⚙️ Como funciona o pipeline?

```
YouTube URL
    ↓
[yt-dlp] → Download do vídeo (.mp4) + extração do áudio (.mp3)
    ↓
[Whisper] → Transcrição automática em inglês com timestamps
    ↓
[silero-vad] → Corrige o início das falas (ignora introduções com música/silêncio)
    ↓
[deep_translator] → Tradução EN → PT-BR (com novas tentativas em caso de falha)
    ↓
[Edge-TTS] → Geração de voz neural em PT-BR para cada segmento
    ↓
[pydub + ffmpeg] → Cada fala é ancorada no seu tempo exato sobre uma trilha
                    de silêncio do tamanho do vídeo (mantém a sincronia)
    ↓
[ffmpeg] → Merge final: vídeo original + novo áudio dublado
    ↓
🎬 Vídeo dublado em português!
```

---

## 🔧 Personalização

### Ajuste fino de sincronia (adiantar/atrasar a voz)

Se a voz dublada ficar levemente adiantada ou atrasada em relação ao vídeo, há **3 formas** de ajustar (em milissegundos):

- **Interface gráfica:** campo **"Ajuste de sincronia"** (abaixo de "Velocidade da voz"). O mais fácil.
- **Linha de comando:** opção `--sync-offset`. Ex.: `--sync-offset -300`.
- **Padrão global no código:** a constante `AJUSTE_SINCRONIA_MS` em `dubber/config.py`.

Regra do valor:
- **Negativo** → **adianta** a voz (use se estiver **atrasada**). Ex.: `-300` antecipa em 0,3s.
- **Positivo** → **atrasa** a voz (use se estiver **adiantada**). Ex.: `+250` atrasa em 0,25s.
- **0** → não altera nada.

### Mudar o modelo Whisper (precisão x velocidade)

No arquivo `dubber/transcribe.py`, altere:

```python
model = whisper.load_model("base")  # tiny, base, small, medium, large
```

| Modelo | Velocidade | Precisão | Uso de RAM |
|--------|-----------|----------|------------|
| `tiny` | Muito rápido | Baixa | ~1 GB |
| `base` | Rápido | Boa | ~1 GB |
| `small` | Médio | Muito boa | ~2 GB |
| `medium` | Lento | Excelente | ~5 GB |
| `large` | Muito lento | Perfeita | ~10 GB |

### Ajustar a aceleração máxima da fala

Quando uma fala dublada não cabe no tempo disponível até a próxima, ela é acelerada (até 2x). No código, em `dubber/assemble.py` (função `adjust_and_concatenate_audio`):

```python
speed_factor = min(len(tts_audio) / janela_ms, 2.0)  # máximo 2x
```

---

## 🐛 Troubleshooting

### "ffmpeg não encontrado"

- **Windows:** você provavelmente está usando um terminal aberto **antes** de instalar o ffmpeg. Feche e abra um novo (ou reinicie o PC uma vez). Pela **interface gráfica** isso não ocorre — ela localiza o ffmpeg sozinha.
- **Linux:** `sudo apt install ffmpeg`

### "ModuleNotFoundError: No module named 'audioop'" (Python 3.13)

```bash
pip install audioop-lts
```

### "ModuleNotFoundError: No module named 'whisper'"

```bash
pip install openai-whisper
```

### "Link inválido" / "Isso não parece ser um link do YouTube"

Por segurança, o programa só aceita links **http(s)** de domínios do **YouTube** (`youtube.com`, `youtu.be`, `m.youtube.com`, etc.). Links de outros sites, endereços `file://`/`ftp://` e texto solto são recusados com um aviso — evitando erros e protegendo o seu sistema. Cole um link no formato `https://www.youtube.com/watch?v=...`.

### Erro ao baixar vídeo do YouTube

O YouTube muda sua proteção com frequência. Atualize o yt-dlp:

```bash
pip install -U yt-dlp
```

### "No translation was found" durante a tradução

É uma falha **intermitente** da API gratuita do Google Translate. O programa já **tenta novamente automaticamente** (até 3 vezes). Se ainda assim algum segmento falhar, ele mantém o texto em inglês e avisa no final — você pode editar o `translation.json` manualmente e reprocessar.

### Diarização: "GatedRepoError" / 403 Forbidden

Você não aceitou os termos de um dos modelos. Confira se aceitou **os três** repositórios listados no Passo 3 (em especial o `speaker-diarization-community-1`, exigido pela versão 4 do pyannote).

### Diarização: "torchcodec is not available"

O programa já contorna isso carregando o áudio por conta própria (via `scipy`). Se aparecer, garanta que o `scipy` está instalado: `pip install scipy`.

### A dublagem está fora de sincronia (vídeo com introdução)

Vídeos com abertura musical/silêncio antes da fala eram o caso clássico: o Whisper ancorava a primeira fala em `0.00s`, adiantando toda a dublagem. Isso é corrigido automaticamente pelo **VAD (silero-vad)**, que detecta o início real da fala. Se o VAD não estiver instalado, o programa avisa e segue sem a correção — para instalar:

```bash
pip install silero-vad scipy
```

Se uma fala específica ficar acelerada, é porque o texto em português ficou mais longo que o trecho original — você pode editar o `translation.json` para encurtar a frase.

---

## 📜 Licença

Distribuído sob a **Licença MIT** — você pode usar, copiar, modificar e redistribuir livremente. Veja o arquivo [LICENSE](LICENSE).

Respeite sempre os direitos autorais dos criadores dos vídeos que você dublar.
