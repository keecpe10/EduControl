# Software Requirements Specification (SRS)
## EduControl

Version: 1.0

## 1. Purpose
EduControl เป็นระบบบริหารและควบคุมห้องปฏิบัติการคอมพิวเตอร์สำหรับโรงเรียน ประกอบด้วย Web Dashboard และ Windows Agent

## 2. Objectives
- ควบคุมเครื่องนักเรียนจากเครื่องครู
- จัดการสิทธิ์การใช้งาน
- บันทึกการเข้าใช้งาน
- เชื่อมต่อ EduCloud

## 3. System Architecture
- Frontend: React + TypeScript + Tailwind CSS
- Backend: Flask REST API + Socket.IO
- Database: PostgreSQL
- Agent: Python Windows Service

## 4. User Roles
### Administrator
- จัดการผู้ใช้
- ตั้งค่านโยบาย
- ดูรายงาน

### Teacher
- ควบคุมห้องเรียน
- เปิดเว็บไซต์
- ล็อกหน้าจอ
- ส่งข้อความ
- ดูหน้าจอนักเรียน

### Student
- Login ด้วยเลขประจำตัวนักเรียน
- Password เริ่มต้น = วันเดือนปีเกิด (ววดดปปปป ปี พ.ศ.)
- ใช้งานตามนโยบายที่กำหนด

## 5. Functional Requirements
### Authentication
- Login ครู
- Login นักเรียน
- Session Management
- Audit Log

### Dashboard
- Online Status
- CPU/RAM
- IP
- Seat Mapping
- Login Status

### Computer Control
- Shutdown
- Restart
- Logoff
- Lock/Unlock
- Wake-on-LAN
- Remote Command

### Browser Control
- เปิดเว็บไซต์ทุกเครื่อง
- เปิดเฉพาะห้อง/เครื่อง
- เลือก Brave/Edge/Chrome
- Full Screen
- Close Existing Tabs
- Synchronize Browser
- Lock URL
- Website Presets

### Policies
- USB
- CMD
- Registry
- PowerShell
- Task Manager
- Control Panel
- Internet
- Website Whitelist
- Program Whitelist

### Temporary Admin
- เปิดสิทธิ์ติดตั้งโปรแกรม 15/30/60 นาที

### Monitoring
- Screenshot
- Remote View
- Remote Control
- Hardware Inventory
- Software Inventory

### Reports
- Login/Logout
- Usage Time
- Website History
- Command History
- Audit Logs

## 6. Non-functional Requirements
- รองรับ 100+ เครื่อง
- Response < 2 วินาทีใน LAN
- HTTPS
- JWT
- Role-based Access Control
- รองรับ Windows 10 IoT Enterprise

## 7. Database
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
policies
software_inventory
events

## 8. REST API
/auth/login
/auth/student-login
/computers
/computers/{id}
/commands
/policies
/reports
/students

## 9. WebSocket Events
computer_online
computer_offline
status_update
execute_command
browser_open
broadcast
lock_screen
unlock_screen

## 10. Milestones
Phase 1: Infrastructure
Phase 2: Dashboard
Phase 3: Classroom Control
Phase 4: Monitoring
Phase 5: Reports
Phase 6: Production

## 11. Future
- LINE Notify
- Mobile App
- AI Analytics
- Multi-school Support
