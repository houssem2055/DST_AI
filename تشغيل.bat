@echo off
chcp 65001 >nul 2>nul
cd /d "%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw app.py
    exit /b 0
)
where python >nul 2>nul
if %errorlevel%==0 (
    python app.py
    exit /b %errorlevel%
)
echo [DST_AI] Python 3.10+ غير مثبّت على هذا الجهاز.
echo الرجاء تثبيت Python ثم تشغيل: pip install -r requirements.txt
pause
exit /b 1
