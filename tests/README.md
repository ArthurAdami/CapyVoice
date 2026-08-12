# Suíte de testes — CapyVoice

Cobre as funções do aplicativo (configuração, áudio, transcrição local/Groq,
bridge, inserção, design, ícone e orquestração do `main`) e os recursos de
reuniões, templates, melhoria opcional por IA e notas locais.

## Como rodar

```bash
# na raiz do projeto (dev/CapyVoice)
python -m pip install -r requirements-dev.txt
python -m pytest tests/ -q
```

## Como funciona o isolamento

Os testes rodam **sem hardware** (sem microfone, GUI, teclado ou download de
modelo). Isso é possível porque:

- `tests/_stubs/` fornece stubs de `sounddevice`, `keyboard`, `webview`,
  `pystray` e `faster_whisper`. O `conftest.py` os coloca no início do
  `sys.path`, então os módulos reais do CapyVoice importam os stubs.
- Todas as chamadas de rede da Groq são **mockadas** — a suíte nunca acessa a
  internet.
- `~/.capyvoice` é redirecionado para um diretório temporário por teste
  (config e `usage.db`). O keyring usa um backend em memória —
  o Windows Credential Manager real nunca é tocado.

## O que é validado

| Arquivo | Cobre |
|---|---|
| `test_imports.py` | Todo módulo importa sem erro |
| `test_config.py` | Defaults, persistência, chave Groq (keyring) |
| `test_usage.py` | Histórico SQLite: salvar, listar, buscar, limpar |
| `test_auth_transcriber.py` | `can_use_groq`, Whisper local, Groq STT (WAV + HTTP) |
| `test_audio.py` | Gravação e detecção de silêncio |
| `test_bridge.py` | API JS↔Python + **contrato com o index.html** |
| `test_inserter_design_icon.py` | Inserção de texto, tema, geração de ícones |
| `test_main.py` | Seleção de transcriber, toggle, pipeline `_process` |
| `test_granola_features.py` | Templates, enhancement por IA, notas (Granola) |
| `test_integration.py` | Ciclo real ponta-a-ponta: gravar → transcrever → inserir → persistir |
| `test_edge.py` | Filtro de data do histórico, fallback JSON sem keyring, forma do request Groq, fallback de rede |

O teste `test_bridge.py::test_frontend_contract_matches_actual_html` lê o
`ui/app/index.html` real e falha se o frontend chamar um método que o bridge
não implementa — foi ele que pegou o bug do `confirm_clear_history`.
