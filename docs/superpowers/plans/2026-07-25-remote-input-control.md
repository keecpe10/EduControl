# Remote Input Control Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** ให้ครูควบคุมเมาส์/คีย์บอร์ดเครื่องนักเรียนระยะไกลได้ และเปิด/ปิดเมาส์กับคีย์บอร์ดของนักเรียนได้

**Architecture:** agent ฝั่งนักเรียนเพิ่มโมดูล `input_control.py` ที่เรียก Win32 API ผ่าน `ctypes` — `SendInput` สำหรับสั่ง input และ low-level hook สำหรับบล็อก โดย hook เช็คแฟล็ก injected เพื่อแยก input ของนักเรียนออกจากที่ครูสั่งมา ทำให้บล็อกและควบคุมพร้อมกันได้ backend ส่งต่อ event ด้วย `@_teacher_only` + `_route_target` ที่มีอยู่แล้ว ฝั่งครูดัก mouse/keyboard บนภาพหน้าจอสดใน `RemoteViewModal`

**Tech Stack:** Python 3.14 + ctypes (agent), Flask-SocketIO 5.3.6 (backend), React 19 + TypeScript 6 + Vite 8 (frontend), pytest + vitest (ทดสอบ — ยังไม่มีในโปรเจกต์ ต้องติดตั้ง)

**Spec:** `docs/superpowers/specs/2026-07-25-remote-input-control-design.md`

## Global Constraints

- **ห้ามเพิ่ม runtime dependency ใน `agent/requirements.txt`** — `ctypes` มากับ Python อยู่แล้ว การเพิ่ม dependency จะทำให้ต้องแก้ `build.bat` และเสี่ยงกับ PyInstaller
- **โค้ดที่เรียก Win32 API ทุกจุดต้องอยู่หลัง `IS_WINDOWS` guard พร้อม mock path** ที่ print แทน — ตามแพตเทิร์นเดิมใน `agent/modules/screen_lock.py` เพื่อให้ dev บน macOS รันได้
- **งาน GUI ทุกอย่างต้องผ่าน `gui_queue`** — Tkinter ทำงานบน main thread เท่านั้น กฎเดิมของโปรเจกต์
- **watchdog ปลดบล็อกที่ 30 วินาที** (`BLOCK_WATCHDOG_SECONDS = 30`)
- **พิกัดเมาส์ส่งเป็นสัดส่วน 0.0–1.0 เสมอ** ห้ามส่งพิกัด pixel เพราะ `screen_capture.py` ย่อภาพเป็น 1280×720 ก่อนส่ง ความละเอียดจริงหายไปแล้ว
- **แฟล็ก injected ของเมาส์กับคีย์บอร์ดคนละค่า** — `LLKHF_INJECTED = 0x10` (คีย์บอร์ด) แต่ `LLMHF_INJECTED = 0x01` (เมาส์) สลับกันแล้วบล็อกจะไม่ทำงาน
- ข้อความ UI ทั้งหมดเป็นภาษาไทย ตามของเดิมในโปรเจกต์

## File Structure

| ไฟล์ | หน้าที่ |
|---|---|
| `agent/modules/input_control.py` | ใหม่ — `to_absolute`, `InputState`, `InputInjector`, `InputBlocker` |
| `agent/tests/conftest.py` | ใหม่ — ใส่ `agent/` ลง `sys.path` ให้ import `modules.*` ได้จาก root |
| `agent/tests/test_input_control.py` | ใหม่ — เทสต์ส่วนที่ไม่ต้องใช้ Windows |
| `agent/requirements-dev.txt` | ใหม่ — pytest |
| `agent/modules/screen_lock.py` | แก้ — เพิ่ม `show_input_banner` / `hide_input_banner` |
| `agent/main.py` | แก้ — handler event ใหม่, state, ปลดบล็อกตอน disconnect |
| `backend/sockets/events.py` | แก้ — ส่งต่อ event ใหม่ |
| `backend/tests/conftest.py` | ใหม่ — ชี้ DB ไป temp file ก่อน import app |
| `backend/tests/test_input_events.py` | ใหม่ — เทสต์ routing + `@_teacher_only` |
| `frontend/src/lib/keymap.ts` | ใหม่ — แปลง KeyboardEvent เป็น payload (ฟังก์ชันบริสุทธิ์ ทดสอบได้) |
| `frontend/src/lib/keymap.test.ts` | ใหม่ |
| `frontend/src/components/RemoteViewModal.tsx` | แก้ — โหมดควบคุม |
| `frontend/src/pages/Dashboard.tsx` | แก้ — ปุ่มบล็อก + state |

---

### Task 1: ตั้ง pytest และแปลงพิกัด

**Files:**
- Create: `agent/requirements-dev.txt`
- Create: `agent/tests/conftest.py`
- Create: `agent/tests/test_input_control.py`
- Create: `agent/modules/input_control.py`

**Interfaces:**
- Consumes: ไม่มี
- Produces: `to_absolute(nx: float, ny: float) -> tuple[int, int]`, ค่าคงที่ `IS_WINDOWS: bool`, `ABS_MAX = 65535`

- [ ] **Step 1: ติดตั้ง pytest**

```bash
echo "pytest==8.3.4" > agent/requirements-dev.txt
./agent/venv/bin/pip install -r agent/requirements-dev.txt
```

- [ ] **Step 2: สร้าง conftest.py ให้ import modules ได้**

สร้าง `agent/tests/conftest.py`:

```python
"""ใส่โฟลเดอร์ agent/ ลง sys.path เพื่อให้ `from modules.x import y` ทำงานได้
เวลารัน pytest จาก root ของ repo"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
```

- [ ] **Step 3: เขียนเทสต์ที่ต้องแดง**

สร้าง `agent/tests/test_input_control.py`:

```python
from modules.input_control import to_absolute


def test_to_absolute_maps_corners():
    assert to_absolute(0.0, 0.0) == (0, 0)
    assert to_absolute(1.0, 1.0) == (65535, 65535)


def test_to_absolute_maps_center():
    assert to_absolute(0.5, 0.5) == (32768, 32768)


def test_to_absolute_clamps_out_of_range():
    """พิกัดนอกจอต้องถูกบีบ ไม่ปล่อยให้ SendInput ได้ค่าลบหรือเกิน 65535"""
    assert to_absolute(-0.5, 2.0) == (0, 65535)
```

- [ ] **Step 4: รันเทสต์ให้เห็นว่าแดง**

```bash
./agent/venv/bin/python -m pytest agent/tests/test_input_control.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'modules.input_control'`

- [ ] **Step 5: เขียนโค้ดให้ผ่าน**

สร้าง `agent/modules/input_control.py`:

```python
"""
Remote Input Control
====================
- สั่งเมาส์/คีย์บอร์ดเครื่องนักเรียนจากระยะไกล (InputInjector)
- บล็อก input ของนักเรียน (InputBlocker)

ใช้ ctypes เรียก Win32 API ตรง ไม่เพิ่ม dependency
บนระบบที่ไม่ใช่ Windows ทุกอย่างเป็น mock เพื่อให้ dev บน macOS ต่อได้
"""
import platform

IS_WINDOWS = platform.system() == 'Windows'

# SendInput รับพิกัด absolute เป็นช่วง 0-65535 เทียบกับจอหลัก
ABS_MAX = 65535


def to_absolute(nx, ny):
    """
    แปลงพิกัดสัดส่วน 0.0-1.0 เป็นพิกัด absolute ของ SendInput

    ใช้สัดส่วนเพราะ screen_capture.py ย่อภาพเป็น 1280x720 ก่อนส่งให้ครู
    ความละเอียดจริงของจอนักเรียนจึงไม่ถูกส่งมา
    ค่านอกช่วงถูกบีบ กัน event หลุดออกนอกจอ
    """
    nx = min(max(nx, 0.0), 1.0)
    ny = min(max(ny, 0.0), 1.0)
    return int(round(nx * ABS_MAX)), int(round(ny * ABS_MAX))
```

- [ ] **Step 6: รันเทสต์ให้ผ่าน**

```bash
./agent/venv/bin/python -m pytest agent/tests/test_input_control.py -v
```

Expected: PASS 3 passed

- [ ] **Step 7: Commit**

```bash
git add agent/requirements-dev.txt agent/tests/ agent/modules/input_control.py
git commit -m "feat(agent): add coordinate conversion for remote input"
```

---

### Task 2: State machine ของการบล็อก

