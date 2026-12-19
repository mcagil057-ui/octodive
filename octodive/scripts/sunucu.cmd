@echo off
rem Octodive MCP sunucusunu baslatir. stdout MCP icin ayrilmistir: mesajlar stderr'e yazilir.
setlocal
if defined OCTODIVE_VERI (set "VERI=%OCTODIVE_VERI%") else (set "VERI=%LOCALAPPDATA%\octodive")
set "PY=%VERI%\venv\Scripts\python.exe"
if not exist "%PY%" (
  echo octodive kurulu degil. Claude'da /octodive:kur komutunu calistir. 1>&2
  exit /b 1
)
set PYTHONIOENCODING=utf-8
"%PY%" "%~dp0..\src\sunucu.py"
