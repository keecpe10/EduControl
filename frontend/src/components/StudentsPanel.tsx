import { useEffect, useState } from 'react';
import { Users, UserPlus, Trash2, RefreshCw, Search, AlertCircle, CheckCircle2, X, Ban, LogIn } from 'lucide-react';
import {
  listStudents, addStudent, deleteStudent, deleteInactiveStudents, deleteAllStudents, syncStudents,
  getEduCloudYears, getEduCloudLevels, getEduCloudRooms,
  type StudentRow, type EduCloudYear, type EduCloudLevel, type EduCloudRoom,
} from '../lib/api';
import { useDialog } from './DialogProvider';

const StudentsPanel = ({ loginEnabled, onToggleLogin }: { loginEnabled: boolean; onToggleLogin: (v: boolean) => void }) => {
  const [students, setStudents] = useState<StudentRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [query, setQuery] = useState('');
  const [filterLevel, setFilterLevel] = useState('');
  const [filterRoom, setFilterRoom] = useState('');
  const [showForm, setShowForm] = useState(false);
  const dialog = useDialog();

  // ฟอร์มเพิ่มนักเรียน
  const [form, setForm] = useState({ student_id: '', first_name: '', last_name: '', birthdate: '', classroom: '' });

  // แผงซิงค์ EduCloud (cascade: ปี → ระดับ → ห้อง)
  const [showSync, setShowSync] = useState(false);
  const [years, setYears] = useState<EduCloudYear[]>([]);
  const [levels, setLevels] = useState<EduCloudLevel[]>([]);
  const [rooms, setRooms] = useState<EduCloudRoom[]>([]);
  const [selYear, setSelYear] = useState('');
  const [selLevel, setSelLevel] = useState('');
  const [selRoom, setSelRoom] = useState('');
  const [prune, setPrune] = useState(false);
  const [optErr, setOptErr] = useState('');

  const hasFilter = !!(selYear || selLevel || selRoom);
  const inactiveCount = students.filter(s => !s.is_active).length;

  const openSync = async () => {
    setShowSync(true);
    setOptErr('');
    if (years.length === 0) {
      try {
        setYears(await getEduCloudYears());
      } catch (e) {
        setOptErr(e instanceof Error ? e.message : 'โหลดปีการศึกษาไม่สำเร็จ');
      }
    }
  };

  const onYearChange = async (v: string) => {
    setSelYear(v); setSelLevel(''); setSelRoom(''); setLevels([]); setRooms([]);
    if (!v) return;
    try {
      setLevels(await getEduCloudLevels(Number(v)));
    } catch (e) {
      setOptErr(e instanceof Error ? e.message : 'โหลดระดับชั้นไม่สำเร็จ');
    }
  };

  const onLevelChange = async (v: string) => {
    setSelLevel(v); setSelRoom(''); setRooms([]);
    if (!v) return;
    try {
      setRooms(await getEduCloudRooms(Number(v)));
    } catch (e) {
      setOptErr(e instanceof Error ? e.message : 'โหลดห้องไม่สำเร็จ');
    }
  };

  const load = async () => {
    setLoading(true);
    try {
      setStudents(await listStudents());
    } catch (e) {
      setMsg({ type: 'err', text: e instanceof Error ? e.message : 'โหลดข้อมูลไม่สำเร็จ' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleSync = async () => {
    setSyncing(true);
    setMsg(null);
    try {
      const r = await syncStudents({
        academic_year_id: selYear ? Number(selYear) : null,
        level_id: selLevel ? Number(selLevel) : null,
        class_room_id: selRoom ? Number(selRoom) : null,
        prune: prune && !hasFilter,
      });
      setMsg({ type: 'ok', text: r.message });
      setShowSync(false);
      await load();
    } catch (e) {
      setMsg({ type: 'err', text: e instanceof Error ? e.message : 'ซิงค์ไม่สำเร็จ' });
    } finally {
      setSyncing(false);
    }
  };

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await addStudent(form);
      setForm({ student_id: '', first_name: '', last_name: '', birthdate: '', classroom: '' });
      setShowForm(false);
      setMsg({ type: 'ok', text: 'เพิ่มนักเรียนแล้ว' });
      await load();
    } catch (e) {
      setMsg({ type: 'err', text: e instanceof Error ? e.message : 'เพิ่มไม่สำเร็จ' });
    }
  };

  const handleDeleteInactive = async () => {
    const ok = await dialog.confirm({
      title: 'ลบนักเรียนที่ปิดใช้งาน',
      message: `ลบนักเรียนที่ปิดใช้งาน ${inactiveCount} คนออกจากฐานข้อมูลถาวร? การลบนี้กู้คืนไม่ได้`,
      confirmText: 'ลบถาวร',
      tone: 'danger',
    });
    if (!ok) return;
    try {
      const r = await deleteInactiveStudents();
      setMsg({ type: 'ok', text: r.message });
      await load();
    } catch (e) {
      setMsg({ type: 'err', text: e instanceof Error ? e.message : 'ลบไม่สำเร็จ' });
    }
  };

  const handleDeleteAll = async () => {
    // ลบข้อมูลจำนวนมากและกู้คืนไม่ได้ → ให้พิมพ์ข้อความยืนยันก่อน กันคลิกพลาด
    const CONFIRM_WORD = 'ลบทั้งหมด';
    const typed = await dialog.prompt({
      title: 'ลบนักเรียนทั้งหมด',
      message: `จะลบนักเรียนทั้งหมด ${students.length} คน พร้อมประวัติการเข้าใช้งาน ออกจากฐานข้อมูลถาวร — กู้คืนไม่ได้\n\nพิมพ์ "${CONFIRM_WORD}" เพื่อยืนยัน`,
      placeholder: CONFIRM_WORD,
      confirmText: 'ลบทั้งหมด',
      tone: 'danger',
    });
    if (typed === null) return; // ยกเลิก
    if (typed.trim() !== CONFIRM_WORD) {
      setMsg({ type: 'err', text: 'ข้อความยืนยันไม่ถูกต้อง — ยกเลิกการลบแล้ว' });
      return;
    }
    try {
      const r = await deleteAllStudents();
      setMsg({ type: 'ok', text: r.message });
      await load();
    } catch (e) {
      setMsg({ type: 'err', text: e instanceof Error ? e.message : 'ลบไม่สำเร็จ' });
    }
  };

  const handleDelete = async (s: StudentRow) => {
    const ok = await dialog.confirm({
      title: 'ลบนักเรียน',
      message: `ลบ ${s.first_name} ${s.last_name} (รหัส ${s.student_id}) ออกจากระบบ?`,
      confirmText: 'ลบ',
      tone: 'danger',
    });
    if (!ok) return;
    try {
      await deleteStudent(s.id);
      await load();
    } catch (e) {
      setMsg({ type: 'err', text: e instanceof Error ? e.message : 'ลบไม่สำเร็จ' });
    }
  };

  // ---- ตัวกรองตามชั้น/ห้อง ----
  // ห้องเก็บเป็นสตริงเดียว เช่น "ป.6/1" → แยกเป็นชั้น "ป.6" + ห้อง "1"
  const splitClassroom = (name: string | null) => {
    if (!name) return { level: '', room: '' };
    const i = name.lastIndexOf('/');
    return i === -1
      ? { level: name, room: '' }
      : { level: name.slice(0, i), room: name.slice(i + 1) };
  };

  // เรียงแบบธรรมชาติ: ป.2 มาก่อน ป.10 และเรียงภาษาไทยถูกต้อง
  const natural = (a: string, b: string) => a.localeCompare(b, 'th', { numeric: true });

  // เรียงชั้นตามลำดับการศึกษาไทย: อนุบาล → ประถม → มัธยม
  const LEVEL_ORDER = ['อ.', 'ป.', 'ม.'];
  const levelRank = (s: string) => {
    const i = LEVEL_ORDER.findIndex(p => s.startsWith(p));
    return i === -1 ? LEVEL_ORDER.length : i;
  };
  const byLevel = (a: string, b: string) => levelRank(a) - levelRank(b) || natural(a, b);

  const levelOptions = [...new Set(
    students.map(s => splitClassroom(s.classroom).level).filter(Boolean)
  )].sort(byLevel);

  // ห้องจะแสดงเฉพาะห้องที่มีอยู่จริงในชั้นที่เลือก
  const roomOptions = [...new Set(
    students
      .filter(s => !filterLevel || splitClassroom(s.classroom).level === filterLevel)
      .map(s => splitClassroom(s.classroom).room)
      .filter(Boolean)
  )].sort(natural);

  const onFilterLevelChange = (v: string) => {
    setFilterLevel(v);
    setFilterRoom(''); // เปลี่ยนชั้นแล้วรีเซ็ตห้อง (ห้องผูกกับชั้น)
  };

  const filtered = students.filter(s => {
    const { level, room } = splitClassroom(s.classroom);
    if (filterLevel && level !== filterLevel) return false;
    if (filterRoom && room !== filterRoom) return false;

    const q = query.trim().toLowerCase();
    if (!q) return true;
    return (
      s.student_id.toLowerCase().includes(q) ||
      `${s.first_name} ${s.last_name}`.toLowerCase().includes(q) ||
      (s.classroom || '').toLowerCase().includes(q)
    );
  });

  const isFiltered = !!(filterLevel || filterRoom || query.trim());

  const th: React.CSSProperties = { textAlign: 'left', padding: '10px 12px', fontSize: '11px', color: 'var(--text-secondary)', fontWeight: 600, letterSpacing: '0.04em', borderBottom: '1px solid var(--border)', textTransform: 'uppercase' };
  const td: React.CSSProperties = { padding: '10px 12px', fontSize: '13px', color: 'var(--text-primary)', borderBottom: '1px solid var(--border)' };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      {/* สวิตช์ระบบล็อกอินนักเรียน */}
      <div className="glass" style={{ padding: '14px 18px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <LogIn size={16} color={loginEnabled ? 'var(--blue)' : 'var(--text-secondary)'} />
          <div>
            <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)' }}>ระบบล็อกอินนักเรียน</div>
            <div style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>
              {loginEnabled ? 'เปิดอยู่ — ครูสั่งให้นักเรียนล็อกอินเข้าใช้เครื่องได้' : 'ปิดอยู่ — นักเรียนใช้เครื่องได้โดยไม่ต้องล็อกอิน'}
            </div>
          </div>
        </div>
        <label className="toggle">
          <input type="checkbox" checked={loginEnabled} onChange={() => onToggleLogin(!loginEnabled)} />
          <span className="toggle-slider" />
        </label>
      </div>

      {/* แถบค้นหา + กรองตามชั้น/ห้อง */}
      <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
        <div className="input-wrapper" style={{ flex: 1, minWidth: '200px' }}>
          <Search size={15} className="input-icon" />
          <input className="input input-with-icon" placeholder="ค้นหา รหัส / ชื่อ / ห้อง" value={query} onChange={e => setQuery(e.target.value)} />
        </div>
        <select className="input" value={filterLevel} onChange={e => onFilterLevelChange(e.target.value)}
          style={{ width: 'auto', minWidth: '130px', fontSize: '13px' }}>
          <option value="">ทุกชั้น</option>
          {levelOptions.map(l => <option key={l} value={l}>{l}</option>)}
        </select>
        <select className="input" value={filterRoom} onChange={e => setFilterRoom(e.target.value)}
          style={{ width: 'auto', minWidth: '120px', fontSize: '13px' }}>
          <option value="">ทุกห้อง</option>
          {roomOptions.map(r => <option key={r} value={r}>ห้อง {r}</option>)}
        </select>
        {isFiltered && (
          <button className="btn btn-ghost btn-sm" onClick={() => { setQuery(''); setFilterLevel(''); setFilterRoom(''); }}>
            <X size={13} /> ล้างตัวกรอง
          </button>
        )}
      </div>

      {/* แถบเครื่องมือ */}
      <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
        <button className="btn btn-primary btn-sm" onClick={() => setShowForm(v => !v)}>
          <UserPlus size={14} /> เพิ่มนักเรียน
        </button>
        <button className="btn btn-ghost btn-sm" onClick={openSync}>
          <RefreshCw size={14} /> ซิงค์จาก EduCloud
        </button>
        {inactiveCount > 0 && (
          <button className="btn btn-danger btn-sm" onClick={handleDeleteInactive} title="ลบนักเรียนที่ปิดใช้งานออกถาวร">
            <Trash2 size={14} /> ลบที่ปิดใช้งาน ({inactiveCount})
          </button>
        )}
        {students.length > 0 && (
          <button
            className="btn btn-ghost btn-sm"
            onClick={handleDeleteAll}
            title="ลบนักเรียนทั้งหมดออกจากฐานข้อมูล"
            style={{ marginLeft: 'auto', color: 'var(--red)', borderColor: 'rgba(220,38,38,0.25)' }}
          >
            <Trash2 size={14} /> ลบทั้งหมด
          </button>
        )}
      </div>

      {/* แผงซิงค์ EduCloud */}
      {showSync && (
        <div className="glass" style={{ padding: '18px' }}>
          <div className="panel-header" style={{ justifyContent: 'space-between' }}>
            <span className="panel-title" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <RefreshCw size={14} color="var(--blue)" /> ซิงค์นักเรียนจาก EduCloud
            </span>
            <button className="btn-icon" onClick={() => setShowSync(false)}><X size={15} /></button>
          </div>

          {optErr && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '10px 12px', marginBottom: '12px', borderRadius: '8px', background: 'rgba(220,38,38,0.08)', border: '1px solid rgba(220,38,38,0.2)', color: 'var(--red)', fontSize: '13px' }}>
              <AlertCircle size={15} /> {optErr}
            </div>
          )}

          <p style={{ fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '14px' }}>
            เลือกตัวกรอง — ถ้าไม่เลือกจะซิงค์ <b>นักเรียนที่กำลังศึกษาอยู่ทั้งโรงเรียน</b>
          </p>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '10px' }}>
            <div>
              <label style={{ fontSize: '11px', color: 'var(--text-secondary)', display: 'block', marginBottom: '4px' }}>ปีการศึกษา</label>
              <select className="input" value={selYear} onChange={e => onYearChange(e.target.value)}>
                <option value="">— ทั้งหมด (active) —</option>
                {years.map(y => <option key={y.academic_year_id} value={y.academic_year_id}>{y.academic_year}</option>)}
              </select>
            </div>
            <div>
              <label style={{ fontSize: '11px', color: 'var(--text-secondary)', display: 'block', marginBottom: '4px' }}>ระดับชั้น</label>
              <select className="input" value={selLevel} onChange={e => onLevelChange(e.target.value)} disabled={!selYear}>
                <option value="">— ทุกระดับ —</option>
                {levels.map(l => <option key={l.level_id} value={l.level_id}>{l.level_name_short || l.level_name}</option>)}
              </select>
            </div>
            <div>
              <label style={{ fontSize: '11px', color: 'var(--text-secondary)', display: 'block', marginBottom: '4px' }}>ห้อง</label>
              <select className="input" value={selRoom} onChange={e => setSelRoom(e.target.value)} disabled={!selLevel}>
                <option value="">— ทุกห้อง —</option>
                {rooms.map(r => <option key={r.class_room_id} value={r.class_room_id}>{r.room_num}</option>)}
              </select>
            </div>
          </div>

          {/* ตัวเลือกปิดใช้งานนักเรียนที่ไม่มีใน EduCloud แล้ว */}
          <label style={{ display: 'flex', alignItems: 'center', gap: '10px', marginTop: '16px', cursor: hasFilter ? 'not-allowed' : 'pointer', opacity: hasFilter ? 0.5 : 1, fontSize: '13px', color: 'var(--text-secondary)' }}>
            <label className="toggle">
              <input type="checkbox" checked={prune && !hasFilter} disabled={hasFilter} onChange={() => setPrune(v => !v)} />
              <span className="toggle-slider" />
            </label>
            ปิดใช้งานนักเรียน EduCloud ที่ไม่มีในรายชื่อแล้ว (ล็อกอินไม่ได้)
          </label>
          {hasFilter && (
            <p style={{ fontSize: '11px', color: 'var(--orange)', marginTop: '6px', paddingLeft: '2px' }}>
              * ปิดใช้งานได้เฉพาะตอนซิงค์ทั้งโรงเรียน (ไม่เลือกตัวกรอง) เพื่อกันการปิดผิดคน
            </p>
          )}

          <button className="btn btn-primary" onClick={handleSync} disabled={syncing} style={{ marginTop: '16px' }}>
            <RefreshCw size={15} style={syncing ? { animation: 'spin 1s linear infinite' } : undefined} />
            {syncing ? 'กำลังซิงค์…' : 'เริ่มซิงค์'}
          </button>
        </div>
      )}

      {/* ข้อความแจ้ง */}
      {msg && (
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '10px 14px', borderRadius: '10px', fontSize: '13px',
          background: msg.type === 'ok' ? 'var(--green-dim)' : 'rgba(220,38,38,0.08)',
          color: msg.type === 'ok' ? 'var(--green)' : 'var(--red)',
          border: `1px solid ${msg.type === 'ok' ? 'rgba(22,163,74,0.2)' : 'rgba(220,38,38,0.2)'}` }}>
          {msg.type === 'ok' ? <CheckCircle2 size={15} /> : <AlertCircle size={15} />} {msg.text}
        </div>
      )}

      {/* ฟอร์มเพิ่มนักเรียน */}
      {showForm && (
        <form onSubmit={handleAdd} className="glass" style={{ padding: '18px', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '10px', alignItems: 'end' }}>
          <div>
            <label style={{ fontSize: '11px', color: 'var(--text-secondary)', display: 'block', marginBottom: '4px' }}>รหัสนักเรียน *</label>
            <input className="input" required value={form.student_id} onChange={e => setForm({ ...form, student_id: e.target.value })} placeholder="เช่น 12345" />
          </div>
          <div>
            <label style={{ fontSize: '11px', color: 'var(--text-secondary)', display: 'block', marginBottom: '4px' }}>ชื่อ *</label>
            <input className="input" required value={form.first_name} onChange={e => setForm({ ...form, first_name: e.target.value })} />
          </div>
          <div>
            <label style={{ fontSize: '11px', color: 'var(--text-secondary)', display: 'block', marginBottom: '4px' }}>นามสกุล</label>
            <input className="input" value={form.last_name} onChange={e => setForm({ ...form, last_name: e.target.value })} />
          </div>
          <div>
            <label style={{ fontSize: '11px', color: 'var(--text-secondary)', display: 'block', marginBottom: '4px' }}>วันเกิด *</label>
            <input className="input" type="date" required value={form.birthdate} onChange={e => setForm({ ...form, birthdate: e.target.value })} />
          </div>
          <div>
            <label style={{ fontSize: '11px', color: 'var(--text-secondary)', display: 'block', marginBottom: '4px' }}>ห้อง</label>
            <input className="input" value={form.classroom} onChange={e => setForm({ ...form, classroom: e.target.value })} placeholder="เช่น ป.6/1" />
          </div>
          <button type="submit" className="btn btn-success" style={{ height: '40px' }}>บันทึก</button>
        </form>
      )}

      {/* ตาราง */}
      <div className="glass" style={{ padding: '4px', overflowX: 'auto' }}>
        {loading ? (
          <div style={{ padding: '40px', textAlign: 'center', color: 'var(--text-secondary)' }}>
            <div className="spinner" style={{ margin: '0 auto 10px' }} /> กำลังโหลด…
          </div>
        ) : filtered.length === 0 ? (
          <div className="empty-state" style={{ border: 'none' }}>
            <Users size={36} color="var(--text-muted)" />
            {isFiltered ? (
              <>
                <div style={{ fontSize: '14px', fontWeight: 600, color: 'var(--text-primary)' }}>ไม่พบนักเรียนตามเงื่อนไข</div>
                <div style={{ fontSize: '13px' }}>ลองเปลี่ยนคำค้นหา หรือกด "ล้างตัวกรอง"</div>
              </>
            ) : (
              <>
                <div style={{ fontSize: '14px', fontWeight: 600, color: 'var(--text-primary)' }}>ยังไม่มีนักเรียน</div>
                <div style={{ fontSize: '13px' }}>กด "เพิ่มนักเรียน" หรือ "ซิงค์จาก EduCloud" เพื่อเริ่มต้น</div>
              </>
            )}
          </div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr>
                <th style={th}>รหัส</th>
                <th style={th}>ชื่อ-นามสกุล</th>
                <th style={th}>วันเกิด</th>
                <th style={th}>ห้อง</th>
                <th style={{ ...th, textAlign: 'right' }}></th>
              </tr>
            </thead>
            <tbody>
              {filtered.map(s => (
                <tr key={s.id} style={s.is_active ? undefined : { opacity: 0.55 }}>
                  <td style={{ ...td, fontFamily: 'ui-monospace, monospace' }}>{s.student_id}</td>
                  <td style={td}>
                    {s.first_name} {s.last_name}
                    {!s.is_active && (
                      <span className="badge" style={{ marginLeft: '8px', background: 'rgba(220,38,38,0.1)', color: 'var(--red)' }}>
                        <Ban size={10} /> ปิดใช้งาน
                      </span>
                    )}
                  </td>
                  <td style={{ ...td, color: 'var(--text-secondary)' }}>{s.birthdate || '—'}</td>
                  <td style={td}>{s.classroom || '—'}</td>
                  <td style={{ ...td, textAlign: 'right' }}>
                    <button className="btn-icon" title="ลบ" onClick={() => handleDelete(s)}
                      onMouseEnter={e => { (e.currentTarget as HTMLButtonElement).style.color = 'var(--red)'; }}
                      onMouseLeave={e => { (e.currentTarget as HTMLButtonElement).style.color = ''; }}>
                      <Trash2 size={15} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
        {isFiltered
          ? `แสดง ${filtered.length} จากทั้งหมด ${students.length} คน`
          : `ทั้งหมด ${students.length} คน`}
        {' · '}รหัสผ่านนักเรียน = วันเดือนปีเกิด (ววดดปปปป พ.ศ.)
      </div>
    </div>
  );
};

export default StudentsPanel;
