"""
EduCloud Sync
=============
ดึงรายชื่อนักเรียนที่กำลังศึกษาอยู่ (is_active) ทั้งโรงเรียนจากฐานข้อมูล
PostgreSQL ของ EduCloud โดยตรง แล้ว upsert เข้าตาราง students ของ EduControl

ตั้งค่าการเชื่อมต่อผ่าน environment variables (มีค่า default ให้):
  EDUCLOUD_PG_HOST, EDUCLOUD_PG_DB, EDUCLOUD_PG_USER,
  EDUCLOUD_PG_PASSWORD, EDUCLOUD_PG_PORT
* แนะนำตั้งรหัสผ่านผ่าน env ไม่ควร hardcode ในโค้ดจริง
"""
import os

import psycopg
from psycopg.rows import dict_row

from extensions import db
from models import Student, Classroom

def _educloud_conn():
    return psycopg.connect(
        host=os.getenv('EDUCLOUD_PG_HOST', '159.192.131.178'),
        dbname=os.getenv('EDUCLOUD_PG_DB', 'EduCloudDB'),
        user=os.getenv('EDUCLOUD_PG_USER', 'postgres'),
        password=os.getenv('EDUCLOUD_PG_PASSWORD', 'Donkrathok16'),
        port=int(os.getenv('EDUCLOUD_PG_PORT', '5432')),
        connect_timeout=10,
        row_factory=dict_row,
    )


def _run(sql, params=None):
    with _educloud_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params or [])
            return cur.fetchall()


# ---- ตัวเลือกสำหรับ dropdown (cascade: ปี → ระดับ → ห้อง) ----
def fetch_academic_years():
    rows = _run("""SELECT academic_year_id, academic_year
                   FROM public.academic_year ORDER BY academic_year DESC;""")
    return [{'academic_year_id': r['academic_year_id'],
             'academic_year': str(r['academic_year']).strip()} for r in rows]


def fetch_levels(academic_year_id):
    rows = _run("""SELECT level_id, level_name, level_name_short
                   FROM public.levels WHERE academic_year_id = %s
                   ORDER BY level_code;""", [academic_year_id])
    return [{'level_id': r['level_id'],
             'level_name': (r['level_name'] or '').strip(),
             'level_name_short': (r['level_name_short'] or '').strip()} for r in rows]


def fetch_rooms(level_id):
    rows = _run("""SELECT class_room_id, room_num
                   FROM public.class_room WHERE level_id = %s
                   ORDER BY room_num;""", [level_id])
    return [{'class_room_id': r['class_room_id'],
             'room_num': str(r['room_num']).strip()} for r in rows]


def _build_student_query(academic_year_id=None, level_id=None, class_room_id=None):
    """
    สร้าง SQL + params ตามตัวกรองที่เลือก

    ดึงเฉพาะนักเรียนที่ "ยังศึกษาอยู่" เสมอ — ไม่ดึงคนที่จำหน่ายแล้ว โดยเช็ค 2 ชั้น:
      1) student_school.is_active = true
      2) ไม่มีบันทึกใน student_leaving (เผื่อกรณี is_active ไม่ได้ถูกอัปเดต)
    """
    params = []
    # เงื่อนไขบน JOIN ของ student_school
    join_conds = ['sch.is_active = true']
    if academic_year_id:
        join_conds.append('sch.academic_year_id = %s')
        params.append(academic_year_id)

    where = [
        'sch.student_code IS NOT NULL',
        's.bdate IS NOT NULL',
        'sl.leaving_id IS NULL',  # ไม่มีบันทึกการจำหน่าย
    ]
    if level_id:
        where.append('cr.level_id = %s')
        params.append(level_id)
    if class_room_id:
        where.append('scr.class_room_id = %s')
        params.append(class_room_id)

    sql = f"""
        SELECT sch.student_code, s.fname, s.lname, s.bdate,
               l.level_name_short, cr.room_num
        FROM public.students s
        JOIN student_school sch
             ON sch.student_id = s.student_id AND {' AND '.join(join_conds)}
        LEFT JOIN student_leaving sl
             ON sl.student_school_id = sch.student_school_id
        LEFT JOIN student_class_room scr
             ON scr.student_id = s.student_id AND scr.academic_year_id = sch.academic_year_id
        LEFT JOIN class_room cr ON cr.class_room_id = scr.class_room_id
        LEFT JOIN levels l ON l.level_id = cr.level_id
        WHERE {' AND '.join(where)}
        ORDER BY sch.student_code;"""
    return sql, params


