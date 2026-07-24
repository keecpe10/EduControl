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

REM --- ลบไฟล์ที่ติดตั้งไว้ ---
if exist "%INSTALL_DIR%\EduControlAgent.exe" del /F /Q "%INSTALL_DIR%\EduControlAgent.exe" >nul 2>&1

echo.
echo [OK] ถอนการติดตั้งเรียบร้อย EduControl Agent จะไม่เปิดเองอีก
pause
