@echo off
setlocal
cd /d "%~dp0"
title MacroForge launcher

where py >nul 2>nul
if errorlevel 1 (
  echo Python was not found on this computer.
  echo Install Python 3.10 or newer from https://www.python.org/downloads/
  echo In the installer, tick "Add python.exe to PATH", then double-click this file again.
  echo.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo First start: creating a private Python environment...
  py -3 -m venv .venv
  if errorlevel 1 (
    echo Could not create the environment. Is Python 3.10 or newer installed?
    pause
    exit /b 1
  )
)

if not exist ".venv\.macroforge-installed" (
  echo Installing the required packages. This takes a few minutes, only the first time...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo.
    echo The installation failed. Check your internet connection and double-click this file again.
    pause
    exit /b 1
  )
  echo ok> ".venv\.macroforge-installed"
)

".venv\Scripts\python.exe" main.py %*
if errorlevel 1 (
  echo.
  echo MacroForge closed with an error. The message above says why.
  pause
)
