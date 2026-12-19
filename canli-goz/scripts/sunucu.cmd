@echo off
rem Canli goz MCP sunucusunu baslatir. stdout MCP icin ayrilmistir: mesajlar stderr'e yazilir.
setlocal
if defined CANLI_GOZ_VERI (set "VERI=%CANLI_GOZ_VERI%") else (set "VERI=%LOCALAPPDATA%\canli-goz")
set "PY=%VERI%\venv\Scripts\python.exe"
if not exist "%PY%" (
  echo canli-goz kurulu degil. Claude'da /canli-goz:kur komutunu calistir. 1>&2
  exit /b 1
)
set PYTHONIOENCODING=utf-8
"%PY%" "%~dp0..\src\sunucu.py"
