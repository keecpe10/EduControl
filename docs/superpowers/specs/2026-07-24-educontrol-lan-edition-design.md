# EduControl v2 — LAN Edition — Design Spec

วันที่: 2026-07-24
สถานะ: อนุมัติแล้ว (design approved)

## 1. เป้าหมาย (Goal)
ทำให้ EduControl ใช้งานได้จริงในวงแลนของโรงเรียน โดยเน้น **"ติดตั้ง/ใช้งานง่ายที่สุด ไม่ซับซ้อน"**:
- เครื่องนักเรียนรัน agent → ส่งข้อมูล (ออนไลน์, CPU/RAM, หน้าจอ) มายังเครื่องครู
- เครื่องครูเปิด dashboard → เห็นเฉพาะเครื่องที่ออนไลน์ → ควบคุมได้ทั้งเจาะจงเครื่องและทั้งหมด
- agent เชื่อมต่อเครื่องครูเองอัตโนมัติ ไม่ต้องตั้งค่า IP

## 2. สถาปัตยกรรม (Architecture)
```
เครื่องครู (1 เครื่อง)                          เครื่องนักเรียน (หลายเครื่อง)
┌─────────────────────────────┐                 ┌────────────────────────┐
│ Flask + Socket.IO  :5001    │◄───Socket.IO────│ agent (Python/.exe)    │
│  - เสิร์ฟหน้าเว็บ (static)   │                 │  - telemetry           │
│  - REST /auth (JWT)         │                 │  - รับคำสั่ง            │
│  - UDP discovery responder  │◄───UDP :50505───│  - UDP discovery client│
│    :50505                   │   (หา IP ครู)   │  - lock overlay        │
│ SQLite/Postgres             │                 │  - screen capture      │
└─────────────────────────────┘                 └────────────────────────┘
        ▲ browser (same-origin socket + JWT)
```
- **การรัน:** backend เสิร์ฟหน้าเว็บที่ build แล้วเอง → ครูรันโปรแกรมเดียว เปิด `http://localhost:5001`
- **ฐานข้อมูล:** เพื่อความง่าย ใช้ SQLite เป็นค่าเริ่มต้น (ไม่ต้องรัน docker/postgres) แต่ยังตั้ง `DATABASE_URL` เป็น postgres ได้

## 3. การค้นหาอัตโนมัติ (UDP Discovery)
- Backend: thread ฟัง UDP `0.0.0.0:50505` — เมื่อได้ข้อความ `EDUCONTROL_DISCOVER` ตอบกลับ `EDUCONTROL_SERVER:<port>`
- Agent: broadcast `EDUCONTROL_DISCOVER` ไป `255.255.255.255:50505` เป็นระยะ จนได้คำตอบ → ได้ IP ครู → ต่อ Socket.IO ที่ `http://<ครู>:5001`
- ถ้า disconnect ภายหลัง → ค้นหาใหม่อัตโนมัติ

## 4. การแสดงเฉพาะเครื่องออนไลน์ (Dynamic Registry)
- ลบ `INITIAL_COMPUTERS` (8 เครื่อง hardcode) ออก
- Backend เก็บทะเบียนเครื่องที่ต่ออยู่ในหน่วยความจำ (keyed by mac): sid, hostname, ip, cpu, ram, last_seen
- **Heartbeat:** agent ส่ง `status_update` ทุก 2 วิ; backend thread ตรวจทุก ~5 วิ ถ้า `last_seen` เกิน 10 วิ = ออฟไลน์ → ส่ง `computer_offline` ให้ครู แล้วลบออกจากทะเบียน
- Frontend เก็บ state เครื่องจาก event `computer_online`/`status_update`/`computer_offline` → แสดงเฉพาะที่ออนไลน์ ถ้าไม่มีเครื่องเลย → แสดง empty state

## 5. การกำหนดเป้าหมายคำสั่ง (Socket.IO Rooms)
- agent เมื่อ connect → `join_room(mac)` และ join ห้อง `agents`
- teacher (dashboard) → `join_room('teachers')` (หลัง JWT ผ่าน)
- สั่งเครื่องเดียว: teacher emit `{target: mac, ...}` → backend `emit(event, data, room=mac)`
- สั่งทั้งหมด: teacher emit `{target: 'all', ...}` → backend `emit(event, data, room='agents')`
- status/screen จาก agent → backend ส่งเข้า `room='teachers'` เท่านั้น (ไม่ broadcast มั่ว)

