"""
System Settings + Usage History API (ครูเท่านั้น)
"""
from flask import Blueprint, jsonify, request
from extensions import db
from models import Setting, ComputerSession, Student, Computer
from routes.auth import require_teacher

settings_bp = Blueprint('settings', __name__)


# ---- ค่าตั้งค่าระบบ (key-value) ----
def get_bool_setting(key, default=True):
    s = db.session.get(Setting, key)
    if s is None:
        return default
    return s.value == 'true'


def _set_setting(key, value):
    s = db.session.get(Setting, key)
    if s is None:
        s = Setting(key=key)
        db.session.add(s)
    s.value = value
    db.session.commit()


@settings_bp.route('/settings', methods=['GET'])
@require_teacher
def get_settings():
    return jsonify({'login_enabled': get_bool_setting('login_enabled', True)})


@settings_bp.route('/settings', methods=['POST'])
@require_teacher
def update_settings():
    data = request.get_json() or {}
    if 'login_enabled' in data:
        _set_setting('login_enabled', 'true' if data['login_enabled'] else 'false')
    return jsonify({'login_enabled': get_bool_setting('login_enabled', True)})


# ---- ประวัติการเข้าใช้งานเครื่อง ----
def _iso(dt):
    return dt.isoformat() + 'Z' if dt else None  # เก็บเป็น UTC → ให้ frontend แปลงเป็นเวลาท้องถิ่น


@settings_bp.route('/sessions', methods=['GET'])
@require_teacher
def usage_history():
    rows = (
        db.session.query(ComputerSession, Student, Computer)
        .join(Student, ComputerSession.student_id == Student.id)
        .outerjoin(Computer, ComputerSession.computer_id == Computer.id)
        .order_by(ComputerSession.login_time.desc())
        .limit(1000)
        .all()
    )
    result = []
    for sess, student, computer in rows:
        result.append({
            'id': sess.id,
            'student_id': student.student_id,
            'student_name': f'{student.first_name} {student.last_name}',
            'computer': computer.hostname if computer else None,
            'mac_address': computer.mac_address if computer else None,
            'login_time': _iso(sess.login_time),
            'logout_time': _iso(sess.logout_time),
        })
    return jsonify(result)