**Files:**
- Modify: `agent/modules/input_control.py`
- Modify: `agent/tests/test_input_control.py`

**Interfaces:**
- Consumes: `IS_WINDOWS` จาก Task 1
- Produces: `BLOCK_WATCHDOG_SECONDS = 30`, คลาส `InputState` ที่มี `set_control(active: bool, now: float)`, `set_manual(blocked: bool, now: float)`, `touch(now: float)`, `clear()`, `should_block(now: float) -> bool`, และแอตทริบิวต์ `control_active: bool`, `block_manual: bool`

- [ ] **Step 1: เขียนเทสต์ที่ต้องแดง**

เพิ่มท้าย `agent/tests/test_input_control.py`:

```python
from modules.input_control import InputState


def test_nothing_requested_means_no_block():
    st = InputState()
    assert st.should_block(now=100.0) is False


def test_control_alone_blocks():
    st = InputState()
    st.set_control(True, now=100.0)
    assert st.should_block(now=100.0) is True


def test_manual_alone_blocks():
    st = InputState()
    st.set_manual(True, now=100.0)
    assert st.should_block(now=100.0) is True


def test_leaving_control_keeps_manual_block():
    """ครูบล็อกทั้งห้องไว้ แล้วเข้า-ออกโหมดควบคุมเครื่องหนึ่ง
    เครื่องนั้นต้องยังบล็อกอยู่ ไม่ถูกปลดโดยไม่ตั้งใจ"""
    st = InputState()
    st.set_manual(True, now=100.0)
    st.set_control(True, now=101.0)
    st.set_control(False, now=102.0)
    assert st.should_block(now=102.0) is True


def test_watchdog_unblocks_after_timeout():
    """ครูหายไปเกิน 30 วินาที ต้องปลดเอง ไม่รอ socket.io"""
    st = InputState()
    st.set_manual(True, now=100.0)
    assert st.should_block(now=129.0) is True
    assert st.should_block(now=131.0) is False


def test_touch_resets_watchdog():
    st = InputState()
    st.set_manual(True, now=100.0)
    st.touch(now=125.0)
    assert st.should_block(now=150.0) is True


def test_clear_resets_everything():
    st = InputState()
    st.set_manual(True, now=100.0)
    st.set_control(True, now=100.0)
    st.clear()
    assert st.should_block(now=100.0) is False
    assert st.control_active is False
    assert st.block_manual is False
```

- [ ] **Step 2: รันเทสต์ให้เห็นว่าแดง**

```bash
./agent/venv/bin/python -m pytest agent/tests/test_input_control.py -v
```

Expected: FAIL — `ImportError: cannot import name 'InputState'`

- [ ] **Step 3: เขียนโค้ดให้ผ่าน**

เพิ่มท้าย `agent/modules/input_control.py`:

```python
# ถ้าไม่ได้ยินคำสั่งจากครูเกินเวลานี้ ให้ปลดบล็อกเอง (fail-open)
# จำเป็นเพราะ socket.io ตั้ง pingInterval 25s + pingTimeout 20s
# กรณีถอดสายแลนจึงอาจใช้เวลาถึง ~45 วินาทีกว่าจะรู้ตัว
BLOCK_WATCHDOG_SECONDS = 30


class InputState:
    """
    สถานะการบล็อก input — แยกออกจากโค้ด Windows เพื่อให้ทดสอบได้

    effective_block = control_active OR block_manual
    """

    def __init__(self, watchdog_seconds=BLOCK_WATCHDOG_SECONDS):
        self.control_active = False
        self.block_manual = False
        self.watchdog_seconds = watchdog_seconds
        self._last_seen = None

    def touch(self, now):
        """บันทึกว่าเพิ่งได้ยินเสียงจากครู"""
        self._last_seen = now

    def set_control(self, active, now):
        self.control_active = active
        self.touch(now)

    def set_manual(self, blocked, now):
        self.block_manual = blocked
        self.touch(now)

    def clear(self):
        """ปลดทุกอย่าง ใช้ตอนหลุดการเชื่อมต่อ"""
        self.control_active = False
        self.block_manual = False
        self._last_seen = None

    def should_block(self, now):
        if not (self.control_active or self.block_manual):
            return False
        if self._last_seen is None:
            return False
        return (now - self._last_seen) <= self.watchdog_seconds
```

- [ ] **Step 4: รันเทสต์ให้ผ่าน**

```bash
./agent/venv/bin/python -m pytest agent/tests/test_input_control.py -v
```

Expected: PASS 10 passed

- [ ] **Step 5: Commit**

```bash
git add agent/modules/input_control.py agent/tests/test_input_control.py
git commit -m "feat(agent): add input block state machine with fail-open watchdog"
```

---

### Task 3: InputInjector — สั่งเมาส์และคีย์บอร์ด

**Files:**
- Modify: `agent/modules/input_control.py`
- Modify: `agent/tests/test_input_control.py`

**Interfaces:**
- Consumes: `to_absolute`, `IS_WINDOWS` จาก Task 1
- Produces: `EDUCONTROL_SIGNATURE = 0xED0C0001`, คลาส `InputInjector` ที่มี `move(nx, ny)`, `button(btn: str, down: bool, nx=None, ny=None)`, `scroll(dy: int)`, `key(vk: int, down: bool)`, `type_text(s: str)` — `btn` รับค่า `'l'`, `'r'`, `'m'`

- [ ] **Step 1: เขียนเทสต์ที่ต้องแดง**

เพิ่มท้าย `agent/tests/test_input_control.py`:

```python
from modules.input_control import InputInjector


def test_injector_is_safe_on_non_windows():
    """บน macOS ต้องเรียกได้โดยไม่ระเบิด เพื่อให้ dev ต่อได้"""
    inj = InputInjector()
    inj.move(0.5, 0.5)
    inj.button('l', True)
    inj.button('l', False)
    inj.scroll(120)
    inj.key(0x0D, True)
    inj.key(0x0D, False)
    inj.type_text('สวัสดี')


def test_injector_rejects_unknown_button():
    inj = InputInjector()
    try:
        inj.button('x', True)
    except ValueError:
        return
    raise AssertionError('ต้องโยน ValueError เมื่อปุ่มไม่รู้จัก')
```

- [ ] **Step 2: รันเทสต์ให้เห็นว่าแดง**

```bash
./agent/venv/bin/python -m pytest agent/tests/test_input_control.py -v
```

Expected: FAIL — `ImportError: cannot import name 'InputInjector'`

- [ ] **Step 3: เขียนโครงสร้าง ctypes**

เพิ่มท้าย `agent/modules/input_control.py`:

```python
# ค่าที่ใส่ใน dwExtraInfo ของ event ที่เราสร้างเอง
# ใช้เป็นลายเซ็นสำรองนอกเหนือจากแฟล็ก injected ของ Windows
EDUCONTROL_SIGNATURE = 0xED0C0001

if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL('user32', use_last_error=True)

    ULONG_PTR = wintypes.WPARAM

    INPUT_MOUSE = 0
    INPUT_KEYBOARD = 1

    MOUSEEVENTF_MOVE = 0x0001
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    MOUSEEVENTF_RIGHTDOWN = 0x0008
    MOUSEEVENTF_RIGHTUP = 0x0010
    MOUSEEVENTF_MIDDLEDOWN = 0x0020
    MOUSEEVENTF_MIDDLEUP = 0x0040
    MOUSEEVENTF_WHEEL = 0x0800
    MOUSEEVENTF_ABSOLUTE = 0x8000

    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_UNICODE = 0x0004

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ('dx', wintypes.LONG),
            ('dy', wintypes.LONG),
            ('mouseData', wintypes.DWORD),
            ('dwFlags', wintypes.DWORD),
            ('time', wintypes.DWORD),
            ('dwExtraInfo', ULONG_PTR),
        ]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ('wVk', wintypes.WORD),
            ('wScan', wintypes.WORD),
            ('dwFlags', wintypes.DWORD),
            ('time', wintypes.DWORD),
            ('dwExtraInfo', ULONG_PTR),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ('uMsg', wintypes.DWORD),
            ('wParamL', wintypes.WORD),
            ('wParamH', wintypes.WORD),
        ]

    class _INPUTUNION(ctypes.Union):
        _fields_ = [('mi', MOUSEINPUT), ('ki', KEYBDINPUT), ('hi', HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [('type', wintypes.DWORD), ('u', _INPUTUNION)]

    user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
    user32.SendInput.restype = wintypes.UINT

    def _send(*inputs):
        arr = (INPUT * len(inputs))(*inputs)
        sent = user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))
        if sent != len(inputs):
            print(f'[Input] SendInput ส่งได้ {sent}/{len(inputs)} '
                  f'error={ctypes.get_last_error()}')
```

