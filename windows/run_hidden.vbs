' Starts the shopping list server silently in the background (no console window).
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh  = CreateObject("WScript.Shell")
folder = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))
sh.CurrentDirectory = folder
pin = ""
pinFile = fso.GetParentFolderName(WScript.ScriptFullName) & "\pin.txt"   ' one line with your family PIN
If fso.FileExists(pinFile) Then pin = Trim(fso.OpenTextFile(pinFile).ReadLine)
If pin = "" Then pin = InputBox("Family PIN or passphrase for the shopping list (4-32 characters). Tip: save it in windows\pin.txt (that file is ignored by git and should be readable by you only).", "Einkaufsliste")
If pin = "" Then WScript.Quit
sh.Environment("Process")("APP_PIN") = pin
sh.Run "pythonw app.py", 0, False
