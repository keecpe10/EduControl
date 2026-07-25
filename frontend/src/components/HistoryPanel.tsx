import { useEffect, useState } from 'react';
import { History, RefreshCw, Search, Clock } from 'lucide-react';
import { getSessions, type SessionRow } from '../lib/api';

function fmt(iso: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  return d.toLocaleString('th-TH', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

function duration(login: string | null, logout: string | null): string {
  if (!login) return '—';
  const start = new Date(login).getTime();
  const end = logout ? new Date(logout).getTime() : Date.now();
  let mins = Math.max(0, Math.round((end - start) / 60000));
  const h = Math.floor(mins / 60);
  mins = mins % 60;
  return h > 0 ? `${h} ชม. ${mins} นาที` : `${mins} นาที`;
}

const HistoryPanel = () => {
  const [rows, setRows] = useState<SessionRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState('');

  const load = async () => {
    setLoading(true);
    try {
      setRows(await getSessions());
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const filtered = rows.filter(r => {
    const q = query.trim().toLowerCase();
    if (!q) return true;
    return (
      r.student_name.toLowerCase().includes(q) ||
      r.student_id.toLowerCase().includes(q) ||
      (r.computer || '').toLowerCase().includes(q)
    );
  });

  const th: React.CSSProperties = { textAlign: 'left', padding: '10px 12px', fontSize: '11px', color: 'var(--text-secondary)', fontWeight: 600, letterSpacing: '0.04em', borderBottom: '1px solid var(--border)', textTransform: 'uppercase' };
  const td: React.CSSProperties = { padding: '10px 12px', fontSize: '13px', color: 'var(--text-primary)', borderBottom: '1px solid var(--border)' };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
        <div className="input-wrapper" style={{ flex: 1, minWidth: '200px' }}>
          <Search size={15} className="input-icon" />
          <input className="input input-with-icon" placeholder="ค้นหา ชื่อนักเรียน / รหัส / เครื่อง" value={query} onChange={e => setQuery(e.target.value)} />
        </div>
        <button className="btn btn-ghost btn-sm" onClick={load}>
          <RefreshCw size={14} /> รีเฟรช
        </button>
      </div>

      <div className="glass" style={{ padding: '4px', overflowX: 'auto' }}>
        {loading ? (
          <div style={{ padding: '40px', textAlign: 'center', color: 'var(--text-secondary)' }}>
            <div className="spinner" style={{ margin: '0 auto 10px' }} /> กำลังโหลด…
          </div>
        ) : filtered.length === 0 ? (
          <div className="empty-state" style={{ border: 'none' }}>
            <History size={36} color="var(--text-muted)" />
            <div style={{ fontSize: '14px', fontWeight: 600, color: 'var(--text-primary)' }}>ยังไม่มีประวัติการเข้าใช้งาน</div>
            <div style={{ fontSize: '13px' }}>ประวัติจะบันทึกเมื่อนักเรียนล็อกอินเข้าใช้เครื่อง</div>
          </div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr>
                <th style={th}>นักเรียน</th>
                <th style={th}>เครื่อง</th>
                <th style={th}>เข้าใช้เมื่อ</th>
                <th style={th}>ออกเมื่อ</th>
                <th style={th}>ระยะเวลา</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map(r => (
                <tr key={r.id}>
                  <td style={td}>
                    {r.student_name}
                    <span style={{ color: 'var(--text-secondary)', fontFamily: 'ui-monospace, monospace', marginLeft: '6px', fontSize: '11px' }}>{r.student_id}</span>
                  </td>
                  <td style={td}>{r.computer || '—'}</td>
                  <td style={{ ...td, color: 'var(--text-secondary)' }}>{fmt(r.login_time)}</td>
                  <td style={{ ...td, color: 'var(--text-secondary)' }}>
                    {r.logout_time ? fmt(r.logout_time) : <span className="badge badge-online">กำลังใช้งาน</span>}
                  </td>
                  <td style={td}>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                      <Clock size={12} color="var(--text-secondary)" /> {duration(r.login_time, r.logout_time)}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
        แสดงล่าสุด {rows.length} รายการ (เวลาเป็นเขตเวลาเครื่องนี้)
      </div>
    </div>
  );
};

export default HistoryPanel;
