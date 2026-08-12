# CapyVoice

Aplicativo desktop de transcrição por voz para Windows e macOS. O CapyVoice
grava pelo atalho global, transcreve e insere o texto diretamente no campo que
está ativo.

## Funcionamento independente

- Não exige conta, ativação, assinatura, pagamento ou servidor próprio.
- Usa Whisper local por padrão; depois do download do modelo, funciona offline.
- A Groq é opcional e usa uma chave fornecida pelo próprio usuário.
- A chave Groq fica no gerenciador seguro de credenciais do sistema quando o
  keyring está disponível.
- Histórico, notas, configurações e transcrições ficam apenas no computador.

Os dados locais são gravados em `~/.capyvoice` (no Windows,
`%USERPROFILE%\.capyvoice`) e estão explicitamente excluídos do Git.

## Recursos

- Ditado por atalho global.
- Whisper local e Groq opcional.
- Inserção automática no aplicativo em uso.
- Histórico local pesquisável.
- Modo reunião com consentimento e captura de microfone/áudio do sistema.
- Notas e templates locais.
- Interface desktop, bandeja e overlay de gravação.
- Instalador Windows e empacotamento macOS.

## Executar em desenvolvimento

Requer Python 3.11.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

No macOS, instale também as dependências específicas:

```bash
python -m pip install -r requirements.txt -r requirements-macos.txt
python main.py
```

## Testes

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest tests -q
```

Os testes substituem microfone, teclado, interface e modelo por stubs e isolam
todo dado local em diretórios temporários.

## Estrutura principal

- `main.py`: ciclo principal de gravação e transcrição.
- `audio.py`, `loopback.py`: captura de microfone e áudio do sistema.
- `transcriber.py`, `transcriber_groq.py`: motores local e opcional na Groq.
- `usage.py`, `notes.py`: histórico e notas locais em SQLite.
- `bridge.py`, `ui/`: integração entre Python e a interface.
- `meeting*.py`: detecção e sessões de reunião.
- `installer/`, `macos/`, `windows/`: empacotamento e integrações do sistema.
- `tests/`: suíte automatizada.

## Privacidade do repositório

O repositório contém somente código, documentação técnica e recursos necessários
ao aplicativo. Ambientes virtuais, caches, builds, logs, bancos locais,
gravações, transcrições, arquivos de configuração e credenciais não são
versionados.
