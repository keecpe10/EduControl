@echo off
chcp 65001 >nul
REM ============================================================
REM  ถอนการติดตั้ง EduControl Agent (หยุดเปิดเองอัตโนมัติ)
REM  *** ต้องคลิกขวา -> Run as administrator ***
REM ============================================================
setlocal
set TASK=EduControlAgent
set INSTALL_DIR=%ProgramData%\EduControl

net session >nul 2>&1
if %errorlevel% neq 0 (
  echo [X] กรุณาคลิกขวาที่ไฟล์นี้แล้วเลือก "Run as administrator"
  pause
  exit /b 1
)

REM --- หยุดโปรเซสที่กำลังทำงาน ---
taskkill /IM EduControlAgent.exe /F >nul 2>&1

REM --- ลบ Scheduled Task ---
schtasks /Delete /TN "%TASK%" /F >nul 2>&1

REM --- ลบโฟลเดอร์ที่ติดตั้งไว้ทั้งหมด ---
REM     แพ็กเกจเป็นแบบ onedir จึงต้องลบทั้งโฟลเดอร์ ไม่ใช่แค่ไฟล์ .exe
REM     ไม่งั้นโฟลเดอร์ _internal จะค้างอยู่หลายสิบ MB
timeout /t 2 /nobreak >nul
if exist "%INSTALL_DIR%" rmdir /s /q "%INSTALL_DIR%" >nul 2>&1
if exist "%INSTALL_DIR%_old" rmdir /s /q "%INSTALL_DIR%_old" >nul 2>&1

if exist "%INSTALL_DIR%" (
  echo.
  echo [!] ลบโฟลเดอร์ไม่หมด อาจมีไฟล์ถูกใช้งานอยู่
  echo     ลองรีสตาร์ทเครื่องแล้วรันไฟล์นี้อีกครั้ง
) else (
  echo.
  echo [OK] ถอนการติดตั้งเรียบร้อย EduControl Agent จะไม่เปิดเองอีก
)
pause
