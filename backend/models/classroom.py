from extensions import db

class Classroom(db.Model):
    __tablename__ = 'classrooms'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(255))
    
    students = db.relationship('Student', backref='classroom', lazy=True)

    def __repr__(self):
        return f'<Classroom {self.name}>'
