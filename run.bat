@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 setup_and_run.py
) else (
    python setup_and_run.py
)
if errorlevel 1 (
    echo.
    echo MediOptima could not start. Read the error above, then press any key to close.
    pause >nul
)
endlocal
