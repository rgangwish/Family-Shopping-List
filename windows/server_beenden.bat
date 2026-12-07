@echo off
rem Stops the background server (e.g. before copying new files in).
taskkill /f /im pythonw.exe >nul 2>nul && echo Server beendet. || echo Es lief kein Server.
pause
