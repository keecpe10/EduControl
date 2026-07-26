"""
Agent Self-Update
=================
ดาวน์โหลด .exe เวอร์ชันใหม่จากเครื่องครู แล้วแทนที่ตัวเอง + รีสตาร์ท

เนื่องจากบน Windows ไฟล์ .exe ที่กำลังรันอยู่แทนที่ตัวเองไม่ได้ จึงใช้วิธี:
  1) โหลดไฟล์ใหม่เป็น EduControlAgent_new.exe
  2) เขียนสคริปต์ .bat ที่รอ agent ปิด แล้วสลับไฟล์ + เปิดใหม่
  3) สั่งรัน .bat แบบ detached แล้วปิด agent ตัวเอง
"""
import os
import sys
import shutil
import tempfile
import subprocess
import urllib.request

# ขนาดขั้นต่ำที่ยอมรับว่าเป็น .exe จริง (ไฟล์จริงมีขนาดหลายสิบ MB)
# กันกรณีเซิร์ฟเวอร์ตอบหน้า error สั้น ๆ แทนไฟล์
MIN_EXE_SIZE = 1_000_000


def is_frozen():
    """True เมื่อรันเป็น .exe (PyInstaller), False เมื่อรันเป็นสคริปต์ dev"""
    return getattr(sys, 'frozen', False)


def is_download_complete(actual_size, expected_size, min_size=MIN_EXE_SIZE):
    """
    ตรวจว่าไฟล์ที่ดาวน์โหลดมาครบถ้วนไหม ก่อนจะเอาไปเขียนทับตัวที่ใช้งานได้อยู่

    - expected_size: ค่าจากเฮดเดอร์ Content-Length (None ถ้าเซิร์ฟเวอร์ไม่ได้บอก)
    - ถ้ารู้ขนาดที่ควรจะเป็น ต้องเท่ากันเป๊ะ — โหลดขาดกลางคันคือสาเหตุที่ทำให้
      agent เสียจนขึ้น "failed to load Python DLL"
    - ถ้าไม่รู้ อย่างน้อยต้องใหญ่กว่า min_size
    """
    if actual_size < min_size:
        return False
    if expected_size is not None and actual_size != expected_size:
        return False
    return True


def _discard(path):
    """ลบไฟล์ที่โหลดมาไม่สมบูรณ์ทิ้ง ไม่ให้ค้างไว้เผลอเอาไปติดตั้ง"""
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def apply_update(download_url):
    """
    ดาวน์โหลดเวอร์ชันใหม่แล้วสลับไฟล์ + รีสตาร์ท
    คืน False ถ้าทำไม่ได้ (เช่นรันเป็นสคริปต์ dev)
    """
    if not is_frozen():
        print(f'[Update] (dev/mock) จะดาวน์โหลดจาก {download_url} และรีสตาร์ท')
        return False

    cur_exe = sys.executable
    install_dir = os.path.dirname(cur_exe)
    exe_name = os.path.basename(cur_exe)
    new_exe = os.path.join(install_dir, 'EduControlAgent_new.exe')

    # 1) ดาวน์โหลดไฟล์ใหม่
    #    ต้องอ่าน Content-Length มาเทียบกับขนาดที่ได้จริง เพราะถ้าโหลดขาดกลางคัน
    #    แล้วปล่อยให้ไปเขียนทับตัวเดิม เครื่องนักเรียนจะเปิด agent ไม่ขึ้นอีกเลย
    print(f'[Update] กำลังดาวน์โหลดเวอร์ชันใหม่จาก {download_url}')
    expected_size = None
    try:
        with urllib.request.urlopen(download_url, timeout=60) as resp:
            header = resp.headers.get('Content-Length')
            if header and header.strip().isdigit():
                expected_size = int(header)
            with open(new_exe, 'wb') as f:
                shutil.copyfileobj(resp, f)
    except Exception as e:
        print(f'[Update] ดาวน์โหลดไม่สำเร็จ: {e}')
        _discard(new_exe)
        return False

    actual_size = os.path.getsize(new_exe) if os.path.exists(new_exe) else 0
    if not is_download_complete(actual_size, expected_size):
        print(f'[Update] ไฟล์ที่โหลดมาไม่ครบ ({actual_size} ไบต์ '
              f'คาดไว้ {expected_size if expected_size is not None else "ไม่ทราบ"}) '
              f'— ยกเลิกการติดตั้ง ใช้เวอร์ชันเดิมต่อ')
        _discard(new_exe)
        return False

    # 2) เขียนสคริปต์อัปเดต
    #    - รอ agent ปิดตัวไม่เกิน ~10 วิ แล้ว "บังคับปิด" ถ้ายังค้าง
    #      (PyInstaller onefile มี 2 process ชื่อเดียวกัน หรืออาจมีหลายอินสแตนซ์)
    #    - ลอง move ซ้ำได้ กันไฟล์ถูกล็อกชั่วคราว
    #    - เขียน log ไว้ตรวจสอบเวลามีปัญหา
    log = os.path.join(tempfile.gettempdir(), 'educontrol_update.log')
    bat = (
        "@echo off\r\n"
        "setlocal enabledelayedexpansion\r\n"
        f'set LOG="{log}"\r\n'
        'echo [%date% %time%] start update >%LOG%\r\n'
        "timeout /t 2 /nobreak >nul\r\n"
        "set /a n=0\r\n"
        ":wait\r\n"
        f'tasklist /fi "imagename eq {exe_name}" 2>nul | find /i "{exe_name}" >nul || goto ready\r\n'
        "set /a n+=1\r\n"
        "if !n! geq 10 (\r\n"
        f'  echo force killing {exe_name} >>%LOG%\r\n'
        f'  taskkill /f /im "{exe_name}" >>%LOG% 2>&1\r\n'
        "  timeout /t 2 /nobreak >nul\r\n"
        "  goto ready\r\n"
        ")\r\n"
        "timeout /t 1 /nobreak >nul\r\n"
        "goto wait\r\n"
        "\r\n"
        ":ready\r\n"
        "set /a m=0\r\n"
        ":retry\r\n"
        f'move /y "{new_exe}" "{cur_exe}" >>%LOG% 2>&1 && goto launch\r\n'
        "set /a m+=1\r\n"
        "if !m! lss 5 ( timeout /t 1 /nobreak >nul & goto retry )\r\n"
        "echo move failed >>%LOG%\r\n"
        "\r\n"
        ":launch\r\n"
        f'echo launching new version >>%LOG%\r\n'
        f'start "" "{cur_exe}"\r\n'
        '(goto) 2>nul & del "%~f0"\r\n'
    )
    bat_path = os.path.join(tempfile.gettempdir(), 'educontrol_update.bat')
    with open(bat_path, 'w', encoding='utf-8') as f:
        f.write(bat)

    # 3) รัน .bat แบบไม่แสดงหน้าต่าง แล้วปิดตัวเอง
    #    CREATE_NO_WINDOW: ไม่ให้ cmd เปิดหน้าต่างดำให้นักเรียนเห็น
    #    (DETACHED_PROCESS ใช้ไม่ได้ เพราะ cmd จะสร้าง console ใหม่ขึ้นมาเอง)
    print('[Update] เริ่มติดตั้งเวอร์ชันใหม่ กำลังรีสตาร์ท...')
    CREATE_NO_WINDOW = 0x08000000
    CREATE_NEW_PROCESS_GROUP = 0x00000200
    subprocess.Popen(
        ['cmd', '/c', bat_path],
        creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
        close_fds=True,
    )
    os._exit(0)
