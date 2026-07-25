"""
EduControl Agent
================
รันบนเครื่องนักเรียน — ค้นหาเครื่องครูเองอัตโนมัติในวงแลน แล้ว:
  - ส่งสถานะ (ออนไลน์, CPU/RAM) ให้ครู
  - รับคำสั่ง: shutdown / restart / lock / unlock / message / เปิดเว็บ / policy / ดูหน้าจอ

หมายเหตุ: GUI (lock/message) ต้องรันบน main thread → ใช้ queue ส่งงานจาก
socket handler (คนละ thread) มาให้ main thread ทำ
"""
import os
import time
import queue
import base64
import threading

import socketio

from modules.telemetry import get_mac_address, get_ip_address, get_hostname, get_telemetry
from modules.policy_enforcer import apply_policies
from modules.browser_controller import open_url
from modules.screen_capture import capture_screen_base64
from modules.discovery import discover_server_blocking
from modules.screen_lock import ScreenController, shutdown as sys_shutdown, restart as sys_restart
from modules.tray import create_tray
from modules.updater import apply_update
from modules.input_control import InputInjector, InputBlocker, InputState, is_admin
from settings import EXIT_PASSWORD
from version import VERSION

DISCOVERY_PORT = 50505

sio = socketio.Client(reconnection=True, reconnection_delay=3)
server_base_url = None  # URL เครื่องครูที่เชื่อมต่ออยู่ (ใช้สร้างลิงก์ดาวน์โหลดอัปเดต)

mac_address = get_mac_address()
hostname = get_hostname()
ip_address = get_ip_address()

streaming_screen = False
gui_queue = queue.Queue()  # งาน GUI ที่ต้องทำบน main thread

# สถานะการรับหน้าจอครู (แสดงเฟรมล่าสุด บน main thread)
share_state = {'active': False, 'frame': None, 'dirty': False}

# ควบคุม/บล็อก input
injector = InputInjector()
blocker = InputBlocker()
input_state = InputState()


def _sync_input_block():
    """ปรับการบล็อกจริงกับแถบแจ้งเตือนให้ตรงกับ InputState แล้วรายงานกลับ"""
    want = input_state.should_block(time.time())
    if want and not blocker.is_blocked:
        blocker.start()
    elif not want and blocker.is_blocked:
        blocker.stop()

    if input_state.control_active:
        gui_queue.put(('input_banner', 'ครูกำลังควบคุมเครื่องนี้'))
    elif input_state.block_manual:
        gui_queue.put(('input_banner', 'ครูปิดเมาส์และคีย์บอร์ดชั่วคราว'))
    else:
        gui_queue.put(('input_banner_hide',))

    try:
        if sio.connected:
            sio.emit('input_state', {
                'mac_address': mac_address,
                'control': input_state.control_active,
                'blocked': blocker.is_blocked,
                'is_admin': is_admin(),
            })
    except Exception:
        pass


def input_watchdog_loop():
    """ปลดบล็อกเองถ้าครูเงียบเกิน 30 วินาที ไม่รอ socket.io รู้ตัว"""
    while True:
        time.sleep(2)
        if blocker.is_blocked and not input_state.should_block(time.time()):
            print('[Input] watchdog: ครูเงียบนานเกินไป ปลดบล็อก')
            input_state.clear()
            _sync_input_block()


# =============================================================================
# SOCKET EVENTS
# =============================================================================
@sio.event
def connect():
    print(f'[{hostname}] เชื่อมต่อเครื่องครูสำเร็จ')
    sio.emit('computer_online', {
        'mac_address': mac_address,
        'ip_address': ip_address,
        'hostname': hostname,
        'version': VERSION,
    })
    # แจ้งสถานะ input (รวม is_admin) ให้ครูรู้ทันทีตั้งแต่ต่อสำเร็จ
    # ไม่ต้องรอจนกว่าครูจะสั่งบล็อกครั้งแรก — connect ใหม่ยังไม่มีอะไรถูกบล็อก
    # (control_active/block_manual เป็น False) จึงเป็นแค่การรายงานสถานะ ไม่เริ่มบล็อก
    _sync_input_block()


