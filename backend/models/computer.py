from extensions import db
from datetime import datetime

class Computer(db.Model):
    __tablename__ = 'computers'
    id = db.Column(db.Integer, primary_key=True)
    mac_address = db.Column(db.String(20), unique=True, nullable=False)
    ip_address = db.Column(db.String(15))
    hostname = db.Column(db.String(100))
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    status = db.relationship('ComputerStatus', backref='computer', uselist=False, lazy=True)
    sessions = db.relationship('ComputerSession', backref='computer', lazy=True)

class ComputerStatus(db.Model):
    __tablename__ = 'computer_status'
    id = db.Column(db.Integer, primary_key=True)
    computer_id = db.Column(db.Integer, db.ForeignKey('computers.id'), nullable=False, unique=True)
    is_online = db.Column(db.Boolean, default=False)
    cpu_usage = db.Column(db.Float, default=0.0)
    ram_usage = db.Column(db.Float, default=0.0)
    last_seen = db.Column(db.DateTime, default=datetime.utcnow)

class ComputerSession(db.Model):
    __tablename__ = 'computer_sessions'
    id = db.Column(db.Integer, primary_key=True)
    computer_id = db.Column(db.Integer, db.ForeignKey('computers.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    login_time = db.Column(db.DateTime, default=datetime.utcnow)
    logout_time = db.Column(db.DateTime, nullable=True)
