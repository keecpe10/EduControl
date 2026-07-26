from modules.updater import is_download_complete, MIN_EXE_SIZE

FULL = 23_171_490  # ขนาดจริงของ EduControlAgent.exe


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
    """เซิร์ฟเวอร์ตอบหน้า error สั้น ๆ แทนไฟล์ .exe"""
    assert is_download_complete(2_000, None) is False


def test_rejects_tiny_file_even_if_size_matches_header():
    """เซิร์ฟเวอร์ตอบ error page พร้อม Content-Length ที่ตรงกับตัวมันเอง
    ต้องไม่ผ่าน เพราะเล็กเกินกว่าจะเป็น .exe จริง"""
    assert is_download_complete(500, 500) is False


def test_min_size_is_large_enough_to_catch_partial_exe():
    """กันไม่ให้เกณฑ์ขั้นต่ำหลวมจนไฟล์ที่ขาดไปมากยังผ่าน"""
    assert MIN_EXE_SIZE >= 1_000_000
