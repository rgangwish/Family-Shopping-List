@echo off
cd /d "%~dp0.."
where python >nul 2>nul || (echo Python not found. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH". & pause & exit /b)
if "%APP_PIN%"=="" if exist "windows\pin.txt" set /p APP_PIN=<"windows\pin.txt"
if "%APP_PIN%"=="" set /p APP_PIN=PIN oder Passphrase fuer die App (4-32 Zeichen; leer = nur dieser PC): 
start "" http://localhost:8000
python app.py
pause