- [ ] **Step 4: เขียนคลาส InputInjector**

เพิ่มท้าย `agent/modules/input_control.py`:

```python
class InputInjector:
    """
    สั่ง input เข้าเครื่อง — ไม่มี state เรียกจาก thread ไหนก็ได้
    (SendInput เป็น thread-safe)
    """

    _BUTTONS = {
        'l': (0x0002, 0x0004),  # MOUSEEVENTF_LEFTDOWN / LEFTUP
        'r': (0x0008, 0x0010),  # RIGHTDOWN / RIGHTUP
        'm': (0x0020, 0x0040),  # MIDDLEDOWN / MIDDLEUP
    }

    def move(self, nx, ny):
        x, y = to_absolute(nx, ny)
        if not IS_WINDOWS:
            print(f'[Input] (mock) เลื่อนเมาส์ -> {x},{y}')
            return
        mi = MOUSEINPUT(x, y, 0, MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE,
                        0, EDUCONTROL_SIGNATURE)
        _send(INPUT(INPUT_MOUSE, _INPUTUNION(mi=mi)))

    def button(self, btn, down, nx=None, ny=None):
        if btn not in self._BUTTONS:
            raise ValueError(f'ปุ่มเมาส์ไม่รู้จัก: {btn}')
        if nx is not None and ny is not None:
            self.move(nx, ny)
        down_flag, up_flag = self._BUTTONS[btn]
        flag = down_flag if down else up_flag
        if not IS_WINDOWS:
            print(f'[Input] (mock) ปุ่ม {btn} {"กด" if down else "ปล่อย"}')
            return
        mi = MOUSEINPUT(0, 0, 0, flag, 0, EDUCONTROL_SIGNATURE)
        _send(INPUT(INPUT_MOUSE, _INPUTUNION(mi=mi)))

    def scroll(self, dy):
        if not IS_WINDOWS:
            print(f'[Input] (mock) สกอลล์ {dy}')
            return
        mi = MOUSEINPUT(0, 0, ctypes.c_uint32(int(dy)).value,
                        MOUSEEVENTF_WHEEL, 0, EDUCONTROL_SIGNATURE)
        _send(INPUT(INPUT_MOUSE, _INPUTUNION(mi=mi)))

    def key(self, vk, down):
        if not IS_WINDOWS:
            print(f'[Input] (mock) ปุ่ม vk={vk} {"กด" if down else "ปล่อย"}')
            return
        flags = 0 if down else KEYEVENTF_KEYUP
        ki = KEYBDINPUT(vk, 0, flags, 0, EDUCONTROL_SIGNATURE)
        _send(INPUT(INPUT_KEYBOARD, _INPUTUNION(ki=ki)))

    def type_text(self, s):
        """
        พิมพ์ข้อความทีละอักขระด้วย KEYEVENTF_UNICODE

        ต้องใช้ unicode เพราะ virtual-key code พิมพ์ภาษาไทยไม่ได้
        อักขระนอก BMP (เช่น emoji) ถูกส่งเป็น surrogate pair อยู่แล้ว
        เพราะ Python เก็บเป็น UTF-16 ตอนแปลงเป็น WORD
        """
        if not IS_WINDOWS:
            print(f'[Input] (mock) พิมพ์: {s}')
            return
        for ch in s:
            for code_unit in _utf16_units(ch):
                for flags in (KEYEVENTF_UNICODE, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP):
                    ki = KEYBDINPUT(0, code_unit, flags, 0, EDUCONTROL_SIGNATURE)
                    _send(INPUT(INPUT_KEYBOARD, _INPUTUNION(ki=ki)))


def _utf16_units(ch):
    """แตกอักขระเป็น UTF-16 code unit (อักขระนอก BMP ได้ 2 ตัว)"""
    raw = ch.encode('utf-16-le')
    return [int.from_bytes(raw[i:i + 2], 'little') for i in range(0, len(raw), 2)]
```

- [ ] **Step 5: รันเทสต์ให้ผ่าน**

```bash
./agent/venv/bin/python -m pytest agent/tests/test_input_control.py -v
```

Expected: PASS 12 passed

- [ ] **Step 6: Commit**

```bash
git add agent/modules/input_control.py agent/tests/test_input_control.py
git commit -m "feat(agent): add SendInput-based mouse and keyboard injection"
```

---

### Task 4: InputBlocker — บล็อก input ของนักเรียน

**Files:**
- Modify: `agent/modules/input_control.py`
- Modify: `agent/tests/test_input_control.py`

**Interfaces:**
- Consumes: `IS_WINDOWS`, `InputState` จาก Task 1–2
- Produces: คลาส `InputBlocker` ที่มี `start()`, `stop()`, แอตทริบิวต์ `is_blocked: bool`, และฟังก์ชัน `is_admin() -> bool`

- [ ] **Step 1: เขียนเทสต์ที่ต้องแดง**

เพิ่มท้าย `agent/tests/test_input_control.py`:

```python
from modules.input_control import InputBlocker, is_admin


def test_blocker_start_stop_is_safe_on_non_windows():
    b = InputBlocker()
    assert b.is_blocked is False
    b.start()
    assert b.is_blocked is True
    b.stop()
    assert b.is_blocked is False


def test_blocker_start_twice_is_idempotent():
    b = InputBlocker()
    b.start()
    b.start()
    assert b.is_blocked is True
    b.stop()
    assert b.is_blocked is False


def test_blocker_stop_without_start_does_not_raise():
    InputBlocker().stop()


def test_is_admin_returns_bool():
    assert isinstance(is_admin(), bool)
```

- [ ] **Step 2: รันเทสต์ให้เห็นว่าแดง**

```bash
./agent/venv/bin/python -m pytest agent/tests/test_input_control.py -v
```

Expected: FAIL — `ImportError: cannot import name 'InputBlocker'`

- [ ] **Step 3: เพิ่ม import ที่หัวไฟล์**

ใน `agent/modules/input_control.py` แก้บรรทัด `import platform` ที่หัวไฟล์เป็น:

```python
import platform
import threading
```

- [ ] **Step 4: เขียนโค้ดให้ผ่าน**

เพิ่มท้าย `agent/modules/input_control.py`:

