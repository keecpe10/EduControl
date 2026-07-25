from extensions import db


class Setting(db.Model):
    """ค่าตั้งค่าระบบแบบ key-value เช่น login_enabled"""
    __tablename__ = 'settings'
    key = db.Column(db.String(50), primary_key=True)
    value = db.Column(db.String(255))