@sio.event
def disconnect():
    print(f'[{hostname}] หลุดการเชื่อมต่อ')
    # Fail-open: ถ้าหน้าล็อกอินเปิดค้างอยู่ตอนหลุดการเชื่อมต่อ ให้ปิดทิ้ง
    # เพื่อให้นักเรียนใช้เครื่องต่อได้ (ไม่ถูกล็อกค้างเพราะครูออฟไลน์)
    gui_queue.put(('close_login',))
    # Fail-open: ปลดบล็อกเมาส์/คีย์บอร์ดทันที ไม่ปล่อยให้เครื่องใช้ไม่ได้
    input_state.clear()
    _sync_input_block()


@sio.on('execute_command')
def on_execute_command(data):
    # backend ส่งมาเฉพาะเครื่องนี้แล้ว ไม่ต้องกรอง target เอง
    cmd = data.get('command')
    print(f'[{hostname}] คำสั่ง: {cmd}')
    if cmd == 'shutdown':
        sys_shutdown()
    elif cmd == 'restart':
        sys_restart()
    elif cmd == 'lock':
        gui_queue.put(('lock', data.get('message', 'กรุณามองหน้าครู')))
    elif cmd == 'unlock':
        gui_queue.put(('unlock',))
    elif cmd == 'message':
        gui_queue.put(('message', data.get('message', '')))
    elif cmd == 'login_screen':
        # ครูสั่งเปิดหน้าล็อกอินให้นักเรียนเข้าใช้งาน
        gui_queue.put(('show_login',))
    elif cmd == 'close_login_screen':
        # ครูยกเลิกการเรียกให้ล็อกอิน → ปิดหน้าล็อกอินที่เปิดค้างอยู่
        gui_queue.put(('close_login',))


@sio.on('browser_open')
def on_browser_open(data):
    open_url(
        url=data.get('url'),
        browser=data.get('browser', 'chrome'),
        fullscreen=data.get('fullscreen', False),
    )


@sio.on('apply_policy')
def on_apply_policy(data):
    apply_policies(data.get('policies', {}))


@sio.on('agent_update')
def on_agent_update(data):
    # ครูสั่งอัปเดต agent → ดาวน์โหลดจากเครื่องครูแล้วแทนที่ตัวเอง
    url = data.get('url')
    if not url and server_base_url:
        url = f'{server_base_url}/api/agent/download'
    if not url:
        print('[Update] ไม่ทราบที่อยู่ดาวน์โหลด')
        return
    print(f'[{hostname}] ครูสั่งอัปเดต agent -> {data.get("version")}')
    threading.Thread(target=apply_update, args=(url,), daemon=True).start()


@sio.on('request_screenshot')
def on_request_screenshot(data):
    global streaming_screen
    print(f'[{hostname}] ครูขอดูหน้าจอ')
    streaming_screen = True


@sio.on('stop_screenshot')
def on_stop_screenshot(data):
    global streaming_screen
    print(f'[{hostname}] ครูหยุดดูหน้าจอ')
    streaming_screen = False


# ---- ควบคุมเมาส์/คีย์บอร์ดระยะไกล ----
@sio.on('remote_control_start')
def on_remote_control_start(data):
    print(f'[{hostname}] ครูเข้าควบคุมเครื่อง')
    input_state.set_control(True, time.time())
    _sync_input_block()


@sio.on('remote_control_stop')
def on_remote_control_stop(data):
    print(f'[{hostname}] ครูออกจากโหมดควบคุม')
    input_state.set_control(False, time.time())
    _sync_input_block()


@sio.on('remote_input')
def on_remote_input(data):
    # ไม่อยู่ในโหมดควบคุม = ทิ้ง ไม่ทำตาม
    if not input_state.control_active:
        return
    input_state.touch(time.time())
    t = data.get('t')
    try:
        if t == 'm':
            injector.move(data['x'], data['y'])
        elif t == 'b':
            injector.button(data['btn'], data['down'], data.get('x'), data.get('y'))
        elif t == 's':
            injector.scroll(data['dy'])
        elif t == 'k':
            injector.key(data['vk'], data['down'])
        elif t == 'txt':
            injector.type_text(data['s'])
    except Exception as e:
        print(f'[Input] ทำคำสั่ง {t} ไม่สำเร็จ: {e}')


@sio.on('input_block')
def on_input_block(data):
    blocked = bool(data.get('blocked'))
    print(f'[{hostname}] ครูสั่ง{"ปิด" if blocked else "เปิด"}เมาส์/คีย์บอร์ด')
    input_state.set_manual(blocked, time.time())
    _sync_input_block()


