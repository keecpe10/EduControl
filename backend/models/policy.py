from extensions import db
from datetime import datetime

class Policy(db.Model):
    __tablename__ = 'policies'
    id = db.Column(db.Integer, primary_key=True)
    target_type = db.Column(db.String(20), nullable=False) # 'global', 'classroom', 'computer'
    target_id = db.Column(db.Integer, nullable=True) # null if global
    
    disable_usb = db.Column(db.Boolean, default=False)
    disable_cmd = db.Column(db.Boolean, default=False)
    disable_powershell = db.Column(db.Boolean, default=False)
    disable_registry = db.Column(db.Boolean, default=False)
    disable_task_manager = db.Column(db.Boolean, default=False)
    disable_control_panel = db.Column(db.Boolean, default=False)
    
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class WebsitePreset(db.Model):
    __tablename__ = 'website_presets'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    url = db.Column(db.String(255), nullable=False)
    icon_url = db.Column(db.String(255), nullable=True)
