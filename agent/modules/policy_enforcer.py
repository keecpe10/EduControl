"""
Policy Enforcer
===============
บังคับใช้นโยบายบนเครื่องนักเรียนผ่าน Windows Registry
รองรับ: disable_usb, disable_cmd, disable_task_manager, disable_control_panel

หมายเหตุ: บางนโยบาย (เช่น USB) ต้องรัน agent ด้วยสิทธิ์ Administrator
บนระบบที่ไม่ใช่ Windows จะเป็นโหมด mock (แค่พิมพ์ log)
"""
import platform

IS_WINDOWS = platform.system() == 'Windows'

if IS_WINDOWS:
    import winreg

# นิยามนโยบาย: key -> (hive, path, value_name, disabled_value, enabled_value)
# hive: 'HKCU' หรือ 'HKLM'
POLICY_MAP = {
    'disable_task_manager': ('HKCU', r'Software\Microsoft\Windows\CurrentVersion\Policies\System',
                             'DisableTaskMgr', 1, 0),
    'disable_cmd': ('HKCU', r'Software\Policies\Microsoft\Windows\System',
                    'DisableCMD', 2, 0),
    'disable_control_panel': ('HKCU', r'Software\Microsoft\Windows\CurrentVersion\Policies\Explorer',
                              'NoControlPanel', 1, 0),
    'disable_usb': ('HKLM', r'SYSTEM\CurrentControlSet\Services\USBSTOR',
                    'Start', 4, 3),  # 4=ปิด, 3=เปิด (ต้องสิทธิ์ admin)
}


def _set_registry_dword(hive_name, key_path, value_name, value):
    if not IS_WINDOWS:
        print(f'[Policy] (mock) {hive_name}\\{key_path}\\{value_name} = {value}')
        return False

    hive = winreg.HKEY_CURRENT_USER if hive_name == 'HKCU' else winreg.HKEY_LOCAL_MACHINE
    try:
        try:
            key = winreg.OpenKey(hive, key_path, 0, winreg.KEY_SET_VALUE)
        except FileNotFoundError:
            key = winreg.CreateKey(hive, key_path)
        winreg.SetValueEx(key, value_name, 0, winreg.REG_DWORD, value)
        winreg.CloseKey(key)
        return True
    except PermissionError:
        print(f'[Policy] ต้องสิทธิ์ Administrator เพื่อตั้ง {key_path}\\{value_name}')
        return False
    except Exception as e:
        print(f'[Policy] Error {key_path}\\{value_name}: {e}')
        return False


def apply_policies(policies):
    """
    รับ dict เช่น {'disable_usb': True, 'disable_cmd': False, ...}
    แล้วเขียน registry ตามนั้น
    """
    print(f'[Policy] บังคับใช้: {policies}')
    for key, enabled in policies.items():
        rule = POLICY_MAP.get(key)
        if not rule:
            continue
        hive, path, value_name, disabled_val, enabled_val = rule
        value = disabled_val if enabled else enabled_val
        _set_registry_dword(hive, path, value_name, value)
