@echo off
rem Rebuilds "START SHIVA.exe" with the C# compiler that ships with Windows (.NET Framework 4.x).
rem No installation needed. Run from this folder.
setlocal
cd /d "%~dp0"
set CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe
if not exist "%CSC%" set CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe
"%CSC%" /nologo /target:winexe /optimize+ /platform:anycpu /win32icon:assets\shiva.ico /out:"..\START SHIVA.exe" /r:System.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll src\ShivaLauncher.cs
if errorlevel 1 (echo BUILD FAILED & exit /b 1)
echo Built "..\START SHIVA.exe"
