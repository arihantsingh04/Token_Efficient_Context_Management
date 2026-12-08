@echo off
REM ---------------------------------------------------------------------------
REM  Repo Context Middleware - one-click demo launcher (Windows)
REM  Double-click this file. It starts the app and opens it in your browser.
REM  Keep the black window open during the demo; close it to stop the app.
REM ---------------------------------------------------------------------------
title Repo Context Middleware - demo (close this window to stop)
cd /d "%~dp0"

REM On the main laptop the model cache lives on D: because C: is nearly full.
if exist "D:\hf_cache" set "HF_HOME=D:\hf_cache"

REM ---- first run only: install the Python packages ---------------------------
if exist "backend\venv\Scripts\python.exe" goto installed
echo.
echo  First run on this computer: installing the app.
echo  This needs internet and takes about 10 to 20 minutes. Please wait...
echo.
where python >nul 2>nul
if errorlevel 1 goto nopython
python -m venv backend\venv
if errorlevel 1 goto failed
backend\venv\Scripts\python.exe -m pip install --upgrade pip
backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if errorlevel 1 goto failed
:installed

if not exist "frontend\build\index.html" goto nobuild

REM ---- already running? then just open the page ------------------------------
powershell -NoProfile -Command "try { Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8000/ -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if not errorlevel 1 goto alreadyrunning

REM ---- open the browser as soon as the server answers ------------------------
if not defined NO_BROWSER start "" /min powershell -NoProfile -WindowStyle Hidden -Command "for ($i = 0; $i -lt 600; $i++) { try { Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8000/ -TimeoutSec 2 | Out-Null; Start-Process 'http://127.0.0.1:8000/app/'; break } catch { Start-Sleep -Seconds 1 } }"

echo.
echo  ================================================================
echo   Starting the app. Your browser opens by itself in a moment.
echo   Address:  http://127.0.0.1:8000/app/
echo   Keep this window open. Close it when the demo is over.
echo  ================================================================
echo.
cd backend
venv\Scripts\python.exe main.py
echo.
echo  The app has stopped.
pause
exit /b 0

:alreadyrunning
echo The app is already running. Opening it in the browser...
if not defined NO_BROWSER start "" "http://127.0.0.1:8000/app/"
exit /b 0

:nopython
echo.
echo  Python is not installed on this computer.
echo  1. Download Python 3.11 or newer from https://www.python.org/downloads/
echo  2. In the installer, tick "Add python.exe to PATH".
echo  3. Double-click START_DEMO.bat again.
echo.
pause
exit /b 1

:nobuild
echo.
echo  The web page files are missing: frontend\build was not found.
echo  Get the latest copy of the project from GitHub and try again.
echo.
pause
exit /b 1

:failed
echo.
echo  Installation failed. Check the internet connection, then delete the
echo  folder backend\venv and double-click START_DEMO.bat again.
echo.
pause
exit /b 1