```python
# แฟล็ก injected — คนละค่ากันระหว่างคีย์บอร์ดกับเมาส์ สลับกันแล้วบล็อกพัง
LLKHF_INJECTED = 0x10  # KBDLLHOOKSTRUCT.flags
LLMHF_INJECTED = 0x01  # MSLLHOOKSTRUCT.flags

WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14
WM_QUIT = 0x0012


def is_admin():
    """เช็คว่ารันด้วยสิทธิ์ administrator ไหม"""
    if not IS_WINDOWS:
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


if IS_WINDOWS:
    class KBDLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [
            ('vkCode', wintypes.DWORD),
            ('scanCode', wintypes.DWORD),
            ('flags', wintypes.DWORD),
            ('time', wintypes.DWORD),
            ('dwExtraInfo', ULONG_PTR),
        ]

    class MSLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [
            ('pt', wintypes.POINT),
            ('mouseData', wintypes.DWORD),
            ('flags', wintypes.DWORD),
            ('time', wintypes.DWORD),
            ('dwExtraInfo', ULONG_PTR),
        ]

    HOOKPROC = ctypes.WINFUNCTYPE(
        ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM
    )

    user32.SetWindowsHookExW.argtypes = (
        ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD
    )
    user32.SetWindowsHookExW.restype = wintypes.HHOOK
    user32.CallNextHookEx.argtypes = (
        wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM
    )
    user32.CallNextHookEx.restype = ctypes.c_ssize_t
    user32.UnhookWindowsHookEx.argtypes = (wintypes.HHOOK,)
    user32.GetMessageW.argtypes = (
        ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT
    )
    user32.PostThreadMessageW.argtypes = (
        wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
    )


class InputBlocker:
    """
    บล็อกเมาส์และคีย์บอร์ดของนักเรียน

    ติดตั้ง low-level hook ใน thread แยกที่มี message pump ของตัวเอง
    เพราะ WH_KEYBOARD_LL / WH_MOUSE_LL บังคับว่า thread ที่ติดตั้ง hook
    ต้องมีลูป GetMessage ไม่งั้น Windows จะถอด hook ทิ้งเอง

    event ที่มีแฟล็ก injected คือของที่ครูสั่งมา ต้องปล่อยผ่าน
    ไม่งั้นครูจะคุมเครื่องไม่ได้ขณะบล็อกอยู่
    """

    def __init__(self):
        self.is_blocked = False
        self._thread = None
        self._thread_id = None
        self._ready = threading.Event()
        self._kb_hook = None
        self._mouse_hook = None
        # ต้องเก็บ reference ของ callback ไว้ ไม่งั้นถูก GC เก็บแล้วโปรแกรมพัง
        self._kb_proc = None
        self._mouse_proc = None

    def start(self):
        if self.is_blocked:
            return
        self.is_blocked = True
        if not IS_WINDOWS:
            print('[Block] (mock) บล็อกเมาส์และคีย์บอร์ด')
            return
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=3)
        if is_admin():
            try:
                user32.BlockInput(True)
            except Exception as e:
                print(f'[Block] BlockInput ไม่สำเร็จ (ข้ามได้): {e}')

    def stop(self):
        if not self.is_blocked:
            return
        self.is_blocked = False
        if not IS_WINDOWS:
            print('[Block] (mock) ปลดบล็อก')
            return
        if is_admin():
            try:
                user32.BlockInput(False)
            except Exception:
                pass
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        if self._thread:
            self._thread.join(timeout=3)
        self._thread = None
        self._thread_id = None

    def _run(self):
        """รันใน thread แยก — ติดตั้ง hook แล้วเข้า message pump"""
        try:
            self._thread_id = ctypes.windll.kernel32.GetCurrentThreadId()

            def kb_handler(ncode, wparam, lparam):
                if ncode >= 0 and self.is_blocked:
                    info = ctypes.cast(
                        lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)
                    ).contents
                    if not (info.flags & LLKHF_INJECTED):
                        return 1  # มาจากมือนักเรียน กลืนทิ้ง
                return user32.CallNextHookEx(None, ncode, wparam, lparam)

            def mouse_handler(ncode, wparam, lparam):
                if ncode >= 0 and self.is_blocked:
                    info = ctypes.cast(
                        lparam, ctypes.POINTER(MSLLHOOKSTRUCT)
                    ).contents
                    if not (info.flags & LLMHF_INJECTED):
                        return 1
                return user32.CallNextHookEx(None, ncode, wparam, lparam)

            self._kb_proc = HOOKPROC(kb_handler)
            self._mouse_proc = HOOKPROC(mouse_handler)
            self._kb_hook = user32.SetWindowsHookExW(
                WH_KEYBOARD_LL, self._kb_proc, None, 0)
            self._mouse_hook = user32.SetWindowsHookExW(
                WH_MOUSE_LL, self._mouse_proc, None, 0)

            if not self._kb_hook or not self._mouse_hook:
                print(f'[Block] ติดตั้ง hook ไม่สำเร็จ '
                      f'error={ctypes.get_last_error()}')
                self.is_blocked = False
                return
        finally:
            self._ready.set()

        try:
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                pass
        except Exception as e:
            print(f'[Block] message pump ผิดพลาด: {e}')
        finally:
            # ปลดบล็อกเสมอ ไม่ปล่อยให้เครื่องค้างในสถานะบล็อก
            if self._kb_hook:
                user32.UnhookWindowsHookEx(self._kb_hook)
            if self._mouse_hook:
                user32.UnhookWindowsHookEx(self._mouse_hook)
            self._kb_hook = None
            self._mouse_hook = None
            self.is_blocked = False
```

- [ ] **Step 5: รันเทสต์ให้ผ่าน**

```bash
./agent/venv/bin/python -m pytest agent/tests/test_input_control.py -v
```

Expected: PASS 16 passed

- [ ] **Step 6: Commit**

```bash
git add agent/modules/input_control.py agent/tests/test_input_control.py
git commit -m "feat(agent): add low-level hook input blocker"
```

---

### Task 5: แถบแจ้งเตือนบนหน้าจอนักเรียน

**Files:**
- Modify: `agent/modules/screen_lock.py`

**Interfaces:**
- Consumes: คลาส `ScreenController` ที่มีอยู่
- Produces: `ScreenController.show_input_banner(text: str)`, `ScreenController.hide_input_banner()`

- [ ] **Step 1: เพิ่ม state ใน `__init__`**

ใน `agent/modules/screen_lock.py` ที่ `ScreenController.__init__` เพิ่มบรรทัดนี้ก่อน `if HAS_TK:`

```python
        self.banner_window = None
```

- [ ] **Step 2: เพิ่มเมธอด**

เพิ่มก่อนเมธอด `message` ในคลาส `ScreenController`:

```python
    # ---- BANNER (แจ้งนักเรียนว่ากำลังถูกควบคุม/บล็อก) ----
    def show_input_banner(self, text):
        """แถบเล็ก ๆ กลางบนจอ ไม่มีขอบ topmost — เรียกผ่าน gui_queue เท่านั้น"""
        if not self.available:
            print(f'[Banner] (mock) {text}')
            return
        if self.banner_window is not None:
            for child in self.banner_window.winfo_children():
                if isinstance(child, tk.Label):
                    child.config(text=text)
            return

        win = tk.Toplevel(self.root)
        self.banner_window = win
        win.overrideredirect(True)
        win.attributes('-topmost', True)
        win.configure(bg='#dc2626')
        tk.Label(win, text=text, bg='#dc2626', fg='white',
                 font=('Segoe UI', 12, 'bold'), padx=20, pady=8).pack()
        win.update_idletasks()
        screen_w = win.winfo_screenwidth()
        win_w = win.winfo_width()
        win.geometry(f'+{(screen_w - win_w) // 2}+0')

    def hide_input_banner(self):
        if self.banner_window is not None:
            try:
                self.banner_window.destroy()
            except Exception:
                pass
            self.banner_window = None
```

- [ ] **Step 3: ตรวจว่า import ได้ไม่พัง**

```bash
./agent/venv/bin/python -c "import sys; sys.path.insert(0,'agent'); from modules.screen_lock import ScreenController; c=ScreenController(); c.show_input_banner('ทดสอบ'); c.hide_input_banner(); print('OK')"
```

Expected: พิมพ์ `OK` (บน macOS จะเห็น mock print ด้วยถ้าไม่มีจอ)

- [ ] **Step 4: Commit**

```bash
git add agent/modules/screen_lock.py
git commit -m "feat(agent): add on-screen banner for remote control and input block"
```

---

### Task 6: ต่อ agent เข้ากับ event

**Files:**
- Modify: `agent/main.py`

**Interfaces:**
- Consumes: `InputInjector`, `InputBlocker`, `InputState`, `is_admin` จาก Task 1–4; `show_input_banner` / `hide_input_banner` จาก Task 5
- Produces: agent รับ event `remote_control_start`, `remote_control_stop`, `remote_input`, `input_block` และส่ง `input_state` กลับ

- [ ] **Step 1: เพิ่ม import และ state ระดับโมดูล**

ใน `agent/main.py` เพิ่มบรรทัด import หลัง `from modules.updater import apply_update`:

```python
from modules.input_control import InputInjector, InputBlocker, InputState, is_admin
```

เพิ่มหลังบรรทัด `share_state = {...}`:

```python
# ควบคุม/บล็อก input
injector = InputInjector()
blocker = InputBlocker()
input_state = InputState()
```

- [ ] **Step 2: เพิ่มฟังก์ชันจัดการสถานะ**

เพิ่มก่อนบล็อก `# ==== SOCKET EVENTS ====` ใน `agent/main.py`:

```python
def _sync_input_block():
    """ปรับการบล็อกจริงกับแถบแจ้งเตือนให้ตรงกับ InputState แล้วรายงานกลับ"""
    want = input_state.should_block(time.time())
    if want and not blocker.is_blocked:
        blocker.start()
    elif not want and blocker.is_blocked:
        blocker.stop()

    if input_state.control_active:
        gui_queue.put(('input_banner', 'ครูกำลังควบคุมเครื่องนี้'))
    elif input_state.block_manual:
        gui_queue.put(('input_banner', 'ครูปิดเมาส์และคีย์บอร์ดชั่วคราว'))
    else:
        gui_queue.put(('input_banner_hide',))

    try:
        if sio.connected:
            sio.emit('input_state', {
                'mac_address': mac_address,
                'control': input_state.control_active,
                'blocked': blocker.is_blocked,
                'is_admin': is_admin(),
            })
    except Exception:
        pass


def input_watchdog_loop():
    """ปลดบล็อกเองถ้าครูเงียบเกิน 30 วินาที ไม่รอ socket.io รู้ตัว"""
    while True:
        time.sleep(2)
        if blocker.is_blocked and not input_state.should_block(time.time()):
            print('[Input] watchdog: ครูเงียบนานเกินไป ปลดบล็อก')
            input_state.clear()
            _sync_input_block()
```

