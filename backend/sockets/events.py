"""
Socket.IO Event Handlers
========================
- ทะเบียนเครื่องนักเรียนแบบ dynamic (เก็บในหน่วยความจำ) + heartbeat ตรวจออฟไลน์
- Rooms: 'agents' (เครื่องนักเรียนทุกตัว), 'teachers' (dashboard ครู), '<mac>' (เจาะจงเครื่อง)
- ครูสั่งได้ทั้งเจาะจงเครื่อง (target=<mac>) และทั้งหมด (target='all')
- ตรวจ JWT ตอนครูเชื่อมต่อ และก่อนรับคำสั่งควบคุม
"""
import time
from datetime import datetime

import jwt
from flask import request, current_app
from flask_socketio import join_room, emit

from extensions import socketio, db
from models import Computer, ComputerSession, Student
from routes.auth import check_student_password

# ---- สถานะในหน่วยความจำ ----
# mac_address -> {mac_address, hostname, ip_address, cpu, ram, status, last_seen}
computers = {}
# sid ของ agent -> mac_address (ใช้ตอน disconnect)
agent_sids = {}
# เซ็ตของ sid ที่เป็นครู (ผ่าน JWT แล้ว)
teacher_sids = set()

OFFLINE_TIMEOUT = 10   # วินาที ไม่ส่ง heartbeat เกินนี้ = ออฟไลน์
HEARTBEAT_CHECK = 5    # วินาที ตรวจทุก ๆ

_monitor_started = False


def _verify_teacher_token(token):
    """คืน payload ถ้า token ถูกต้องและเป็นครู/แอดมิน ไม่งั้นคืน None"""
    if not token:
        return None
    try:
        payload = jwt.decode(
            token,
            current_app.config.get('SECRET_KEY'),
            algorithms=['HS256'],
        )
        if payload.get('role') in ('teacher', 'admin'):
            return payload
        return None
    except Exception:
        return None


def _public_computer(c):
    """ข้อมูลเครื่องที่ส่งให้ frontend"""
    return {
        'mac_address': c['mac_address'],
        'hostname': c['hostname'],
        'ip_address': c['ip_address'],
        'status': 'online',
        'cpu': c['cpu'],
        'ram': c['ram'],
        'current_user': c.get('current_user'),
        'version': c.get('version'),
    }


def _get_or_create_computer(mac):
    """หา/สร้างแถว Computer ในฐานข้อมูล (ไว้ผูก ComputerSession)"""
    comp = Computer.query.filter_by(mac_address=mac).first()
    if not comp:
        info = computers.get(mac, {})
        comp = Computer(
            mac_address=mac,
            hostname=info.get('hostname'),
            ip_address=info.get('ip_address'),
        )
        db.session.add(comp)
        db.session.commit()
    return comp


def _close_open_session(mac):
    """ปิด ComputerSession ที่ยังเปิดอยู่ของเครื่องนี้ (ตั้ง logout_time)"""
    comp = Computer.query.filter_by(mac_address=mac).first()
    if not comp:
        return
    open_sess = ComputerSession.query.filter_by(
        computer_id=comp.id, logout_time=None
    ).first()
    if open_sess:
        open_sess.logout_time = datetime.utcnow()
        db.session.commit()


def _start_monitor():
    global _monitor_started
    if _monitor_started:
        return
    _monitor_started = True
    socketio.start_background_task(_offline_monitor)


def _offline_monitor():
    """ตรวจเครื่องที่ขาด heartbeat แล้วแจ้งครูว่าออฟไลน์"""
    while True:
        socketio.sleep(HEARTBEAT_CHECK)
        now = time.monotonic()
        stale = [
            mac for mac, c in computers.items()
            if now - c['last_seen'] > OFFLINE_TIMEOUT
        ]
        for mac in stale:
            computers.pop(mac, None)
            socketio.emit('computer_offline', {'mac_address': mac}, room='teachers')
            print(f'[Socket] Computer offline (timeout): {mac}')


# =============================================================================
# CONNECT / DISCONNECT
# =============================================================================
@socketio.on('connect')
def handle_connect(auth=None):
    _start_monitor()
    token = (auth or {}).get('token') if isinstance(auth, dict) else None
    payload = _verify_teacher_token(token)

    if payload:
        # ครู: เข้าห้อง teachers และส่งภาพรวมเครื่องออนไลน์ปัจจุบันให้
        teacher_sids.add(request.sid)
        join_room('teachers')
        print(f'[Socket] Teacher connected: {payload.get("name")}')
        for c in computers.values():
            emit('computer_online', _public_computer(c))
    else:
        # ยังไม่รู้ว่าเป็น agent หรือไม่ จนกว่าจะได้ event computer_online
        print(f'[Socket] Client connected: {request.sid}')


