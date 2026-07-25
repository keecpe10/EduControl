@echo off
chcp 65001 >nul
echo ============================================
echo   เปิด EduControl Server
echo ============================================
echo Dashboard: http://localhost:5001
echo (ปิดเซิร์ฟเวอร์ = ปิดหน้าต่างนี้ หรือกด Ctrl+C)
echo.

cd /d "%~dp0backend"

:: เปิดเบราว์เซอร์อัตโนมัติหลังเซิร์ฟเวอร์เริ่ม (หน่วง 4 วิ)
start "" cmd /c "timeout /t 4 >nul & start http://localhost:5001"

:: รันเซิร์ฟเวอร์
call venv\Scripts\activate.bat
python app.py

pause
