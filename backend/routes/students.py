"""
Student Management API
======================
เพิ่ม/ดู/ลบ/แก้ไขนักเรียน + sync จาก EduCloud (ครูเท่านั้น)
"""
from datetime import datetime

from flask import Blueprint, jsonify, request
from extensions import db
from models import Student, Classroom, ComputerSession
from routes.auth import require_teacher
from educloud_sync import (
    sync_students, fetch_academic_years, fetch_levels, fetch_rooms,
)

students_bp = Blueprint('students', __name__)


def _get_or_create_classroom_id(name):
    if not name:
        return None
    name = name.strip()
    if not name:
        return None
    c = Classroom.query.filter_by(name=name).first()
    if not c:
        c = Classroom(name=name)
        db.session.add(c)
        db.session.commit()
    return c.id


def _serialize(s):
    return {
        'id': s.id,
        'student_id': s.student_id,
        'first_name': s.first_name,
        'last_name': s.last_name,
        'birthdate': s.birthdate.isoformat() if s.birthdate else None,
        'classroom': s.classroom.name if s.classroom else None,
        'is_active': s.is_active,
        'source': s.source,
    }


def _delete_student(s):
    """ลบนักเรียน + session ที่ผูกไว้ (กัน FK ค้าง)"""
    ComputerSession.query.filter_by(student_id=s.id).delete()
    db.session.delete(s)


@students_bp.route('', methods=['GET'], strict_slashes=False)
@require_teacher
def list_students():
    students = Student.query.order_by(Student.student_id).all()
    return jsonify([_serialize(s) for s in students])


@students_bp.route('', methods=['POST'], strict_slashes=False)
@require_teacher
def add_student():
    data = request.get_json() or {}
    sid = (data.get('student_id') or '').strip()
    fn = (data.get('first_name') or '').strip()
    ln = (data.get('last_name') or '').strip()
    bd = data.get('birthdate')

    if not sid or not fn or not bd:
        return jsonify({'message': 'กรอกข้อมูลไม่ครบ (รหัสนักเรียน / ชื่อ / วันเกิด)'}), 400
    if Student.query.filter_by(student_id=sid).first():
        return jsonify({'message': 'มีรหัสนักเรียนนี้อยู่แล้ว'}), 409
    try:
        birthdate = datetime.strptime(bd, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'message': 'รูปแบบวันเกิดไม่ถูกต้อง (ต้องเป็น YYYY-MM-DD)'}), 400

    s = Student(
        student_id=sid, first_name=fn, last_name=ln, birthdate=birthdate,
        classroom_id=_get_or_create_classroom_id(data.get('classroom')),
    )
    db.session.add(s)
    db.session.commit()
    return jsonify(_serialize(s)), 201


@students_bp.route('/<int:pk>', methods=['PUT'])
@require_teacher
def update_student(pk):
    s = db.session.get(Student, pk)
    if not s:
        return jsonify({'message': 'ไม่พบนักเรียน'}), 404
    data = request.get_json() or {}
    if data.get('first_name') is not None:
        s.first_name = data['first_name'].strip()
    if data.get('last_name') is not None:
        s.last_name = data['last_name'].strip()
    if data.get('birthdate'):
        try:
            s.birthdate = datetime.strptime(data['birthdate'], '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'message': 'รูปแบบวันเกิดไม่ถูกต้อง (YYYY-MM-DD)'}), 400
    if 'classroom' in data:
        s.classroom_id = _get_or_create_classroom_id(data.get('classroom'))
    db.session.commit()
    return jsonify(_serialize(s))


@students_bp.route('/<int:pk>', methods=['DELETE'])
@require_teacher
def delete_student(pk):
    s = db.session.get(Student, pk)
    if not s:
        return jsonify({'message': 'ไม่พบนักเรียน'}), 404
    _delete_student(s)
    db.session.commit()
    return jsonify({'message': 'ลบนักเรียนแล้ว'})


@students_bp.route('/all', methods=['DELETE'])
@require_teacher
def delete_all_students():
    """ลบนักเรียนทั้งหมด + ประวัติการเข้าใช้งานที่ผูกไว้ (bulk เพื่อความเร็ว)"""
    total = Student.query.count()
    ComputerSession.query.delete(synchronize_session=False)
    Student.query.delete(synchronize_session=False)
    db.session.commit()
    return jsonify({'message': f'ลบนักเรียนทั้งหมด {total} คนแล้ว', 'deleted': total})


@students_bp.route('/inactive', methods=['DELETE'])
@require_teacher
def delete_inactive_students():
    """ลบนักเรียนที่ปิดใช้งานทั้งหมดออกถาวร"""
    inactive = Student.query.filter_by(is_active=False).all()
    for s in inactive:
        _delete_student(s)
    db.session.commit()
    return jsonify({'message': f'ลบนักเรียนที่ปิดใช้งาน {len(inactive)} คนแล้ว', 'deleted': len(inactive)})


# ---- ตัวเลือกจาก EduCloud (cascade: ปี → ระดับ → ห้อง) ----
@students_bp.route('/educloud/academic-years', methods=['GET'])
@require_teacher
def educloud_academic_years():
    try:
        return jsonify(fetch_academic_years())
    except Exception as e:
        return jsonify({'message': f'เชื่อมต่อ EduCloud ไม่สำเร็จ: {e}'}), 502


@students_bp.route('/educloud/levels', methods=['GET'])
@require_teacher
def educloud_levels():
    year = request.args.get('academic_year_id', type=int)
    if not year:
        return jsonify({'message': 'ต้องระบุ academic_year_id'}), 400
    try:
        return jsonify(fetch_levels(year))
    except Exception as e:
        return jsonify({'message': f'เชื่อมต่อ EduCloud ไม่สำเร็จ: {e}'}), 502


@students_bp.route('/educloud/rooms', methods=['GET'])
@require_teacher
def educloud_rooms():
    level_id = request.args.get('level_id', type=int)
    if not level_id:
        return jsonify({'message': 'ต้องระบุ level_id'}), 400
    try:
        return jsonify(fetch_rooms(level_id))
    except Exception as e:
        return jsonify({'message': f'เชื่อมต่อ EduCloud ไม่สำเร็จ: {e}'}), 502


@students_bp.route('/sync', methods=['POST'])
@require_teacher
def sync_from_educloud():
    data = request.get_json(silent=True) or {}
    try:
        stats = sync_students(
            academic_year_id=data.get('academic_year_id') or None,
            level_id=data.get('level_id') or None,
            class_room_id=data.get('class_room_id') or None,
            prune=bool(data.get('prune')),
        )
    except Exception as e:
        return jsonify({'message': f'เชื่อมต่อ EduCloud ไม่สำเร็จ: {e}'}), 502
    msg = f'ซิงค์สำเร็จ: เพิ่ม {stats["added"]} คน, อัปเดต {stats["updated"]} คน'
    if stats.get('deactivated'):
        msg += f', ปิดใช้งาน {stats["deactivated"]} คน'
    return jsonify({'message': msg, **stats})
