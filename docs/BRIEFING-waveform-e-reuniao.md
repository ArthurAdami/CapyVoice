# Briefing — Waveform reativo à voz + Transcrição de reuniões

> Status: **Ponto 1 IMPLEMENTADO** · **Ponto 2 IMPLEMENTADO** (modo reunião desligado por padrão)
> Alvo: `dev/CapyVoice/` (feature nova → dev primeiro)
> Data: 2026-08-04

---

## ✅ Ponto 2 — Implementado (modo reunião)

| Arquivo | Papel |
|---------|-------|
| `loopback.py` *(novo)* | Captura loopback (sistema) + mic via pyaudiowpatch, mixado em 16 kHz mono, streaming por blocos |
| `meeting_session.py` *(novo)* | Segmenta por silêncio e transcreve por trecho num worker (não carrega a reunião toda) |
| `meeting_detector.py` *(novo)* | Zoom/Teams por processo (psutil) + Meet por título de janela (ctypes) |
| `meeting.py` *(novo)* | Controlador: detecção → convite → sessão → indicador → salva transcript |
| `overlay.py` | Convite "posso anotar?" (some em 8 s) + indicador discreto no canto |
| `config.py` | `MEETING_ENABLED` (False), `MEETING_CONSENT_SHOWN`, `MEETING_INCLUDE_MIC` |
| `bridge.py` + `ui/app` | Card "Transcrição de reuniões", toggle, sub-toggle de microfone, modal de consentimento (com nota LGPD) |
| `main.py` | `_apply_meeting_mode()` liga/desliga a detecção conforme o toggle |
| `requirements.txt` | + `pyaudiowpatch==0.2.12.7` |

Fluxo: detecta reunião → convite discreto na base ("✓ Anotar" / "✕", some em 8 s) → indicador
"● Transcrevendo reunião" no canto superior direito (com ✕ para parar) → ao sair da reunião ou
parar, salva o transcript no histórico (`source="meeting"`). Tudo local, guardado por try/except.

**Validado:** compila, importa, `get_meeting_config` OK, detecção de processo OK, **suíte 138 passando**,
app reinicia limpo (log de startup sem erros). **Não testado em runtime real:** a captura/transcrição
de uma reunião de verdade e as janelas Tk do convite/indicador (só aparecem quando há reunião ativa) —
isso depende de você entrar numa call para validar.
**Só Windows** (loopback WASAPI). Modo **desligado por padrão** — ativa em Configurações com consentimento.

---

## ✅ Decisões fechadas com o cliente

**Ponto 1:** abordagem **espectro (FFT)** confirmada.

**Ponto 2:**
- **Escopo:** capturar **microfone + call** (o usuário fala na reunião de qualquer jeito).
- **Ideia futura:** separar falas por **quem** está falando (por fonte/canal, **não** por biometria de voz). Registrado como evolução, fora do MVP.
- **Loopback:** adotar **`pyaudiowpatch`** para capturar o áudio do sistema.
- **Início:** **perguntar antes** — um botãozinho discreto na parte inferior (como o pop-up atual) com um "confere" que fica ~5-10 s na tela e some sozinho se ignorado.
- **Privacidade:** modo reunião **desligado por padrão** + onboarding de consentimento na 1ª ativação.
- **Encerramento:** desliga **ao sair da reunião** (detecção some) e o usuário pode desligar o pop-up de forma fácil/prática — "quase automático", sem fricção.

---

## ✅ Ponto 1 — Implementado (waveform por espectro)

| Arquivo | Mudança |
|---------|---------|
| `audio.py` | FFT por bloco → 24 faixas log-espaçadas (80–4000 Hz), normalização com pico adaptativo; `get_levels(n)` thread-safe reamostra p/ n barras |
| `overlay.py` | `set_level_provider()`; `_animate()` usa o espectro real como alvo (fallback aleatório quando transcrevendo/sem sinal) |
| `main.py` | `overlay.set_level_provider(recorder.get_levels)` |
| `tests/test_audio.py` | 4 testes: comprimento, grave→esquerda, agudo→direita, decaimento no silêncio |

