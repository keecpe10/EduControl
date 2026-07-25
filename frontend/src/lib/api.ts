// เชื่อมต่อ backend
// - ตอน dev (Vite :5173) ให้ชี้ไป backend ที่ :5001 บนโฮสต์เดียวกัน
// - ตอน production (backend เสิร์ฟหน้าเว็บเอง) ใช้ origin เดียวกัน (relative)
export const API_BASE = import.meta.env.DEV
  ? `http://${window.location.hostname}:5001`
  : '';

// URL สำหรับ Socket.IO — dev ระบุชัด, production ใช้ same-origin (undefined)
export const SOCKET_URL: string | undefined = import.meta.env.DEV
  ? `http://${window.location.hostname}:5001`
  : undefined;

const TOKEN_KEY = 'educontrol_token';
const USER_KEY = 'educontrol_user';

export interface AuthUser {
  id: number;
  name: string;
  role: string;
  username?: string;
  student_id?: string;
}

export function saveAuth(token: string, user: AuthUser) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getUser(): AuthUser | null {
  const raw = localStorage.getItem(USER_KEY);
  return raw ? JSON.parse(raw) : null;
}

export function isAuthed(): boolean {
  return !!getToken();
}

export function logout() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

// แปลง response เป็น JSON — ถ้าเซิร์ฟเวอร์ตอบมาไม่ใช่ JSON (เช่น ตกไปที่ index.html
// เพราะยังไม่มี route นั้น) ให้โยน error ที่อ่านรู้เรื่อง แทนที่จะคืน {} เงียบ ๆ
// ซึ่งทำให้โค้ดที่คาดว่าได้ array ไปเรียก .map() แล้วหน้าเว็บพังทั้งหน้า
async function parseJson(res: Response, path: string) {
  const text = await res.text();
  try {
    return text ? JSON.parse(text) : {};
  } catch {
    if (res.ok) {
      throw new Error(`เซิร์ฟเวอร์ตอบกลับไม่ใช่ JSON ที่ ${path} — อาจต้องรีสตาร์ทเซิร์ฟเวอร์`);
    }
    return {};
  }
}

async function postJson(path: string, body: unknown) {
  const res = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const data = await parseJson(res, path);
  if (!res.ok) {
    throw new Error(data.message || 'เกิดข้อผิดพลาด กรุณาลองใหม่');
  }
  return data;
}

export function loginTeacher(username: string, password: string) {
  return postJson('/auth/login', { username, password });
}

export function getLatestAgentVersion(): Promise<{ version: string | null; exe_ready?: boolean }> {
  return fetch(`${API_BASE}/api/agent/latest-version`).then(r => r.json());
}

// ---- authenticated requests (แนบ JWT) ----
async function authedFetch(path: string, opts: RequestInit = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    ...opts,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${getToken() || ''}`,
      ...(opts.headers || {}),
    },
  });
  const data = await parseJson(res, path);
  if (!res.ok) {
    throw new Error((data as { message?: string }).message || 'เกิดข้อผิดพลาด');
  }
  return data;
}

export interface StudentRow {
  id: number;
  student_id: string;
  first_name: string;
  last_name: string;
  birthdate: string | null;
  classroom: string | null;
  is_active: boolean;
  source: string;
}

export function listStudents(): Promise<StudentRow[]> {
  return authedFetch('/api/students');
}

export function addStudent(s: {
  student_id: string; first_name: string; last_name: string; birthdate: string; classroom?: string;
}) {
  return authedFetch('/api/students', { method: 'POST', body: JSON.stringify(s) });
}

export function deleteStudent(id: number) {
  return authedFetch(`/api/students/${id}`, { method: 'DELETE' });
}

export function deleteInactiveStudents(): Promise<{ message: string; deleted: number }> {
  return authedFetch('/api/students/inactive', { method: 'DELETE' });
}

export function deleteAllStudents(): Promise<{ message: string; deleted: number }> {
  return authedFetch('/api/students/all', { method: 'DELETE' });
}

// ---- ตั้งค่าระบบ ----
export function getSettings(): Promise<{ login_enabled: boolean }> {
  return authedFetch('/api/settings');
}
export function updateSettings(s: { login_enabled?: boolean }): Promise<{ login_enabled: boolean }> {
  return authedFetch('/api/settings', { method: 'POST', body: JSON.stringify(s) });
}

// ---- รายการเว็บที่ใช้บ่อย ----
export interface PresetRow { id: number; name: string; url: string; }

export function listPresets(): Promise<PresetRow[]> {
  return authedFetch('/api/presets');
}
export function addPreset(p: { name: string; url: string }): Promise<PresetRow> {
  return authedFetch('/api/presets', { method: 'POST', body: JSON.stringify(p) });
}
export function deletePreset(id: number) {
  return authedFetch(`/api/presets/${id}`, { method: 'DELETE' });
}

// ---- ประวัติการเข้าใช้งานเครื่อง ----
export interface SessionRow {
  id: number;
  student_id: string;
  student_name: string;
  computer: string | null;
  mac_address: string | null;
  login_time: string | null;
  logout_time: string | null;
}
export function getSessions(): Promise<SessionRow[]> {
  return authedFetch('/api/sessions');
}

export interface EduCloudYear { academic_year_id: number; academic_year: string; }
export interface EduCloudLevel { level_id: number; level_name: string; level_name_short: string; }
export interface EduCloudRoom { class_room_id: number; room_num: string; }

export function getEduCloudYears(): Promise<EduCloudYear[]> {
  return authedFetch('/api/students/educloud/academic-years');
}
export function getEduCloudLevels(academicYearId: number): Promise<EduCloudLevel[]> {
  return authedFetch(`/api/students/educloud/levels?academic_year_id=${academicYearId}`);
}
export function getEduCloudRooms(levelId: number): Promise<EduCloudRoom[]> {
  return authedFetch(`/api/students/educloud/rooms?level_id=${levelId}`);
}

export interface SyncFilters {
  academic_year_id?: number | null;
  level_id?: number | null;
  class_room_id?: number | null;
  prune?: boolean;
}
export function syncStudents(filters: SyncFilters = {}): Promise<{ message: string; added: number; updated: number; deactivated: number; total: number }> {
  return authedFetch('/api/students/sync', { method: 'POST', body: JSON.stringify(filters) });
}