- [ ] **Step 3: เพิ่ม socket handler**

เพิ่มหลัง `on_stop_screenshot` ใน `agent/main.py`:

```python
# ---- ควบคุมเมาส์/คีย์บอร์ดระยะไกล ----
@sio.on('remote_control_start')
def on_remote_control_start(data):
    print(f'[{hostname}] ครูเข้าควบคุมเครื่อง')
    input_state.set_control(True, time.time())
    _sync_input_block()


@sio.on('remote_control_stop')
def on_remote_control_stop(data):
    print(f'[{hostname}] ครูออกจากโหมดควบคุม')
    input_state.set_control(False, time.time())
    _sync_input_block()


@sio.on('remote_input')
def on_remote_input(data):
    # ไม่อยู่ในโหมดควบคุม = ทิ้ง ไม่ทำตาม
    if not input_state.control_active:
        return
    input_state.touch(time.time())
    t = data.get('t')
    try:
        if t == 'm':
            injector.move(data['x'], data['y'])
        elif t == 'b':
            injector.button(data['btn'], data['down'], data.get('x'), data.get('y'))
        elif t == 's':
            injector.scroll(data['dy'])
        elif t == 'k':
            injector.key(data['vk'], data['down'])
        elif t == 'txt':
            injector.type_text(data['s'])
    except Exception as e:
        print(f'[Input] ทำคำสั่ง {t} ไม่สำเร็จ: {e}')


@sio.on('input_block')
def on_input_block(data):
    blocked = bool(data.get('blocked'))
    print(f'[{hostname}] ครูสั่ง{"ปิด" if blocked else "เปิด"}เมาส์/คีย์บอร์ด')
    input_state.set_manual(blocked, time.time())
    _sync_input_block()
```

- [ ] **Step 4: ปลดบล็อกตอนหลุดการเชื่อมต่อ (fail-open)**

แก้ฟังก์ชัน `disconnect` ใน `agent/main.py` ให้เป็น:

```python
@sio.event
def disconnect():
    print(f'[{hostname}] หลุดการเชื่อมต่อ')
    # Fail-open: ถ้าหน้าล็อกอินเปิดค้างอยู่ตอนหลุดการเชื่อมต่อ ให้ปิดทิ้ง
    # เพื่อให้นักเรียนใช้เครื่องต่อได้ (ไม่ถูกล็อกค้างเพราะครูออฟไลน์)
    gui_queue.put(('close_login',))
    # Fail-open: ปลดบล็อกเมาส์/คีย์บอร์ดทันที ไม่ปล่อยให้เครื่องใช้ไม่ได้
    input_state.clear()
    if blocker.is_blocked:
        blocker.stop()
    gui_queue.put(('input_banner_hide',))
```

- [ ] **Step 5: ต่อ gui_queue เข้ากับแถบแจ้งเตือน**

ใน `process_gui_action` ของ `agent/main.py` เพิ่มก่อน `elif kind == 'exit_request':`

```python
    elif kind == 'input_banner':
        screen_ctl.show_input_banner(action[1])
    elif kind == 'input_banner_hide':
        screen_ctl.hide_input_banner()
```

- [ ] **Step 6: เริ่ม watchdog thread**

ใน `main()` ของ `agent/main.py` เพิ่มหลังบรรทัด `threading.Thread(target=connect_loop, daemon=True).start()`:

```python
    threading.Thread(target=input_watchdog_loop, daemon=True).start()
```

- [ ] **Step 7: ตรวจว่า syntax ถูกและ import ได้**

```bash
./agent/venv/bin/python -c "import ast; ast.parse(open('agent/main.py').read()); print('syntax OK')"
```

Expected: `syntax OK`

- [ ] **Step 8: Commit**

```bash
git add agent/main.py
git commit -m "feat(agent): wire remote input control events with fail-open unblock"
```

---

### Task 7: ส่งต่อ event ที่ backend

**Files:**
- Modify: `backend/sockets/events.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_input_events.py`

**Interfaces:**
- Consumes: `_teacher_only`, `_route_target`, `teacher_sids` ที่มีอยู่ใน `events.py`
- Produces: handler ของ `remote_control_start`, `remote_control_stop`, `remote_input`, `input_block`, `input_state`

- [ ] **Step 1: ติดตั้ง pytest ฝั่ง backend**

```bash
./backend/venv/bin/pip install pytest==8.3.4
echo "pytest==8.3.4" > backend/requirements-dev.txt
```

- [ ] **Step 2: สร้าง conftest ที่ชี้ DB ไป temp**

สร้าง `backend/tests/conftest.py`:

```python
"""ชี้ฐานข้อมูลไปไฟล์ชั่วคราวก่อน import app
เพราะ app.py รัน db.create_all() + seed ตอน import ห้ามไปแตะ DB จริงของครู"""
import os
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_BACKEND = os.path.dirname(_HERE)
sys.path.insert(0, _BACKEND)

_tmp = tempfile.mkdtemp(prefix='educontrol-test-')
os.environ['DATABASE_URL'] = f'sqlite:///{_tmp}/test.db'
os.environ['AGENT_DIST_DIR'] = f'{_tmp}/agent_dist'
```

- [ ] **Step 3: เขียนเทสต์ที่ต้องแดง**

สร้าง `backend/tests/test_input_events.py`:

```python
import jwt
import pytest

import app as appmod
from sockets import events


def _teacher_token():
    """JWT ของครูจริง — ทดสอบเส้นทางยืนยันตัวตนเดียวกับที่หน้าเว็บใช้
    ไม่ใช่ไปแหย่ teacher_sids ตรง ๆ ซึ่งจะข้ามด่านที่ต้องการทดสอบ"""
    return jwt.encode(
        {'role': 'teacher', 'name': 'ครูทดสอบ'},
        appmod.app.config['SECRET_KEY'],
        algorithm='HS256',
    )


@pytest.fixture
def routed(monkeypatch):
    """ดัก _route_target เพื่อดูว่า event ถูกส่งต่อให้เครื่องปลายทางจริงไหม"""
    calls = []
    monkeypatch.setattr(events, '_route_target',
                        lambda event, data: calls.append((event, data)))
    return calls


def test_client_without_token_cannot_send_remote_input(routed):
    """ด่านสำคัญที่สุดของงานนี้ — คนที่ไม่ได้ยืนยันตัวตนเป็นครู
    ต้องสั่งเมาส์/คีย์บอร์ดเข้าเครื่องนักเรียนไม่ได้"""
    c = appmod.socketio.test_client(appmod.app)
    c.emit('remote_input', {'target': 'aa:bb', 't': 'm', 'x': 0.5, 'y': 0.5})
    c.disconnect()
    assert routed == []


def test_teacher_remote_input_is_routed(routed):
    c = appmod.socketio.test_client(appmod.app, auth={'token': _teacher_token()})
    c.emit('remote_input', {'target': 'aa:bb', 't': 'm', 'x': 0.5, 'y': 0.5})
    c.disconnect()
    assert len(routed) == 1
    event, data = routed[0]
    assert event == 'remote_input'
    assert data['target'] == 'aa:bb'
    assert data['t'] == 'm'


def test_client_without_token_cannot_block_input(routed):
    c = appmod.socketio.test_client(appmod.app)
    c.emit('input_block', {'target': 'all', 'blocked': True})
    c.disconnect()
    assert routed == []


def test_teacher_block_input_is_routed(routed):
    c = appmod.socketio.test_client(appmod.app, auth={'token': _teacher_token()})
    c.emit('input_block', {'target': 'all', 'blocked': True})
    c.disconnect()
    assert routed == [('input_block', {'target': 'all', 'blocked': True})]


def test_control_start_stop_are_routed_for_teacher(routed):
    c = appmod.socketio.test_client(appmod.app, auth={'token': _teacher_token()})
    c.emit('remote_control_start', {'target': 'aa:bb'})
    c.emit('remote_control_stop', {'target': 'aa:bb'})
    c.disconnect()
    assert [e for e, _ in routed] == ['remote_control_start', 'remote_control_stop']


def test_input_state_is_relayed_to_teachers():
    """agent รายงานสถานะกลับ -> ครูที่ต่ออยู่ต้องได้รับ"""
    teacher = appmod.socketio.test_client(appmod.app, auth={'token': _teacher_token()})
    teacher.get_received()  # ล้างของที่ค้างตอน connect
    agent = appmod.socketio.test_client(appmod.app)
    agent.emit('input_state', {
        'mac_address': 'aa:bb', 'control': True, 'blocked': True, 'is_admin': False,
    })
    received = teacher.get_received()
    teacher.disconnect()
    agent.disconnect()
    payloads = [r['args'][0] for r in received if r['name'] == 'input_state']
    assert payloads == [{
        'mac_address': 'aa:bb', 'control': True, 'blocked': True, 'is_admin': False,
    }]
```

