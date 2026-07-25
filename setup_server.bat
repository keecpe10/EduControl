@echo off
chcp 65001 >nul
echo ============================================
echo   ตั้งค่า EduControl Server (ทำครั้งเดียว)
echo ============================================
echo ต้องติดตั้ง Python และ Node.js บนเครื่องนี้ก่อน
echo.

echo [1/3] ติดตั้ง Backend (Python)...
cd /d "%~dp0backend"
python -m venv venv
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
python seed.py
if errorlevel 1 goto error

echo.
echo [2/3] Build หน้าเว็บ (Frontend)...
cd /d "%~dp0frontend"
call npm install
call npm run build
if errorlevel 1 goto error

echo.
echo ============================================
echo   [3/3] เสร็จสิ้น! เปิดใช้งานด้วย start_server.bat
echo ============================================
pause
exit /b 0

:error
echo.
echo [X] เกิดข้อผิดพลาด ตรวจสอบว่าติดตั้ง Python และ Node.js แล้ว
pause
exit /b 1
