@echo off
rem Runs the WingStruct / ANSYS comparison models with MAPDL 2023 R1 (batch mode, no GUI).
rem Results: *.txt files in this folder (send them back), the MAPDL output in *.out.
setlocal
cd /d "%~dp0"
set "MAPDL=%ANSYS231_DIR%\bin\winx64\MAPDL.exe"
if not exist "%MAPDL%" set "MAPDL=C:\Program Files\ANSYS Inc\v231\ansys\bin\winx64\MAPDL.exe"
if not exist "%MAPDL%" (
  echo MAPDL.exe not found. Edit the MAPDL line of this file.
  pause
  exit /b 1
)
for %%J in (uav sec_root sec_mid sec_tip fin) do (
  echo Running %%J ...
  "%MAPDL%" -b -np 2 -dir "%~dp0." -j %%J -i "%~dp0%%J.inp" -o "%~dp0%%J.out"
  if exist "%~dp0%%J.rst" del "%~dp0%%J.rst"
)
echo All done.
pause
