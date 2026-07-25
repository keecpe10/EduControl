"""
Remote Input Control
====================
- สั่งเมาส์/คีย์บอร์ดเครื่องนักเรียนจากระยะไกล (InputInjector)
- บล็อก input ของนักเรียน (InputBlocker)

ใช้ ctypes เรียก Win32 API ตรง ไม่เพิ่ม dependency
บนระบบที่ไม่ใช่ Windows ทุกอย่างเป็น mock เพื่อให้ dev บน macOS ต่อได้
"""
import platform
import threading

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


# ค่าที่ใส่ใน dwExtraInfo ของ event ที่เราสร้างเอง
# ใช้เป็นลายเซ็นสำรองนอกเหนือจากแฟล็ก injected ของ Windows
EDUCONTROL_SIGNATURE = 0xED0C0001

# ค่าคงที่ Input Type — ค่าแค่ integer ใช้ได้บนทุก platform
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

# ค่าคงที่ Mouse Event Flags — ค่าแค่ integer ใช้ได้บนทุก platform
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_ABSOLUTE = 0x8000

# ค่าคงที่ Keyboard Event Flags — ค่าแค่ integer ใช้ได้บนทุก platform
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL('user32', use_last_error=True)

    ULONG_PTR = wintypes.WPARAM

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


class InputInjector:
    """
    สั่ง input เข้าเครื่อง — ไม่มี state เรียกจาก thread ไหนก็ได้
    (SendInput เป็น thread-safe)
    """

    _BUTTONS = {
        'l': (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
        'r': (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
        'm': (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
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
                if self._kb_hook:
                    user32.UnhookWindowsHookEx(self._kb_hook)
                if self._mouse_hook:
                    user32.UnhookWindowsHookEx(self._mouse_hook)
                self._kb_hook = None
                self._mouse_hook = None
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
