@echo off
setlocal
cd /d "%~dp0"
if not defined RMS_PYTHON set "RMS_PYTHON=.venv\Scripts\python.exe"
set "PYTHONHASHSEED=0"
set "SOURCE_DATE_EPOCH=1797033600"
set "PY=build\release-env\Scripts\python.exe"
"%RMS_PYTHON%" -m venv build\release-env || exit /b 1
"%PY%" -m pip install --force-reinstall --only-binary=:all: --require-hashes -r requirements.txt || exit /b 1
"%PY%" -m pip check || exit /b 1
"%PY%" -m unittest discover -s tests -v || exit /b 1
"%PY%" release.py || exit /b 1
endlocal
