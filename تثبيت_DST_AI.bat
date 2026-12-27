@echo off
chcp 65001 >nul 2>nul
cd /d "%~dp0"
echo ==================================================
echo   DST_AI v2.0 - مثبّت البرنامج الشامل بضغطة زر
echo ==================================================
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [DST_AI] Python غير مثبّت — جاري تثبيت Python 3.12 تلقائياً عبر winget...
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    if %errorlevel% neq 0 (
        echo تعذر تثبيت Python تلقائياً. الرجاء تثبيت Python 3.10+ من python.org ثم إعادة تشغيل هذا الملف.
        pause
        exit /b 1
    )
)
python installer\setup_gui.py
if %errorlevel% neq 0 (
    echo حدث خطأ أثناء التثبيت — جاري التشغيل بالوضع النصي...
    python installer\install_core.py --silent
    pause
)
