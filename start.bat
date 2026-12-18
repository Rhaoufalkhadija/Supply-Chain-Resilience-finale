@echo off
title SupplyChain Intelligence
cd /d "%~dp0"
echo ============================================================
echo   SupplyChain Intelligence - Demarrage (application complete)
echo ============================================================
echo.

if not exist ".env" (
    echo [INFO] Creation de .env a partir de .env.example...
    copy ".env.example" ".env" >nul
)

if exist ".venv\Scripts\activate.bat" call ".venv\Scripts\activate.bat"

python -c "import flask, flask_cors, simpy, langgraph" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Installation des dependances Python ^(premiere execution^)...
    python -m pip install -r backend\requirements.txt
    if errorlevel 1 (
        echo [ERREUR] Installation impossible. Verifiez Python 3.10+ et votre connexion Internet.
        pause
        exit /b 1
    )
)

if not exist "frontend\dist\index.html" (
    where npm >nul 2>&1
    if errorlevel 1 (
        echo [ERREUR] Interface non construite et Node.js absent. Installez Node.js 18+ puis relancez.
        pause
        exit /b 1
    )
    echo [INFO] Construction de l'interface React ^(premiere execution^)...
    pushd frontend
    call npm install
    call npm run build
    popd
)

echo.
echo Application disponible sur : http://127.0.0.1:5000
echo ^(Ctrl+C pour arreter le serveur^)
echo.
start "" "http://127.0.0.1:5000"
python backend\run.py
pause
