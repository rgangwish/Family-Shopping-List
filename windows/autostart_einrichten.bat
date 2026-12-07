@echo off
rem Puts a shortcut to run_hidden.vbs into the Windows Startup folder and starts the server now.
cd /d "%~dp0.."
powershell -NoProfile -Command ^
 "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup')+'\Einkaufsliste.lnk');" ^
 "$s.TargetPath='%~dp0run_hidden.vbs'; $s.WorkingDirectory='%~dp0'; $s.Description='Einkaufsliste Server'; $s.Save()"
if errorlevel 1 (echo Konnte Autostart nicht einrichten. & pause & exit /b)
echo.
echo  Autostart eingerichtet: die Einkaufsliste startet ab jetzt bei jeder Anmeldung im Hintergrund.
echo  Starte den Server jetzt ...
wscript "%~dp0run_hidden.vbs"
timeout /t 3 >nul
start "" http://localhost:8000
echo.
echo  Fertig. Dieses Fenster kann geschlossen werden.
echo  (Autostart entfernen: Win+R, shell:startup, Verknuepfung "Einkaufsliste" loeschen.)
pause
