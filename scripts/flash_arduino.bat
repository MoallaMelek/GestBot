@echo off
REM Compilation + téléversement du firmware avec arduino-cli. Usage : scripts\flash_arduino.bat COM3
if "%1"=="" (echo Usage : flash_arduino.bat COM3 & exit /b 1)
cd /d %~dp0\..
arduino-cli core update-index || exit /b 1
arduino-cli core install arduino:avr || exit /b 1
python -m gestbot.cli firmware sync || exit /b 1
python -m gestbot.cli firmware compile || exit /b 1
python -m gestbot.cli firmware upload --port %1
