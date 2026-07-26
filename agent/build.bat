@echo off
chcp 65001 >nul
echo ============================================
echo   Building EduControl Agent (onedir + zip)
echo ============================================
echo.
echo หมายเหตุ: ใช้ --onedir ไม่ใช่ --onefile
echo   onefile จะแตกไฟล์ทั้งหมดลง %%TEMP%%\_MEIxxxx ทุกครั้งที่เปิดโปรแกรม
echo   ถ้าแอนติไวรัส ดิสก์เต็ม หรือสิทธิ์ Temp ขวางแม้แต่นิดเดียว จะขึ้น
echo   "failed to load Python DLL" ทั้งที่ไฟล์สมบูรณ์ดี
echo   onedir ไม่แตกไฟล์ลง Temp เลย เปิดเร็วกว่าและเสถียรกว่ามาก
echo.

python -m pip install --upgrade pip
pip install -r requirements.txt

rmdir /s /q dist 2>nul
rmdir /s /q build 2>nul

pyinstaller --noconfirm --onedir --noconsole --name EduControlAgent ^
  --hidden-import pystray._win32 ^
  --hidden-import engineio.async_drivers.threading ^
  --hidden-import PIL._tkinter_finder ^
  main.py

if not exist "dist\EduControlAgent\EduControlAgent.exe" (
  echo.
  echo [X] build ไม่สำเร็จ ไม่พบ dist\EduControlAgent\EduControlAgent.exe
  pause
  exit /b 1
)

echo.
echo กำลังบีบอัดเป็น .zip สำหรับวางที่ backend\agent_dist\ ...
powershell -NoProfile -Command ^
  "Compress-Archive -Path 'dist\EduControlAgent\*' -DestinationPath 'dist\EduControlAgent.zip' -Force"

if not exist "dist\EduControlAgent.zip" (
  echo [X] บีบอัดไม่สำเร็จ
  pause
  exit /b 1
)

echo.
echo ============================================
echo   เสร็จแล้ว
echo ============================================
echo   โฟลเดอร์สำหรับติดตั้งเครื่องแรก : dist\EduControlAgent\
echo   ไฟล์สำหรับให้เครื่องอื่นอัปเดต  : dist\EduControlAgent.zip
echo.
echo   ขั้นตอนต่อไป:
echo     1. ก๊อป dist\EduControlAgent.zip ไปวางที่ backend\agent_dist\
echo     2. แก้ backend\agent_dist\version.txt ให้ตรงกับ agent\version.py
echo        *** ถ้าสองค่านี้ไม่ตรงกัน ปุ่มอัปเดตจะขึ้นค้างไม่หาย ***
echo.
pause
