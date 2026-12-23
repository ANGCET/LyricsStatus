@echo off
setlocal
cd /d "%~dp0"
python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
python -m PyInstaller --noconfirm --clean LyricsStatus.spec
if errorlevel 1 exit /b 1
for /f %%v in ('python -B -c "import release; print(release.VERSION)"') do set "APPVER=%%v"
if not defined APPVER exit /b 1
if not defined ISCC set "ISCC=ISCC.exe"
for %%i in ("build\compiler\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe" "%ProgramFiles%\Inno Setup 7\ISCC.exe") do if exist "%%~i" set "ISCC=%%~i"
"%ISCC%" /DAppVersion=%APPVER% setup.iss
if errorlevel 1 (
 echo EXE ready. Check Inno Setup and ISCC for installer build.
 exit /b 1
)
echo Done: dist