@sio.on('input_keepalive')
def on_input_keepalive(data):
    # ครูส่งสัญญาณว่ายังออนไลน์อยู่ — เลื่อน watchdog ออกไป
    # touch เฉพาะเมื่อกำลังบล็อก/ควบคุมอยู่จริง เพื่อไม่รบกวน fail-open ตอนไม่มีอะไรทำงาน
    if input_state.control_active or input_state.block_manual:
        input_state.touch(time.time())


# ---- รับการแชร์หน้าจอจากครู (นักเรียนดูได้อย่างเดียว) ----
@sio.on('teacher_screen_share_start')
def on_teacher_share_start(data):
    print(f'[{hostname}] ครูเริ่มแชร์หน้าจอ')
    share_state['active'] = True
    gui_queue.put(('share_start',))


@sio.on('teacher_screen_frame')
def on_teacher_frame(data):
    b64 = data.get('image_data')
    if not b64:
        return
    try:
        share_state['frame'] = base64.b64decode(b64)
        share_state['dirty'] = True
    except Exception:
        pass


@sio.on('teacher_screen_share_stop')
def on_teacher_share_stop(data):
    print(f'[{hostname}] ครูหยุดแชร์หน้าจอ')
    share_state['active'] = False
    gui_queue.put(('share_stop',))


# =============================================================================
# BACKGROUND LOOPS
# =============================================================================
def submit_login(student_id, password):
    """ส่งรหัสนักเรียนไปตรวจที่ backend (ผลกลับผ่าน callback → gui_queue)"""
    if not student_id or not password:
        gui_queue.put(('login_result', {'ok': False, 'message': 'กรุณากรอกให้ครบ'}))
        return
    if not sio.connected:
        gui_queue.put(('login_result', {'ok': False, 'message': 'ยังเชื่อมต่อครูไม่ได้ กรุณารอสักครู่'}))
        return

    def cb(resp):
        gui_queue.put(('login_result', resp or {'ok': False, 'message': 'เซิร์ฟเวอร์ไม่ตอบสนอง'}))

    try:
        sio.emit('student_login',
                 {'mac': mac_address, 'student_id': student_id, 'password': password},
                 callback=cb)
    except Exception as e:
        gui_queue.put(('login_result', {'ok': False, 'message': f'ผิดพลาด: {e}'}))


def student_logout():
    """นักเรียนออกจากระบบ → แจ้ง backend แล้วแสดงหน้าล็อกอินอีกครั้ง"""
    try:
        if sio.connected:
            sio.emit('student_logout', {'mac': mac_address})
    except Exception:
        pass
    gui_queue.put(('show_login',))


def telemetry_loop():
    while True:
        if sio.connected:
            stats = get_telemetry()
            try:
                sio.emit('status_update', {
                    'mac_address': mac_address,
                    'status': 'online',
                    'cpu': stats['cpu'],
                    'ram': stats['ram'],
                })
            except Exception:
                pass
        time.sleep(2)


def screen_stream_loop():
    while True:
        if sio.connected and streaming_screen:
            try:
                sio.emit('screen_stream', {
                    'mac_address': mac_address,
                    'image_data': capture_screen_base64(),
                })
            except Exception as e:
                print(f'[Screen] error: {e}')
            time.sleep(0.1)  # ~10 FPS
        else:
            time.sleep(0.5)


def _resolve_server():
    """
    หา URL เครื่องครู:
    - ถ้าตั้ง env EDUCONTROL_SERVER (เช่น '192.168.1.10' หรือ '192.168.1.10:5001')
      จะใช้ค่านั้นเลย (เผื่อกรณีวงแลนบล็อก UDP broadcast)
    - ไม่งั้นค้นหาอัตโนมัติผ่าน UDP
    """
    manual = os.environ.get('EDUCONTROL_SERVER')
    if manual:
        if ':' in manual:
            ip, port = manual.split(':', 1)
            return f'http://{ip}:{int(port)}'
        return f'http://{manual}:5001'
    ip, port = discover_server_blocking(DISCOVERY_PORT)
    return f'http://{ip}:{port}'


