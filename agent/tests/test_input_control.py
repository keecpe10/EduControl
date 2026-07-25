from modules.input_control import to_absolute


def test_to_absolute_maps_corners():
    assert to_absolute(0.0, 0.0) == (0, 0)
    assert to_absolute(1.0, 1.0) == (65535, 65535)


def test_to_absolute_maps_center():
    assert to_absolute(0.5, 0.5) == (32768, 32768)


def test_to_absolute_clamps_out_of_range():
    """พิกัดนอกจอต้องถูกบีบ ไม่ปล่อยให้ SendInput ได้ค่าลบหรือเกิน 65535"""
    assert to_absolute(-0.5, 2.0) == (0, 65535)
