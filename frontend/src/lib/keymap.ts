// แปลง KeyboardEvent ของเบราว์เซอร์เป็น payload ที่ agent เข้าใจ
//
// กติกา: อักขระธรรมดาส่งเป็นข้อความ (t:'txt') เพื่อให้พิมพ์ภาษาไทยได้ถูกตัว
// เพราะ virtual-key code พิมพ์ไทยไม่ได้ ส่วนปุ่มพิเศษกับคีย์ลัดส่งเป็น
// virtual-key (t:'k') เพื่อให้ Ctrl+C / Ctrl+V ทำงาน

export type RemoteInputEvent =
  | { t: 'm'; x: number; y: number }
  | { t: 'b'; btn: 'l' | 'r' | 'm'; down: boolean; x: number; y: number }
  | { t: 's'; dy: number }
  | { t: 'k'; vk: number; down: boolean }
  | { t: 'txt'; s: string };

const NAMED_VK: Record<string, number> = {
  Backspace: 0x08, Tab: 0x09, Enter: 0x0d, Escape: 0x1b,
  Shift: 0x10, Control: 0x11, Alt: 0x12, CapsLock: 0x14,
  ' ': 0x20, PageUp: 0x21, PageDown: 0x22, End: 0x23, Home: 0x24,
  ArrowLeft: 0x25, ArrowUp: 0x26, ArrowRight: 0x27, ArrowDown: 0x28,
  Insert: 0x2d, Delete: 0x2e, Meta: 0x5b,
  F1: 0x70, F2: 0x71, F3: 0x72, F4: 0x73, F5: 0x74, F6: 0x75,
  F7: 0x76, F8: 0x77, F9: 0x78, F10: 0x79, F11: 0x7a, F12: 0x7b,
};

/** หา virtual-key จาก e.code — ใช้ตอนกดคีย์ลัด เพราะ e.key เปลี่ยนตามผังแป้น */
function vkFromCode(code: string): number | null {
  if (/^Key[A-Z]$/.test(code)) return 0x41 + (code.charCodeAt(3) - 65);
  if (/^Digit[0-9]$/.test(code)) return 0x30 + Number(code[5]);
  return null;
}

export function keyToRemote(
  e: Pick<KeyboardEvent, 'key' | 'code' | 'ctrlKey' | 'altKey' | 'metaKey'>,
  down: boolean,
): RemoteInputEvent | null {
  const modified = e.ctrlKey || e.altKey || e.metaKey;

  // อักขระเดี่ยวที่ไม่ได้กดร่วมกับ modifier -> ส่งเป็นข้อความ
  if (e.key.length === 1 && !modified && e.key !== ' ') {
    return down ? { t: 'txt', s: e.key } : null;
  }

  const named = NAMED_VK[e.key];
  if (named !== undefined) return { t: 'k', vk: named, down };

  const fromCode = vkFromCode(e.code);
  if (fromCode !== null) return { t: 'k', vk: fromCode, down };

  return null;
}
