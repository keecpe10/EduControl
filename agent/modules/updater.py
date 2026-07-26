"""
Agent Self-Update
=================
ดาวน์โหลดแพ็กเกจเวอร์ชันใหม่จากเครื่องครู แล้วแทนที่ตัวเอง + รีสตาร์ท

แพ็กเกจเป็น .zip ของ build แบบ onedir (โฟลเดอร์ที่มี EduControlAgent.exe
กับโฟลเดอร์ _internal ที่เก็บ python DLL และไลบรารีทั้งหมด)

เหตุผลที่ใช้ onedir ไม่ใช่ onefile:
  onefile จะแตกไฟล์ทั้งหมดลง %TEMP%\\_MEIxxxx ทุกครั้งที่เปิดโปรแกรม
  ถ้ามีอะไรขวางแค่นิดเดียว (แอนติไวรัสสแกน, ดิสก์เต็ม, สิทธิ์ Temp,
  โฟลเดอร์เก่าค้างล็อก) จะขึ้น "failed to load Python DLL" ทันที
  ทั้งที่ไฟล์ .exe สมบูรณ์ดี — onedir ไม่แตกไฟล์ลง Temp เลยจึงไม่มีปัญหานี้

ลำดับการอัปเดต (ออกแบบให้ "ตรวจให้ครบก่อนแตะของเดิม"):
  1) โหลด .zip มาไว้ที่ temp แล้วเทียบขนาดกับ Content-Length
  2) แตกไฟล์ลงโฟลเดอร์ใหม่ข้าง ๆ ที่ติดตั้ง แล้วตรวจว่าครบจริง
  3) ผ่านแล้วค่อยเขียนสคริปต์ .bat ให้รอ agent ปิด แล้วสลับโฟลเดอร์ + เปิดใหม่
  ถ้าขั้นไหนไม่ผ่าน จะทิ้งของที่โหลดมาและใช้เวอร์ชันเดิมต่อ โดยไม่แตะของเดิมเลย
"""
import os
import sys
import shutil
import zipfile
import tempfile
import subprocess
import urllib.request

EXE_NAME = 'EduControlAgent.exe'
INTERNAL_DIR = '_internal'  # โฟลเดอร์ที่ PyInstaller onedir เก็บ DLL/ไลบรารี

# ขนาดขั้นต่ำที่ยอมรับว่าเป็นแพ็กเกจจริง (ของจริงมีขนาดหลายสิบ MB)
# กันกรณีเซิร์ฟเวอร์ตอบหน้า error สั้น ๆ แทนไฟล์
MIN_PACKAGE_SIZE = 1_000_000


def is_frozen():
    """True เมื่อรันเป็น .exe (PyInstaller), False เมื่อรันเป็นสคริปต์ dev"""
    return getattr(sys, 'frozen', False)


