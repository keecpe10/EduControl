from flask import Blueprint, jsonify, request
from models import Policy
from extensions import db, socketio

policies_bp = Blueprint('policies', __name__)

# นโยบายที่ agent บังคับใช้ได้จริงในรอบนี้
POLICY_FIELDS = ['disable_usb', 'disable_cmd', 'disable_task_manager', 'disable_control_panel']


@policies_bp.route('/global', methods=['GET', 'POST'])
def global_policy():
    policy = Policy.query.filter_by(target_type='global').first()
    if not policy:
        policy = Policy(target_type='global')
        db.session.add(policy)
        db.session.commit()

    if request.method == 'GET':
        return jsonify({f: getattr(policy, f) for f in POLICY_FIELDS})

    # POST
    data = request.get_json() or {}
    for f in POLICY_FIELDS:
        if f in data:
            setattr(policy, f, bool(data[f]))
    db.session.commit()

    # กระจายให้ agent ทุกเครื่อง
    socketio.emit('apply_policy', {
        'target': 'all',
        'policies': {f: getattr(policy, f) for f in POLICY_FIELDS},
    }, room='agents')

    return jsonify({"message": "Global policy updated successfully"})
