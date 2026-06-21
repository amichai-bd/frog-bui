@echo off
rem Repo-local bootstrap wrapper for the FROG builder entrypoint (Windows).
rem Only the `-host_check` action is implemented at this bootstrap stage
rem (issue 05). Later builder issues own the remaining actions.
setlocal
set "HERE=%~dp0"
set "REPO=%HERE%..\.."
if "%FROG_PYTHON%"=="" set "FROG_PYTHON=python"

if "%~1"=="" (
    echo usage: frog-build -host_check [-tag ^<tag^>] [-json] [-dry_run] 1>&2
    echo frog-build: no action given 1>&2
    exit /b 2
)

if /I "%~1"=="-host_check" goto hostcheck
if /I "%~1"=="--host-check" goto hostcheck

echo frog-build: action '%~1' is not implemented at the bootstrap stage. 1>&2
echo frog-build: only '-host_check' is available until later builder issues land. 1>&2
exit /b 2

:hostcheck
rem host_check.py accepts -host_check as a no-op, so pass all args through.
"%FROG_PYTHON%" "%REPO%\tools\ci_check\host_check.py" %*
exit /b %ERRORLEVEL%
