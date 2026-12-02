@echo off
REM Build the Windows package of Composite Wing Lab (folder dist\CompositeWingLab).
REM Needs Python 3.10+ (python.org). Run from anywhere: packaging\build_windows.bat
cd /d "%~dp0\.."
python -m pip install -r requirements.txt pyinstaller || goto :error
python -m PyInstaller --noconfirm packaging\CompositeWingLab.spec || goto :error
start /wait "" dist\CompositeWingLab\CompositeWingLab.exe --selftest dist\selftest.txt
type dist\selftest.txt
echo.
echo Package: dist\CompositeWingLab\CompositeWingLab.exe  (copy the whole CompositeWingLab folder)
goto :eof
:error
echo Build failed.
pause
