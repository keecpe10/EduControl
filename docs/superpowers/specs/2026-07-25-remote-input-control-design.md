# Remote Input Control — Design

วันที่: 2026-07-25
สถานะ: อนุมัติแล้ว รอเขียน implementation plan

## เป้าหมาย

เพิ่มความสามารถ 2 อย่างให้ครูควบคุมเครื่องนักเรียนได้:

1. **ควบคุมเมาส์และคีย์บอร์ดระยะไกล** — ครูสั่งงานเครื่องนักเรียนได้เหมือนนั่งอยู่หน้าเครื่อง
2. **เปิด/ปิดเมาส์และคีย์บอร์ดของนักเรียน** — ครูสั่งบล็อก input เพื่อให้นักเรียนหยุดเล่นแล้วมองกระดาน

ปัจจุบันระบบทำได้แค่ "ดูหน้าจอ" อย่างเดียว (`RemoteViewModal` รับภาพมาแสดง ไม่มี event ส่งกลับ) และ agent ไม่มีไลบรารีจำลอง input ใด ๆ

## ข้อตกลงจากการ brainstorm

| หัวข้อ | ที่เลือก |
|---|---|
| ความสัมพันธ์ของสองฟีเจอร์ | เข้าโหมดควบคุม = บล็อก input นักเรียนอัตโนมัติ **และ** มีปุ่มบล็อกแยกไว้ใช้ตอนสอน |
| เมื่อเครื่องครูดับ/เน็ตหลุด | ปลดบล็อกอัตโนมัติทันที (fail-open) |
| การแจ้งนักเรียน | แสดงแถบเล็ก ๆ บนหน้าจอนักเรียน ทั้งตอนถูกควบคุมและตอนถูกบล็อก |
| สิทธิ์ admin | ทำงานได้โดยไม่ต้องมี admin และถ้ามีจะบล็อกครอบคลุมขึ้น |
| แนวทางเทคนิค | `ctypes` เรียก Win32 API ตรง ไม่เพิ่ม dependency |

## แนวทางที่พิจารณาแล้วไม่เลือก

**pynput** — `Listener(suppress=True)` กลืน event ทุกตัวรวมถึงที่ครูสั่งมาเอง เพราะไม่เปิดให้เช็คแฟล็ก `LLKHF_INJECTED` ทำให้ "บล็อกไปด้วย คุมไปด้วย" ทำไม่ได้ ซึ่งขัดกับข้อตกลงข้อแรก

**pyautogui + BlockInput** — `BlockInput()` ต้องใช้สิทธิ์ admin เสมอ ถ้าไม่มีจะล้มเหลวเงียบ ๆ ขัดกับข้อตกลงเรื่อง admin และ pyautogui ลากหลาย dependency พร้อม delay ในตัวที่ทำให้ควบคุมหนืด

## สถาปัตยกรรม

### โมดูลใหม่: `agent/modules/input_control.py`

ครอบทั้งไฟล์ด้วย `IS_WINDOWS` พร้อม mock path สำหรับ dev บน macOS ตามแพตเทิร์นเดียวกับ `screen_lock.py`

**`InputInjector`** — ไม่มี state เรียกจาก socket handler thread ได้ตรง (`SendInput` เป็น thread-safe)

| เมธอด | หน้าที่ |
|---|---|
| `move(nx, ny)` | เลื่อนเมาส์ พิกัดสัดส่วน 0.0–1.0 |
| `button(btn, down)` | กด/ปล่อยปุ่มซ้าย กลาง ขวา |
| `scroll(dy)` | สกอลล์ |
| `key(vk, down)` | กด/ปล่อยปุ่มตาม virtual-key code |
| `type_text(s)` | พิมพ์ข้อความผ่าน `KEYEVENTF_UNICODE` |

ใช้ `SendInput` กับแฟล็ก `MOUSEEVENTF_ABSOLUTE` ซึ่งรับพิกัด 0–65535 เทียบกับจอหลัก ฝั่งครูจึงส่งพิกัดเป็นสัดส่วน 0.0–1.0 แล้ว agent คูณ 65535 **ไม่ต้องรู้ความละเอียดจอปลายทาง** — จำเป็นเพราะ `screen_capture.py` ย่อภาพเป็น 1280×720 ก่อนส่ง ความละเอียดจริงจึงหายไปแล้ว

`type_text` ต้องใช้ `KEYEVENTF_UNICODE` เพราะ virtual-key code พิมพ์ภาษาไทยไม่ได้

**`InputBlocker`** — มี state และเป็นเจ้าของ thread

| เมธอด | หน้าที่ |
|---|---|
| `start()` | ติดตั้ง hook เริ่มบล็อก |
| `stop()` | ถอด hook ปลดบล็อก |
| `is_blocked` | สถานะปัจจุบัน |

