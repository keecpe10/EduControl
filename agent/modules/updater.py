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
import tempfile
import subprocess
import urllib.request


def is_frozen():
    """True เมื่อรันเป็น .exe (PyInstaller), False เมื่อรันเป็นสคริปต์ dev"""
    return getattr(sys, 'frozen', False)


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
    print(f'[Update] กำลังดาวน์โหลดเวอร์ชันใหม่จาก {download_url}')
    try:
        urllib.request.urlretrieve(download_url, new_exe)
    except Exception as e:
        print(f'[Update] ดาวน์โหลดไม่สำเร็จ: {e}')
        return False

    if not os.path.exists(new_exe) or os.path.getsize(new_exe) < 1000:
        print('[Update] ไฟล์ที่โหลดมาไม่ถูกต้อง')
        return False

    # 2) เขียนสคริปต์อัปเดต
    bat = (
        "@echo off\r\n"
        "timeout /t 2 /nobreak >nul\r\n"
        ":wait\r\n"
        f'tasklist /fi "imagename eq {exe_name}" 2>nul | find /i "{exe_name}" >nul '
        "&& ( timeout /t 1 /nobreak >nul & goto wait )\r\n"
        f'move /y "{new_exe}" "{cur_exe}" >nul\r\n'
        f'start "" "{cur_exe}"\r\n'
        'del "%~f0"\r\n'
    )
    bat_path = os.path.join(tempfile.gettempdir(), 'educontrol_update.bat')
    with open(bat_path, 'w', encoding='utf-8') as f:
        f.write(bat)

    # 3) รัน .bat แบบ detached แล้วปิดตัวเอง
    print('[Update] เริ่มติดตั้งเวอร์ชันใหม่ กำลังรีสตาร์ท...')
    DETACHED = 0x00000008  # DETACHED_PROCESS
    subprocess.Popen(['cmd', '/c', bat_path], creationflags=DETACHED, close_fds=True)
    os._exit(0)