def is_download_complete(actual_size, expected_size, min_size=MIN_PACKAGE_SIZE):
    """
    ตรวจว่าไฟล์ที่ดาวน์โหลดมาครบถ้วนไหม ก่อนจะเอาไปติดตั้งทับของเดิม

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


def is_valid_package(folder):
    """
    ตรวจว่าโฟลเดอร์ที่แตกไฟล์ออกมาเป็นแพ็กเกจ agent ที่ใช้งานได้จริง

    ต้องมีทั้ง EduControlAgent.exe และโฟลเดอร์ _internal ที่ไม่ว่าง
    เพราะ _internal คือที่อยู่ของ python DLL — ถ้าขาดไปจะติดตั้งแล้วเปิดไม่ขึ้น
    ต้องจับให้ได้ตรงนี้ ก่อนจะไปแตะของเดิมที่ยังใช้งานได้อยู่
    """
    if not folder or not os.path.isdir(folder):
        return False
    if not os.path.isfile(os.path.join(folder, EXE_NAME)):
        return False
    internal = os.path.join(folder, INTERNAL_DIR)
    if not os.path.isdir(internal):
        return False
    return any(os.scandir(internal))


def _discard(path):
    """ลบไฟล์/โฟลเดอร์ที่โหลดมาไม่สมบูรณ์ทิ้ง ไม่ให้ค้างไว้เผลอเอาไปติดตั้ง"""
    try:
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def _download_package(download_url, dest_zip):
    """โหลด .zip มาไว้ที่ dest_zip แล้วตรวจว่าครบ — คืน True ถ้าใช้ได้"""
    expected_size = None
    try:
        with urllib.request.urlopen(download_url, timeout=120) as resp:
            header = resp.headers.get('Content-Length')
            if header and header.strip().isdigit():
                expected_size = int(header)
            with open(dest_zip, 'wb') as f:
                shutil.copyfileobj(resp, f)
    except Exception as e:
        print(f'[Update] ดาวน์โหลดไม่สำเร็จ: {e}')
        return False

    actual_size = os.path.getsize(dest_zip) if os.path.exists(dest_zip) else 0
    if not is_download_complete(actual_size, expected_size):
        print(f'[Update] ไฟล์ที่โหลดมาไม่ครบ ({actual_size} ไบต์ '
              f'คาดไว้ {expected_size if expected_size is not None else "ไม่ทราบ"})')
        return False
    return True


def apply_update(download_url):
    """
    ดาวน์โหลดเวอร์ชันใหม่ ตรวจให้ครบ แล้วสลับโฟลเดอร์ + รีสตาร์ท
    คืน False ถ้าทำไม่ได้ (เช่นรันเป็นสคริปต์ dev หรือแพ็กเกจไม่ผ่านการตรวจ)
    """
    if not is_frozen():
        print(f'[Update] (dev/mock) จะดาวน์โหลดจาก {download_url} และรีสตาร์ท')
        return False

    cur_exe = sys.executable
    install_dir = os.path.dirname(cur_exe)
    staging = os.path.join(tempfile.gettempdir(), 'educontrol_update_new')
    zip_path = os.path.join(tempfile.gettempdir(), 'educontrol_update.zip')

    # เริ่มจากสภาพสะอาด เผื่อรอบก่อนค้างไว้
    _discard(staging)
    _discard(zip_path)

    # 1) ดาวน์โหลด + ตรวจขนาด
    print(f'[Update] กำลังดาวน์โหลดเวอร์ชันใหม่จาก {download_url}')
    if not _download_package(download_url, zip_path):
        _discard(zip_path)
        print('[Update] ยกเลิกการติดตั้ง ใช้เวอร์ชันเดิมต่อ')
        return False

    # 2) แตกไฟล์ลงที่พักแล้วตรวจว่าครบ — ยังไม่แตะของเดิม
    try:
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(staging)
    except Exception as e:
        print(f'[Update] แตกไฟล์ไม่สำเร็จ: {e}')
        _discard(zip_path)
        _discard(staging)
        return False
    _discard(zip_path)

    # บาง zip ห่อไว้อีกชั้นเป็นโฟลเดอร์ชื่อเดียวกัน — เขยิบเข้าไปให้ถูกชั้น
    inner = os.path.join(staging, 'EduControlAgent')
    if not is_valid_package(staging) and is_valid_package(inner):
        staging = inner

    if not is_valid_package(staging):
        print('[Update] แพ็กเกจที่โหลดมาไม่สมบูรณ์ (ขาด .exe หรือ _internal) '
              '— ยกเลิกการติดตั้ง ใช้เวอร์ชันเดิมต่อ')
        _discard(staging)
        return False

    # 3) ถึงตรงนี้ของใหม่ผ่านการตรวจแล้ว ค่อยสลับของเดิมได้
    log = os.path.join(tempfile.gettempdir(), 'educontrol_update.log')
    backup = install_dir + '_old'
    bat = (
        "@echo off\r\n"
        "setlocal enabledelayedexpansion\r\n"
        f'set LOG="{log}"\r\n'
        'echo [%date% %time%] start update >%LOG%\r\n'
        "timeout /t 2 /nobreak >nul\r\n"
        "set /a n=0\r\n"
        ":wait\r\n"
        f'tasklist /fi "imagename eq {EXE_NAME}" 2>nul | find /i "{EXE_NAME}" >nul || goto ready\r\n'
        "set /a n+=1\r\n"
        "if !n! geq 10 (\r\n"
        f'  echo force killing {EXE_NAME} >>%LOG%\r\n'
        f'  taskkill /f /im "{EXE_NAME}" >>%LOG% 2>&1\r\n'
        "  timeout /t 2 /nobreak >nul\r\n"
        "  goto ready\r\n"
        ")\r\n"
        "timeout /t 1 /nobreak >nul\r\n"
        "goto wait\r\n"
        "\r\n"
        ":ready\r\n"
        # เก็บของเดิมไว้ก่อน ถ้าย้ายของใหม่เข้าไม่สำเร็จจะได้เอากลับมาได้
        f'rd /s /q "{backup}" >nul 2>&1\r\n'
        f'move /y "{install_dir}" "{backup}" >>%LOG% 2>&1\r\n'
        f'move /y "{staging}" "{install_dir}" >>%LOG% 2>&1 && goto ok\r\n'
        f'echo move failed, rolling back >>%LOG%\r\n'
        f'move /y "{backup}" "{install_dir}" >>%LOG% 2>&1\r\n'
        f'start "" "{cur_exe}"\r\n'
        '(goto) 2>nul & del "%~f0"\r\n'
        "\r\n"
        ":ok\r\n"
        f'rd /s /q "{backup}" >nul 2>&1\r\n'
        f'echo launching new version >>%LOG%\r\n'
        f'start "" "{cur_exe}"\r\n'
        '(goto) 2>nul & del "%~f0"\r\n'
    )
    bat_path = os.path.join(tempfile.gettempdir(), 'educontrol_update.bat')
    with open(bat_path, 'w', encoding='utf-8') as f:
        f.write(bat)

    # 4) รัน .bat แบบไม่แสดงหน้าต่าง แล้วปิดตัวเอง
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
