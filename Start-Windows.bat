@echo off
cd /d "%~dp0"
if exist config.bat call config.bat
python -m pip install -r requirements.txt
if errorlevel 1 (
  pause
  exit /b 1
)
start "" /min cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8000"
python app.py
pause
