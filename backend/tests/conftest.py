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
