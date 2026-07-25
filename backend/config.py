import os
import sys

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def writable_dir():
    """
    โฟลเดอร์สำหรับไฟล์ที่ต้องเขียนได้ (ฐานข้อมูล, agent_dist, .env)
    - เมื่อ build เป็น .exe (frozen): ใช้โฟลเดอร์ที่วาง .exe ไว้
    - รันเป็น Python ปกติ: ใช้โฟลเดอร์ backend/
    """
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return BASE_DIR


WRITABLE_DIR = writable_dir()

# โหลด .env ที่วางข้าง ๆ (ถ้ามี) — ใช้ตั้ง SECRET_KEY / DATABASE_URL / EDUCLOUD_PG_* ฯลฯ
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(WRITABLE_DIR, '.env'))
except Exception:
    pass


class Config:
    # อ่านจาก environment ก่อน ถ้าไม่มีใช้ค่า dev
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'super-secret-key-please-change'

    # ค่าเริ่มต้นใช้ SQLite (เก็บข้าง ๆ .exe / ในโฟลเดอร์ backend)
    # ตั้ง DATABASE_URL เพื่อชี้ไป Postgres ได้
    SQLALCHEMY_DATABASE_URI = (
        os.environ.get('DATABASE_URL')
        or 'sqlite:///' + os.path.join(WRITABLE_DIR, 'educontrol.db')
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # พอร์ตของเซิร์ฟเวอร์ (Socket.IO + REST + หน้าเว็บ)
    SERVER_PORT = int(os.environ.get('SERVER_PORT', 5001))

    # พอร์ต UDP สำหรับให้ agent ค้นหาเครื่องครูอัตโนมัติ
    DISCOVERY_PORT = int(os.environ.get('DISCOVERY_PORT', 50505))

    # โฟลเดอร์เก็บไฟล์ agent เวอร์ชันใหม่ (วาง EduControlAgent.exe + version.txt ที่นี่)
    AGENT_DIST_DIR = os.environ.get('AGENT_DIST_DIR') or os.path.join(WRITABLE_DIR, 'agent_dist')
