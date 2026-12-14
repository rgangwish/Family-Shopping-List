@echo off
rem Stops the background server (e.g. before copying new files in). Only this app's pythonw (command line contains app.py),
rem never other Python programs that happen to run.
powershell -NoProfile -Command "$p=Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*app.py*' }; if ($p) { $p | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }; 'Server beendet.' } else { 'Es lief kein Server.' }"
pause
