import jwt
import pytest

import app as appmod
from sockets import events


def _teacher_token():
    """JWT ของครูจริง — ทดสอบเส้นทางยืนยันตัวตนเดียวกับที่หน้าเว็บใช้
    ไม่ใช่ไปแหย่ teacher_sids ตรง ๆ ซึ่งจะข้ามด่านที่ต้องการทดสอบ"""
    return jwt.encode(
        {'role': 'teacher', 'name': 'ครูทดสอบ'},
        appmod.app.config['SECRET_KEY'],
        algorithm='HS256',
    )


@pytest.fixture
def routed(monkeypatch):
    """ดัก _route_target เพื่อดูว่า event ถูกส่งต่อให้เครื่องปลายทางจริงไหม"""
    calls = []
    monkeypatch.setattr(events, '_route_target',
                        lambda event, data: calls.append((event, data)))
    return calls


def test_client_without_token_cannot_send_remote_input(routed):
    """ด่านสำคัญที่สุดของงานนี้ — คนที่ไม่ได้ยืนยันตัวตนเป็นครู
    ต้องสั่งเมาส์/คีย์บอร์ดเข้าเครื่องนักเรียนไม่ได้"""
    c = appmod.socketio.test_client(appmod.app)
    c.emit('remote_input', {'target': 'aa:bb', 't': 'm', 'x': 0.5, 'y': 0.5})
    c.disconnect()
    assert routed == []


def test_teacher_remote_input_is_routed(routed):
    c = appmod.socketio.test_client(appmod.app, auth={'token': _teacher_token()})
    c.emit('remote_input', {'target': 'aa:bb', 't': 'm', 'x': 0.5, 'y': 0.5})
    c.disconnect()
    assert len(routed) == 1
    event, data = routed[0]
    assert event == 'remote_input'
    assert data['target'] == 'aa:bb'
    assert data['t'] == 'm'


def test_client_without_token_cannot_block_input(routed):
    c = appmod.socketio.test_client(appmod.app)
    c.emit('input_block', {'target': 'all', 'blocked': True})
    c.disconnect()
    assert routed == []


def test_teacher_block_input_is_routed(routed):
    c = appmod.socketio.test_client(appmod.app, auth={'token': _teacher_token()})
    c.emit('input_block', {'target': 'all', 'blocked': True})
    c.disconnect()
    assert routed == [('input_block', {'target': 'all', 'blocked': True})]


def test_control_start_stop_are_routed_for_teacher(routed):
    c = appmod.socketio.test_client(appmod.app, auth={'token': _teacher_token()})
    c.emit('remote_control_start', {'target': 'aa:bb'})
    c.emit('remote_control_stop', {'target': 'aa:bb'})
    c.disconnect()
    assert [e for e, _ in routed] == ['remote_control_start', 'remote_control_stop']


def test_client_without_token_cannot_send_keepalive(routed):
    """คนที่ไม่ได้ยืนยันตัวตนเป็นครู ต้องส่ง heartbeat ไปกันไม่ให้ agent ปลดบล็อกไม่ได้"""
    c = appmod.socketio.test_client(appmod.app)
    c.emit('input_keepalive', {'target': 'all'})
    c.disconnect()
    assert routed == []


def test_teacher_keepalive_is_routed(routed):
    c = appmod.socketio.test_client(appmod.app, auth={'token': _teacher_token()})
    c.emit('input_keepalive', {'target': 'all'})
    c.disconnect()
    assert routed == [('input_keepalive', {'target': 'all'})]


def test_input_state_is_relayed_to_teachers():
    """agent รายงานสถานะกลับ -> ครูที่ต่ออยู่ต้องได้รับ"""
    teacher = appmod.socketio.test_client(appmod.app, auth={'token': _teacher_token()})
    teacher.get_received()  # ล้างของที่ค้างตอน connect
    agent = appmod.socketio.test_client(appmod.app)
    agent.emit('input_state', {
        'mac_address': 'aa:bb', 'control': True, 'blocked': True, 'is_admin': False,
    })
    received = teacher.get_received()
    teacher.disconnect()
    agent.disconnect()
    payloads = [r['args'][0] for r in received if r['name'] == 'input_state']
    assert payloads == [{
        'mac_address': 'aa:bb', 'control': True, 'blocked': True, 'is_admin': False,
    }]
