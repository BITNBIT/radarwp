@echo off
setlocal
chcp 65001 >nul
title RadarWP
set "RADARWP_PAUSA=1"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -I -B "%~dp0radarwp.py" %*
  goto :eof
)
where python >nul 2>nul
if not errorlevel 1 (
  python -I -B "%~dp0radarwp.py" %*
  goto :eof
)
echo.
echo  RadarWP ha bisogno di Python (gratuito).
echo  Si apre la pagina di download: installalo, poi riapri RadarWP.cmd.
echo  Non vuoi installare niente? Usa il plugin WordPress: vedi README.
start "" "https://www.python.org/downloads/windows/"
pause
