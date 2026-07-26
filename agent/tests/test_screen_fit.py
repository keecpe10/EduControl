from modules.screen_lock import fit_size


def test_upscales_small_image_to_fill_screen():
    """เคสที่พังอยู่: ครูส่งภาพกว้าง 1280 จอนักเรียน 1920
    ของเดิมใช้ thumbnail() ซึ่งขยายไม่ได้ ภาพเลยค้างที่ 1280 ไม่เต็มจอ"""
    assert fit_size(1280, 720, 1920, 1080) == (1920, 1080)


def test_same_aspect_fills_exactly_without_bars():
    """จอ 16:9 แท้ ๆ ภาพ 16:9 ต้องเต็มพอดีไม่มีขอบเลย"""
    assert fit_size(1280, 720, 2560, 1440) == (2560, 1440)


def test_1366x768_screen_keeps_aspect_instead_of_stretching():
    """1366x768 เป็นจอโรงเรียนที่พบบ่อย แต่ไม่ใช่ 16:9 แท้ (1.7786 ไม่ใช่ 1.7778)
    ภาพ 16:9 จึงเต็มพอดีไม่ได้ถ้าไม่ยอมให้บิด — ต้องได้ 1365 ไม่ใช่ 1366
    เหลือขอบดำบางมากดีกว่ายืดภาพให้เพี้ยน"""
    assert fit_size(1280, 720, 1366, 768) == (1365, 768)


def test_wide_image_on_43_screen_letterboxes_vertically():
    """ครู 16:9 บนจอนักเรียน 4:3 — กว้างเต็ม สูงเหลือเป็นขอบดำบนล่าง"""
    assert fit_size(1280, 720, 1024, 768) == (1024, 576)


def test_tall_image_on_wide_screen_letterboxes_horizontally():
    """ครู 4:3 บนจอนักเรียน 16:9 — สูงเต็ม กว้างเหลือเป็นขอบดำซ้ายขวา"""
    assert fit_size(1024, 768, 1920, 1080) == (1440, 1080)


def test_downscales_when_image_larger_than_screen():
    assert fit_size(2560, 1440, 1280, 720) == (1280, 720)


def test_never_exceeds_screen_bounds():
    for iw, ih in [(1280, 720), (1024, 768), (3840, 2160), (800, 600)]:
        w, h = fit_size(iw, ih, 1366, 768)
        assert w <= 1366 and h <= 768, f'{iw}x{ih} ล้นจอ -> {w}x{h}'


def test_preserves_aspect_ratio():
    """ภาพต้องไม่บิด — สัดส่วนหลังปรับต้องเท่าเดิม"""
    for iw, ih, sw, sh in [(1280, 720, 1920, 1080), (1280, 720, 1024, 768),
                           (1024, 768, 1920, 1080), (1600, 900, 1366, 768)]:
        w, h = fit_size(iw, ih, sw, sh)
        assert abs((w / h) - (iw / ih)) < 0.01, f'สัดส่วนเพี้ยน {iw}x{ih} -> {w}x{h}'


def test_returns_at_least_one_pixel():
    """กันกรณีจอเล็กผิดปกติจนคำนวณได้ 0 แล้ว PIL resize ระเบิด"""
    w, h = fit_size(1920, 1080, 1, 1)
    assert w >= 1 and h >= 1
