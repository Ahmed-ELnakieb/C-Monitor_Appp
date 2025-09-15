@echo off
echo Installing required dependencies...
pip install -r requirements.txt

echo.
echo Starting Application Monitor...
start /b pythonw app.py