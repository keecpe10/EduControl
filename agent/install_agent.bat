@echo off
chcp 65001 >nul
REM ============================================================
REM  ติดตั้ง EduControl Agent ให้เปิดเองอัตโนมัติทุกครั้งที่เข้าสู่ระบบ
REM  *** ต้องคลิกขวา -> Run as administrator ***
REM
REM  วางไฟล์นี้ไว้ "ข้างนอก" โฟลเดอร์ EduControlAgent เช่น
REM     D:\ตัวติดตั้ง\install_agent.bat
REM     D:\ตัวติดตั้ง\EduControlAgent\EduControlAgent.exe
REM     D:\ตัวติดตั้ง\EduControlAgent\_internal\...
REM ============================================================
setlocal
set TASK=EduControlAgent
set INSTALL_DIR=%ProgramData%\EduControl
set SRC=%~dp0EduControlAgent

REM --- ตรวจสิทธิ์ Administrator ---
net session >nul 2>&1
if %errorlevel% neq 0 (
  echo [X] กรุณาคลิกขวาที่ไฟล์นี้แล้วเลือก "Run as administrator"
  pause
  exit /b 1
)

REM --- ตรวจว่ามีโฟลเดอร์แพ็กเกจอยู่ข้าง ๆ ---
if not exist "%SRC%\EduControlAgent.exe" (
  echo [X] ไม่พบ EduControlAgent\EduControlAgent.exe
  echo     วางไฟล์นี้ไว้ข้างนอกโฟลเดอร์ EduControlAgent ที่ได้จาก build
  pause
  exit /b 1
)
if not exist "%SRC%\_internal" (
  echo [X] ไม่พบโฟลเดอร์ _internal
  echo     แพ็กเกจไม่สมบูรณ์ กรุณา build ใหม่หรือแตก .zip ให้ครบ
  pause
  exit /b 1
)

REM --- หยุดตัวเดิมก่อน ไม่งั้นไฟล์ถูกล็อกทับไม่ได้ ---
schtasks /End /TN "%TASK%" >nul 2>&1
taskkill /f /im EduControlAgent.exe >nul 2>&1
timeout /t 2 /nobreak >nul

REM --- ก็อปทั้งโฟลเดอร์ไปไว้ที่ถาวร (ล้างของเดิมก่อนกันไฟล์เก่าค้าง) ---
if exist "%INSTALL_DIR%" rmdir /s /q "%INSTALL_DIR%"
mkdir "%INSTALL_DIR%"
xcopy "%SRC%" "%INSTALL_DIR%" /E /I /Y /Q >nul
set EXE=%INSTALL_DIR%\EduControlAgent.exe

if not exist "%EXE%" (
  echo [X] ก็อปไฟล์ไม่สำเร็จ
  pause
  exit /b 1
)

REM --- สร้าง Scheduled Task: รันเมื่อเข้าสู่ระบบ ด้วยสิทธิ์สูงสุด ---
schtasks /Create /TN "%TASK%" /TR "\"%EXE%\"" /SC ONLOGON /RL HIGHEST /F

if %errorlevel%==0 (
  echo.
  echo [OK] ติดตั้งสำเร็จ!
  echo      EduControl Agent จะเปิดเองทุกครั้งที่เข้าสู่ระบบ
  echo      และปิดเองเมื่อ Shutdown/Log off
  echo.
  echo      กำลังเริ่มทำงานเดี๋ยวนี้...
  start "" "%EXE%"
) else (
  echo.
  echo [X] ติดตั้งไม่สำเร็จ
)
pause
