@echo off
python -B -X utf8 "%~dp0open.py" %*
if errorlevel 1 pause
