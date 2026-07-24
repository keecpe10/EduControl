import jwt
import datetime
from functools import wraps
from flask import Blueprint, jsonify, request, current_app
from werkzeug.security import check_password_hash
from models import User, Student, Role

auth_bp = Blueprint('auth', __name__)


def require_teacher(f):
    """Decorator: ต้องแนบ JWT ของครู/แอดมิน (Authorization: Bearer <token>)"""
    @wraps(f)
    def wrapper(*args, **kwargs):
        raw = request.headers.get('Authorization', '')
        token = raw[7:] if raw.startswith('Bearer ') else raw
        try:
            payload = jwt.decode(token, current_app.config.get('SECRET_KEY'), algorithms=['HS256'])
        except Exception:
            return jsonify({'message': 'กรุณาเข้าสู่ระบบ'}), 401
        if payload.get('role') not in ('teacher', 'admin'):
            return jsonify({'message': 'ต้องเป็นครู/แอดมินเท่านั้น'}), 403
        return f(*args, **kwargs)
    return wrapper


def check_student_password(student, password):
    """
    รหัสผ่านนักเรียน = วันเดือนปีเกิด รูปแบบ DDMMYYYY ปี พ.ศ.
    เช่น เกิด 25/08/2002(ค.ศ.) -> พ.ศ. 2545 -> '25082545'
    """
    db_year_be = student.birthdate.year + 543
    expected = f"{student.birthdate.day:02d}{student.birthdate.month:02d}{db_year_be}"
    return password == expected

def generate_token(user_id, role, name):
    payload = {
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=12),
        'iat': datetime.datetime.utcnow(),
        'sub': user_id,
        'role': role,
        'name': name
    }
    return jwt.encode(payload, current_app.config.get('SECRET_KEY'), algorithm='HS256')

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    if not data or not data.get('username') or not data.get('password'):
        return jsonify({"message": "Missing username or password"}), 400

    user = User.query.filter_by(username=data['username']).first()

    if not user or not check_password_hash(user.password_hash, data['password']):
        return jsonify({"message": "Invalid username or password"}), 401

    token = generate_token(user.id, user.role.name, user.full_name)
    return jsonify({
        "token": token,
        "user": {
            "id": user.id,
            "username": user.username,
            "role": user.role.name,
            "name": user.full_name
        }
    }), 200

@auth_bp.route('/student-login', methods=['POST'])
def student_login():
    data = request.get_json()
    if not data or not data.get('student_id') or not data.get('password'):
        return jsonify({"message": "Missing student ID or password"}), 400

    student = Student.query.filter_by(student_id=data['student_id']).first()

    if not student:
        return jsonify({"message": "Invalid student ID or password"}), 401

    if not check_student_password(student, data['password']):
        return jsonify({"message": "Invalid student ID or password"}), 401

    token = generate_token(student.id, 'student', f"{student.first_name} {student.last_name}")
    return jsonify({
        "token": token,
        "user": {
            "id": student.id,
            "student_id": student.student_id,
            "role": "student",
            "name": f"{student.first_name} {student.last_name}"
        }
    }), 200
