"""
Screen Lock Overlay + System Commands
=====================================
- Lock: หน้าต่างเต็มจอ topmost ปิดไม่ได้ แสดงข้อความจากครู
- Message: popup ข้อความ
- Shutdown / Restart: สั่งระบบปฏิบัติการ

หมายเหตุ: โค้ด GUI (Tkinter) ต้องรันบน main thread เท่านั้น
main.py จึงส่งคำสั่งผ่าน queue มาให้ main thread เรียกฟังก์ชันในไฟล์นี้
"""
import os
import platform

IS_WINDOWS = platform.system() == 'Windows'

try:
    import tkinter as tk
    HAS_TK = True
except Exception:
    HAS_TK = False


def fit_size(img_w, img_h, screen_w, screen_h):
    """
    คำนวณขนาดภาพให้พอดีจอนักเรียนโดยรักษาสัดส่วนเดิม (ส่วนที่เหลือเป็นขอบดำ)

    ต้องคำนวณเองแทนการใช้ PIL.thumbnail() เพราะ thumbnail ย่อได้อย่างเดียว
    ขยายไม่ได้ ภาพจากครู (กว้างสุด 1280) จึงไม่เคยเต็มจอ 1920 เลย
    """
    if img_w <= 0 or img_h <= 0:
        return max(1, screen_w), max(1, screen_h)
    scale = min(screen_w / img_w, screen_h / img_h)
    return max(1, round(img_w * scale)), max(1, round(img_h * scale))


def _enable_dpi_awareness():
    """
    บอก Windows ว่าโปรแกรมนี้คิดพิกัดเป็นพิกเซลจริงเอง

    ถ้าไม่ประกาศ เครื่องที่ตั้งสเกลการแสดงผล 125%/150% จะรายงานขนาดจอผิด
    (เช่น 1536 แทน 1920) แล้ว Windows จะยืดหน้าต่างให้เองจนภาพเบลอ
    ต้องเรียกก่อนสร้าง Tk root ไม่งั้นไม่มีผล
    """
    if not IS_WINDOWS:
        return
    import ctypes
    try:
        # PROCESS_PER_MONITOR_DPI_AWARE (Windows 8.1+)
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()  # Windows 7
        except Exception:
            pass


