"""
UDP Discovery Responder
=======================
ให้เครื่องนักเรียน (agent) ค้นหา IP ของเครื่องครูเองอัตโนมัติในวงแลน
โดยไม่ต้องตั้งค่า IP ด้วยมือ

การทำงาน:
  - agent broadcast ข้อความ "EDUCONTROL_DISCOVER" มาที่ UDP <DISCOVERY_PORT>
  - เซิร์ฟเวอร์ตอบกลับ "EDUCONTROL_SERVER:<server_port>"
  - agent อ่าน IP ผู้ส่ง (เครื่องครู) จาก address ที่ตอบกลับมา
"""
import socket
import threading

DISCOVER_MESSAGE = b'EDUCONTROL_DISCOVER'
RESPONSE_PREFIX = 'EDUCONTROL_SERVER:'


def _responder_loop(discovery_port: int, server_port: int):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    except (AttributeError, OSError):
        pass  # SO_REUSEPORT ไม่มีบางแพลตฟอร์ม
    sock.bind(('0.0.0.0', discovery_port))
    print(f'[Discovery] Listening for agents on UDP :{discovery_port}')

    response = f'{RESPONSE_PREFIX}{server_port}'.encode('utf-8')

    while True:
        try:
            data, addr = sock.recvfrom(1024)
            if data.strip() == DISCOVER_MESSAGE:
                sock.sendto(response, addr)
                print(f'[Discovery] Replied to agent at {addr[0]}')
        except Exception as e:
            print(f'[Discovery] Error: {e}')


def start_discovery_responder(discovery_port: int, server_port: int):
    """เริ่ม UDP responder ใน background thread"""
    t = threading.Thread(
        target=_responder_loop,
        args=(discovery_port, server_port),
        daemon=True,
    )
    t.start()
    return t