def fetch_educloud_students(academic_year_id=None, level_id=None, class_room_id=None):
    """ดึงข้อมูลนักเรียนจาก EduCloud ตามตัวกรอง (read-only)"""
    sql, params = _build_student_query(academic_year_id, level_id, class_room_id)
    return _run(sql, params)


def _classroom_name(row):
    lvl = row.get('level_name_short')
    room = row.get('room_num')
    lvl = str(lvl).strip() if lvl is not None else ''
    room = str(room).strip() if room is not None else ''
    if lvl and room:
        return f'{lvl}/{room}'
    return None


def sync_students(academic_year_id=None, level_id=None, class_room_id=None, prune=False):
    """
    ดึงจาก EduCloud (ตามตัวกรอง) แล้ว upsert เข้า EduControl
    - มีอยู่แล้ว → อัปเดต (+ ตั้ง active), ยังไม่มี → เพิ่มใหม่
    - prune=True และ 'ซิงค์ทั้งโรงเรียน' (ไม่มีตัวกรอง) → ปิดใช้งานนักเรียนที่มาจาก EduCloud
      แต่ไม่มีในรายชื่อ active แล้ว (ไม่แตะนักเรียนที่ครูเพิ่มเอง)
    คืน {added, updated, deactivated, total}
    """
    rows = fetch_educloud_students(academic_year_id, level_id, class_room_id)

    # กันซ้ำด้วย student_code (แถวหลังทับแถวก่อน)
    by_code = {str(r['student_code']): r for r in rows}
    is_full_sync = not (academic_year_id or level_id or class_room_id)

    classroom_cache = {}

    def classroom_id(name):
        if not name:
            return None
        if name in classroom_cache:
            return classroom_cache[name]
        c = Classroom.query.filter_by(name=name).first()
        if not c:
            c = Classroom(name=name)
            db.session.add(c)
            db.session.flush()  # ให้ได้ c.id ก่อน commit
        classroom_cache[name] = c.id
        return c.id

    added = updated = 0
    for code, r in by_code.items():
        cid = classroom_id(_classroom_name(r))
        fn = (r['fname'] or '').strip()
        ln = (r['lname'] or '').strip()
        s = Student.query.filter_by(student_id=code).first()
        if s:
            s.first_name = fn or s.first_name
            s.last_name = ln or s.last_name
            s.birthdate = r['bdate']
            s.classroom_id = cid
            s.is_active = True          # กลับมาอยู่ในรายชื่อ → เปิดใช้งาน
            s.source = 'educloud'
            updated += 1
        else:
            db.session.add(Student(
                student_id=code,
                first_name=fn,
                last_name=ln,
                birthdate=r['bdate'],
                classroom_id=cid,
                is_active=True,
                source='educloud',
            ))
            added += 1

    # ปิดใช้งานนักเรียน EduCloud ที่ไม่มีในรายชื่อ active แล้ว (เฉพาะซิงค์ทั้งโรงเรียน)
    deactivated = 0
    if prune and is_full_sync:
        present = set(by_code.keys())
        stale = Student.query.filter_by(source='educloud', is_active=True).all()
        for s in stale:
            if s.student_id not in present:
                s.is_active = False
                deactivated += 1

    db.session.commit()
    return {'added': added, 'updated': updated, 'deactivated': deactivated, 'total': len(by_code)}
