@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ==========================================
echo Starting Survey Assistant Development Mode
echo ==========================================
echo.

:: Start Vite dev server in background (same terminal)
echo [1/2] Starting Vite dev server...
start /b "" cmd /c "cd /d "%~dp0vue-frontend" && npm run dev"

:: Wait for Vite to start
echo [2/2] Waiting for Vite server (5 seconds)...
timeout /t 5 /nobreak >nul

:: Start Electron (blocks)
echo Starting Electron...
npm run electron:dev
