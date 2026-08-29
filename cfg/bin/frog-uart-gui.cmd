@echo off
rem Repo-local wrapper for the FROG FPGA Control Center (Windows).
setlocal
set "HERE=%~dp0"
set "REPO=%HERE%..\.."
if "%FROG_PYTHON%"=="" set "FROG_PYTHON=python"

"%FROG_PYTHON%" "%REPO%\tools\uart_ctrl\uart_gui.py" %*
exit /b %ERRORLEVEL%
