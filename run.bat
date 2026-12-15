@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo [1/3] Restarting Ollama...
taskkill /F /IM "ollama app.exe" >nul 2>&1
taskkill /F /IM ollama.exe >nul 2>&1
timeout /t 2 /nobreak >nul
start "Ollama server" /min ollama serve
timeout /t 8 /nobreak >nul

echo [2/3] Loading model and checking GPU...
ollama run qwen2.5:7b "hi" >nul 2>&1
ollama ps
echo.
echo ^>^> PROCESSOR column must say 100%% GPU. If it says CPU, tell me.
echo.

echo [3/3] Starting chatbot... open http://127.0.0.1:7860 when you see "Running on local URL"
"%~dp0venv\Scripts\python.exe" scripts\04_chat.py
pause
