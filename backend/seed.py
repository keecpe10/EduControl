from datetime import date

from app import app, db
from models.user import Role, User
from models.classroom import Classroom
from models.student import Student
from werkzeug.security import generate_password_hash

with app.app_context():
    # ---- บทบาทครู ----
    teacher_role = Role.query.filter_by(name='teacher').first()
    if not teacher_role:
        teacher_role = Role(name='teacher', description='Teacher/Admin')
        db.session.add(teacher_role)
        db.session.commit()

    # ---- ผู้ใช้ admin เริ่มต้น ----
    admin_user = User.query.filter_by(username='admin').first()
    if not admin_user:
        admin_user = User(
            username='admin',
            password_hash=generate_password_hash('password123'),
            full_name='System Administrator',
            role_id=teacher_role.id
        )
        db.session.add(admin_user)
        db.session.commit()
        print("Default admin user created.")
    else:
        print("Admin user already exists.")

    # ---- ห้องเรียนตัวอย่าง ----
    classroom = Classroom.query.filter_by(name='ป.6/1').first()
    if not classroom:
        classroom = Classroom(name='ป.6/1', description='ห้องเรียนตัวอย่าง')
        db.session.add(classroom)
        db.session.commit()

    # ---- นักเรียนตัวอย่าง ----
    # รหัสผ่าน = วันเดือนปีเกิด ววดดปปปป (พ.ศ.)
    # เกิด 25/08/2012(ค.ศ.) -> พ.ศ. 2555 -> รหัสผ่าน '25082555'
    if not Student.query.filter_by(student_id='12345').first():
        db.session.add(Student(
            student_id='12345',
            first_name='สมชาย',
            last_name='ใจดี',
            birthdate=date(2012, 8, 25),
            classroom_id=classroom.id,
        ))
        db.session.commit()
        print("Sample student created: รหัส 12345 / รหัสผ่าน 25082555")
    else:
        print("Sample student already exists.")
