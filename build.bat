@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment .venv not found.
    exit /b 1
)

echo [1/3] Running smoke tests...
".venv\Scripts\python.exe" -m unittest discover -s tests -v
if errorlevel 1 (
    echo [ERROR] Tests failed. Build aborted.
    exit /b 1
)

echo [2/3] Building standalone onefile windowed EXE via PyInstaller...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean RobloxMacroSuite.spec
if errorlevel 1 (
    echo [ERROR] PyInstaller build failed.
    exit /b 1
)

if not exist "dist\RobloxMacroSuite.exe" (
    echo [ERROR] dist\RobloxMacroSuite.exe was not generated.
    exit /b 1
)

echo [3/3] Build complete: dist\RobloxMacroSuite.exe
endlocal
