import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # อ่านจาก environment ก่อน ถ้าไม่มีใช้ค่า dev
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'super-secret-key-please-change'

    # ค่าเริ่มต้นใช้ SQLite (ไม่ต้องรัน Docker/Postgres)
    # ตั้ง DATABASE_URL เพื่อชี้ไป Postgres ได้ เช่น
    #   postgresql+psycopg://educontrol:educontrol_password@localhost:5435/educontrol_db
    SQLALCHEMY_DATABASE_URI = (
        os.environ.get('DATABASE_URL')
        or 'sqlite:///' + os.path.join(BASE_DIR, 'educontrol.db')
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # พอร์ตของเซิร์ฟเวอร์ (Socket.IO + REST + หน้าเว็บ)
    SERVER_PORT = int(os.environ.get('SERVER_PORT', 5001))

    # พอร์ต UDP สำหรับให้ agent ค้นหาเครื่องครูอัตโนมัติ
    DISCOVERY_PORT = int(os.environ.get('DISCOVERY_PORT', 50505))

    # โฟลเดอร์เก็บไฟล์ agent เวอร์ชันใหม่ (วาง EduControlAgent.exe + version.txt ที่นี่)
    AGENT_DIST_DIR = os.environ.get('AGENT_DIST_DIR') or os.path.join(BASE_DIR, 'agent_dist')
