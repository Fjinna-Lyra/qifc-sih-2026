@echo off
REM ==========================================================================
REM  QIFC - start the entire project with one double-click
REM
REM    Backend API (FastAPI)      http://localhost:8000   (docs: /docs)
REM    Main frontend              http://localhost:5174   <- opens in browser
REM    Classic React frontend     http://localhost:5173
REM    Streamlit console          http://localhost:8501
REM
REM  First run sets up .venv (Python 3.12) and the npm packages: a few minutes.
REM  To stop everything: close the four "QIFC" windows.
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
echo   [setup] First run: creating Python 3.12 environment in .venv ...
where uv >nul 2>nul
if %errorlevel%==0 (
  uv venv --python 3.12 .venv || goto :fail_py
  uv pip install --python "%PY%" -r requirements.txt || goto :fail_py
) else (
  py -3.12 -m venv .venv || goto :fail_py
  "%PY%" -m pip install --upgrade pip
  "%PY%" -m pip install -r requirements.txt || goto :fail_py
)
:py_ok

REM ---------- 2. Node packages for both frontends ----------
where npm >nul 2>nul || goto :fail_node
if not exist "%ROOT%frontend-v2\node_modules\vite\dist" (
  echo   [setup] Installing packages: main frontend ...
  pushd "%ROOT%frontend-v2"
  call npm install --no-audit --no-fund || (popd & goto :fail_npm)
  popd
)
REM Classic frontend: "npm ci" installs the exact versions from package-lock.json.
if not exist "%ROOT%frontend\node_modules\vite\dist\node\cli.js" (
  echo   [setup] Installing packages: classic frontend ^(npm ci^) ...
  pushd "%ROOT%frontend"
  call npm ci --no-audit --no-fund || (popd & goto :fail_npm)
  popd
)

REM ---------- 3. Start the four services (skips any already running) ----------
curl -s -o nul http://127.0.0.1:8000/health
if errorlevel 1 (
  echo   [start] Backend API         :8000
  start "QIFC backend :8000" /d "%ROOT%" cmd /k ""%PY%" -m uvicorn backend.app:app --host 127.0.0.1 --port 8000"
) else (echo   [ok]    Backend API already running)

curl -s -o nul http://127.0.0.1:5174
if errorlevel 1 (
  echo   [start] Main frontend       :5174
  start "QIFC frontend :5174" /d "%ROOT%frontend-v2" cmd /k "npm run dev"
) else (echo   [ok]    Main frontend already running)

curl -s -o nul http://127.0.0.1:5173
if errorlevel 1 (
  echo   [start] Classic frontend    :5173
  start "QIFC classic :5173" /d "%ROOT%frontend" cmd /k "npm run dev"
) else (echo   [ok]    Classic frontend already running)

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
curl -s -o nul http://127.0.0.1:5174 || goto :wait

start "" http://localhost:5174
echo.
echo   Ready:
echo     Main frontend        http://localhost:5174   (opened)
echo     Classic frontend     http://localhost:5173
echo     Streamlit console    http://localhost:8501
echo     API + docs           http://localhost:8000/docs
echo.
echo   Close the four QIFC windows to stop everything.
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