Validado por testes (grave 180 Hz acende à esquerda, agudo 3 kHz à direita, silêncio decai). Suíte: **138 passando**.
Verificação visual real depende de rodar o app com microfone (janela Tkinter nativa) — não dá para conferir no preview headless.
**Só Windows** por ora (overlay Tkinter é desativado no macOS).

Dois pontos independentes. O #1 é pequeno e contido; o #2 é um recurso grande, com
uma decisão técnica pesada (captura de áudio do sistema) e implicações de LGPD.

---

## PONTO 1 — Os palitinhos reagindo à voz de verdade

### Como está hoje
Quando o pop-up abre e grava, quem desenha os "palitinhos" é o **`overlay.py`** (um
canvas **Tkinter**, não o `ui/overlay/index.html` — esse HTML está no projeto mas
**não é usado** por ninguém, é legado). As alturas das barras são **100% aleatórias**:

```
# overlay.py, _animate()  (linhas ~313-336)
if random.random() < 0.38:
    self._tgt_arr[i] = BAR_MIN + random.random() * max(0, amp * bias - BAR_MIN)
```

Ou seja: não há nenhuma relação com o que o microfone capta. A boa notícia é que a
**fonte de dados já existe** — o `audio.py` já recebe cada bloco do microfone e já
calcula o RMS (volume) por bloco no `_callback` (linha ~103). Falta só transformar isso
em níveis por barra e mandar para o overlay.

### O que "reagir à frequência da voz" pode significar (2 leituras)
| Abordagem | O que faz | Visual |
|-----------|-----------|--------|
| **A — Amplitude** | Todas as barras sobem/descem juntas conforme o **volume** da voz | Simples, "respira" com a fala |
| **B — Espectro (FFT)** | Cada barra = uma **faixa de frequência** (grave→agudo) da voz | Parece um equalizador real reagindo à sua voz |

Você falou "com base especificamente na **frequência** da minha voz" → isso aponta para a
**abordagem B** (espectro). É a que dá a sensação real de "as barras são a minha voz".
Recomendo **B**, com um leve ganho de amplitude embutido (barras ficam mais altas quando você fala mais alto).

### Como funciona tecnicamente (abordagem B)
1. No `audio.py`, a cada bloco do microfone, calcular a **FFT** (`numpy.fft.rfft`) e agregar
   a energia em **N faixas** (N = número de barras, hoje 14 no mini / 18 no full), cobrindo a
   banda útil da voz (~80 Hz a ~4 kHz), em escala logarítmica (como o ouvido percebe).
2. Guardar esse vetor de níveis num buffer **thread-safe** (lock) — `recorder.get_levels()`.
3. O `overlay.py` recebe um `level_provider` (callable) e, no `_animate()`, usa esses níveis
   como **alvo** das barras em vez do `random`. A interpolação (`LERP`) que já existe deixa o
   movimento suave.

### Arquivos afetados
| Arquivo | Mudança |
|---------|---------|
| `audio.py` | Calcular FFT→N faixas por bloco; expor `get_levels(n)` thread-safe |
| `overlay.py` | Aceitar um `level_provider`; `_animate()` usa níveis reais como alvo (mantém fallback aleatório se não houver sinal) |
| `main.py` | Ligar os dois: passar `recorder.get_levels` ao `overlay` |

### Detalhes e limites (para não ter surpresa)
- **Taxa de atualização:** blocos vêm a cada ~64 ms (1024 amostras @ 16 kHz); a animação roda a
  ~60 fps. Com a interpolação atual fica fluido. Se quiser mais "responsivo", dá para baixar o
  `blocksize` (ex.: 512 = ~32 ms) — leve custo de CPU.
- **CPU:** uma `rfft` de 1024 pontos por bloco é barata (µs). Sem impacto perceptível.
- **macOS:** o overlay Tkinter está **desativado no macOS** hoje (`self._disabled` em darwin) —
  então o waveform reativo valeria **só para Windows** por ora. Precisa decidir se investimos num
  overlay nativo no Mac depois.
- **Transcrição na nuvem (Groq):** o áudio continua sendo capturado localmente pelo mesmo
  `recorder`, então os níveis funcionam igual, independente de ser Groq ou local.

