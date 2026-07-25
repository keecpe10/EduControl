"""ใส่โฟลเดอร์ agent/ ลง sys.path เพื่อให้ `from modules.x import y` ทำงานได้
เวลารัน pytest จาก root ของ repo"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
