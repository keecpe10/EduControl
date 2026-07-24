import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { Socket } from 'socket.io-client';

interface RemoteViewModalProps {
  macAddress: string;
  hostname: string;
  socket: Socket | null;
  onClose: () => void;
}

const RemoteViewModal: React.FC<RemoteViewModalProps> = ({ macAddress, hostname, socket, onClose }) => {
  const [imageSrc, setImageSrc] = useState<string | null>(null);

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
          <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
            <button className="btn-icon" title="ปิด" onClick={onClose} style={{ color: 'var(--red)' }}>
              <X size={16} />
            </button>
          </div>
        </div>

        {/* Screen Feed */}
        <div style={{ background: '#000', minHeight: '440px', display: 'flex', alignItems: 'center', justifyContent: 'center', position: 'relative' }}>
          {imageSrc ? (
            <img src={imageSrc} alt={`${hostname} screen`} style={{ width: '100%', height: 'auto', objectFit: 'contain', display: 'block' }} />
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
      </div>
    </div>
  );
};

export default RemoteViewModal;
