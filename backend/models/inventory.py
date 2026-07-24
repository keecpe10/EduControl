from extensions import db
from datetime import datetime

class HardwareInventory(db.Model):
    __tablename__ = 'hardware_inventory'
    id = db.Column(db.Integer, primary_key=True)
    computer_id = db.Column(db.Integer, db.ForeignKey('computers.id'), nullable=False, unique=True)
    cpu_model = db.Column(db.String(255))
    total_ram = db.Column(db.BigInteger) # In bytes
    disk_space = db.Column(db.BigInteger) # In bytes
    os_version = db.Column(db.String(255))
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class SoftwareInventory(db.Model):
    __tablename__ = 'software_inventory'
    id = db.Column(db.Integer, primary_key=True)
    computer_id = db.Column(db.Integer, db.ForeignKey('computers.id'), nullable=False)
    software_name = db.Column(db.String(255), nullable=False)
    version = db.Column(db.String(100))
    install_date = db.Column(db.DateTime)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)
