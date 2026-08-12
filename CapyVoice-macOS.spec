# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path


project = Path.cwd()

a = Analysis(
    [str(project / "main.py")],
    pathex=[str(project)],
    binaries=[],
    datas=[
        (str(project / "ui" / "app"), "ui/app"),
        (str(project / "icon.icns"), "."),
    ],
    hiddenimports=[
        "webview.platforms.cocoa",
        "pystray._darwin",
        "pynput.keyboard._darwin",
        "macos.app",
        "macos.keyboard_backend",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["keyboard", "win32com", "pythoncom"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CapyVoice",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)

collection = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="CapyVoice",
)

app = BUNDLE(
    collection,
    name="CapyVoice.app",
    icon=str(project / "icon.icns"),
    bundle_identifier="com.codefounder.CapyVoice",
    version="1.0.0",
    info_plist={
        "CFBundleDisplayName": "CapyVoice",
        "CFBundleName": "CapyVoice",
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleVersion": "1.0.0",
        "NSPrincipalClass": "NSApplication",
        "LSUIElement": False,
        "LSBackgroundOnly": False,
        "LSMultipleInstancesProhibited": True,
        "LSMinimumSystemVersion": "13.0",
        "NSHighResolutionCapable": True,
        "NSMicrophoneUsageDescription": (
            "O CapyVoice usa o microfone para transcrever sua voz."
        ),
    },
)
