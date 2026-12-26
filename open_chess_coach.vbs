Option Explicit
Dim sh, fso, scriptDir, pyScript, url, healthUrl, http, isUp, pyExe, cand

Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
pyScript = scriptDir & "\app.py"
url = "http://127.0.0.1:8765"
healthUrl = url & "/"

isUp = False
On Error Resume Next
Set http = CreateObject("WinHttp.WinHttpRequest.5.1")
http.SetTimeouts 1000, 1000, 1000, 2000
http.Open "GET", healthUrl, False
http.Send
If Err.Number = 0 And http.Status = 200 Then
    isUp = True
End If
Err.Clear
On Error GoTo 0

If isUp Then
    sh.Run url, 1, False
Else
    sh.CurrentDirectory = scriptDir
    sh.Environment("PROCESS")("PYTHONDONTWRITEBYTECODE") = "1"
    pyExe = "python.exe"
    cand = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%\Programs\Python\Python312\python.exe")
    If fso.FileExists(cand) Then pyExe = cand
    sh.Run """" & pyExe & """ """ & pyScript & """ --open", 0, False
End If
