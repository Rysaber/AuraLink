Option Explicit
Dim shell, files, folder, target, launcher
Set shell = CreateObject("WScript.Shell")
Set files = CreateObject("Scripting.FileSystemObject")
folder = files.GetParentFolderName(WScript.ScriptFullName)
target = files.BuildPath(folder, "Auralink.pyw")
If Not files.FileExists(target) Then
    MsgBox "Extrae primero todos los archivos del ZIP.", 48, "Auralink"
    WScript.Quit 1
End If
shell.CurrentDirectory = folder
On Error Resume Next
shell.Run "pyw.exe " & Chr(34) & target & Chr(34), 0, False
If Err.Number <> 0 Then
    Err.Clear
    shell.Run "pythonw.exe " & Chr(34) & target & Chr(34), 0, False
    If Err.Number <> 0 Then
        MsgBox "Abre Auralink.pyw con Python (sin consola).", 48, "Auralink"
    End If
End If
