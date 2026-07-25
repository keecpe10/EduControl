import { useEffect, useState } from 'react';
import { Socket } from 'socket.io-client';
import { Globe, Send, Maximize2, Pencil, Plus, X, Check, AlertCircle } from 'lucide-react';
import { listPresets, addPreset, deletePreset, type PresetRow } from '../lib/api';
import { useDialog } from './DialogProvider';

const BrowserPanel = ({ socket }: { socket: Socket | null }) => {
  const [url, setUrl] = useState('');
  const [browser, setBrowser] = useState('chrome');
  const [fullscreen, setFullscreen] = useState(false);

  const [presets, setPresets] = useState<PresetRow[]>([]);
  const [editing, setEditing] = useState(false);
  const [newName, setNewName] = useState('');
  const [newUrl, setNewUrl] = useState('');
  const [err, setErr] = useState('');
  const dialog = useDialog();

  const load = async () => {
    try {
      setPresets(await listPresets());
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'โหลดรายการเว็บไม่สำเร็จ');
    }
  };

  useEffect(() => { load(); }, []);

  const handleSend = () => {
    if (url && socket) socket.emit('browser_open', { target: 'all', url, browser, fullscreen });
  };

  const handleAdd = async () => {
    setErr('');
    if (!newName.trim() || !newUrl.trim()) {
      setErr('กรอกชื่อและ URL ให้ครบ');
      return;
    }
    try {
      await addPreset({ name: newName.trim(), url: newUrl.trim() });
      setNewName(''); setNewUrl('');
      await load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'เพิ่มไม่สำเร็จ');
    }
  };

  const handleDelete = async (p: PresetRow) => {
    const ok = await dialog.confirm({
      title: 'ลบรายการเว็บ',
      message: `ลบ "${p.name}" ออกจากรายการเว็บที่ใช้บ่อย?`,
      confirmText: 'ลบ',
      tone: 'danger',
    });
    if (!ok) return;
    try {
      await deletePreset(p.id);
      await load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'ลบไม่สำเร็จ');
    }
  };

  return (
    <div className="glass" style={{ padding: '20px' }}>
      <div className="panel-header">
        <Globe size={15} color="var(--green)" />
        <span className="panel-title">ควบคุมเบราว์เซอร์ (ส่งทุกเครื่อง)</span>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
        {/* URL + ปุ่มส่ง */}
        <div>
          <label style={{ fontSize: '11px', color: 'var(--text-secondary)', display: 'block', marginBottom: '6px', letterSpacing: '0.04em' }}>URL ปลายทาง</label>
          <div style={{ display: 'flex', gap: '8px' }}>
            <input className="input" placeholder="https://..." value={url} onChange={e => setUrl(e.target.value)} style={{ flex: 1 }} />
            <button className="btn btn-success btn-sm" onClick={handleSend} style={{ flexShrink: 0 }}>
              <Send size={13} /> เปิด
            </button>
          </div>
        </div>

        {/* รายการเว็บที่ใช้บ่อย */}
        <div>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
            <label style={{ fontSize: '11px', color: 'var(--text-secondary)', letterSpacing: '0.04em' }}>เว็บที่ใช้บ่อย</label>
            <button className="btn btn-ghost btn-sm" onClick={() => { setEditing(v => !v); setErr(''); }} style={{ padding: '3px 9px', fontSize: '12px' }}>
              {editing ? <><Check size={12} /> เสร็จ</> : <><Pencil size={12} /> แก้ไขรายการ</>}
            </button>
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
            {presets.map(p => (
              <div key={p.id} style={{ display: 'inline-flex', alignItems: 'center' }}>
                <button
                  className="btn btn-ghost btn-sm"
                  onClick={() => !editing && setUrl(p.url)}
                  title={p.url}
                  style={{
                    fontSize: '12px',
                    borderTopRightRadius: editing ? 0 : undefined,
                    borderBottomRightRadius: editing ? 0 : undefined,
                    borderRight: editing ? 'none' : undefined,
                    cursor: editing ? 'default' : 'pointer',
                  }}
                >
                  {p.name}
                </button>
                {editing && (
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() => handleDelete(p)}
                    title={`ลบ ${p.name}`}
                    style={{ padding: '6px 8px', color: 'var(--red)', borderTopLeftRadius: 0, borderBottomLeftRadius: 0 }}
                  >
                    <X size={12} />
                  </button>
                )}
              </div>
            ))}
            {presets.length === 0 && (
              <span style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>ยังไม่มีรายการ — กด "แก้ไขรายการ" เพื่อเพิ่ม</span>
            )}
          </div>

          {/* ฟอร์มเพิ่มรายการ */}
          {editing && (
            <div style={{ display: 'flex', gap: '6px', marginTop: '10px', flexWrap: 'wrap' }}>
              <input className="input" placeholder="ชื่อ เช่น Scratch" value={newName} onChange={e => setNewName(e.target.value)}
                style={{ flex: '1 1 130px', fontSize: '13px' }} />
              <input className="input" placeholder="scratch.mit.edu" value={newUrl} onChange={e => setNewUrl(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter') handleAdd(); }}
                style={{ flex: '2 1 200px', fontSize: '13px' }} />
              <button className="btn btn-primary btn-sm" onClick={handleAdd}>
                <Plus size={13} /> เพิ่ม
              </button>
            </div>
          )}

          {err && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginTop: '8px', fontSize: '12px', color: 'var(--red)' }}>
              <AlertCircle size={13} /> {err}
            </div>
          )}
        </div>

        {/* ตัวเลือกเบราว์เซอร์ */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px', alignItems: 'center', paddingTop: '12px', borderTop: '1px solid var(--border)' }}>
          <div>
            <label style={{ fontSize: '11px', color: 'var(--text-secondary)', display: 'block', marginBottom: '6px', letterSpacing: '0.04em' }}>เบราว์เซอร์</label>
            <select className="input" value={browser} onChange={e => setBrowser(e.target.value)} style={{ fontSize: '13px' }}>
              <option value="chrome">Google Chrome</option>
              <option value="edge">Microsoft Edge</option>
              <option value="brave">Brave</option>
            </select>
          </div>
          <label style={{ display: 'flex', alignItems: 'center', gap: '10px', cursor: 'pointer', fontSize: '13px', color: 'var(--text-secondary)', marginTop: '18px' }}>
            <label className="toggle">
              <input type="checkbox" checked={fullscreen} onChange={() => setFullscreen(!fullscreen)} />
              <span className="toggle-slider" />
            </label>
            <Maximize2 size={13} /> เต็มจอ
          </label>
        </div>
      </div>
    </div>
  );
};

export default BrowserPanel;
