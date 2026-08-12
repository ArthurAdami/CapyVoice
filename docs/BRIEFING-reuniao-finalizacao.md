# Briefing — Reunião: finalização rápida (sem excesso de processamento) + abrir na reunião processada

> Status: **IMPLEMENTADO em `dev/CapyVoice`** (R1: mantido o modelo já baixado; R2: abre direto)
> Alvo: `dev/CapyVoice/` (feature nova → dev primeiro)
> Data: 2026-08-04

---

## ✅ Implementado

- **Finalização correta (corrige o bug):** `meeting_session.stop()` agora **aguarda o worker drenar**
  a fila (com teto de 60 s) antes de retornar; `meeting.py` só lê/salva o transcript **depois** disso
  → o final da reunião não se perde mais. Indicador mostra **"Finalizando transcrição…"** durante o dreno.
- **Processamento:** transcrição incremental (já existia) + segmento mínimo maior (menos micro-chamadas);
  mantido o modelo base já carregado (sem forçar download de um segundo modelo). `pending()` monitora backlog.
- **Abrir na reunião processada:** `usage.save_transcription` retorna id + `get_meeting(id)`; ao salvar,
  `main` chama `bridge.push_open_meeting(id)` → traz a janela à frente (janela normal) e abre a
  **tela de detalhe** da reunião (`openMeeting(id)`); itens da lista também abrem o detalhe ao clicar.
- Testes: +4 (id/get_meeting/separação). Suíte: **144 passando**.

> Obs.: o modelo `tiny` para reunião (R1 recomendava) ficou como opção futura — evitei forçar um
> segundo download. Trocar é de baixo custo quando quiser.

Dois pedidos:
1. Processar sem "excesso" e, ao fim de uma reunião longa (ex.: 1h20), ter tudo transcrito em **no máximo ~1 min**.
2. Depois de processar, o app **abrir sozinho direto na reunião** que acabou de sair (janela normal, não tela cheia).

---

## PONTO 1 — Processamento leve + finalização em ≤ 1 min

### Como está hoje
`meeting_session.py` **já transcreve de forma incremental** durante a reunião: junta o áudio,
fecha um trecho quando há silêncio (0,8 s) ou a cada 18 s, e um worker transcreve trecho a trecho.
Então, em tese, quando a reunião acaba, a maior parte **já foi transcrita**.

### A tensão que precisa ficar clara
Terminar em ≤ 1 min ao fim de 1h20 **só é possível transcrevendo durante a reunião**. Transcrever
1h20 de áudio "de uma vez" no final levaria **vários minutos** mesmo com o Whisper local rápido
(80 min de áudio, mesmo a 4–6× tempo real, dá ~13–20 min). Ou seja:

> "Sem excesso de processamento" **não** é "processar zero durante a reunião" — é manter o
> processamento **leve, constante e em tempo real**, sem picos e sem acúmulo, para que no fim
> reste quase nada.

O código já vai nessa direção; o trabalho é **garantir** que ele nunca fique para trás e **fechar
corretamente** no final.

### 🐞 Bug atual que precisa entrar aqui
Hoje, ao encerrar, o `meeting.py` (`stop_current`) **salva o transcript imediatamente**, sem esperar
o worker terminar de transcrever a fila. Numa reunião longa, os **últimos trechos podem não estar
prontos** na hora do save → **o final da reunião é perdido**. A finalização correta é justamente
esperar a fila drenar (deve ser rápida se acompanhamos em tempo real) e só então salvar.

### O que otimizar (proposta)
1. **Garantir tempo real (sem "tail" no fim):**
   - Opção de **modelo mais leve para reuniões** (`tiny`) via config — garante transcrição acima do
     tempo real mesmo em CPU mais fraca. (`base` é mais preciso, mas pode não acompanhar fala densa
     em máquinas modestas.)
   - Reusar **uma única instância** do modelo (já feito) e `int8` (já feito).
2. **Finalização correta e rápida:** no encerramento, `session.stop()` passa a **aguardar o worker
   drenar a fila** antes de salvar, com um teto (ex.: 60 s). Mostra o estado **"Finalizando
   transcrição…"** no indicador do canto enquanto drena. Como acompanhamos em tempo real, isso é
   questão de segundos.
