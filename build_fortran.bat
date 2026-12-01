@echo off
REM Build the Fortran solvers on Windows (needs gfortran in PATH, e.g. from MSYS2 / MinGW-w64)
cd /d "%~dp0"
gfortran -O2 -static -o ply_calc.exe ply.f90 ply_calc.f90 || goto :error
gfortran -O2 -static -o laminate_calc.exe laminate.f90 laminate_calc.f90 || goto :error
gfortran -O2 -static -o section_calc.exe laminate.f90 section.f90 section_calc.f90 || goto :error
gfortran -O2 -static -o beam_calc.exe beam.f90 beam_calc.f90 || goto :error
del /q *.mod 2>nul
echo Built ply_calc.exe, laminate_calc.exe, section_calc.exe and beam_calc.exe
goto :eof
:error
echo Build failed. Make sure gfortran is installed and in PATH.
pause
