"""
UDP Discovery Client (ฝั่ง agent)
=================================
ค้นหา IP ของเครื่องครูเองอัตโนมัติในวงแลน โดยไม่ต้องตั้งค่า IP ด้วยมือ
"""
import socket
import time

DISCOVER_MESSAGE = b'EDUCONTROL_DISCOVER'
RESPONSE_PREFIX = b'EDUCONTROL_SERVER:'


def _local_ip():
    """หา IP ของเครื่องนี้ในวงแลน (best-effort)"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        return s.getsockname()[0]
    except Exception:
        return '127.0.0.1'
    finally:
        s.close()


def _broadcast_targets():
    """รายการที่อยู่ broadcast ที่จะลองส่ง (บางระบบไม่รับ 255.255.255.255)"""
    targets = ['255.255.255.255']
    ip = _local_ip()
    parts = ip.split('.')
    if len(parts) == 4 and ip != '127.0.0.1':
        # subnet-directed broadcast เช่น 192.168.1.255
        targets.append(f'{parts[0]}.{parts[1]}.{parts[2]}.255')
    return targets


def discover_server(discovery_port=50505, wait_seconds=3):
    """
    Broadcast หาเครื่องครู 1 รอบ (รอคำตอบ wait_seconds วินาที)
    คืน (server_ip, server_port) ถ้าเจอ, ไม่งั้นคืน None
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(wait_seconds)
    try:
        for target in _broadcast_targets():
            try:
                sock.sendto(DISCOVER_MESSAGE, (target, discovery_port))
            except OSError:
                continue  # เช่น No route to host — ลองที่อยู่ถัดไป
        deadline = time.time() + wait_seconds
        while time.time() < deadline:
            try:
                data, addr = sock.recvfrom(1024)
            except socket.timeout:
                break
            if data.startswith(RESPONSE_PREFIX):
                server_port = int(data[len(RESPONSE_PREFIX):].decode('utf-8').strip())
                return addr[0], server_port
    except Exception as e:
        print(f'[Discovery] Error: {e}')
    finally:
        sock.close()
    return None


def discover_server_blocking(discovery_port=50505, retry_delay=3):
    """ค้นหาซ้ำไปเรื่อย ๆ จนกว่าจะเจอเครื่องครู แล้วคืน (ip, port)"""
    print('[Discovery] กำลังค้นหาเครื่องครูในวงแลน...')
    while True:
        result = discover_server(discovery_port)
        if result:
            print(f'[Discovery] เจอเครื่องครูที่ {result[0]}:{result[1]}')
            return result
        print('[Discovery] ยังไม่เจอเครื่องครู กำลังลองใหม่...')
        time.sleep(retry_delay)
