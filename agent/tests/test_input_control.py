from modules.input_control import to_absolute, InputState


def test_to_absolute_maps_corners():
    assert to_absolute(0.0, 0.0) == (0, 0)
    assert to_absolute(1.0, 1.0) == (65535, 65535)


def test_to_absolute_maps_center():
    assert to_absolute(0.5, 0.5) == (32768, 32768)


def test_to_absolute_clamps_out_of_range():
    """พิกัดนอกจอต้องถูกบีบ ไม่ปล่อยให้ SendInput ได้ค่าลบหรือเกิน 65535"""
    assert to_absolute(-0.5, 2.0) == (0, 65535)


def test_nothing_requested_means_no_block():
    st = InputState()
    assert st.should_block(now=100.0) is False


def test_control_alone_blocks():
    st = InputState()
    st.set_control(True, now=100.0)
    assert st.should_block(now=100.0) is True


def test_manual_alone_blocks():
    st = InputState()
    st.set_manual(True, now=100.0)
    assert st.should_block(now=100.0) is True


def test_leaving_control_keeps_manual_block():
    """ครูบล็อกทั้งห้องไว้ แล้วเข้า-ออกโหมดควบคุมเครื่องหนึ่ง
    เครื่องนั้นต้องยังบล็อกอยู่ ไม่ถูกปลดโดยไม่ตั้งใจ"""
    st = InputState()
    st.set_manual(True, now=100.0)
    st.set_control(True, now=101.0)
    st.set_control(False, now=102.0)
    assert st.should_block(now=102.0) is True


def test_watchdog_unblocks_after_timeout():
    """ครูหายไปเกิน 30 วินาที ต้องปลดเอง ไม่รอ socket.io"""
    st = InputState()
    st.set_manual(True, now=100.0)
    assert st.should_block(now=129.0) is True
    assert st.should_block(now=131.0) is False


def test_touch_resets_watchdog():
    st = InputState()
    st.set_manual(True, now=100.0)
    st.touch(now=125.0)
    assert st.should_block(now=150.0) is True


def test_clear_resets_everything():
    st = InputState()
    st.set_manual(True, now=100.0)
    st.set_control(True, now=100.0)
    st.clear()
    assert st.should_block(now=100.0) is False
    assert st.control_active is False
    assert st.block_manual is False


from modules.input_control import InputInjector


def test_injector_is_safe_on_non_windows():
    """บน macOS ต้องเรียกได้โดยไม่ระเบิด เพื่อให้ dev ต่อได้"""
    inj = InputInjector()
    inj.move(0.5, 0.5)
    inj.button('l', True)
    inj.button('l', False)
    inj.scroll(120)
    inj.key(0x0D, True)
    inj.key(0x0D, False)
    inj.type_text('สวัสดี')


def test_injector_rejects_unknown_button():
    inj = InputInjector()
    try:
        inj.button('x', True)
    except ValueError:
        return
    raise AssertionError('ต้องโยน ValueError เมื่อปุ่มไม่รู้จัก')


from modules.input_control import _utf16_units


def test_utf16_units_ascii():
    """อักขระ ASCII ควรให้ code unit เดียว"""
    result = _utf16_units('A')
    assert len(result) == 1
    assert result[0] == ord('A')


def test_utf16_units_thai():
    """อักขระภาษาไทยอยู่ใน BMP ควรให้ code unit เดียว
    ค่า Unicode ของ 'ก' (Thai letter Ko Kai) คือ U+0E01"""
    result = _utf16_units('ก')
    assert len(result) == 1
    assert result[0] == 0x0E01


def test_utf16_units_emoji_surrogate_pair():
    """emoji (non-BMP) ต้องแตกเป็น surrogate pair (2 code units)
    😀 (U+1F600) ควรแตกเป็น high surrogate 0xD83D และ low surrogate 0xDE00"""
    result = _utf16_units('😀')
    assert len(result) == 2
    # ตรวจสอบค่า code units ของ U+1F600 ในรูปแบบ UTF-16
    # high surrogate: 0xD83D, low surrogate: 0xDE00
    assert result[0] == 0xD83D
    assert result[1] == 0xDE00


from modules.input_control import InputBlocker, is_admin


def test_blocker_start_stop_is_safe_on_non_windows():
    b = InputBlocker()
    assert b.is_blocked is False
    b.start()
    assert b.is_blocked is True
    b.stop()
    assert b.is_blocked is False


def test_blocker_start_twice_is_idempotent():
    b = InputBlocker()
    b.start()
    b.start()
    assert b.is_blocked is True
    b.stop()
    assert b.is_blocked is False


def test_blocker_stop_without_start_does_not_raise():
    InputBlocker().stop()


def test_is_admin_returns_bool():
    assert isinstance(is_admin(), bool)