3. **Segmentação eficiente:** afinar min/max por trecho para evitar muitas micro-chamadas ao modelo
   (cada chamada tem custo fixo); trechos um pouco maiores = menos overhead = menos CPU total.
4. **Monitor de backlog:** se a fila crescer (CPU não está acompanhando), sinalizar e sugerir o
   modelo `tiny` — em vez de acumular silenciosamente.
5. **Sem trabalho supérfluo:** não rodar FFT/espectro no áudio de reunião (já não roda); manter
   captura/resample enxutos (já enxutos, blocos de ~100 ms).
6. **Memória limitada:** buffer e fila com teto, para uma reunião de horas não crescer sem limite.
7. **(Opcional) Drenar em paralelo no fim:** se sobrar backlog, transcrever os últimos trechos em
   2–3 threads para fechar antes. Só vale se o item 1 não bastar.

### Arquivos afetados
| Arquivo | Mudança |
|---------|---------|
| `meeting_session.py` | `stop()` aguarda o worker drenar (com teto); monitor de backlog; segmentação afinada |
| `meeting.py` | Salva **depois** de drenar; dispara estado "Finalizando…" |
| `overlay.py` | Novo estado do indicador: "Finalizando transcrição…" |
| `config.py` | `MEETING_MODEL_SIZE` (ex.: `tiny` p/ reunião) |

### Decisão que preciso de você (Ponto 1)
- **R1.** Modelo da reunião: **`tiny`** por padrão (mais leve/rápido, garante ≤1 min mesmo em CPU
  fraca) ou **`base`** (mais preciso, mas pode gerar um "tail" em máquinas modestas)? *(Recomendo
  `tiny` por padrão para reunião, deixando a opção de trocar.)*

---

## PONTO 2 — Abrir o app direto na reunião processada

### Como está hoje
Ao salvar a reunião, o app só **atualiza a lista em segundo plano** — a janela **não** é trazida à
frente, e **não existe uma tela de detalhe** de uma reunião (a aba Reuniões é uma lista).

### O que fazer
Assim que terminar de processar:
1. **Trazer a janela à frente** — janela normal, **não** maximizada/tela cheia (`_app_instance.show()`
   já faz isso; no macOS ativa o app).
2. **Abrir direto a reunião recém-processada** numa **tela de detalhe** (uma reunião de 1h20 pede uma
   visão de leitura própria, não um item de lista).

**Fluxo técnico:**
- `usage.save_transcription` passa a **retornar o id** (lastrowid); novo `usage.get_meeting(id)`.
- `main._meeting_on_save` pega o id, chama `_app_instance.show()` e um `evaluate_js` do tipo
  `openMeeting(id)`.
- Nova **tela de detalhe de reunião** na UI (título/data + transcript completo, rolável, com copiar).
- `openMeeting(id)` navega para Reuniões e abre esse detalhe.

### Arquivos afetados
| Arquivo | Mudança |
|---------|---------|
| `usage.py` | `save_transcription` retorna id; `get_meeting(id)` |
| `bridge.py` | `get_meeting(id)`; push para abrir a reunião |
| `main.py` | Ao salvar: `show()` + `evaluate_js(openMeeting(id))` |
| `ui/app/index.html` | Tela de detalhe de reunião + `openMeeting(id)` |

### Decisão que preciso de você (Ponto 2)
- **R2.** Trazer a janela à frente **automaticamente** ao fim de toda reunião (é o que você pediu), ou
  mostrar antes um **aviso/toast "Reunião pronta — abrir"** que você clica (menos intrusivo se você
  ainda estiver ocupado em outra coisa)? *(Recomendo abrir direto, como você pediu, e podemos tornar
  isso uma opção depois.)*

---

## Resumo

| # | Pedido | Essência da solução |
|---|--------|---------------------|
| 1 | Sem excesso + pronto em ≤1 min | Manter incremental em **tempo real** (modelo leve p/ reunião), **esperar drenar** no fim (corrige bug de perder o final) e mostrar "Finalizando…" |
| 2 | Abrir direto na reunião | `show()` + **tela de detalhe** da reunião via `openMeeting(id)` ao terminar |

Preciso das suas respostas em **R1** (modelo tiny vs base) e **R2** (abrir direto vs avisar) para
executar. Nada foi implementado ainda.
