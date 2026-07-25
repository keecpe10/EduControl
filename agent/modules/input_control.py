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
