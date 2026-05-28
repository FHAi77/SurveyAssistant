@echo off
chcp 65001 >nul
echo Stopping Survey Assistant services...

for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":7898" ^| findstr "LISTENING"') do (
    echo Killing PID %%a
    taskkill /F /PID %%a >nul 2>&1
)

echo All services on port 7898 stopped.
