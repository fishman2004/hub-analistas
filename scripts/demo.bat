@echo off
rem Abre o Hub em modo demonstracao (empresa ficticia "Distribuidora Exemplo"), com a Chave API IA.
rem Usa outra pasta de dados (%LOCALAPPDATA%\Hub-demo) e outra porta (8899): nao mexe no Hub de verdade.
cd /d "%~dp0.."
if not exist ".venv\Scripts\pythonw.exe" (
  echo  O Hub ainda nao foi instalado. Abra o Instalar.exe primeiro.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import anthropic" >nul 2>nul
if errorlevel 1 (
  echo  Instalando a biblioteca da API de IA...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)
set "HUB_DADOS=%LOCALAPPDATA%\Hub-demo"
set "HUB_DEMO=1"
start "" ".venv\Scripts\pythonw.exe" -m hub
echo.
echo  Demonstracao abrindo: a TV em http://127.0.0.1:8899/tv
echo  e o app em http://127.0.0.1:8899  (entre como Ana Souza, PIN 1234; menu Dados - Hub com Chave API IA)
echo.
timeout /t 8 >nul
