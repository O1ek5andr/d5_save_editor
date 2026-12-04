@echo off
setlocal
pushd "%~dp0.."
python -m d5_save_editor.app
set "exit_code=%ERRORLEVEL%"
popd
if not "%exit_code%"=="0" (
    echo.
    echo The editor did not start. Check that Python 3.10 or newer is installed and on PATH.
    pause
)
exit /b %exit_code%