@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    teacher_sids.discard(sid)

    mac = agent_sids.pop(sid, None)
    if mac:
        computers.pop(mac, None)
        _close_open_session(mac)  # ปิด session นักเรียนเมื่อเครื่องหลุด/ปิด
        socketio.emit('computer_offline', {'mac_address': mac}, room='teachers')
        print(f'[Socket] Agent disconnected: {mac}')


# =============================================================================
# EVENTS จาก AGENT (เครื่องนักเรียน)
# =============================================================================
@socketio.on('computer_online')
def handle_computer_online(data):
    mac = data.get('mac_address')
    if not mac:
        return

    computers[mac] = {
        'mac_address': mac,
        'hostname': data.get('hostname', mac),
        'ip_address': data.get('ip_address', ''),
        'cpu': 0,
        'ram': 0,
        'status': 'online',
        'current_user': None,
        'version': data.get('version'),
        'last_seen': time.monotonic(),
    }
    agent_sids[request.sid] = mac
    join_room(mac)        # ห้องเจาะจงเครื่องนี้
    join_room('agents')   # ห้องรวมทุกเครื่อง

    # บันทึกเครื่องลงฐานข้อมูล + ปิด session เก่าที่อาจค้าง
    _get_or_create_computer(mac)
    _close_open_session(mac)

    emit('computer_online', _public_computer(computers[mac]), room='teachers')
    print(f'[Socket] Agent online: {data.get("hostname")} ({mac})')


@socketio.on('status_update')
def handle_status_update(data):
    mac = data.get('mac_address')
    c = computers.get(mac)
    if not c:
        return
    c['cpu'] = data.get('cpu', c['cpu'])
    c['ram'] = data.get('ram', c['ram'])
    c['last_seen'] = time.monotonic()
    emit('status_update', {
        'mac_address': mac,
        'status': 'online',
        'cpu': c['cpu'],
        'ram': c['ram'],
    }, room='teachers')


@socketio.on('screen_stream')
def handle_screen_stream(data):
    # ภาพหน้าจอจาก agent → ส่งให้ครูเท่านั้น
    emit('screen_stream', data, room='teachers')


# ---- นักเรียนล็อกอินหน้าเครื่อง (agent gate) ----
@socketio.on('student_login')
def handle_student_login(data):
    """
    ตรวจสอบรหัสนักเรียน + วันเกิด แล้วบันทึก ComputerSession
    คืน dict กลับให้ agent ผ่าน callback: {ok, name/message}
    """
    mac = data.get('mac')
    student_id = data.get('student_id')
    password = data.get('password')

    student = Student.query.filter_by(student_id=student_id).first()
    if not student or not check_student_password(student, password):
        return {'ok': False, 'message': 'รหัสนักเรียนหรือรหัสผ่านไม่ถูกต้อง'}
    if not student.is_active:
        return {'ok': False, 'message': 'บัญชีนักเรียนถูกปิดใช้งาน'}

    name = f'{student.first_name} {student.last_name}'
    comp = _get_or_create_computer(mac)

    # ปิด session เดิม (ถ้ามี) แล้วเปิดใหม่
    _close_open_session(mac)
    db.session.add(ComputerSession(computer_id=comp.id, student_id=student.id))
    db.session.commit()

    c = computers.get(mac)
    if c:
        c['current_user'] = name
    socketio.emit('session_update', {'mac_address': mac, 'student_name': name}, room='teachers')
    print(f'[Socket] Student login: {name} @ {mac}')
    return {'ok': True, 'name': name}


@socketio.on('student_logout')
def handle_student_logout(data):
    """นักเรียนออกจากระบบ (เปลี่ยนผู้ใช้) — ปิด session"""
    mac = data.get('mac')
    _close_open_session(mac)
    c = computers.get(mac)
    if c:
        c['current_user'] = None
    socketio.emit('session_update', {'mac_address': mac, 'student_name': None}, room='teachers')
    print(f'[Socket] Student logout @ {mac}')


# =============================================================================
# EVENTS จาก TEACHER (dashboard) — ต้องผ่าน JWT
# =============================================================================
def _route_target(event, data):
    """ส่ง event ไปยังเป้าหมาย: 'all' = ทุกเครื่อง, ไม่งั้น = mac เจาะจง"""
    target = data.get('target')
    if target == 'all':
        socketio.emit(event, data, room='agents')
    else:
        mac = target or data.get('mac_address')
        if mac:
            socketio.emit(event, data, room=mac)


