import os
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from config import Config, BASE_DIR
from extensions import db, socketio
import models
import sockets.events  # noqa: F401  (ลงทะเบียน event handlers)
from discovery import start_discovery_responder

# โฟลเดอร์ไฟล์เว็บที่ build แล้ว (frontend/dist)
FRONTEND_DIST = os.path.abspath(os.path.join(BASE_DIR, '..', 'frontend', 'dist'))

# static_folder=None: ปิด static route อัตโนมัติของ Flask ที่จะทับ SPA fallback
# (มิฉะนั้น reload ที่ /dashboard, /login จะได้ 404) — เสิร์ฟไฟล์เองใน serve_frontend
app = Flask(__name__, static_folder=None)
app.config.from_object(Config)

CORS(app)
db.init_app(app)
socketio.init_app(app, cors_allowed_origins='*')

def _ensure_schema():
    """เพิ่มคอลัมน์ใหม่ให้ฐานข้อมูลเดิม (idempotent migration แบบเบา)"""
    from sqlalchemy import inspect, text
    insp = inspect(db.engine)
    cols = [c['name'] for c in insp.get_columns('students')]
    is_pg = db.engine.dialect.name == 'postgresql'
    alters = []
    if 'is_active' not in cols:
        alters.append(f"ALTER TABLE students ADD COLUMN is_active BOOLEAN DEFAULT {'TRUE' if is_pg else '1'}")
    if 'source' not in cols:
        alters.append("ALTER TABLE students ADD COLUMN source VARCHAR(20) DEFAULT 'manual'")
    if alters:
        with db.engine.begin() as conn:
            for stmt in alters:
                conn.execute(text(stmt))
        print(f'[Migration] students: {len(alters)} column(s) added')


with app.app_context():
    db.create_all()
    _ensure_schema()


@app.route('/api/health')
def health_check():
    return jsonify({"status": "healthy", "service": "EduControl Backend"})


from routes.auth import auth_bp
from routes.policies import policies_bp
from routes.students import students_bp
from routes.agent_update import agent_bp

app.register_blueprint(auth_bp, url_prefix='/auth')
app.register_blueprint(policies_bp, url_prefix='/api/policies')
app.register_blueprint(students_bp, url_prefix='/api/students')
app.register_blueprint(agent_bp, url_prefix='/api/agent')


# ---- เสิร์ฟหน้าเว็บ (SPA) ----
# ทุก path ที่ไม่ใช่ API ให้ตอบ index.html เพื่อให้ react-router จัดการเอง
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_frontend(path):
    if path and os.path.exists(os.path.join(FRONTEND_DIST, path)):
        return send_from_directory(FRONTEND_DIST, path)
    index_file = os.path.join(FRONTEND_DIST, 'index.html')
    if os.path.exists(index_file):
        return send_from_directory(FRONTEND_DIST, 'index.html')
    return jsonify({
        "message": "Frontend ยังไม่ได้ build — รัน `npm run build` ในโฟลเดอร์ frontend ก่อน",
    }), 404


if __name__ == '__main__':
    port = app.config['SERVER_PORT']
    # เริ่ม UDP discovery ให้ agent หาเครื่องครูเจอเอง
    start_discovery_responder(app.config['DISCOVERY_PORT'], port)
    print(f'[EduControl] Server running on http://0.0.0.0:{port}')
    print('[EduControl] เปิด dashboard ที่เครื่องนี้: http://localhost:%d' % port)
    socketio.run(app, host='0.0.0.0', port=port, debug=False, allow_unsafe_werkzeug=True)