### Decisões que preciso de você (Ponto 1)
- **P1-A.** Abordagem **B (espectro por frequência)** — confirmado? Ou prefere **A (amplitude)**? *(Recomendo B.)*
- **P1-B.** Manter só o **mini** e **full** atuais, ou aproveitar para melhorar o visual das barras (mais barras, gradiente)? *(Recomendo manter o layout; só trocar a fonte dos dados agora.)*

---

## PONTO 2 — Transcrição de reuniões (Zoom / Meet / Teams)

### O objetivo (do seu pedido)
O app percebe sozinho que existe uma reunião rolando (Zoom, Google Meet, Microsoft Teams),
começa a **transcrever localmente** o que é falado, **sem** o pop-up central grande — em vez
disso, um **indicador pequeno e discreto num canto** da tela, que não atrapalha a reunião.

Isso se divide em **4 subproblemas** independentes:

### 2.1 — Detectar que há uma reunião acontecendo
O `psutil` **já está nas dependências** (com o comentário "Detecção de chamadas ativas
(Zoom, Teams, etc.)"), então essa parte já foi antecipada.

| Sinal | Como | Confiabilidade |
|-------|------|----------------|
| **Processo rodando** | `psutil` procura `Zoom.exe`, `Teams.exe`/`ms-teams.exe`, e navegadores | Fraco sozinho (app aberto ≠ em reunião) |
| **Sessão de áudio ativa** | Windows Core Audio (via `pycaw`) — o app está de fato **tocando/captando áudio** | Forte (é o melhor sinal de "estou numa call") |
| **Título da janela** | "Zoom Meeting", aba `meet.google.com`, etc. | Médio (bom para o Meet no navegador) |

**Recomendo:** processo (`psutil`) **+** sessão de áudio ativa (`pycaw`) como sinal principal.
Para o **Meet** (que roda no navegador), o processo não basta — aí entra o título da aba / sessão de áudio do navegador.
- Nova dependência provável: **`pycaw`** (Windows Core Audio) para detectar sessão de áudio ativa.

### 2.2 — Capturar o áudio da reunião (o ponto crítico)
Para transcrever a reunião, precisamos do áudio **dos outros participantes**, que sai pela
**saída de som** (não pelo microfone). Isso é captura **loopback** (o que está tocando nos
alto-falantes). **Verifiquei:** o `sounddevice==0.5.1` que temos hoje **NÃO** expõe loopback
(o `WasapiSettings` só tem `exclusive`/`auto_convert`). Então precisamos de uma biblioteca de
captura loopback. Opções:

| Opção | Prós | Contras |
|-------|------|---------|
| **`pyaudiowpatch`** (recomendada) | Fork do PyAudio feito exatamente para loopback WASAPI; maduro | +1 dependência nativa |
| **`soundcard`** | API simples, `include_loopback=True` | Menos usada, empacotamento no PyInstaller exige atenção |
| **"Stereo Mix"** do Windows | Sem dependência | Frequentemente desativado; experiência ruim |

**Recomendo `pyaudiowpatch`.** Fluxo de captura:
1. Abrir o **loopback** da saída padrão (voz dos outros) → resample p/ 16 kHz mono.
2. (Opcional) Abrir também o **microfone** (sua voz) → misturar os dois num só canal.
3. Alimentar o Whisper local em **blocos contínuos**.

### 2.3 — Pipeline de transcrição contínua
Reunião é longa e sem "aperte para parar". Diferente do ditado atual (grava → para → transcreve),
aqui precisa ser **streaming**:
- Segmentar por **VAD** (silêncio) em trechos de fala (o Whisper já traz VAD Silero).
- Transcrever cada trecho conforme fecha, **em background**, sem travar.
- Ir **anexando** ao transcript da reunião (com timestamps).
- Ao encerrar a reunião (detecção some), fechar e **salvar** a transcrição.

**Onde salva:** aproveitar o `usage.save_transcription(..., source="meeting", ...)` (o campo
`source` já existe) e/ou criar uma entrada de **Nota/Reunião** (a infra de notas existe no
`bridge.py`, hoje latente). Provável nova tela "Reuniões" na UI depois.

### 2.4 — Indicador discreto no canto
Em vez do pop-up central, um **mini-indicador** (ex.: canto superior direito): uma pílula
pequena "● Transcrevendo reunião" que aparece de forma sutil e pode recolher para um pontinho.
Dá para **estender o `overlay.py`** com um modo novo (`corner`/`meeting`): tamanho menor,
posição no canto, sem waveform grande. Reaproveita toda a infra Win32 (topmost, no-activate)
que já existe.

### Arquivos afetados (estimativa)
| Arquivo | Mudança |
|---------|---------|
| `meeting_detector.py` *(novo)* | Loop de detecção (psutil + pycaw + título de janela) |
| `loopback.py` *(novo)* | Captura de áudio do sistema (pyaudiowpatch) + mixagem com mic |
| `meeting_session.py` *(novo)* | Orquestra: detecção → captura → VAD → transcrição contínua → salvar |
| `overlay.py` | Novo modo `corner`/`meeting` (pílula pequena no canto) |
| `main.py` | Iniciar/parar a sessão de reunião conforme a detecção |
| `config.py` | Flags: ligar/desligar modo reunião, apps monitorados, capturar só a call ou call+mic |
| `bridge.py` + `ui/app` | Tela/aba "Reuniões" (histórico) + toggle nas Configurações |
| `requirements.txt` | + `pyaudiowpatch`, + `pycaw` |

### ⚠️ Privacidade / LGPD (leia antes de decidir)
Transcrever uma reunião significa **gravar a voz de outras pessoas** — isso é **dado pessoal de
terceiros** sob a LGPD, e mais sensível que o ditado (que é só o próprio usuário). Pontos que o
briefing precisa endereçar antes de qualquer código:

- **Base legal / consentimento:** em muitos contextos, gravar/transcrever uma call exige avisar
  ou obter consentimento dos participantes. O app deve, no mínimo, deixar **explícito** que está
  transcrevendo (o indicador no canto ajuda) e idealmente exigir que o usuário **ative** o modo
  reunião conscientemente (não ligado por padrão sem aviso claro).
- **Minimização e local-only:** a favor do produto — a transcrição é **100% local**, o áudio não
  vai para a nuvem. Isso deve ser dito com destaque (é um diferencial e reduz risco).
- **Controle do titular:** transcrições de reunião devem ser **fáceis de apagar**, ficar só na
  máquina, e o usuário deve poder **excluir apps** da detecção.
- **Transparência:** um aviso de primeiro uso explicando o que é capturado, de onde (saída de som),
  e a responsabilidade do usuário quanto a avisar os participantes.

> Recomendo: modo reunião **desligado por padrão**, com um onboarding claro de privacidade na
> primeira ativação, indicador sempre visível enquanto transcreve, e tudo apagável.

### Decisões que preciso de você (Ponto 2)
- **P2-A. Escopo de captura:** transcrever **só a call** (voz dos outros) ou **call + seu microfone** (reunião inteira)? *(Recomendo call + mic, pra ter os dois lados.)*
- **P2-B. Biblioteca de loopback:** topa adicionar **`pyaudiowpatch`** (recomendada) para capturar o áudio do sistema? *(Sem loopback, não há como transcrever os outros participantes.)*
- **P2-C. Início:** o app **começa sozinho** ao detectar a reunião, ou **pergunta/avisa** antes ("Detectei uma reunião no Zoom — transcrever?")? *(Recomendo perguntar na 1ª vez de cada app e depois lembrar a escolha.)*
- **P2-D. Onde ficam as transcrições:** no histórico atual (com `source="meeting"`) ou numa tela nova "Reuniões"? *(Recomendo tela nova depois; começar salvando no histórico.)*
- **P2-E. Consentimento/LGPD:** confirma que quer o onboarding de privacidade + modo desligado por padrão como proposto?

---

## Resumo — o que preciso decidir com você

**Ponto 1 (rápido):** P1-A (espectro vs amplitude), P1-B (layout).
**Ponto 2 (grande):** P2-A (escopo), P2-B (pyaudiowpatch), P2-C (auto vs perguntar), P2-D (onde salva), P2-E (privacidade).

Nada foi implementado. Sugiro fecharmos o **Ponto 1** primeiro (é pequeno e satisfatório de ver
funcionando) e tratarmos o **Ponto 2** como um projeto à parte, começando pela prova de conceito
da captura loopback — que é o que decide toda a viabilidade.