def _teacher_only(handler):
    """ตรวจว่าเป็นครูที่ผ่าน JWT ก่อนทำคำสั่ง"""
    def wrapper(data):
        if request.sid not in teacher_sids:
            print('[Socket] ปฏิเสธคำสั่ง: ผู้ส่งไม่ใช่ครูที่ยืนยันตัวตน')
            return
        return handler(data)
    wrapper.__name__ = handler.__name__
    return wrapper


@socketio.on('execute_command')
@_teacher_only
def handle_execute_command(data):
    # data: {target: 'all'|<mac>, command: 'shutdown'|'restart'|'lock'|'unlock'|'login_screen', message?}
    # ถ้าปิดระบบล็อกอินไว้ ไม่ต้องส่งคำสั่งเปิดหน้าล็อกอิน
    if data.get('command') == 'login_screen':
        from routes.settings import get_bool_setting
        if not get_bool_setting('login_enabled', True):
            print('[Socket] ข้ามคำสั่ง login_screen: ระบบล็อกอินถูกปิดอยู่')
            return
    _route_target('execute_command', data)


@socketio.on('browser_open')
@_teacher_only
def handle_browser_open(data):
    # data: {target, url, browser, fullscreen}
    _route_target('browser_open', data)


@socketio.on('apply_policy')
@_teacher_only
def handle_apply_policy(data):
    # data: {target, policies: {...}}
    _route_target('apply_policy', data)


@socketio.on('agent_update')
@_teacher_only
def handle_agent_update(data):
    # data: {target: 'all'|<mac>, version}
    _route_target('agent_update', data)


@socketio.on('request_screenshot')
@_teacher_only
def handle_request_screenshot(data):
    # data: {mac_address}
    mac = data.get('mac_address')
    if mac:
        socketio.emit('request_screenshot', data, room=mac)


@socketio.on('stop_screenshot')
@_teacher_only
def handle_stop_screenshot(data):
    mac = data.get('mac_address')
    if mac:
        socketio.emit('stop_screenshot', data, room=mac)


# ---- ครูแชร์หน้าจอไปยังเครื่องนักเรียนทุกเครื่อง ----
@socketio.on('teacher_screen_share_start')
@_teacher_only
def handle_teacher_share_start(data):
    socketio.emit('teacher_screen_share_start', {}, room='agents')


@socketio.on('teacher_screen_frame')
@_teacher_only
def handle_teacher_frame(data):
    # data: {image_data: base64 jpeg} — ส่งต่อให้ agent ทุกเครื่อง
    socketio.emit('teacher_screen_frame', data, room='agents')


@socketio.on('teacher_screen_share_stop')
@_teacher_only
def handle_teacher_share_stop(data):
    socketio.emit('teacher_screen_share_stop', {}, room='agents')


# ---- ควบคุมเมาส์/คีย์บอร์ดเครื่องนักเรียน ----
@socketio.on('remote_control_start')
@_teacher_only
def handle_remote_control_start(data):
    # data: {target: <mac>}
    _route_target('remote_control_start', data)


@socketio.on('remote_control_stop')
@_teacher_only
def handle_remote_control_stop(data):
    # data: {target: <mac>}
    _route_target('remote_control_stop', data)


@socketio.on('remote_input')
@_teacher_only
def handle_remote_input(data):
    # data: {target: <mac>, t: 'm'|'b'|'s'|'k'|'txt', ...}
    _route_target('remote_input', data)


@socketio.on('input_block')
@_teacher_only
def handle_input_block(data):
    # data: {target: 'all'|<mac>, blocked: bool}
    _route_target('input_block', data)


@socketio.on('input_keepalive')
@_teacher_only
def handle_input_keepalive(data):
    # data: {target: 'all'} — สัญญาณ heartbeat จากครูไปยัง agent ที่กำลังถูกบล็อก/ควบคุม
    _route_target('input_keepalive', data)


@socketio.on('input_state')
def handle_input_state(data):
    """agent รายงานสถานะกลับ — ส่งต่อให้ครูทุกคนเห็น"""
    socketio.emit('input_state', {
        'mac_address': data.get('mac_address'),
        'control': bool(data.get('control')),
        'blocked': bool(data.get('blocked')),
        'is_admin': bool(data.get('is_admin')),
    }, room='teachers')
