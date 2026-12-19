@echo off
REM ==========================================================================
REM  QIFC - start the entire project with one double-click
REM
REM    Backend API (FastAPI)      http://localhost:8000   (docs: /docs)
REM    Main frontend              http://localhost:5174   <- opens in browser
REM                               (pre-built copy also at http://localhost:8000,
REM                                used automatically if Node/Vite can't run)
REM    Streamlit console          http://localhost:8501
REM
REM  First run sets up .venv (Python 3.12) and the npm packages: a few minutes.
REM  To stop everything: close the three "QIFC" windows.
REM ==========================================================================
setlocal EnableExtensions
title QIFC - project launcher
cd /d "%~dp0"
set "ROOT=%~dp0"
set "PY=%ROOT%.venv\Scripts\python.exe"

echo.
echo   Q I F C  //  Fleet Intelligence  -  starting the full project
echo   -------------------------------------------------------------
echo.

REM ---------- 1. Python environment ----------
if exist "%PY%" goto :py_ok
echo   [setup] First run: creating Python environment in .venv ...
where uv >nul 2>nul
if %errorlevel%==0 (
  uv venv --python 3.12 .venv || goto :fail_py
  uv pip install --python "%PY%" -r requirements.txt || goto :fail_py
) else (
  py -m venv .venv || goto :fail_py
  "%PY%" -m pip install --upgrade pip
  "%PY%" -m pip install -r requirements.txt || goto :fail_py
)
:py_ok

REM ---------- 2. Node packages for main frontend ----------
REM Without Node the backend still serves the pre-built main frontend at :8000.
set "NONODE="
set "UI=http://localhost:5174"
where npm >nul 2>nul || goto :no_node
if not exist "%ROOT%frontend-v2\node_modules\vite\dist" (
  echo   [setup] Installing packages: main frontend ...
  pushd "%ROOT%frontend-v2"
  call npm install --no-audit --no-fund || (popd & goto :fail_npm)
  popd
)
goto :node_done

:no_node
echo   [info]  Node.js not found: the main frontend will be served by the backend at :8000.
set "NONODE=1"
set "UI=http://localhost:8000"
:node_done

REM ---------- 3. Start the three services (skips any already running) ----------
curl -s -o nul http://127.0.0.1:8000/health
if errorlevel 1 (
  echo   [start] Backend API         :8000
  start "QIFC backend :8000" /d "%ROOT%" cmd /k ""%PY%" -m uvicorn backend.app:app --host 127.0.0.1 --port 8000"
) else (echo   [ok]    Backend API already running)

if defined NONODE goto :skip_vite
curl -s -o nul http://127.0.0.1:5174
if errorlevel 1 (
  echo   [start] Main frontend       :5174
  start "QIFC frontend :5174" /d "%ROOT%frontend-v2" cmd /k "npm run dev"
) else (echo   [ok]    Main frontend already running)
:skip_vite

curl -s -o nul http://127.0.0.1:8501
if errorlevel 1 (
  echo   [start] Streamlit console   :8501
  start "QIFC streamlit :8501" /d "%ROOT%" cmd /k ""%PY%" -m streamlit run streamlit_app/app.py --server.port 8501 --server.headless true"
) else (echo   [ok]    Streamlit console already running)

REM ---------- 4. Wait for backend + main frontend, then open the browser ----------
echo   [wait]  Waiting for the backend and the main frontend ...
set /a tries=0
:wait
set /a tries+=1
if %tries% gtr 150 goto :timeout
timeout /t 1 /nobreak >nul
curl -s -o nul http://127.0.0.1:8000/health || goto :wait
if defined NONODE goto :ready
curl -s -o nul http://127.0.0.1:5174 && goto :ready
REM Vite can be blocked (e.g. Windows Application Control). After ~60 s with the
REM backend up, fall back to the pre-built frontend the backend serves at :8000.
if %tries% lss 60 goto :wait
echo   [info]  The Vite dev server on :5174 did not start; using the pre-built frontend on :8000.
set "UI=http://localhost:8000"

:ready
start "" %UI%
echo.
echo   Ready:
echo     Main frontend        %UI%   (opened)
echo     Streamlit console    http://localhost:8501
echo     API + docs           http://localhost:8000/docs
echo.
echo   Close the three QIFC windows to stop everything.
timeout /t 8 >nul
exit /b 0

:timeout
echo.
echo   [!] The backend or main frontend did not come up within 2.5 minutes.
echo       Check the QIFC windows for errors.
pause
exit /b 1

:fail_py
echo.
echo   [!] Could not set up Python. Install Python 3.12 (python.org) or uv, then run again.
echo       If a half-created .venv folder exists, delete it first.
pause
exit /b 1

:fail_node
echo.
echo   [!] Node.js was not found. Install it from https://nodejs.org and run again.
pause
exit /b 1

:fail_npm
echo.
echo   [!] npm install failed. See the messages above.
pause
exit /b 1
