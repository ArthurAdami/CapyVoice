# Briefing — Download de Modelos Local + Auto-abertura / Auto-start

> Status: **Implementado em `dev/CapyVoice/`** (aguardando teste/aprovação para promover a prod)
> Alvo: `dev/CapyVoice/` (feature nova → dev primeiro, conforme regra de trabalho)
> Data: 2026-08-04

---

## ✅ Decisões tomadas e implementação

Decisões aprovadas: **D1** automático-com-aviso na 1ª vez + botão de reinstalar · **D2** só `base` ·
**D3** instalador Inno Setup · **D4** auto-start ligado por padrão · **D5** abre escondido na bandeja no boot.

Arquivos alterados/criados:

| Arquivo | O que mudou |
|---------|-------------|
| `models.py` *(novo)* | `is_installed()`, `download()` com progresso agregado, `approx_size_mb()` |
| `bridge.py` | `get_model_status`, `download_model`, `get_autostart`, `set_autostart` + pushes `onModelProgress`/`onModelState` |
| `main.py` | Não baixa escondido nem faz `os._exit(1)`; carrega só se instalado, senão sinaliza onboarding; `_apply_autostart`/`_unregister_startup`; `_register_startup` corrigido para builds `frozen` |
| `config.py` | Nova flag `AUTOSTART_ENABLED` (default `True`) |
| `macos/app.py` | `unregister_login_item()` |
| `ui/app/index.html` | Onboarding (gate) com progresso + cards "Modelo de transcrição" e "Inicialização" (toggle) + wiring JS |
| `installer/CapyVoice.iss` *(novo)* | Instalador Inno Setup: copia p/ Program Files, atalhos, roda o app ao final |
| `.github/workflows/release.yml` | Compila o instalador e publica `CapyVoiceSetup.exe` + `.exe` portátil |

**Privacidade/LGPD:** o áudio nunca sai da máquina (transcrição local); o download busca só o modelo no HuggingFace, sem enviar dados do cliente; o toggle de inicialização apenas grava um atalho local. Sem coleta de dados sensíveis.

---


---

## 0. Contexto — como o app está hoje

Antes de propor mudanças, o que a análise do código encontrou:

| Item | Estado atual | Onde |
|------|--------------|------|
| **Transcrição local** | `faster-whisper`, modelo `base`, roda em CPU (`int8`) | `transcriber.py`, `config.py:33` |
| **Download do modelo** | **Automático e silencioso** na primeira execução, dentro do carregamento em background. Sem UI, sem progresso, sem consentimento. Se falhar → `MessageBox` fatal + `os._exit(1)` | `main.py:400-425` |
| **Cache do modelo** | `~/.cache/huggingface/hub/models--Systran--faster-whisper-base` (~145 MB) | HuggingFace Hub |
| **Distribuição** | `.exe` **portátil** (PyInstaller `--onefile`). Release diz "execute diretamente — sem instalação". **Não há instalador.** | `.github/workflows/release.yml` |
| **Auto-start no boot** | **Já existe**, porém silencioso e incondicional: cria `.lnk` na pasta Startup em toda execução, sem opção de desligar | `main.py:434-475` (`_register_startup`) |
| **Auto-abrir ao rodar** | O `.exe` abre a janela quando executado (a não ser com `--background`) | `main.py:60, 508` |
| **UI de Configurações** | Página `#page-settings` com cards de Aparência e Transcrição | `ui/app/index.html:1545` |
| **Ponte JS↔Python** | Classe `CapyAPI` expõe métodos ao front | `bridge.py` |

**Conclusão de contexto:** as duas features que você pediu *tecnicamente já acontecem por baixo dos panos* (o modelo baixa sozinho; o app já se registra no boot). O problema é que **nada disso é explícito nem controlável pelo usuário** — que é exatamente o que você quer resolver.

---

## ALTERAÇÃO 1 — Download de modelos explícito e controlável

### Problema
Hoje o modelo baixa "escondido" na primeira vez. O usuário não sabe que está baixando ~145 MB, não vê progresso, e se a internet cair o app **fecha sozinho com erro fatal**. Não há botão, não há aviso.

### O que vamos entregar
Uma **tela de primeiro uso (onboarding)** + um **card permanente em Configurações** que deixam o download explícito e sob controle do usuário.

**Fluxo proposto (recomendado):**

1. Na primeira execução, o app detecta que o modelo **ainda não está no cache**.
2. Em vez de baixar escondido, mostra uma tela clara:
   > **"Transcrição 100% no seu computador"**
   > O CapyVoice transcreve localmente, sem enviar seu áudio para a nuvem. Para isso, precisa baixar o modelo de voz uma única vez (~145 MB). Depois disso, funciona offline.
   > **[ Baixar modelo agora ]**  ·  progresso: `▓▓▓▓▓░░░░ 62%`
3. Durante o download, **barra de progresso real** (via `huggingface_hub.snapshot_download` com callback).
4. Se falhar → mensagem amigável + **botão "Tentar de novo"** (nunca mais fechar o app com erro fatal).
5. Terminou → app segue para a tela normal, modelo pronto.

Em **Configurações** fica um card permanente "Modelo de transcrição" mostrando:
- Status: `✓ Modelo instalado (base, 145 MB)` ou `Não instalado`.
- Botão para baixar/reinstalar.
- (Opcional) seletor de tamanho do modelo: `tiny` (rápido/leve) → `base` (padrão) → `small` (mais preciso/pesado).

