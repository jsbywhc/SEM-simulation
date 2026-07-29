@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 run_local.py %*
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        echo Python 3 was not found. Install Python 3 and try again.
        pause
        exit /b 1
    )
    python run_local.py %*
)

if errorlevel 1 (
    echo.
    echo The local server did not start successfully.
    pause
)