- [ ] **Step 4: รันเทสต์ให้เห็นว่าแดง**

```bash
./backend/venv/bin/python -m pytest backend/tests/test_input_events.py -v
```

Expected: FAIL — เทสต์ที่คาดว่า event ถูกส่งต่อจะตก เพราะยังไม่ได้ลงทะเบียน handler (`routed` ว่างเปล่า และ `test_input_state_is_relayed_to_teachers` ไม่ได้รับอะไร)

หมายเหตุ: เทสต์ `test_client_without_token_*` จะผ่านตั้งแต่ยังไม่เขียนโค้ด เพราะยังไม่มี handler ให้เรียก — ถือว่าปกติ มันจะมีความหมายจริงหลังเพิ่ม handler แล้ว

- [ ] **Step 5: เพิ่ม handler**

เพิ่มท้าย `backend/sockets/events.py`:

```python
# ---- ควบคุมเมาส์/คีย์บอร์ดเครื่องนักเรียน ----
@socketio.on('remote_control_start')
@_teacher_only
def handle_remote_control_start(data):
    # data: {target: <mac>}
    _route_target('remote_control_start', data)


@socketio.on('remote_control_stop')
@_teacher_only
def handle_remote_control_stop(data):
    # data: {target: <mac>}
    _route_target('remote_control_stop', data)


@socketio.on('remote_input')
@_teacher_only
def handle_remote_input(data):
    # data: {target: <mac>, t: 'm'|'b'|'s'|'k'|'txt', ...}
    _route_target('remote_input', data)


@socketio.on('input_block')
@_teacher_only
def handle_input_block(data):
    # data: {target: 'all'|<mac>, blocked: bool}
    _route_target('input_block', data)


@socketio.on('input_state')
def handle_input_state(data):
    """agent รายงานสถานะกลับ — ส่งต่อให้ครูทุกคนเห็น"""
    socketio.emit('input_state', {
        'mac_address': data.get('mac_address'),
        'control': bool(data.get('control')),
        'blocked': bool(data.get('blocked')),
        'is_admin': bool(data.get('is_admin')),
    }, room='teachers')
```

- [ ] **Step 6: รันเทสต์ให้ผ่าน**

```bash
./backend/venv/bin/python -m pytest backend/tests/test_input_events.py -v
```

Expected: PASS 6 passed

- [ ] **Step 7: Commit**

```bash
git add backend/sockets/events.py backend/tests/ backend/requirements-dev.txt
git commit -m "feat(backend): route remote input control events"
```

---

### Task 8: แปลงปุ่มคีย์บอร์ดฝั่งครู

**Files:**
- Create: `frontend/src/lib/keymap.ts`
- Create: `frontend/src/lib/keymap.test.ts`
- Modify: `frontend/package.json`

**Interfaces:**
- Consumes: ไม่มี
- Produces: type `RemoteInputEvent`, ฟังก์ชัน `keyToRemote(e: KeyboardEvent | React.KeyboardEvent, down: boolean): RemoteInputEvent | null`

- [ ] **Step 1: ติดตั้ง vitest**

```bash
cd frontend && npm install -D vitest
```

ไม่ปักหมุดเวอร์ชัน เพราะโปรเจกต์ใช้ Vite 8 ซึ่งใหม่กว่าที่ vitest รุ่นเก่ารองรับ ปล่อยให้ npm เลือกรุ่นที่เข้ากันได้เอง — ถ้า npm เตือน peer dependency ขัดกัน ให้ติดตั้ง `vitest@latest` แล้วรันเทสต์ยืนยันว่าใช้ได้จริง

เพิ่มใน `scripts` ของ `frontend/package.json`:

```json
    "test": "vitest run",
```

- [ ] **Step 2: เขียนเทสต์ที่ต้องแดง**

สร้าง `frontend/src/lib/keymap.test.ts`:

```ts
import { describe, it, expect } from 'vitest';
import { keyToRemote } from './keymap';

const ev = (o: Partial<KeyboardEvent>) =>
  ({ key: '', code: '', ctrlKey: false, altKey: false, metaKey: false, ...o }) as KeyboardEvent;

describe('keyToRemote', () => {
  it('ส่งอักขระธรรมดาเป็นข้อความ', () => {
    expect(keyToRemote(ev({ key: 'a', code: 'KeyA' }), true)).toEqual({ t: 'txt', s: 'a' });
  });

  it('ส่งภาษาไทยเป็นข้อความได้', () => {
    expect(keyToRemote(ev({ key: 'ก', code: 'KeyD' }), true)).toEqual({ t: 'txt', s: 'ก' });
  });

  it('ไม่ส่งซ้ำตอนปล่อยปุ่มอักขระ', () => {
    expect(keyToRemote(ev({ key: 'a', code: 'KeyA' }), false)).toBeNull();
  });

  it('แปลง Enter เป็น virtual-key', () => {
    expect(keyToRemote(ev({ key: 'Enter', code: 'Enter' }), true)).toEqual({ t: 'k', vk: 0x0d, down: true });
  });

  it('แปลง Backspace ตอนปล่อยปุ่มด้วย', () => {
    expect(keyToRemote(ev({ key: 'Backspace', code: 'Backspace' }), false)).toEqual({ t: 'k', vk: 0x08, down: false });
  });

  it('Ctrl+C ไปเป็น virtual-key ไม่ใช่ข้อความ', () => {
    expect(keyToRemote(ev({ key: 'c', code: 'KeyC', ctrlKey: true }), true)).toEqual({ t: 'k', vk: 0x43, down: true });
  });

  it('ตัวเลขตอนกด Ctrl ไปเป็น virtual-key', () => {
    expect(keyToRemote(ev({ key: '1', code: 'Digit1', ctrlKey: true }), true)).toEqual({ t: 'k', vk: 0x31, down: true });
  });

  it('ปุ่ม Control เองส่งเป็น virtual-key', () => {
    expect(keyToRemote(ev({ key: 'Control', code: 'ControlLeft' }), true)).toEqual({ t: 'k', vk: 0x11, down: true });
  });

  it('ปุ่มที่แปลงไม่ได้คืน null', () => {
    expect(keyToRemote(ev({ key: 'F13', code: 'F13' }), true)).toBeNull();
  });
});
```

- [ ] **Step 3: รันเทสต์ให้เห็นว่าแดง**

```bash
cd frontend && npx vitest run src/lib/keymap.test.ts
```

Expected: FAIL — หา `./keymap` ไม่เจอ

- [ ] **Step 4: เขียนโค้ดให้ผ่าน**

สร้าง `frontend/src/lib/keymap.ts`:

