@echo off
cd /d "%~dp0.."
python tests\run_all.py %*
if errorlevel 1 (echo. & echo *** TESTS FAILED *** & pause) else (echo. & echo Alle Tests bestanden. & timeout /t 5)
