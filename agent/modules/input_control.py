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
