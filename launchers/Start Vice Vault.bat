@echo off
rem Vice Vault - a modified version of Save Garage. Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
rem Starts Vice Vault and opens it in your browser (http://127.0.0.1:8423). Keep this window open while you use it.
setlocal
title Vice Vault
cd /d "%~dp0app" || (echo Vice Vault's app folder is missing. & pause & exit /b 1)

set "PY=%~dp0app\python\python.exe"
set "SG_PY=%LOCALAPPDATA%\Programs\Save Garage\app\python"

rem 1. Vice Vault's own Python runtime (app\python)
if exist "%PY%" goto run

rem 2. First start: copy the Python runtime that Save Garage installed, so Vice Vault has its own from now on
if not exist "%SG_PY%\python.exe" goto system
echo First start: copying a Python runtime for Vice Vault from your Save Garage install...
xcopy "%SG_PY%" "%~dp0app\python\" /E /I /Q /Y >nul
if exist "%PY%" goto run

:system
rem 3. Python installed on this PC: a virtual environment in app\.venv, made once
set "PY=%~dp0app\.venv\Scripts\python.exe"
if exist "%PY%" goto run
echo Setting up Python for Vice Vault (first start only)...
where py >nul 2>nul && (py -3 -m venv "%~dp0app\.venv") || (python -m venv "%~dp0app\.venv")
if not exist "%PY%" (
  echo.
  echo Vice Vault needs Python 3.11 or newer. Install it from python.org, or install Save Garage, then start this again.
  pause
  exit /b 1
)
"%PY%" -m pip install --disable-pip-version-check -q -r "%~dp0app\requirements.txt" || (echo Couldn't install Vice Vault's Python packages. & pause & exit /b 1)

:run
echo Vice Vault is starting. Your browser opens it in a moment. Keep this window open while you use it.
"%PY%" "%~dp0app\engine\main.py" --open %*
if errorlevel 1 (
  echo.
  echo Vice Vault stopped with an error. The details are above.
  pause
)
endlocal
