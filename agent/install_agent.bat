@echo off
chcp 65001 >nul
REM ============================================================
REM  ติดตั้ง EduControl Agent ให้เปิดเองอัตโนมัติทุกครั้งที่เข้าสู่ระบบ
REM  *** ต้องคลิกขวา -> Run as administrator ***
REM ============================================================
setlocal
set TASK=EduControlAgent
set INSTALL_DIR=%ProgramData%\EduControl
set SRC=%~dp0EduControlAgent.exe

REM --- ตรวจสิทธิ์ Administrator ---
net session >nul 2>&1
if %errorlevel% neq 0 (
  echo [X] กรุณาคลิกขวาที่ไฟล์นี้แล้วเลือก "Run as administrator"
  pause
  exit /b 1
)

REM --- ตรวจว่ามีไฟล์ exe อยู่ข้าง ๆ ---
if not exist "%SRC%" (
  echo [X] ไม่พบไฟล์ EduControlAgent.exe
  echo     กรุณาวาง install_agent.bat ไว้โฟลเดอร์เดียวกับ EduControlAgent.exe
  pause
  exit /b 1
)

REM --- ก็อปไฟล์ไปไว้ที่ถาวร ---
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
copy /Y "%SRC%" "%INSTALL_DIR%\EduControlAgent.exe" >nul
set EXE=%INSTALL_DIR%\EduControlAgent.exe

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
