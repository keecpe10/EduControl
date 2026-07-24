@echo off
chcp 65001 >nul
echo ============================================
echo   Building EduControl Agent (.exe)
echo ============================================

python -m pip install --upgrade pip
pip install -r requirements.txt

pyinstaller --noconfirm --onefile --noconsole --name EduControlAgent --hidden-import pystray._win32 --hidden-import engineio.async_drivers.threading --hidden-import PIL._tkinter_finder main.py

echo.
echo ============================================
echo   Done!  ->  dist\EduControlAgent.exe
echo ============================================
pause
