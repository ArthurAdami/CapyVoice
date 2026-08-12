# CapyVoice no macOS

O agrupamento correto no Dock depende do bundle `CapyVoice.app`. Não use
`python main.py` como instalação final, pois nesse modo o macOS identifica o
host Python em vez do aplicativo.

## Build

Requisitos: macOS 13 ou posterior, Python 3.11 e Xcode Command Line Tools.

```zsh
zsh build-macos.sh
```

O resultado fica em `dist/CapyVoice.app`, assinado localmente e validado pelo
script. Mova esse bundle para `/Applications` **antes de fixá-lo**, abra-o por
esse local e escolha **Options > Keep in Dock** no ícone.

Se uma versão antiga, um atalho do Python ou um bundle vindo de `dist/` já foi
fixado, remova esse item antigo do Dock e fixe somente
`/Applications/CapyVoice.app`. O macOS associa o item fixado ao caminho e ao
identificador do bundle; fixar uma cópia e depois abrir outra é o que produz os
dois ícones.

O bundle usa sempre `com.codefounder.CapyVoice`, proíbe múltiplas instâncias e o
início no login reabre exatamente o mesmo `.app`. Executar `python main.py` no
desenvolvimento não cria mais um login item apontando para Python.

Na primeira execução, permita **Microphone** e **Accessibility** em System
Settings. O microfone é necessário para gravar; Accessibility permite a hotkey
global e a inserção do texto no aplicativo ativo.

## Comportamento implementado

- abertura normal mostra e ativa a janela;
- início no login usa `--background` e não rouba foco;
- uma segunda execução sinaliza a instância existente em vez de criar outra;
- clicar no Dock ou voltar com Cmd+Tab restaura a janela oculta;
- posição salva fora das telas conectadas é ignorada;
- o ícone nativo vem de `icon.icns` dentro do mesmo bundle;
- o build recebe assinatura ad-hoc e valida o `Info.plist` antes de concluir.
