"""
Agent Update API
================
- GET /api/agent/latest-version : เวอร์ชัน agent ล่าสุดที่ครูเตรียมไว้ (อ่านจาก version.txt)
- GET /api/agent/download        : ดาวน์โหลด EduControlAgent.exe เวอร์ชันใหม่

ครูวางไฟล์ที่โฟลเดอร์ AGENT_DIST_DIR (ค่าเริ่มต้น backend/agent_dist/):
  - EduControlAgent.zip  (แพ็กเกจ onedir ที่ build.bat สร้างให้)
  - version.txt  (บรรทัดเดียว เช่น 1.1.0)

หมายเหตุ: เปลี่ยนจากแจก .exe เดี่ยว (onefile) มาเป็น .zip ของ onedir
เพราะ onefile ต้องแตกไฟล์ลง %TEMP% ทุกครั้งที่เปิด ทำให้เจอ
"failed to load Python DLL" บ่อยเมื่อมีแอนติไวรัสหรือสิทธิ์ Temp ขวาง
"""
import os

from flask import Blueprint, jsonify, current_app, send_from_directory

agent_bp = Blueprint('agent', __name__)

PACKAGE_NAME = 'EduControlAgent.zip'


def _dist_dir():
    return current_app.config['AGENT_DIST_DIR']


@agent_bp.route('/latest-version', methods=['GET'])
def latest_version():
    path = os.path.join(_dist_dir(), 'version.txt')
    if not os.path.exists(path):
        return jsonify({'version': None})
    with open(path, 'r', encoding='utf-8') as f:
        version = f.read().strip()
    # ชื่อ exe_ready คงไว้เพื่อไม่ต้องแก้ฝั่งหน้าเว็บ แต่ตอนนี้หมายถึงแพ็กเกจ .zip
    exe_ready = os.path.exists(os.path.join(_dist_dir(), PACKAGE_NAME))
    return jsonify({'version': version or None, 'exe_ready': exe_ready})


@agent_bp.route('/download', methods=['GET'])
def download_agent():
    path = os.path.join(_dist_dir(), PACKAGE_NAME)
    if not os.path.exists(path):
        return jsonify({'message': 'ยังไม่มีแพ็กเกจ agent เวอร์ชันใหม่บนเซิร์ฟเวอร์'}), 404
    return send_from_directory(_dist_dir(), PACKAGE_NAME, as_attachment=True)