def connect_loop():
    """ค้นหาเครื่องครูแล้วเชื่อมต่อ (retry จนสำเร็จ)"""
    global server_base_url
    while True:
        if sio.connected:
            time.sleep(2)
            continue
        url = _resolve_server()
        server_base_url = url  # จำ URL เครื่องครูไว้ใช้ตอนอัปเดต
        try:
            sio.connect(url, wait_timeout=10)
        except Exception as e:
            print(f'[Agent] เชื่อมต่อ {url} ไม่สำเร็จ: {e} — ลองใหม่ใน 3 วิ')
            time.sleep(3)


# =============================================================================
# MAIN (GUI บน main thread)
# =============================================================================
def process_gui_action(screen_ctl, action):
    kind = action[0]
    if kind == 'lock':
        screen_ctl.lock(action[1])
    elif kind == 'unlock':
        screen_ctl.unlock()
    elif kind == 'message':
        screen_ctl.message(action[1])
    elif kind == 'share_start':
        screen_ctl.share_start()
    elif kind == 'share_stop':
        screen_ctl.share_stop()
    elif kind == 'show_login':
        screen_ctl.show_login_gate(submit_login)
    elif kind == 'close_login':
        screen_ctl.close_login_gate()
    elif kind == 'login_result':
        resp = action[1]
        if resp.get('ok'):
            print(f'[Agent] นักเรียนเข้าสู่ระบบ: {resp.get("name")}')
            screen_ctl.close_login_gate()
        else:
            screen_ctl.login_error(resp.get('message'))
    elif kind == 'input_banner':
        screen_ctl.show_input_banner(action[1])
    elif kind == 'input_banner_hide':
        screen_ctl.hide_input_banner()
    elif kind == 'exit_request':
        # นักเรียนกด "ออกจากโปรแกรม" -> ต้องใส่รหัสผ่านให้ถูกก่อน
        pw = screen_ctl.ask_password()
        if pw is None:
            return  # ยกเลิก
        if pw == EXIT_PASSWORD:
            print('[Agent] รหัสถูกต้อง — ปิดโปรแกรม')
            try:
                sio.disconnect()
            except Exception:
                pass
            os._exit(0)
        else:
            screen_ctl.message('รหัสผ่านไม่ถูกต้อง ไม่สามารถปิดโปรแกรมได้')


def main():
    print(f'เริ่ม EduControl Agent: {hostname} ({mac_address})')

    # ScreenController ต้องสร้างบน main thread
    screen_ctl = ScreenController()

    # หมายเหตุ: ไม่แสดงหน้าล็อกอินตอนเปิดเครื่องแล้ว
    # นักเรียนใช้เครื่องได้ทันที จนกว่าครูจะสั่ง "เปิดหน้าล็อกอิน"
    # และถ้าเชื่อมต่อครูไม่ได้ ก็ใช้งานได้เลย (fail-open)

    # ไอคอน system tray + เมนูปิดโปรแกรม (รหัสผ่าน) + ออกจากระบบนักเรียน
    icon = create_tray(
        on_exit_request=lambda: gui_queue.put(('exit_request',)),
        on_logout_request=student_logout,
    )
    if icon is not None:
        threading.Thread(target=icon.run, daemon=True).start()

    # background threads
    threading.Thread(target=telemetry_loop, daemon=True).start()
    threading.Thread(target=screen_stream_loop, daemon=True).start()
    threading.Thread(target=connect_loop, daemon=True).start()
    threading.Thread(target=input_watchdog_loop, daemon=True).start()

    if screen_ctl.available:
        # ใช้ Tkinter mainloop เป็นลูปหลัก + poll คิว GUI
        root = screen_ctl.root

        def poll():
            try:
                while True:
                    process_gui_action(screen_ctl, gui_queue.get_nowait())
            except queue.Empty:
                pass
            # แสดงเฟรมหน้าจอครูล่าสุด (ถ้ากำลังแชร์)
            if share_state['active'] and share_state['dirty'] and share_state['frame']:
                share_state['dirty'] = False
                try:
                    screen_ctl.share_update(share_state['frame'])
                except Exception as e:
                    print(f'[Share] render error: {e}')
            root.after(100, poll)

        root.after(100, poll)
        try:
            root.mainloop()
        except KeyboardInterrupt:
            pass
    else:
        # ไม่มีจอ/GUI: แค่ประมวลผลคิวเพื่อ log
        try:
            while True:
                try:
                    process_gui_action(screen_ctl, gui_queue.get(timeout=1))
                except queue.Empty:
                    pass
        except KeyboardInterrupt:
            print('ปิด agent')


if __name__ == '__main__':
    main()