### O que muda no código
| Arquivo | Mudança |
|---------|---------|
| **novo** `models.py` | Funções `is_model_installed(size)`, `download_model(size, progress_cb)`, `model_info()`. Encapsula o `snapshot_download` do HuggingFace com progresso. |
| `bridge.py` | Novos métodos na `CapyAPI`: `get_model_status()`, `download_model()` (dispara download em thread e faz push do progresso pro front), `is_model_ready()`. |
| `main.py` | `_background_init()` deixa de baixar escondido. Só carrega o modelo se já estiver instalado; senão, sinaliza o front para mostrar o onboarding. Remove o `os._exit(1)` fatal. |
| `ui/app/index.html` | Nova tela de onboarding + card "Modelo de transcrição" em Configurações + barra de progresso. |
| `config.py` | (Se optarmos por seletor de tamanho) já existe `MODEL_SIZE`; só expor na UI. |

### Decisões em aberto (preciso da sua resposta)
- **D1.** Download **explícito com botão** (usuário clica pra baixar) *ou* **automático com aviso + progresso** (baixa sozinho mas mostrando o que está fazendo)? → *Recomendo: automático-com-aviso na 1ª vez, e botão de reinstalar em Configurações. Melhor dos dois mundos.*
- **D2.** Oferecer **escolha de tamanho** do modelo (tiny/base/small) ou manter só o `base`? → *Recomendo: só `base` agora; seletor fica pra depois.*

---

## ALTERAÇÃO 2 — Auto-abrir ao instalar + Auto-start no boot (com liga/desliga)

Essa alteração tem **duas partes distintas** que valem separar.

### Parte A — Auto-start no boot (JÁ EXISTE, falta controle)
Hoje o app se registra no boot sozinho e **não dá pra desligar** pela interface. Vamos transformar isso num **interruptor explícito**.

**O que vamos entregar** — um card em Configurações:
> **Inicialização**
> ☑ Abrir o CapyVoice quando eu ligar o computador
> *Ele inicia discretamente na bandeja do sistema, pronto pra usar com o atalho. Você pode desligar isso a qualquer momento.*

**O que muda no código**
| Arquivo | Mudança |
|---------|---------|
| `config.py` | Nova flag `AUTOSTART_ENABLED` (bool). |
| `main.py` | `_register_startup()` passa a respeitar a flag; adicionar `_unregister_startup()` que **remove** o `.lnk` da pasta Startup. |
| `bridge.py` | Métodos `get_autostart()` e `set_autostart(bool)` (este último registra ou remove o atalho na hora). |
| `ui/app/index.html` | Card "Inicialização" com o toggle. |
| macOS | Espelhar com `register_login_item()` / remover login item (já há base em `macos/app.py`). |

### Parte B — Auto-abrir ao instalar (depende de uma decisão de distribuição)
Aqui tem uma pegadinha: **hoje não existe instalação** — é um `.exe` portátil. Então "abrir automaticamente após instalar" só faz sentido de verdade se a gente adotar um instalador. Dois caminhos:

- **Caminho 1 — Continuar portátil (mais simples).**
  "Instalar" = o usuário roda o `.exe`. Ele já abre na primeira vez. A única melhoria real: nas execuções seguintes (via boot) ele abre **escondido na bandeja** com `--background` (já suportado), pra não incomodar. Nada de instalador.

- **Caminho 2 — Adotar um instalador de verdade (recomendado p/ a experiência que você descreveu).**
  Criar um instalador com **Inno Setup** que: copia o `.exe` pra `Program Files`, cria atalho no Menu Iniciar e Desktop, e **na última tela roda o app automaticamente** ("☑ Executar o CapyVoice agora"). Isso é o comportamento clássico de "instalou → abriu". Também resolve o aviso chato do SmartScreen de forma mais limpa e dá um desinstalador.
  - Custo: um arquivo `.iss` novo + um passo a mais no `release.yml` (instalar Inno Setup e gerar o `CapyVoiceSetup.exe`).

### Decisões em aberto (preciso da sua resposta)
- **D3.** **Caminho 1 (portátil)** ou **Caminho 2 (instalador Inno Setup)**? → *Recomendo o Caminho 2: é o que entrega de fato o "instalou e abriu" e melhora a percepção de produto.*
- **D4.** O auto-start no boot deve vir **ligado por padrão** (usuário desliga se quiser) ou **desligado por padrão** (usuário liga se quiser)? → *Recomendo: ligado por padrão* (é o comportamento atual e o esperado pra um app de bandeja), *desde que fique visível e fácil de desligar.*
- **D5.** No boot, abrir **visível** ou **escondido na bandeja** (`--background`)? → *Recomendo: escondido na bandeja — menos intrusivo, e o atalho continua funcionando.*

---

## Resumo executivo

| # | O que você pediu | Situação hoje | O que faremos |
|---|------------------|---------------|---------------|
| 1 | Instalar modelos automaticamente ou por botão, de forma explícita | Baixa escondido, sem UI, fecha com erro se falhar | Onboarding claro + card em Configurações, progresso real, retry sem crash |
| 2a | Auto-start no boot, habilitável/desabilitável e explícito | Já se registra, mas silencioso e sem desligar | Toggle explícito em Configurações (Win + Mac) |
| 2b | Abrir automaticamente ao instalar | Não há instalador (é portátil) | Decidir: manter portátil **ou** criar instalador Inno Setup que abre no fim |

**Nenhum código foi alterado.** Preciso das suas respostas em **D1–D5** antes de começar. A que mais muda o escopo é a **D3** (portátil vs. instalador).