## 6. Authentication (JWT จริง)
- `POST /auth/login` (มีอยู่แล้ว) → คืน JWT + user
- Frontend: เก็บ token ใน `localStorage`, `ProtectedRoute` กัน `/dashboard`, ปุ่ม logout
- Socket: dashboard ส่ง `auth: { token }` ตอน connect → backend ตรวจ JWT ใน `handle_connect`; ถ้าเป็น teacher ที่ผ่าน → join `teachers`; ถ้าไม่มี token ถือเป็น agent
- เหตุการณ์ควบคุม (execute_command/browser_open/apply_policy/request_screenshot) — backend ตรวจว่าผู้ส่งอยู่ห้อง `teachers` ก่อนส่งต่อ
- `SECRET_KEY` อ่านจาก env, มี default สำหรับ dev

## 7. คำสั่งที่ทำงานจริงบน Agent
Windows จริง + fallback mock บน macOS/Linux (สำหรับ dev):
| คำสั่ง | การทำงาน |
|---|---|
| shutdown | `shutdown /s /t 0` |
| restart | `shutdown /r /t 0` |
| lock | เปิดหน้าต่าง Tkinter เต็มจอ topmost "🔒 กรุณามองหน้าครู" ปิดไม่ได้ |
| unlock | ปิดหน้าต่าง lock |
| message | popup ข้อความจากครู |
| browser_open | เปิด URL (kiosk ถ้า fullscreen) |
| apply_policy | เขียน registry: USB / CMD / Task Manager / Control Panel |
| request/stop_screenshot | สตรีมภาพหน้าจอ (mss, JPEG base64) |

Lock overlay ต้องรันบน thread หลัก (Tkinter) — agent จะจัดคิวคำสั่ง lock/unlock ให้ main thread จัดการ

## 8. ธีมสว่างมินิมอล (Light Theme)
- เขียน `index.css` ใหม่ทั้ง design tokens:
  - พื้นหลัง `#f8fafc`, การ์ด `#ffffff`, เส้นขอบ `#e2e8f0`
  - ข้อความหลัก `#0f172a`, รอง `#64748b`
  - accent น้ำเงิน `#2563eb`, เขียว `#16a34a` (online), แดง/ส้มสำหรับ action
  - เงาบางแบบ soft, ตัด orbs/grid/noise/glass มืดออก
- ปรับ inline style ใน `Dashboard.tsx`, `Login.tsx`, `StudentLogin.tsx` ให้เข้าโทนสว่าง
- โหลดฟอนต์ Inter แบบ optional (มี system-ui fallback เผื่อออฟไลน์)

## 9. แก้บั๊ก + เก็บกวาด (Cleanup)
- ลบ `backend/mock_agent.py` (พอร์ตผิด 5000)
- ลบ component ซ้ำที่ไม่ถูก import: `frontend/src/components/ComputerCard.tsx`, `BrowserControl.tsx`, `PolicyPanel.tsx`
- ลบ Tailwind ที่ไม่ได้ใช้ (`tailwind.config.js`, `postcss` tailwind) — ระบบใช้ CSS ใน `index.css` ล้วน
- จัด field policy ให้ตรงกัน FE/BE/model: `disable_usb, disable_cmd, disable_task_manager, disable_control_panel` (ตัด powershell/registry/internet ที่ agent ไม่ได้ทำจริงในรอบนี้ออกจาก UI)
- `RemoteViewModal` เก็บปุ่ม snapshot/fullscreen ให้ทำงานหรือลบถ้าไม่ทำ
- เพิ่ม `README.md` วิธีติดตั้ง/รัน ครบทั้งครูและนักเรียน

## 10. ขอบเขตที่ตัดออก (Out of Scope — YAGNI)
Reports, Audit log, Hardware/Software Inventory, Wake-on-LAN, Temporary Admin, Seat mapping, Website/Program whitelist, Remote control (mouse/keyboard), Unlock ผ่าน student login — ไม่ทำในรอบนี้

## 11. เกณฑ์ความสำเร็จ (Success Criteria)
1. ครูรัน backend + เปิดเว็บ, login ด้วย admin/password123 สำเร็จ, guard ทำงาน
2. เปิด agent บนอีกเครื่องในแลน → เครื่องโผล่บน dashboard เองภายในไม่กี่วิ (ไม่ต้องตั้ง IP)
3. ปิด agent → เครื่องหายจาก dashboard ภายใน ~10 วิ
4. สั่ง lock เครื่องเดียว → เฉพาะเครื่องนั้นถูกล็อก; สั่ง "Lock All" → ทุกเครื่องถูกล็อก
5. เปิดเว็บ/ดูหน้าจอสด/ตั้ง policy ทำงานตามเป้า
6. ธีมเป็นโทนสว่างมินิมอล
7. `npm run build` และ backend start ผ่านไม่มี error
