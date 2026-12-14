@echo off
REM Build the Windows packages: three independent folders dist\AeroCompStudio, dist\LamiCalc,
REM dist\WingStruct (each runs on its own).
REM Needs Python 3.10+ (python.org). Run from anywhere: packaging\build_windows.bat
cd /d "%~dp0\.."
python -m pip install -r requirements.txt pyinstaller || goto :error
python -m PyInstaller --noconfirm packaging\CompositeWingLab.spec || goto :error
start /wait "" dist\AeroCompStudio\AeroCompStudio.exe --selftest dist\selftest.txt
type dist\selftest.txt
echo.
echo Packages (copy a whole folder; each one is independent):
echo   dist\AeroCompStudio\AeroCompStudio.exe  full program
echo   dist\LamiCalc\LamiCalc.exe              plies and laminates
echo   dist\WingStruct\WingStruct.exe          wing structure
goto :eof
:error
echo Build failed.
pause
