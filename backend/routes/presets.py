"""
Website Presets API
===================
รายการเว็บที่ใช้บ่อย — ครูเพิ่ม/ลบได้จากหน้าเว็บ
"""
from flask import Blueprint, jsonify, request
from extensions import db
from models import WebsitePreset
from routes.auth import require_teacher

presets_bp = Blueprint('presets', __name__)

# รายการเริ่มต้น (ใส่ให้ครั้งแรกที่ยังไม่มีข้อมูล)
DEFAULT_PRESETS = [
    ('micro:bit', 'https://makecode.microbit.org/'),
    ('Kahoot', 'https://kahoot.it'),
    ('Code.org', 'https://code.org'),
    ('Classroom', 'https://classroom.google.com'),
    ('Desmos', 'https://desmos.com'),
]


def _serialize(p):
    return {'id': p.id, 'name': p.name, 'url': p.url}


def _normalize_url(url):
    """เติม https:// ให้ถ้าครูพิมพ์มาแบบไม่มี scheme"""
    url = url.strip()
    if url and not url.startswith(('http://', 'https://')):
        url = 'https://' + url
    return url


@presets_bp.route('', methods=['GET'], strict_slashes=False)
@require_teacher
def list_presets():
    presets = WebsitePreset.query.order_by(WebsitePreset.id).all()
    return jsonify([_serialize(p) for p in presets])


@presets_bp.route('', methods=['POST'], strict_slashes=False)
@require_teacher
def add_preset():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    url = _normalize_url(data.get('url') or '')

    if not name or not url:
        return jsonify({'message': 'กรอกชื่อและ URL ให้ครบ'}), 400
    if WebsitePreset.query.filter_by(name=name).first():
        return jsonify({'message': 'มีชื่อนี้อยู่แล้ว'}), 409

    p = WebsitePreset(name=name, url=url)
    db.session.add(p)
    db.session.commit()
    return jsonify(_serialize(p)), 201


@presets_bp.route('/<int:pk>', methods=['PUT'])
@require_teacher
def update_preset(pk):
    p = db.session.get(WebsitePreset, pk)
    if not p:
        return jsonify({'message': 'ไม่พบรายการ'}), 404
    data = request.get_json() or {}
    if data.get('name'):
        p.name = data['name'].strip()
    if data.get('url'):
        p.url = _normalize_url(data['url'])
    db.session.commit()
    return jsonify(_serialize(p))


@presets_bp.route('/<int:pk>', methods=['DELETE'])
@require_teacher
def delete_preset(pk):
    p = db.session.get(WebsitePreset, pk)
    if not p:
        return jsonify({'message': 'ไม่พบรายการ'}), 404
    db.session.delete(p)
    db.session.commit()
    return jsonify({'message': 'ลบรายการแล้ว'})