- เป็นเจ้าของ thread แยก 1 ตัวที่รัน `SetWindowsHookEx(WH_KEYBOARD_LL)` + `SetWindowsHookEx(WH_MOUSE_LL)` แล้วเข้า message pump (`GetMessage`) ของตัวเอง — low-level hook บังคับว่า thread ที่ติดตั้ง hook ต้องมี message loop
- hook proc เช็คแฟล็ก `LLKHF_INJECTED` (0x10): มาจากมือนักเรียน → `return 1` กลืนทิ้ง, มาจากที่ครูสั่ง → ปล่อยผ่าน **นี่คือกลไกที่ทำให้บล็อกและควบคุมพร้อมกันได้**
- ถ้ารันเป็น admin เรียก `BlockInput(True)` เสริมอีกชั้นเพื่อครอบคลุมหน้าต่างที่รันด้วยสิทธิ์ admin — เป็น best-effort ล้มเหลวได้โดยไม่กระทบ hook

เหตุผลที่แยกสองคลาส: `InputInjector` ไม่มี state ทดสอบง่าย ส่วน `InputBlocker` ถือ thread กับ OS handle ที่ต้องเก็บกวาด ถ้าปนกันจะทดสอบยาก

### แถบแจ้งเตือนบนหน้าจอนักเรียน

เพิ่มใน `ScreenController` (`agent/modules/screen_lock.py`):

- `show_input_banner(text)` — Toplevel เล็ก ๆ topmost ไม่มีขอบ วางกลางบนจอ
- `hide_input_banner()`

**ต้องเรียกผ่าน `gui_queue` เท่านั้น** เพราะ Tkinter ทำงานบน main thread ได้อย่างเดียว ซึ่งเป็นกฎเดิมของโปรเจกต์ (`main.py` มี `process_gui_action` รับงานจากคิว)

ข้อความตามสถานะ:
- กำลังถูกควบคุม → "ครูกำลังควบคุมเครื่องนี้"
- ถูกบล็อกอย่างเดียว → "ครูปิดเมาส์และคีย์บอร์ดชั่วคราว"

## Event protocol

### ครู → backend → agent

เพิ่มใน `backend/sockets/events.py` ประมาณ 15 บรรทัด ใช้ `@_teacher_only` และ `_route_target` ที่มีอยู่แล้ว ไม่เขียนกลไกใหม่

| Event | Payload |
|---|---|
| `remote_control_start` | `{target: mac}` |
| `remote_control_stop` | `{target: mac}` |
| `remote_input` | `{target: mac, t: ..., ...}` |
| `input_block` | `{target: mac \| 'all', blocked: bool}` |

ชนิดของ `remote_input` ใช้ key สั้นเพราะยิงถี่:

| payload | ความหมาย |
|---|---|
| `{t:'m', x:0.42, y:0.31}` | เลื่อนเมาส์ |
| `{t:'b', btn:'l'\|'r'\|'m', down:bool, x, y}` | คลิก/ลาก |
| `{t:'s', dy:120}` | สกอลล์ |
| `{t:'k', vk:65, down:bool}` | ปุ่มเดี่ยว รวม modifier |
| `{t:'txt', s:'สวัสดี'}` | พิมพ์ข้อความ |

### agent → ครู

| Event | Payload |
|---|---|
| `input_state` | `{mac_address, control: bool, blocked: bool, is_admin: bool}` |

backend ส่งต่อเข้า `room='teachers'` เพื่อให้ปุ่มบนหน้าเว็บสะท้อนสถานะจริงของเครื่อง ไม่ใช่เดาจากที่กดไป และถ้า `is_admin` เป็น false หน้าเว็บจะขึ้นหมายเหตุว่าบล็อกหน้าต่าง admin ไม่ได้

### State machine ฝั่ง agent

```
effective_block = control_active OR block_manual
```

แยกสองตัวแปรแล้ว OR กัน ผลคือถ้าครูกดบล็อกทั้งห้องไว้ก่อน แล้วเข้าไปคุมเครื่องหนึ่งและออกมา เครื่องนั้นยังบล็อกอยู่ตามที่สั่งไว้เดิม ไม่ถูกปลดโดยไม่ตั้งใจ

### การจำกัดอัตราส่ง

ฝั่งครู throttle `mouse_move` ที่ ~40 ครั้ง/วินาที (ทุก 25ms) และส่งเฉพาะตอนพิกัดเปลี่ยนจริง กันไม่ให้ socket ท่วมตอนลากเมาส์

## UI ฝั่งครู

### `RemoteViewModal`

เพิ่มปุ่มสลับ "เข้าควบคุม" ที่แถบหัว เมื่อเปิด:

