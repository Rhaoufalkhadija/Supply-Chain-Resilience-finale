@echo off
title SupplyChain Intelligence - Mode developpement
cd /d "%~dp0"
echo ============================================================
echo   Mode developpement : backend Flask + frontend React (Vite)
echo ============================================================
echo.

if not exist ".env" copy ".env.example" ".env" >nul

if not exist "frontend\node_modules" (
    echo [INFO] Installation des dependances du frontend...
    pushd frontend
    call npm install
    popd
)

echo [1/2] Lancement du backend Flask (http://127.0.0.1:5000)...
start "SupplyChain Backend (Flask)" cmd /k "cd /d "%~dp0" && if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat && python backend/run.py"

timeout /t 3 /nobreak >nul

echo [2/2] Lancement du frontend React Vite (http://127.0.0.1:5173)...
start "SupplyChain Frontend (Vite)" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo.
echo   - Frontend : http://127.0.0.1:5173
echo   - API REST : http://127.0.0.1:5000/api/health
echo.
pause
