@echo off
rem Beginner-friendly Windows launcher for the FROG FPGA Control Center.
setlocal
title FROG FPGA Control Center
set "FROG_REPO=%~dp0"

call "%FROG_REPO%cfg\bin\frog-uart-gui.cmd" %*
set "FROG_GUI_EXIT=%ERRORLEVEL%"

if not "%FROG_GUI_EXIT%"=="0" (
  echo.
  echo FROG FPGA Control Center could not start ^(exit code %FROG_GUI_EXIT%^).
  echo Check that Python 3 is installed, then run:
  echo   python -m pip install -r "%FROG_REPO%tools\uart_ctrl\requirements.txt"
  if not defined FROG_GUI_NO_PAUSE pause
)

exit /b %FROG_GUI_EXIT%
