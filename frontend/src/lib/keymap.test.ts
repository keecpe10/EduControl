import { describe, it, expect } from 'vitest';
import { keyToRemote } from './keymap';

const ev = (o: Partial<KeyboardEvent>) =>
  ({ key: '', code: '', ctrlKey: false, altKey: false, metaKey: false, ...o }) as KeyboardEvent;

describe('keyToRemote', () => {
  it('ส่งอักขระธรรมดาเป็นข้อความ', () => {
    expect(keyToRemote(ev({ key: 'a', code: 'KeyA' }), true)).toEqual({ t: 'txt', s: 'a' });
  });

  it('ส่งภาษาไทยเป็นข้อความได้', () => {
    expect(keyToRemote(ev({ key: 'ก', code: 'KeyD' }), true)).toEqual({ t: 'txt', s: 'ก' });
  });

  it('ไม่ส่งซ้ำตอนปล่อยปุ่มอักขระ', () => {
    expect(keyToRemote(ev({ key: 'a', code: 'KeyA' }), false)).toBeNull();
  });

  it('แปลง Enter เป็น virtual-key', () => {
    expect(keyToRemote(ev({ key: 'Enter', code: 'Enter' }), true)).toEqual({ t: 'k', vk: 0x0d, down: true });
  });

  it('แปลง Backspace ตอนปล่อยปุ่มด้วย', () => {
    expect(keyToRemote(ev({ key: 'Backspace', code: 'Backspace' }), false)).toEqual({ t: 'k', vk: 0x08, down: false });
  });

  it('Ctrl+C ไปเป็น virtual-key ไม่ใช่ข้อความ', () => {
    expect(keyToRemote(ev({ key: 'c', code: 'KeyC', ctrlKey: true }), true)).toEqual({ t: 'k', vk: 0x43, down: true });
  });

  it('ตัวเลขตอนกด Ctrl ไปเป็น virtual-key', () => {
    expect(keyToRemote(ev({ key: '1', code: 'Digit1', ctrlKey: true }), true)).toEqual({ t: 'k', vk: 0x31, down: true });
  });

  it('ปุ่ม Control เองส่งเป็น virtual-key', () => {
    expect(keyToRemote(ev({ key: 'Control', code: 'ControlLeft' }), true)).toEqual({ t: 'k', vk: 0x11, down: true });
  });

  it('ปุ่มที่แปลงไม่ได้คืน null', () => {
    expect(keyToRemote(ev({ key: 'F13', code: 'F13' }), true)).toBeNull();
  });
});
