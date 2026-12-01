@echo off
REM Composite Wing Lab
REM Chay chuong trinh Composite Wing Lab

cd /d "%~dp0"
python app.py

if errorlevel 1 (
    echo Error: Could not run app.py
    echo Make sure Python is installed and in PATH
    echo Or run: python app.py
    pause
)
