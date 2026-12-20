@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title LWH India Conference Tracker V9
where py >nul 2>&1
if not errorlevel 1 (
    set "PY=py -3"
) else (
    where python >nul 2>&1
    if errorlevel 1 goto missing
    set "PY=python"
)
%PY% -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1
if errorlevel 1 goto missing
%PY% -c "import lxml, openpyxl, pypdf" >nul 2>&1
if errorlevel 1 (
    echo Installing required packages (first run only)...
    %PY% -m pip install --user -r requirements.txt
    if errorlevel 1 goto failed
)
echo.
%PY% conference_tracker.py %*
set "RESULT=%ERRORLEVEL%"
echo.
if "%RESULT%"=="0" (
    if /I not "%~1"=="--install-daily" (
        if exist "output\index.html" if exist "output\Conference_List.xlsx" start "" "%~dp0output\Conference_List.xlsx"
    )
    echo Finished.
) else (
    echo No new list was published. The last successful report is retained.
)
pause
exit /b %RESULT%

:missing
echo Install Python 3.10+ from https://www.python.org/downloads/
echo Select Add Python to PATH and run this file again.
pause
exit /b 1

:failed
echo Required packages could not be installed. Check your connection.
pause
exit /b 1
