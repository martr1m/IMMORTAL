@echo off
cd /d "%~dp0"
echo Starting IMMORTAL local dashboard...
echo If Python is not installed, install Python 3 from python.org and check "Add python.exe to PATH".
py -3 server.py
if errorlevel 1 python server.py
pause
