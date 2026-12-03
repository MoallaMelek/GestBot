@echo off
REM Client PC GestBot (Windows) : webcam -> Raspberry Pi. Usage : run_pc.bat 192.168.1.50
if "%1"=="" (echo Usage : run_pc.bat ADRESSE_IP_DU_PI & exit /b 1)
cd /d %~dp0\..
python -m gestbot.cli pc --host %1
