from extensions import db
from datetime import datetime

class Student(db.Model):
    __tablename__ = 'students'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), unique=True, nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    birthdate = db.Column(db.Date, nullable=False) # Used for default password Validation
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)  # ปิดใช้งาน = ล็อกอินไม่ได้
    source = db.Column(db.String(20), default='manual')  # 'manual' | 'educloud'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Student {self.student_id}>'
