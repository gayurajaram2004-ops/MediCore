@echo off
cd /d "C:\Users\bshan\Downloads\gayathri"

start "" cmd /c python app.py
timeout /t 2 >nul
start http://127.0.0.1:5000