"""
System Tray Icon
================
แสดงไอคอนใน system tray (มุมขวาล่าง) บอกว่า agent กำลังทำงาน
เมนู "ออกจากโปรแกรม" จะเรียก callback ให้ main thread ถามรหัสผ่านก่อนปิด
"""


def create_tray(on_exit_request, on_logout_request=None):
    """
    สร้างไอคอน tray — คืน object ที่มีเมธอด .run() และ .stop()
    ถ้าสร้างไม่ได้ (ไม่มี pystray/ไม่มีจอ) คืน None
    on_exit_request:  เรียกเมื่อเลือก "ออกจากโปรแกรม" (ต้องใส่รหัสผ่าน)
    on_logout_request: เรียกเมื่อเลือก "ออกจากระบบนักเรียน" (เปลี่ยนผู้ใช้)
    """
    try:
        import pystray
        from PIL import Image, ImageDraw
    except Exception as e:
        print(f'[Tray] ใช้ system tray ไม่ได้: {e}')
        return None

    # วาดไอคอนอย่างง่าย (จอมอนิเตอร์สีน้ำเงิน)
    img = Image.new('RGB', (64, 64), '#ffffff')
    d = ImageDraw.Draw(img)
    d.rectangle([10, 14, 54, 44], fill='#2563eb')
    d.rectangle([26, 44, 38, 52], fill='#2563eb')
    d.rectangle([20, 52, 44, 56], fill='#1e3a8a')

    items = [
        pystray.MenuItem('EduControl Agent (กำลังทำงาน)', None, enabled=False),
        pystray.Menu.SEPARATOR,
    ]
    if on_logout_request is not None:
        items.append(pystray.MenuItem('ออกจากระบบนักเรียน (เปลี่ยนผู้ใช้)',
                                      lambda icon, item: on_logout_request()))
    items.append(pystray.MenuItem('ออกจากโปรแกรม...',
                                  lambda icon, item: on_exit_request()))

    return pystray.Icon('EduControl', img, 'EduControl Agent', pystray.Menu(*items))
