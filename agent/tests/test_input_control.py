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
