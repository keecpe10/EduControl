@echo off
chcp 65001 >nul
echo ============================================
echo   Build EduControl Server เป็น .exe เดียว
echo   (ต้องมี Python + Node.js บนเครื่อง build)
echo ============================================

echo [1/3] Build หน้าเว็บ...
cd /d "%~dp0frontend"
call npm install
call npm run build

echo [2/3] ติดตั้ง dependencies...
cd /d "%~dp0"
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
python -m pip install pyinstaller

echo [3/3] แพ็กเป็น .exe...
pyinstaller --noconfirm --onefile --name EduControlServer --paths backend --add-data "frontend/dist;frontend_dist" --collect-all sqlalchemy --collect-all psycopg --collect-all psycopg_binary --hidden-import engineio.async_drivers.threading --hidden-import simple_websocket backend\app.py

echo.
echo เสร็จแล้ว -^> dist\EduControlServer.exe
pause
