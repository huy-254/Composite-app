@echo off
REM Build the Windows packages: three independent folders dist\CompositeWingLab, dist\CompositeLab,
REM dist\WingStructureLab (each runs on its own).
REM Needs Python 3.10+ (python.org). Run from anywhere: packaging\build_windows.bat
cd /d "%~dp0\.."
python -m pip install -r requirements.txt pyinstaller || goto :error
python -m PyInstaller --noconfirm packaging\CompositeWingLab.spec || goto :error
start /wait "" dist\CompositeWingLab\CompositeWingLab.exe --selftest dist\selftest.txt
type dist\selftest.txt
echo.
echo Packages (copy a whole folder; each one is independent):
echo   dist\CompositeWingLab\CompositeWingLab.exe  full program
echo   dist\CompositeLab\CompositeLab.exe          plies and laminates
echo   dist\WingStructureLab\WingStructureLab.exe  wing structure
goto :eof
:error
echo Build failed.
pause
