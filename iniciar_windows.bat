@echo off
cd /d "%~dp0"
python iniciar_samuel.py
if errorlevel 1 (
 echo.
 echo Nao foi possivel iniciar. Verifique README.md e instale as dependencias.
 pause
)
