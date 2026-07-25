import React, { useEffect, useRef, useState } from 'react';
import { X, MousePointerClick, Eye } from 'lucide-react';
import { Socket } from 'socket.io-client';
import { keyToRemote, type RemoteInputEvent } from '../lib/keymap';

interface RemoteViewModalProps {
  macAddress: string;
  hostname: string;
  socket: Socket | null;
  onClose: () => void;
}

const RemoteViewModal: React.FC<RemoteViewModalProps> = ({ macAddress, hostname, socket, onClose }) => {
  const [imageSrc, setImageSrc] = useState<string | null>(null);
  const [controlling, setControlling] = useState(false);
  const surfaceRef = useRef<HTMLDivElement>(null);
  const imgRef = useRef<HTMLImageElement>(null);
  const lastMoveRef = useRef(0);

  useEffect(() => {
    if (!socket) return;
    socket.emit('request_screenshot', { mac_address: macAddress });

    const handleStream = (data: any) => {
      if (data.mac_address === macAddress) {
        setImageSrc(`data:image/jpeg;base64,${data.image_data}`);
      }
    };
    socket.on('screen_stream', handleStream);

    return () => {
      socket.emit('stop_screenshot', { mac_address: macAddress });
      socket.off('screen_stream', handleStream);
    };
  }, [socket, macAddress]);

  // เข้า/ออกโหมดควบคุม
  useEffect(() => {
    if (!socket || !controlling) return;
    socket.emit('remote_control_start', { target: macAddress });
    surfaceRef.current?.focus();
    return () => { socket.emit('remote_control_stop', { target: macAddress }); };
  }, [socket, controlling, macAddress]);

  const send = (ev: RemoteInputEvent) => {
    if (socket && controlling) socket.emit('remote_input', { target: macAddress, ...ev });
  };

  // แปลงตำแหน่งเมาส์บนภาพเป็นสัดส่วน 0-1 ของจอนักเรียน
  // ต้องวัดจากกรอบของ <img> จริง ไม่ใช่ div ด้านนอก เพราะภาพถูกจัดกลางและอาจมีขอบว่างบน/ล่าง (letterbox)
  const norm = (e: React.MouseEvent) => {
    const img = imgRef.current;
    if (!img) return { x: 0, y: 0 };
    const r = img.getBoundingClientRect();
    return {
      x: (e.clientX - r.left) / r.width,
      y: (e.clientY - r.top) / r.height,
    };
  };

  const onMouseMove = (e: React.MouseEvent) => {
    if (!controlling) return;
    const now = performance.now();
    if (now - lastMoveRef.current < 25) return; // ~40 ครั้ง/วินาที
    lastMoveRef.current = now;
    const { x, y } = norm(e);
    send({ t: 'm', x, y });
  };

  const onMouseBtn = (e: React.MouseEvent, down: boolean) => {
    if (!controlling) return;
    e.preventDefault();
    // preventDefault ข้างบนกัน focus-on-click ของเบราว์เซอร์ไปด้วย
    // ต้อง focus คืนเอง ไม่งั้นถ้า surface หลุด focus แล้ว คีย์บอร์ดจะไม่ทำงานอีก
    surfaceRef.current?.focus();
    const btn = e.button === 2 ? 'r' : e.button === 1 ? 'm' : 'l';
    const { x, y } = norm(e);
    send({ t: 'b', btn, down, x, y });
  };

  const onWheel = (e: React.WheelEvent) => {
    if (!controlling) return;
    send({ t: 's', dy: e.deltaY > 0 ? -120 : 120 });
  };

  const onKey = (e: React.KeyboardEvent, down: boolean) => {
    if (!controlling) return;
    e.preventDefault();
    const ev = keyToRemote(e.nativeEvent, down);
    if (ev) send(ev);
  };

  return (
    <div className="overlay" onClick={e => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal" style={{ maxWidth: '960px' }}>

        {/* Header */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '14px 20px', borderBottom: '1px solid var(--border)', background: 'var(--bg-surface)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <span className="status-dot status-dot-live" />
            <span style={{ fontSize: '14px', fontWeight: 600, color: 'var(--text-primary)' }}>
              ดูหน้าจอสด — {hostname}
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <button
              className={`btn btn-sm ${controlling ? 'btn-danger' : 'btn-ghost'}`}
              onClick={() => setControlling(v => !v)}
              title={controlling ? 'ออกจากโหมดควบคุม' : 'เข้าควบคุมเมาส์และคีย์บอร์ด'}
            >
              {controlling ? <><Eye size={13} /> ดูอย่างเดียว</> : <><MousePointerClick size={13} /> เข้าควบคุม</>}
            </button>
            <button className="btn-icon" title="ปิด" onClick={onClose} style={{ color: 'var(--red)' }}>
              <X size={16} />
            </button>
          </div>
        </div>

        {/* Screen Feed */}
        <div
          ref={surfaceRef}
          tabIndex={controlling ? 0 : -1}
          onMouseMove={onMouseMove}
          onMouseDown={e => onMouseBtn(e, true)}
          onMouseUp={e => onMouseBtn(e, false)}
          onContextMenu={e => e.preventDefault()}
          onWheel={onWheel}
          onKeyDown={e => onKey(e, true)}
          onKeyUp={e => onKey(e, false)}
          style={{
            background: '#000', minHeight: '440px', display: 'flex',
            alignItems: 'center', justifyContent: 'center', position: 'relative',
            cursor: controlling ? 'crosshair' : 'default',
            outline: controlling ? '2px solid var(--red)' : 'none',
          }}
        >
          {imageSrc ? (
            <img ref={imgRef} src={imageSrc} alt={`${hostname} screen`} style={{ width: '100%', height: 'auto', objectFit: 'contain', display: 'block' }} />
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '12px', color: 'var(--text-secondary)' }}>
              <div className="spinner" style={{ width: 28, height: 28 }} />
              <span style={{ fontSize: '13px' }}>Connecting to {hostname}…</span>
            </div>
          )}

          {/* Live Badge */}
          <div style={{ position: 'absolute', bottom: '12px', left: '12px', display: 'flex', alignItems: 'center', gap: '6px', background: 'rgba(0,0,0,0.7)', backdropFilter: 'blur(8px)', padding: '4px 10px', borderRadius: '99px', border: '1px solid rgba(255,255,255,0.08)' }}>
            <span className="status-dot status-dot-live" />
            <span style={{ fontSize: '11px', fontWeight: 500, color: '#fff' }}>LIVE</span>
          </div>
        </div>

        {controlling && (
          <div style={{ padding: '8px 16px', fontSize: '11px', color: 'var(--text-secondary)', borderTop: '1px solid var(--border)' }}>
            * ส่ง Ctrl+Alt+Del ไม่ได้ — Windows สงวนไว้ให้ระบบ
          </div>
        )}
      </div>
    </div>
  );
};

export default RemoteViewModal;
