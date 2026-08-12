@echo off
rem Inicia o CapyVoice sem janela de console, usando a venv do app.
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" "main.py"