- ครอบ `<img>` ด้วย div ที่ดัก `onMouseMove` / `onMouseDown` / `onMouseUp` / `onWheel` / `onContextMenu` แปลงพิกัดจาก `getBoundingClientRect()` เป็นสัดส่วน 0–1 ทำงานถูกต้องทุกขนาดหน้าต่าง
- `onContextMenu` ต้อง `preventDefault()` ไม่งั้นเมนูขวาของเบราว์เซอร์เด้งแทนที่จะส่งคลิกขวาไปเครื่องนักเรียน
- div มี `tabIndex` และ auto-focus ตอนเข้าโหมด ดัก `onKeyDown` / `onKeyUp`
- เปลี่ยน cursor เป็น crosshair และใส่ขอบเรืองแสงให้เห็นว่ากำลังคุมอยู่

**กติกาแปลงปุ่ม:**

```
ถ้า e.key ยาว 1 ตัว และไม่กด Ctrl/Alt  →  ส่ง {t:'txt', s:e.key}
ไม่งั้น                                →  ส่ง {t:'k', vk:...}
```

ข้อแรกทำให้พิมพ์ ก-ฮ สระ วรรณยุกต์ และสัญลักษณ์จาก Shift ได้ถูกตัวโดยไม่ต้องทำตารางผังแป้นไทย ข้อสองครอบคลุม Enter, Backspace, Tab, ลูกศร, F1–F12, Esc, Delete, Home/End/PgUp/PgDn และ Ctrl/Alt/Shift ที่ต้องกดค้าง ทำให้ Ctrl+C / Ctrl+V ใช้ได้

### `ComputerCard`

เพิ่มปุ่มสลับเปิด/ปิดเมาส์+คีย์บอร์ดของเครื่องนั้นต่อจากแถวปุ่มเดิม (ไอคอน `MouseOff`) ปุ่มติดสีแดงค้างเมื่อกำลังบล็อก

หมายเหตุ: แถวปุ่มปัจจุบันมี 6–7 ปุ่มแล้วแต่ว่าเปิดระบบล็อกอินไว้ไหม (`loginEnabled`) ถ้าเพิ่มอีกปุ่มแล้วแน่นเกินไป ให้ย้ายปุ่มที่ใช้น้อยไปเมนูรวมแทน

### แถบปุ่มด้านบน

เพิ่ม "ปิดเมาส์/คีย์บอร์ดทั้งหมด" และ "เปิดคืนทั้งหมด" ข้างปุ่มล็อกทั้งหมดที่มีอยู่

### state ใน `Dashboard`

`inputBlocked: Record<mac, boolean>` อัปเดตจาก event `input_state`

## การรับมือข้อผิดพลาด

### Fail-open สองชั้น

ข้อตกลงคือ "ปลดอัตโนมัติทันที" แต่ทำได้จริงเฉพาะตอนตัดการเชื่อมต่อแบบสะอาด กรณีถอดสายแลนหรือเครื่องครูดับ socket.io จะรู้ตัวช้าเพราะ handshake ที่ backend ตั้งไว้คือ `pingInterval 25s` + `pingTimeout 20s` อาจกินเวลาถึง ~45 วินาที ระหว่างนั้นนักเรียนใช้เครื่องไม่ได้

จึงทำสองชั้นเพื่อให้ "ทันที" เป็นจริงทุกกรณี:

1. `disconnect` handler ใน `main.py` ปลดบล็อกทันที ครอบกรณีสะอาด ต่อยอดจาก hook เดิมที่ทำ `gui_queue.put(('close_login',))` อยู่แล้ว
2. watchdog ใน `InputBlocker` เอง: ถ้าไม่มีการติดต่อจากครูเกิน 30 วินาที ปลดบล็อกทิ้งโดยไม่รอ socket.io

Watchdog นับ "การติดต่อจากครู" จาก `_last_seen` ซึ่งไม่ได้รีเฟรชแค่ตอนเปลี่ยนสถานะ (`input_block`/`remote_control_start`) เท่านั้น — ระหว่างที่ยังบล็อก/ควบคุมอยู่ Dashboard จะยิง event `input_keepalive` (heartbeat ที่แค่ touch watchdog ไม่เปลี่ยน state ใด ๆ) ไปทุก 10 วินาที ตราบใดที่ socket ยังเชื่อมต่ออยู่ จึงทำให้การบล็อกค้างไว้ยืนระยะได้ตามปกติแม้ครูจะไม่ได้ขยับเมาส์/พิมพ์เลย และปลดออกก็ต่อเมื่อ heartbeat หยุดจริง (ครูดับ/หลุด) ภายใน 30 วินาที หรือปลดทันทีเมื่อ disconnect แบบสะอาดตามข้อ 1

### กรณีอื่น

