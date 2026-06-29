@echo off
rem Repo-local wrapper for the FROG Python builder entrypoint (Windows).
setlocal
set "HERE=%~dp0"
set "REPO=%HERE%..\.."
if "%FROG_PYTHON%"=="" set "FROG_PYTHON=python"

"%FROG_PYTHON%" "%REPO%\tools\build\frog_builder.py" %*
exit /b %ERRORLEVEL%
