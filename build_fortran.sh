#!/bin/sh
# Build the Fortran solvers.
#   ./build_fortran.sh          -> native binaries for this OS (ply_calc, laminate_calc)
#   ./build_fortran.sh windows  -> Windows .exe files with the MinGW cross-compiler
set -e
cd "$(dirname "$0")"
MODDIR=$(mktemp -d)
if [ "$1" = "windows" ]; then
    FC=x86_64-w64-mingw32-gfortran
    EXT=.exe
else
    FC=gfortran
    EXT=
fi
$FC -O2 -static -J "$MODDIR" -o "ply_calc$EXT" ply.f90 ply_calc.f90
$FC -O2 -static -J "$MODDIR" -o "laminate_calc$EXT" laminate.f90 laminate_calc.f90
$FC -O2 -static -J "$MODDIR" -o "section_calc$EXT" laminate.f90 section.f90 section_calc.f90
$FC -O2 -static -J "$MODDIR" -o "beam_calc$EXT" beam.f90 beam_calc.f90
$FC -O2 -static -J "$MODDIR" -o "plate_calc$EXT" plate.f90 plate_calc.f90
rm -rf "$MODDIR"
echo "Built ply_calc$EXT, laminate_calc$EXT, section_calc$EXT, beam_calc$EXT and plate_calc$EXT"
