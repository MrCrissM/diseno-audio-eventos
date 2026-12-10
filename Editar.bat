@echo off
rem Abre el editor local del proyecto: doble clic y se abre el navegador. Cierra la ventana (o Ctrl+C) para terminar.
cd /d "%~dp0"
set PYTHONPATH=%~dp0src
set PROYECTO=%~1
if "%PROYECTO%"=="" for %%f in (proyectos\*\*.json) do set PROYECTO=%%f
if "%PROYECTO%"=="" (
  echo No se encontro ningun proyecto en la carpeta proyectos
  pause
  exit /b 1
)
python -m audiodesign editar "%PROYECTO%"
if errorlevel 1 pause
