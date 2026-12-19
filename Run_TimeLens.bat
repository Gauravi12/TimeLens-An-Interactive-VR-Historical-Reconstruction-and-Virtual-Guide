@echo off
setlocal
cd /d "%~dp0"

set "GODOT_EXE=..\Godot_v4.7.2-stable_win64.exe"
if not exist "%GODOT_EXE%" (
    echo [ERROR] Godot executable not found at:
    echo         "%CD%\..\Godot_v4.7.2-stable_win64.exe"
    pause
    exit /b 1
)

echo ===================================================
echo   TimeLens - Taj Mahal VR (Godot 4 + OpenXR + Python)
echo ===================================================
echo.

where python >nul 2>&1
if %errorlevel%==0 (
    echo [1/2] Starting Python FastAPI backend on http://127.0.0.1:8765 ...
    powershell -NoProfile -Command "Start-Process -FilePath 'python' -ArgumentList '-m','uvicorn','backend.python.server:app','--host','127.0.0.1','--port','8765' -WorkingDirectory '%CD%' -WindowStyle Minimized" >nul 2>&1
    ping -n 3 127.0.0.1 >nul
) else (
    echo [1/2] Python not found in PATH; Godot will use its offline tour catalog.
)

echo [2/2] Launching TimeLens in Godot 4.7.2 (OpenXR auto-detect, Desktop fallback)...
"%GODOT_EXE%" --path . %*
set "APP_EXIT=%errorlevel%"

echo.
echo Stopping TimeLens Python Backend (if running)...
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*backend.python.server:app*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1

endlocal & exit /b %APP_EXIT%