class ScreenController:
    """จัดการหน้าต่าง lock/message — สร้างครั้งเดียวบน main thread"""

    def __init__(self):
        self.root = None
        self.lock_window = None
        self.share_window = None
        self.share_label = None
        self._share_imgref = None
        self.login_window = None
        self.login_error_label = None
        self._login_pw_entry = None
        self.banner_window = None
        if HAS_TK:
            try:
                _enable_dpi_awareness()  # ต้องเรียกก่อนสร้าง Tk root
                self.root = tk.Tk()
                self.root.withdraw()  # ซ่อน root หลัก
            except Exception as e:
                print(f'[Lock] สร้าง Tk ไม่ได้ (ไม่มีจอ?): {e}')
                self.root = None

    @property
    def available(self):
        return self.root is not None

    def screen_size(self):
        """ขนาดจอจริงของเครื่องนักเรียน (พิกเซลจริง เพราะประกาศ DPI-aware แล้ว)"""
        if not self.available:
            return (0, 0)
        return self.root.winfo_screenwidth(), self.root.winfo_screenheight()

    def _make_fullscreen(self, win):
        """
        ทำให้หน้าต่างเต็มจอนักเรียนจริง ๆ

        ไม่ใช้ attributes('-fullscreen') เพราะบน Windows มันตีกับ
        overrideredirect() — เรียกอย่างหลังทีหลังแล้วสถานะเต็มจอจะหลุด
        เหลือหน้าต่างเล็กไม่มีขอบ จึงกำหนด geometry ตามขนาดจอที่ตรวจได้แทน
        """
        sw, sh = self.screen_size()
        try:
            win.overrideredirect(True)
        except Exception:
            pass
        win.geometry(f'{sw}x{sh}+0+0')
        win.attributes('-topmost', True)
        return sw, sh

    # ---- LOCK ----
    def lock(self, message='กรุณามองหน้าครู'):
        if not self.available:
            print(f'[Lock] (mock) ล็อกหน้าจอ: {message}')
            return
        if self.lock_window is not None:
            return  # ล็อกอยู่แล้ว

        win = tk.Toplevel(self.root)
        self.lock_window = win
        win.configure(bg='#0f172a')
        win.protocol('WM_DELETE_WINDOW', lambda: None)  # ปิดด้วย X ไม่ได้
        sw, sh = self._make_fullscreen(win)

        # ขนาดตัวอักษรคิดตามความสูงจอ ไม่ฮาร์ดโค้ด
        # จอ 1366x768 กับจอ 4K จะได้สัดส่วนที่อ่านได้เหมือนกัน
        # ใช้เลขติดลบเพราะ Tkinter ตีความเลขบวกเป็น point แล้วคูณ DPI อีกชั้น
        # ซึ่งจะทำให้ตัวอักษรใหญ่เกินจริงบนเครื่องที่ตั้งสเกล ส่วนเลขติดลบคือพิกเซลตรง ๆ
        icon_px = -max(48, int(sh * 0.11))
        msg_px = -max(18, int(sh * 0.045))
        sub_px = -max(11, int(sh * 0.020))

        tk.Label(win, text='🔒', font=('Arial', icon_px),
                 bg='#0f172a', fg='#f8fafc').pack(pady=(int(sh * 0.15), int(sh * 0.01)))
        tk.Label(win, text=message, font=('Arial', msg_px, 'bold'),
                 bg='#0f172a', fg='#f8fafc', wraplength=int(sw * 0.8)).pack(pady=int(sh * 0.012))
        tk.Label(win, text='หน้าจอถูกล็อกโดยครู', font=('Arial', sub_px),
                 bg='#0f172a', fg='#94a3b8').pack(pady=int(sh * 0.008))

        # กันปิดด้วยคีย์ลัด (best-effort)
        win.bind('<Escape>', lambda e: 'break')
        win.focus_force()
        try:
            win.grab_set()
        except Exception:
            pass

    def unlock(self):
        if not self.available:
            print('[Lock] (mock) ปลดล็อกหน้าจอ')
            return
        if self.lock_window is not None:
            try:
                self.lock_window.grab_release()
            except Exception:
                pass
            self.lock_window.destroy()
            self.lock_window = None

    # ---- TEACHER SCREEN SHARE (นักเรียนดูได้อย่างเดียว) ----
    def share_start(self):
        if not self.available:
            print('[Share] (mock) เริ่มแสดงหน้าจอครู')
            return
        if self.share_window is not None:
            return
        win = tk.Toplevel(self.root)
        self.share_window = win
        win.configure(bg='black')
        win.protocol('WM_DELETE_WINDOW', lambda: None)  # ปิดด้วย X ไม่ได้
        sw, sh = self._make_fullscreen(win)

        self.share_label = tk.Label(win, bg='black',
                                    text='กำลังเชื่อมต่อหน้าจอครู...',
                                    fg='#94a3b8', font=('Arial', -max(12, int(sh * 0.025))))
        self.share_label.pack(expand=True, fill='both')
        self._share_imgref = None

        # ล็อกอินพุต — นักเรียนดูได้อย่างเดียว คลิก/พิมพ์แทรกไม่ได้
        win.bind('<Escape>', lambda e: 'break')
        win.focus_force()
        try:
            win.grab_set()
        except Exception:
            pass

    def share_update(self, jpeg_bytes):
        if not self.available or self.share_window is None:
            return
        from PIL import Image, ImageTk
        import io
        img = Image.open(io.BytesIO(jpeg_bytes))
        sw, sh = self.screen_size()
        target = fit_size(img.width, img.height, sw, sh)
        if target != img.size:
            # LANCZOS ให้คุณภาพดีที่สุดตอนขยาย ภาพจากครูกว้างสุด 1280
            # จึงต้องขยายขึ้นเกือบทุกครั้งบนจอ 1920
            img = img.resize(target, Image.LANCZOS)
        photo = ImageTk.PhotoImage(img)
        self.share_label.configure(image=photo, text='')
        self._share_imgref = photo  # เก็บ ref กัน GC ลบภาพ

    def share_stop(self):
        if not self.available:
            print('[Share] (mock) หยุดแสดงหน้าจอครู')
            return
        if self.share_window is not None:
            try:
                self.share_window.grab_release()
            except Exception:
                pass
            self.share_window.destroy()
            self.share_window = None
            self.share_label = None
            self._share_imgref = None

    # ---- STUDENT LOGIN GATE (ประตูหน้าเครื่อง) ----
    def show_login_gate(self, on_submit):
        """
        แสดงหน้าล็อกอินเต็มจอ (ปิด/ข้ามไม่ได้) ให้นักเรียนกรอกรหัสก่อนใช้เครื่อง
        on_submit(student_id, password): ถูกเรียกเมื่อกดเข้าสู่ระบบ
        """
        if not self.available:
            print('[Login] (mock) แสดงหน้าล็อกอินนักเรียน')
            return
        if self.login_window is not None:
            return
        win = tk.Toplevel(self.root)
        self.login_window = win
        win.configure(bg='#0f172a')
        win.protocol('WM_DELETE_WINDOW', lambda: None)
        self._make_fullscreen(win)

        card = tk.Frame(win, bg='#ffffff', padx=52, pady=42)
        card.place(relx=0.5, rely=0.5, anchor='center')

        tk.Label(card, text='🎓', font=('Arial', 46), bg='#ffffff').pack()
        tk.Label(card, text='เข้าสู่ระบบเพื่อใช้งานเครื่อง', font=('Arial', 22, 'bold'),
                 bg='#ffffff', fg='#0f172a').pack(pady=(6, 22))

        tk.Label(card, text='รหัสนักเรียน', font=('Arial', 12), bg='#ffffff',
                 fg='#64748b', anchor='w').pack(fill='x')
        e_id = tk.Entry(card, font=('Arial', 16), width=26, justify='center')
        e_id.pack(pady=(3, 14), ipady=4)
        e_id.focus_force()

        tk.Label(card, text='รหัสผ่าน (วันเดือนปีเกิด ววดดปปปป)', font=('Arial', 12),
                 bg='#ffffff', fg='#64748b', anchor='w').pack(fill='x')
        e_pw = tk.Entry(card, font=('Arial', 16), width=26, justify='center', show='*')
        e_pw.pack(pady=(3, 6), ipady=4)
        self._login_pw_entry = e_pw

        self.login_error_label = tk.Label(card, text='', font=('Arial', 12),
                                          bg='#ffffff', fg='#dc2626')
        self.login_error_label.pack(pady=(4, 0))

        def submit():
            on_submit(e_id.get().strip(), e_pw.get().strip())

        tk.Button(card, text='เข้าสู่ระบบ', font=('Arial', 15, 'bold'), command=submit,
                  bg='#2563eb', fg='#ffffff', relief='flat', padx=36, pady=9).pack(pady=(16, 0))

        win.bind('<Return>', lambda ev: submit())
        win.focus_force()
        try:
            win.grab_set()
        except Exception:
            pass

    def login_error(self, msg):
        if self.available and self.login_error_label is not None:
            self.login_error_label.configure(text=msg or 'เข้าสู่ระบบไม่สำเร็จ')
            if self._login_pw_entry is not None:
                self._login_pw_entry.delete(0, 'end')

    def close_login_gate(self):
        if not self.available:
            print('[Login] (mock) ปิดหน้าล็อกอิน')
            return
        if self.login_window is not None:
            try:
                self.login_window.grab_release()
            except Exception:
                pass
            self.login_window.destroy()
            self.login_window = None
            self.login_error_label = None
            self._login_pw_entry = None

    # ---- PASSWORD PROMPT (ก่อนปิดโปรแกรม) ----
    def ask_password(self):
        """
        แสดงช่องใส่รหัสผ่าน (modal บน main thread)
        คืนสตริงที่ผู้ใช้พิมพ์ หรือ None ถ้ายกเลิก
        """
        if not self.available:
            return None
        result = {'value': None}
        dlg = tk.Toplevel(self.root)
        dlg.title('ปิดโปรแกรม EduControl')
        dlg.attributes('-topmost', True)
        dlg.configure(bg='#ffffff')
        dlg.geometry('400x220')
        dlg.resizable(False, False)

        tk.Label(dlg, text='🔒', font=('Arial', 34), bg='#ffffff').pack(pady=(20, 4))
        tk.Label(dlg, text='ใส่รหัสผ่านเพื่อปิดโปรแกรม', font=('Arial', 14, 'bold'),
                 bg='#ffffff', fg='#0f172a').pack()

        entry = tk.Entry(dlg, show='*', font=('Arial', 14), justify='center', width=22)
        entry.pack(pady=14)
        entry.focus_force()

        def submit():
            result['value'] = entry.get()
            dlg.destroy()

        def cancel():
            result['value'] = None
            dlg.destroy()

        btns = tk.Frame(dlg, bg='#ffffff')
        btns.pack()
        tk.Button(btns, text='ตกลง', font=('Arial', 12), command=submit,
                  bg='#2563eb', fg='#ffffff', relief='flat', padx=22, pady=6).pack(side='left', padx=6)
        tk.Button(btns, text='ยกเลิก', font=('Arial', 12), command=cancel,
                  bg='#e2e8f0', fg='#0f172a', relief='flat', padx=18, pady=6).pack(side='left', padx=6)

        dlg.bind('<Return>', lambda e: submit())
        dlg.bind('<Escape>', lambda e: cancel())
        try:
            dlg.grab_set()
        except Exception:
            pass
        self.root.wait_window(dlg)
        return result['value']

    # ---- BANNER (แจ้งนักเรียนว่ากำลังถูกควบคุม/บล็อก) ----
    def show_input_banner(self, text):
        """แถบเล็ก ๆ กลางบนจอ ไม่มีขอบ topmost — เรียกผ่าน gui_queue เท่านั้น"""
        if not self.available:
            print(f'[Banner] (mock) {text}')
            return
        if self.banner_window is not None:
            for child in self.banner_window.winfo_children():
                if isinstance(child, tk.Label):
                    child.config(text=text)
            return

        win = tk.Toplevel(self.root)
        self.banner_window = win
        win.overrideredirect(True)
        win.attributes('-topmost', True)
        win.configure(bg='#dc2626')
        tk.Label(win, text=text, bg='#dc2626', fg='white',
                 font=('Segoe UI', 12, 'bold'), padx=20, pady=8).pack()
        win.update_idletasks()
        screen_w = win.winfo_screenwidth()
        win_w = win.winfo_width()
        win.geometry(f'+{(screen_w - win_w) // 2}+0')

    def hide_input_banner(self):
        if self.banner_window is not None:
            try:
                self.banner_window.destroy()
            except Exception:
                pass
            self.banner_window = None

    # ---- MESSAGE ----
    def message(self, text):
        if not self.available:
            print(f'[Message] (mock) ข้อความจากครู: {text}')
            return
        popup = tk.Toplevel(self.root)
        popup.attributes('-topmost', True)
        popup.title('ข้อความจากครู')
        popup.configure(bg='#ffffff')
        popup.geometry('460x220')
        tk.Label(popup, text='📢 ข้อความจากครู', font=('Arial', 16, 'bold'),
                 bg='#ffffff', fg='#2563eb').pack(pady=(24, 10))
        tk.Label(popup, text=text, font=('Arial', 14), bg='#ffffff',
                 fg='#0f172a', wraplength=400).pack(pady=10)
        tk.Button(popup, text='รับทราบ', font=('Arial', 12), command=popup.destroy,
                  bg='#2563eb', fg='#ffffff', relief='flat', padx=20, pady=6).pack(pady=16)


# ---- SYSTEM COMMANDS (เรียกจาก thread ไหนก็ได้) ----
def shutdown():
    if IS_WINDOWS:
        os.system('shutdown /s /t 0')
    else:
        print('[Command] (mock) shutdown')


def restart():
    if IS_WINDOWS:
        os.system('shutdown /r /t 0')
    else:
        print('[Command] (mock) restart')