| สถานการณ์ | การรับมือ |
|---|---|
| hook thread ตายหรือ exception | จับไว้แล้วปลดบล็อกเสมอ ไม่ปล่อยให้ค้างในสถานะบล็อก |
| `BlockInput()` ล้มเหลวเพราะไม่ใช่ admin | best-effort log ไว้เฉย ๆ hook ยังทำงานได้ ฟีเจอร์ไม่พัง |
| ได้รับ `remote_input` ตอนไม่ได้อยู่ในโหมดควบคุม | agent ทิ้ง ไม่ทำตาม |
| agent ถูกปิดขณะบล็อกอยู่ | hook ตายไปกับ process และ `BlockInput` ถูกปลดเมื่อ thread ที่เรียกจบ |

## การทดสอบ

โปรเจกต์ยังไม่มี test framework จะเพิ่ม `pytest` เป็น dev dependency

### ทดสอบอัตโนมัติได้บน macOS

- การแปลงพิกัดสัดส่วน 0–1 เป็น 0–65535 (ฟังก์ชันบริสุทธิ์)
- state machine `effective_block = control_active OR block_manual`
- การ route event ที่ backend ผ่าน `flask_socketio.test_client` (ติดมากับ venv แล้ว) รวมถึงยืนยันว่า `@_teacher_only` ปฏิเสธผู้ที่ไม่ใช่ครู
- กติกาแปลงปุ่ม `e.key` เป็น txt หรือ vk

### ต้องทดสอบด้วยมือบน Windows

`SendInput` และ low-level hook ทดสอบอัตโนมัติบน macOS ไม่ได้ จะทำเป็น checklist:

- [ ] เลื่อนเมาส์ คลิกซ้าย คลิกขวา ลาก และสกอลล์ ตรงตำแหน่ง
- [ ] พิมพ์ภาษาอังกฤษและภาษาไทยได้ถูกตัว
- [ ] Ctrl+C / Ctrl+V ทำงาน
- [ ] เข้าโหมดควบคุมแล้วเมาส์นักเรียนหยุดทำงาน แต่ครูยังสั่งได้
- [ ] ออกจากโหมดควบคุมแล้วนักเรียนใช้เมาส์ได้ตามเดิม
- [ ] ปุ่มบล็อกแยกทำงานทั้งรายเครื่องและทั้งห้อง
- [ ] บล็อกทั้งห้องไว้ แล้วเข้า-ออกโหมดควบคุมเครื่องหนึ่ง เครื่องนั้นยังบล็อกอยู่
- [ ] ถอดสายแลนเครื่องครู แล้วนักเรียนใช้เมาส์ได้ภายใน 30 วินาที
- [ ] ปิด agent ขณะบล็อกอยู่ แล้วเมาส์กลับมาใช้ได้
- [ ] แถบแจ้งเตือนขึ้นและหายตามสถานะ
- [ ] ทดสอบทั้งแบบรันปกติและรันเป็น admin

## ข้อจำกัดที่ทราบ

- **Ctrl+Alt+Del ส่งไปไม่ได้** Windows สงวนไว้เป็น Secure Attention Sequence ไม่มีซอฟต์แวร์ใดส่งได้ถ้าไม่ติดตั้ง credential provider ระดับระบบ จะเขียนกำกับไว้ใน UI
- **ถ้าไม่รันเป็น admin จะบล็อก input ในหน้าต่างที่รันด้วยสิทธิ์ admin ไม่ได้** เช่น Task Manager ที่เปิดแบบ Run as administrator
- **Windows เท่านั้น** บน macOS เป็น mock path สำหรับ dev เหมือนฟีเจอร์เดิมของ agent
- ภาพหน้าจอยังเป็น 1280×720 JPEG q60 ที่ ~10 FPS ตามเดิม การควบคุมจะรู้สึกหน่วงกว่า remote desktop จริง ถ้าไม่พอค่อยปรับ FPS และคุณภาพเฉพาะตอนอยู่ในโหมดควบคุมเป็นงานถัดไป

## ไฟล์ที่จะแตะ

| ไฟล์ | การเปลี่ยนแปลง |
|---|---|
| `agent/modules/input_control.py` | ใหม่ — `InputInjector` + `InputBlocker` |
| `agent/modules/screen_lock.py` | เพิ่ม `show_input_banner` / `hide_input_banner` |
| `agent/main.py` | handler ของ event ใหม่, สถานะ control/block, ปลดบล็อกตอน disconnect |
| `backend/sockets/events.py` | ส่งต่อ event ใหม่ด้วย `@_teacher_only` + `_route_target` |
| `frontend/src/components/RemoteViewModal.tsx` | โหมดควบคุม ดัก mouse/keyboard |
| `frontend/src/pages/Dashboard.tsx` | ปุ่มบล็อกรายเครื่องและทั้งห้อง, state `inputBlocked` |