```ts
// แปลง KeyboardEvent ของเบราว์เซอร์เป็น payload ที่ agent เข้าใจ
//
// กติกา: อักขระธรรมดาส่งเป็นข้อความ (t:'txt') เพื่อให้พิมพ์ภาษาไทยได้ถูกตัว
// เพราะ virtual-key code พิมพ์ไทยไม่ได้ ส่วนปุ่มพิเศษกับคีย์ลัดส่งเป็น
// virtual-key (t:'k') เพื่อให้ Ctrl+C / Ctrl+V ทำงาน

export type RemoteInputEvent =
  | { t: 'm'; x: number; y: number }
  | { t: 'b'; btn: 'l' | 'r' | 'm'; down: boolean; x: number; y: number }
  | { t: 's'; dy: number }
  | { t: 'k'; vk: number; down: boolean }
  | { t: 'txt'; s: string };

const NAMED_VK: Record<string, number> = {
  Backspace: 0x08, Tab: 0x09, Enter: 0x0d, Escape: 0x1b,
  Shift: 0x10, Control: 0x11, Alt: 0x12, CapsLock: 0x14,
  ' ': 0x20, PageUp: 0x21, PageDown: 0x22, End: 0x23, Home: 0x24,
  ArrowLeft: 0x25, ArrowUp: 0x26, ArrowRight: 0x27, ArrowDown: 0x28,
  Insert: 0x2d, Delete: 0x2e, Meta: 0x5b,
  F1: 0x70, F2: 0x71, F3: 0x72, F4: 0x73, F5: 0x74, F6: 0x75,
  F7: 0x76, F8: 0x77, F9: 0x78, F10: 0x79, F11: 0x7a, F12: 0x7b,
};

/** หา virtual-key จาก e.code — ใช้ตอนกดคีย์ลัด เพราะ e.key เปลี่ยนตามผังแป้น */
function vkFromCode(code: string): number | null {
  if (/^Key[A-Z]$/.test(code)) return 0x41 + (code.charCodeAt(3) - 65);
  if (/^Digit[0-9]$/.test(code)) return 0x30 + Number(code[5]);
  return null;
}

export function keyToRemote(
  e: Pick<KeyboardEvent, 'key' | 'code' | 'ctrlKey' | 'altKey' | 'metaKey'>,
  down: boolean,
): RemoteInputEvent | null {
  const modified = e.ctrlKey || e.altKey || e.metaKey;

  // อักขระเดี่ยวที่ไม่ได้กดร่วมกับ modifier -> ส่งเป็นข้อความ
  if (e.key.length === 1 && !modified && e.key !== ' ') {
    return down ? { t: 'txt', s: e.key } : null;
  }

  const named = NAMED_VK[e.key];
  if (named !== undefined) return { t: 'k', vk: named, down };

  const fromCode = vkFromCode(e.code);
  if (fromCode !== null) return { t: 'k', vk: fromCode, down };

  return null;
}
```

- [ ] **Step 5: รันเทสต์ให้ผ่าน**

```bash
cd frontend && npx vitest run src/lib/keymap.test.ts
```

Expected: PASS 9 passed

- [ ] **Step 6: Commit**

```bash
git add frontend/src/lib/keymap.ts frontend/src/lib/keymap.test.ts frontend/package.json frontend/package-lock.json
git commit -m "feat(frontend): add keyboard event to remote input mapping"
```

---

### Task 9: โหมดควบคุมใน RemoteViewModal

**Files:**
- Modify: `frontend/src/components/RemoteViewModal.tsx`

**Interfaces:**
- Consumes: `keyToRemote`, `RemoteInputEvent` จาก Task 8
- Produces: RemoteViewModal ที่ส่ง event `remote_control_start` / `remote_control_stop` / `remote_input`

- [ ] **Step 1: เพิ่ม import และ state**

แทนที่ 4 บรรทัดแรกของ `frontend/src/components/RemoteViewModal.tsx`:

```tsx
import React, { useEffect, useRef, useState } from 'react';
import { X, MousePointerClick, Eye } from 'lucide-react';
import { Socket } from 'socket.io-client';
import { keyToRemote, type RemoteInputEvent } from '../lib/keymap';
```

เพิ่มหลังบรรทัด `const [imageSrc, setImageSrc] = useState<string | null>(null);`

```tsx
  const [controlling, setControlling] = useState(false);
  const surfaceRef = useRef<HTMLDivElement>(null);
  const lastMoveRef = useRef(0);
```

- [ ] **Step 2: เพิ่มฟังก์ชันส่ง event**

เพิ่มหลัง `useEffect` ที่มีอยู่:

```tsx
  // เข้า/ออกโหมดควบคุม
  useEffect(() => {
    if (!socket || !controlling) return;
    socket.emit('remote_control_start', { target: macAddress });
    surfaceRef.current?.focus();
    return () => { socket.emit('remote_control_stop', { target: macAddress }); };
  }, [socket, controlling, macAddress]);

  const send = (ev: RemoteInputEvent) => {
    if (socket && controlling) socket.emit('remote_input', { target: macAddress, ...ev });
  };

  // แปลงตำแหน่งเมาส์บนภาพเป็นสัดส่วน 0-1 ของจอนักเรียน
  const norm = (e: React.MouseEvent) => {
    const r = e.currentTarget.getBoundingClientRect();
    return { x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height };
  };

  const onMouseMove = (e: React.MouseEvent) => {
    if (!controlling) return;
    const now = performance.now();
    if (now - lastMoveRef.current < 25) return; // ~40 ครั้ง/วินาที
    lastMoveRef.current = now;
    const { x, y } = norm(e);
    send({ t: 'm', x, y });
  };

  const onMouseBtn = (e: React.MouseEvent, down: boolean) => {
    if (!controlling) return;
    e.preventDefault();
    const btn = e.button === 2 ? 'r' : e.button === 1 ? 'm' : 'l';
    const { x, y } = norm(e);
    send({ t: 'b', btn, down, x, y });
  };

  const onWheel = (e: React.WheelEvent) => {
    if (!controlling) return;
    send({ t: 's', dy: e.deltaY > 0 ? -120 : 120 });
  };

  const onKey = (e: React.KeyboardEvent, down: boolean) => {
    if (!controlling) return;
    e.preventDefault();
    const ev = keyToRemote(e.nativeEvent, down);
    if (ev) send(ev);
  };
```

- [ ] **Step 3: เพิ่มปุ่มสลับโหมดในแถบหัว**

แทนที่ div ที่ครอบปุ่มปิด (บล็อกที่ขึ้นต้นด้วย `<div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>`) ด้วย:

```tsx
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <button
              className={`btn btn-sm ${controlling ? 'btn-danger' : 'btn-ghost'}`}
              onClick={() => setControlling(v => !v)}
              title={controlling ? 'ออกจากโหมดควบคุม' : 'เข้าควบคุมเมาส์และคีย์บอร์ด'}
            >
              {controlling ? <><Eye size={13} /> ดูอย่างเดียว</> : <><MousePointerClick size={13} /> เข้าควบคุม</>}
            </button>
            <button className="btn-icon" title="ปิด" onClick={onClose} style={{ color: 'var(--red)' }}>
              <X size={16} />
            </button>
          </div>
```

- [ ] **Step 4: ครอบภาพด้วย surface ที่ดัก input**

แทนที่ div ที่ครอบภาพ (บล็อกที่ขึ้นต้นด้วย `<div style={{ background: '#000', minHeight: '440px'`) — เปลี่ยนแท็กเปิดเป็น:

```tsx
        <div
          ref={surfaceRef}
          tabIndex={controlling ? 0 : -1}
          onMouseMove={onMouseMove}
          onMouseDown={e => onMouseBtn(e, true)}
          onMouseUp={e => onMouseBtn(e, false)}
          onContextMenu={e => e.preventDefault()}
          onWheel={onWheel}
          onKeyDown={e => onKey(e, true)}
          onKeyUp={e => onKey(e, false)}
          style={{
            background: '#000', minHeight: '440px', display: 'flex',
            alignItems: 'center', justifyContent: 'center', position: 'relative',
            cursor: controlling ? 'crosshair' : 'default',
            outline: controlling ? '2px solid var(--red)' : 'none',
          }}
        >
```

- [ ] **Step 5: เพิ่มหมายเหตุ Ctrl+Alt+Del**

เพิ่มก่อนปิด `</div>` ของ modal (หลังบล็อก Live Badge):

```tsx
        {controlling && (
          <div style={{ padding: '8px 16px', fontSize: '11px', color: 'var(--text-secondary)', borderTop: '1px solid var(--border)' }}>
            * ส่ง Ctrl+Alt+Del ไม่ได้ — Windows สงวนไว้ให้ระบบ
          </div>
        )}
```

- [ ] **Step 6: ตรวจว่า build ผ่าน**

```bash
cd frontend && npm run build
```

Expected: `tsc -b` ไม่มี error และ vite build สำเร็จ

- [ ] **Step 7: Commit**

```bash
git add frontend/src/components/RemoteViewModal.tsx
git commit -m "feat(frontend): add remote control mode to live view"
```

---

### Task 10: ปุ่มบล็อก input ใน Dashboard

**Files:**
- Modify: `frontend/src/pages/Dashboard.tsx`

**Interfaces:**
- Consumes: event `input_state` จาก Task 7
- Produces: ปุ่มบล็อกรายเครื่องและทั้งห้อง

- [ ] **Step 1: เพิ่มไอคอนที่ import**

ใน `frontend/src/pages/Dashboard.tsx` เพิ่ม `MousePointerBan` เข้าไปในรายการ import จาก `lucide-react` (ต่อท้าย `Ban`)

