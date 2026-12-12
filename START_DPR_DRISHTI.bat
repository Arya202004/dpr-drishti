@echo off
cd /d "%~dp0"
echo Stopping any older DPR Drishti server on port 8080...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8080 ^| findstr LISTENING') do taskkill /F /PID %%a >nul 2>&1
echo Starting DPR Drishti at http://localhost:8080 (keep this window open)
echo Set GEMINI_API_KEY in your environment for optional AI explanations; everything else works without it.
start "" http://localhost:8080
python -m server.app || py -m server.app
pause
