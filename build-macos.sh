#!/bin/zsh
set -euo pipefail

cd "$(dirname "$0")"

python3 -m venv .venv-macos
source .venv-macos/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-macos.txt
python -c "import icon; print(icon.ensure())"
pyinstaller --noconfirm --clean CapyVoice-macOS.spec

# A assinatura ad-hoc estabiliza a identidade usada por LaunchServices e Dock
# em builds locais. Distribuicoes publicas devem usar um certificado Developer ID.
codesign --force --deep --sign - dist/CapyVoice.app

bundle_id=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' \
  dist/CapyVoice.app/Contents/Info.plist)
multiple_instances=$(/usr/libexec/PlistBuddy -c 'Print :LSMultipleInstancesProhibited' \
  dist/CapyVoice.app/Contents/Info.plist)

[[ "$bundle_id" == "com.codefounder.CapyVoice" ]]
[[ "$multiple_instances" == "true" ]]
codesign --verify --deep --strict dist/CapyVoice.app

echo "Build concluído: dist/CapyVoice.app"