- [ ] **Step 2: เพิ่ม state**

เพิ่มหลังบรรทัด `const [loginEnabled, setLoginEnabled] = useState(true);`

```tsx
  const [inputBlocked, setInputBlocked] = useState<Record<string, boolean>>({});
  const [nonAdminAgents, setNonAdminAgents] = useState<Record<string, boolean>>({});
```

- [ ] **Step 3: รับ event input_state**

เพิ่มใน `useEffect` ที่ตั้งค่า socket ก่อนบรรทัด `return () => { s.disconnect(); };`

```tsx
    s.on('input_state', (data: { mac_address: string; blocked: boolean; is_admin: boolean }) => {
      setInputBlocked(prev => ({ ...prev, [data.mac_address]: data.blocked }));
      setNonAdminAgents(prev => ({ ...prev, [data.mac_address]: !data.is_admin }));
    });
```

- [ ] **Step 3b: แสดงหมายเหตุเมื่อ agent ไม่ได้รันเป็น admin**

เพิ่มใต้แถบปุ่มด้านบน ก่อนบล็อก `{/* Computers Tab */}`:

```tsx
        {activeTab === 'computers' && online.some(c => nonAdminAgents[c.mac_address]) && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '10px 14px', marginBottom: '14px', fontSize: '12px', background: 'rgba(234,88,12,0.08)', border: '1px solid rgba(234,88,12,0.25)', borderRadius: '10px', color: 'var(--orange)' }}>
            <Shield size={14} />
            บางเครื่องรัน agent โดยไม่มีสิทธิ์ administrator — บล็อกเมาส์/คีย์บอร์ดในหน้าต่างที่รันด้วยสิทธิ์ admin (เช่น Task Manager) ไม่ได้
          </div>
        )}
```

`Shield` ถูก import อยู่แล้วในไฟล์นี้ ไม่ต้องเพิ่ม

- [ ] **Step 4: ส่งคำสั่งบล็อก**

เพิ่มหลังฟังก์ชัน `broadcast`:

```tsx
  const setBlock = (target: string, blocked: boolean) => {
    socket?.emit('input_block', { target, blocked });
    if (target === 'all') {
      setInputBlocked(Object.fromEntries(online.map(c => [c.mac_address, blocked])));
    }
  };
```

หมายเหตุ: ต้องย้ายบรรทัด `const online = Object.values(computers);` ขึ้นไปไว้ก่อนฟังก์ชันนี้

- [ ] **Step 5: เพิ่ม prop และปุ่มใน ComputerCard**

แก้ signature ของ `ComputerCard` เป็น:

```tsx
const ComputerCard = ({ data, onCommand, latestVersion, loginEnabled, blocked, onToggleBlock }: {
  data: ComputerData; onCommand: (mac: string, cmd: string) => void;
  latestVersion: string | null; loginEnabled: boolean;
  blocked: boolean; onToggleBlock: (mac: string, blocked: boolean) => void;
}) => {
```

เพิ่มปุ่มต่อท้ายแถวปุ่ม (หลังบล็อก `.map(...)` ที่สร้างปุ่ม ก่อนปิด `</div>`):

```tsx
        <button
          className="btn-icon"
          title={blocked ? 'เปิดเมาส์และคีย์บอร์ด' : 'ปิดเมาส์และคีย์บอร์ด'}
          onClick={() => onToggleBlock(data.mac_address, !blocked)}
          style={{ flex: 1, color: blocked ? 'var(--red)' : undefined }}
        >
          <MousePointerBan size={14} />
        </button>
```

- [ ] **Step 6: ส่ง prop ตอนเรียกใช้**

แก้จุดที่ render `ComputerCard` เป็น:

```tsx
                <ComputerCard key={pc.mac_address} data={pc} onCommand={handleCommand}
                  latestVersion={latestVersion} loginEnabled={loginEnabled}
                  blocked={!!inputBlocked[pc.mac_address]}
                  onToggleBlock={setBlock} />
```

- [ ] **Step 7: เพิ่มปุ่มทั้งห้อง**

เพิ่มหลังปุ่ม "ปลดล็อกทั้งหมด" ในแถบปุ่มด้านบน:

```tsx
              <button className="btn btn-ghost btn-sm" onClick={() => setBlock('all', true)}>
                <MousePointerBan size={13} /> ปิดเมาส์/คีย์บอร์ดทั้งหมด
              </button>
              <button className="btn btn-ghost btn-sm" onClick={() => setBlock('all', false)}>
                <MousePointerClick size={13} /> เปิดคืนทั้งหมด
              </button>
```

เพิ่ม `MousePointerClick` เข้าไปใน import จาก `lucide-react` ด้วย

- [ ] **Step 8: ตรวจว่า build ผ่าน**

```bash
cd frontend && npm run build
```

Expected: `tsc -b` ไม่มี error และ vite build สำเร็จ

- [ ] **Step 9: รันเทสต์ทั้งหมด**

```bash
./agent/venv/bin/python -m pytest agent/tests/ -v
./backend/venv/bin/python -m pytest backend/tests/ -v
cd frontend && npx vitest run
```

Expected: ผ่านทั้งหมด

- [ ] **Step 10: Commit**

```bash
git add frontend/src/pages/Dashboard.tsx
git commit -m "feat(frontend): add per-machine and classroom input block controls"
```

---

## Checklist ทดสอบด้วยมือบน Windows

`SendInput` และ low-level hook ทดสอบอัตโนมัติบน macOS ไม่ได้ ต้องลองบนเครื่อง Windows จริง ติดตั้ง agent แล้วไล่ทีละข้อ:

- [ ] เลื่อนเมาส์ คลิกซ้าย คลิกขวา ลาก และสกอลล์ ตรงตำแหน่ง
- [ ] พิมพ์ภาษาอังกฤษและภาษาไทยได้ถูกตัว
- [ ] Ctrl+C / Ctrl+V ทำงาน
- [ ] เข้าโหมดควบคุมแล้วเมาส์นักเรียนหยุดทำงาน แต่ครูยังสั่งได้
- [ ] ออกจากโหมดควบคุมแล้วนักเรียนใช้เมาส์ได้ตามเดิม
- [ ] ปุ่มบล็อกแยกทำงานทั้งรายเครื่องและทั้งห้อง
- [ ] บล็อกทั้งห้องไว้ แล้วเข้า-ออกโหมดควบคุมเครื่องหนึ่ง เครื่องนั้นยังบล็อกอยู่
- [ ] ถอดสายแลนเครื่องครู แล้วนักเรียนใช้เมาส์ได้ภายใน 30 วินาที
- [ ] บล็อกทั้งห้องไว้ โดยครูยังเชื่อมต่ออยู่ รอ 60 วินาที นักเรียนต้องยังถูกบล็อกอยู่ (heartbeat กัน watchdog ปลดเอง)
- [ ] ปิด agent ขณะบล็อกอยู่ แล้วเมาส์กลับมาใช้ได้
- [ ] แถบแจ้งเตือนขึ้นและหายตามสถานะ
- [ ] ทดสอบทั้งแบบรันปกติและรันเป็น admin
- [ ] build เป็น .exe ด้วย `agent/build.bat` แล้วยังทำงานครบ

## Checklist การแสดงผลเต็มจอ (แก้เพิ่มภายหลัง)

- [ ] แชร์หน้าจอครู — ภาพเต็มจอนักเรียนจริง ไม่เหลือพื้นดำรอบใหญ่ ๆ
- [ ] แชร์หน้าจอบนจอนักเรียนที่สัดส่วนต่างจากครู — ภาพไม่บิด มีขอบดำเฉพาะด้านที่เหลือ
- [ ] ล็อกหน้าจอ — เต็มจอ ไม่ใช่หน้าต่างเล็กไม่มีขอบ และตัวอักษรอ่านได้พอดีจอ
- [ ] หน้าล็อกอินนักเรียน — เต็มจอ มองไม่เห็นเดสก์ท็อปรอบ ๆ
- [ ] ทดสอบจอ 1366x768 (จอโรงเรียนที่พบบ่อย) ทั้งล็อกและแชร์
- [ ] ทดสอบเครื่องที่ตั้งสเกลการแสดงผล 125% หรือ 150% — เต็มจอจริงและภาพไม่เบลอ
- [ ] ตัวอักษรบนหน้าล็อกอินกับแถบแจ้งเตือนยังอ่านได้ปกติหลังเปิด DPI-aware
