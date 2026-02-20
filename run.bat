@echo off
cd /d "%~dp0"
call venv\Scripts\activate
daphne -b 0.0.0.0 -p 8900 config.asgi:application
