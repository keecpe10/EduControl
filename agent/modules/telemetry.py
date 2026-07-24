import psutil
import socket
import uuid

def get_mac_address():
    """Gets the MAC address of the current machine."""
    mac = uuid.UUID(int=uuid.getnode()).hex[-12:]
    return ":".join([mac[e:e+2] for e in range(0, 11, 2)]).upper()

def get_ip_address():
    """Gets the local IP address."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP

def get_hostname():
    return socket.gethostname()

def get_telemetry():
    """Returns current CPU and RAM usage percentages."""
    return {
        'cpu': psutil.cpu_percent(interval=None),
        'ram': psutil.virtual_memory().percent
    }
