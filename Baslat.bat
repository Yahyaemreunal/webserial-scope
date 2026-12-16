@echo off
title WebSerial Scope - ESP32/Arduino Canli Osiloskop
cd /d "%~dp0"
python app.py --port 8132
pause
