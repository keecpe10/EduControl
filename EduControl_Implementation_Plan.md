# EduControl Implementation Plan

## Overview
EduControl เป็นระบบบริหารและควบคุมห้องคอมพิวเตอร์แบบ Hybrid (Web Application + Windows Agent)

## Architecture
- Web Dashboard: React + TypeScript + Tailwind CSS
- Backend: Flask + PostgreSQL + Socket.IO
- Windows Agent: Python Windows Service
- Communication: HTTPS + WebSocket

## Modules
### 1. Authentication
- ครู (RBAC)
- นักเรียน Login ด้วยเลขประจำตัวนักเรียน
- รหัสผ่านเริ่มต้น = วันเดือนปีเกิด รูปแบบ ววดดปปปป (ปี พ.ศ.)
- เชื่อมฐานข้อมูล EduCloud
- บันทึก Login/Logout/Session
- ล็อกชั่วคราวเมื่อใส่รหัสผิดหลายครั้ง

### 2. Dashboard
- สถานะออนไลน์
- CPU/RAM
- IP
- ผู้ใช้งานปัจจุบัน
- เวลาเปิดเครื่อง
- แผนผังห้องเรียน (Seat Mapping)

### 3. Computer Control
- Shutdown
- Restart
- Logoff
- Lock Screen
- Wake-on-LAN
- Remote Command
- Remote PowerShell

### 4. Classroom Control
- Broadcast Message
- Lock ทุกเครื่อง ("กรุณามองหน้าครู")
- Unlock
- เปิดเว็บไซต์ทุกเครื่องพร้อมกัน
- เปิดเฉพาะห้อง/เฉพาะเครื่อง
- เลือก Browser (Brave/Edge/Chrome)
- Full Screen
- ปิดแท็บเดิม
- Website Presets (Code.org, Scratch, Canva, Google Classroom, Kahoot, ChatGPT)
- Synchronize Browser
- Lock URL
- Return to Lesson

### 5. Usage Policies
- เปิด/ปิด USB
- CMD
- PowerShell
- Registry
- Control Panel
- Settings
- Task Manager
- Run
- File Explorer
- Microsoft Store
- Firewall
- Internet
- Website Whitelist
- Program Whitelist

### 6. Temporary Admin
- อนุญาตติดตั้งโปรแกรมชั่วคราว
- กำหนดเวลา 15/30/60 นาที
- หมดเวลาเรียกคืนสิทธิ์อัตโนมัติ

### 7. Monitoring
- Screenshot
- Remote View
- Remote Control
- Inventory Hardware
- Inventory Software

### 8. Reports
- Login/Logout
- เวลาใช้งาน
- ประวัติคำสั่ง
- ประวัติการเปิดเว็บไซต์
- Audit Log

## Database
users
roles
students
classrooms
computers
computer_status
computer_sessions
computer_login_logs
commands
command_logs
software
software_inventory
policies
events

## Milestones
### Phase 1 (2 สัปดาห์)
- Backend
- Dashboard
- Agent
- Authentication

### Phase 2 (2 สัปดาห์)
- Dashboard Real-time
- Computer Control
- Broadcast

### Phase 3 (3 สัปดาห์)
- Website Control
- Browser Sync
- Policies
- Student Login

### Phase 4 (3 สัปดาห์)
- Remote Desktop
- Screenshot
- Inventory
- Reports

## Future
- Mobile Dashboard
- แจ้งเตือนผ่าน LINE
- AI วิเคราะห์การใช้งาน
- เชื่อม EduCloud เต็มรูปแบบ
