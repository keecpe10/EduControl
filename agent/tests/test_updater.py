import os

from modules.updater import is_download_complete, is_valid_package, MIN_PACKAGE_SIZE

FULL = 23_174_432  # ขนาดจริงของแพ็กเกจ agent


def test_complete_download_is_accepted():
    assert is_download_complete(FULL, FULL) is True


def test_truncated_download_is_rejected():
    """เคสที่ทำให้เครื่องนักเรียนพัง: โหลดขาดกลางคันแล้วเขียนทับตัวดี"""
    assert is_download_complete(5_000_000, FULL) is False


def test_oversized_download_is_rejected():
    assert is_download_complete(FULL + 1, FULL) is False


def test_accepts_when_server_omits_content_length():
    assert is_download_complete(FULL, None) is True


def test_rejects_tiny_file_when_server_omits_content_length():
    """เซิร์ฟเวอร์ตอบหน้า error สั้น ๆ แทนไฟล์แพ็กเกจ"""
    assert is_download_complete(2_000, None) is False


def test_rejects_tiny_file_even_if_size_matches_header():
    assert is_download_complete(500, 500) is False


def test_min_size_is_large_enough_to_catch_partial_package():
    assert MIN_PACKAGE_SIZE >= 1_000_000


# ---- ตรวจแพ็กเกจที่แตกไฟล์ออกมาแล้ว (onedir) ----

def _make_package(root, with_exe=True, with_internal=True, dll=True):
    os.makedirs(root, exist_ok=True)
    if with_exe:
        with open(os.path.join(root, 'EduControlAgent.exe'), 'wb') as f:
            f.write(b'MZ' + b'\0' * 100)
    if with_internal:
        internal = os.path.join(root, '_internal')
        os.makedirs(internal, exist_ok=True)
        if dll:
            with open(os.path.join(internal, 'python312.dll'), 'wb') as f:
                f.write(b'\0' * 100)
    return root


def test_valid_package_is_accepted(tmp_path):
    assert is_valid_package(_make_package(str(tmp_path / 'pkg'))) is True


def test_package_without_exe_is_rejected(tmp_path):
    pkg = _make_package(str(tmp_path / 'pkg'), with_exe=False)
    assert is_valid_package(pkg) is False


def test_package_without_internal_folder_is_rejected(tmp_path):
    """_internal คือที่อยู่ของ python DLL — ขาดไปคือสาเหตุของ
    'failed to load Python DLL' ต้องจับให้ได้ก่อนติดตั้งทับตัวเดิม"""
    pkg = _make_package(str(tmp_path / 'pkg'), with_internal=False)
    assert is_valid_package(pkg) is False


def test_package_with_empty_internal_folder_is_rejected(tmp_path):
    pkg = _make_package(str(tmp_path / 'pkg'), dll=False)
    assert is_valid_package(pkg) is False


def test_missing_folder_is_rejected(tmp_path):
    assert is_valid_package(str(tmp_path / 'ไม่มีอยู่จริง')) is False
