; ─────────────────────────────────────────────────────────────────────────────
; CapyVoice — Instalador Windows (Inno Setup)
;
; Gera CapyVoiceSetup.exe a partir de dist\CapyVoice.exe (build PyInstaller).
; Comportamento "instalou → abriu": ao final, roda o app automaticamente e,
; nessa primeira execução (visível), aparece o onboarding de download do modelo.
;
; O início automático no login é gerenciado PELO PRÓPRIO APP (Configurações →
; Inicialização), então o instalador não cria atalho na pasta Startup.
;
; Uso: iscc /DMyAppVersion=1.0.0 installer\CapyVoice.iss
; ─────────────────────────────────────────────────────────────────────────────

#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

#define MyAppName "CapyVoice"
#define MyAppPublisher "CodeFounder"
#define MyAppExeName "CapyVoice.exe"

[Setup]
; AppId identifica o produto para upgrades/desinstalação. NÃO alterar entre versões.
AppId={{9C4B2E7A-1F3D-4B6C-9E21-CA71D0CE0001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; Instala por usuário (não exige privilégios de administrador).
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=CapyVoiceSetup
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar um atalho na Área de Trabalho"; GroupDescription: "Atalhos:"

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; Abre o app ao final da instalação (primeira execução visível → onboarding).
Filename: "{app}\{#MyAppExeName}"; Description: "Executar o {#MyAppName} agora"; Flags: nowait postinstall skipifsilent
