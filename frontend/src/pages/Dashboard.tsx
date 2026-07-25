import { useEffect, useRef, useState } from 'react';
import { io, Socket } from 'socket.io-client';
import { useNavigate } from 'react-router-dom';
import {
  Monitor, LayoutGrid, Shield, Power, Eye, RotateCcw, Lock, LockOpen,
  MessageSquare, Usb, Terminal, Activity, Settings, Globe,
  LogOut, MonitorOff, ScreenShare, ScreenShareOff, MonitorUp, LogIn, Users, Download, History, Ban,
  MousePointerBan, MousePointerClick,
} from 'lucide-react';
import RemoteViewModal from '../components/RemoteViewModal';
import StudentsPanel from '../components/StudentsPanel';
import HistoryPanel from '../components/HistoryPanel';
import BrowserPanel from '../components/BrowserPanel';
import { useDialog } from '../components/DialogProvider';
import { SOCKET_URL, getToken, getUser, logout, getLatestAgentVersion, getSettings, updateSettings } from '../lib/api';

interface ComputerData {
  mac_address: string;
  hostname: string;
  status: 'online' | 'offline';
  ip_address: string;
  cpu: number;
  ram: number;
  current_user?: string | null;
  version?: string | null;
}

interface Policy {
  disable_usb: boolean;
  disable_cmd: boolean;
  disable_task_manager: boolean;
  disable_control_panel: boolean;
}

// ─── Computer Card ─────────────────────────────────────────────────────────────
const ComputerCard = ({ data, onCommand, latestVersion, loginEnabled, blocked, onToggleBlock }: {
  data: ComputerData; onCommand: (mac: string, cmd: string) => void;
  latestVersion: string | null; loginEnabled: boolean;
  blocked: boolean; onToggleBlock: (mac: string, blocked: boolean) => void;
}) => {
  const cpuColor = data.cpu > 80 ? 'progress-red' : data.cpu > 50 ? 'progress-amber' : 'progress-blue';
  const outdated = !!latestVersion && data.version !== latestVersion;

  return (
    <div className="card card-online animate-in" style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <div style={{ width: '32px', height: '32px', borderRadius: '8px', background: 'var(--blue-dim)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <Monitor size={16} color="var(--blue)" />
          </div>
          <div>
            <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)', letterSpacing: '-0.01em' }}>{data.hostname}</div>
            <div style={{ fontSize: '11px', color: 'var(--text-secondary)', fontFamily: 'ui-monospace, monospace' }}>{data.ip_address || '—'}</div>
          </div>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: '4px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <span className="status-dot status-dot-online" />
            <span className="badge badge-online">online</span>
          </div>
          {data.version && (
            <span style={{ fontSize: '10px', color: outdated ? 'var(--orange)' : 'var(--text-secondary)', fontFamily: 'ui-monospace, monospace' }}>
              v{data.version}
            </span>
          )}
        </div>
      </div>

      {/* ปุ่มอัปเดตเมื่อเวอร์ชันไม่ตรงกับล่าสุด */}
      {outdated && (
        <button className="btn btn-sm" onClick={() => onCommand(data.mac_address, 'agent_update')}
          style={{ background: 'rgba(234,88,12,0.1)', color: 'var(--orange)', border: '1px solid rgba(234,88,12,0.25)', justifyContent: 'center' }}>
          <Download size={13} /> อัปเดตเป็น v{latestVersion}
        </button>
      )}

      {/* ผู้ใช้งานปัจจุบัน (นักเรียนที่ล็อกอิน) */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px', padding: '7px 10px', borderRadius: '8px', background: data.current_user ? 'var(--blue-dim)' : 'var(--bg-hover)', color: data.current_user ? 'var(--blue)' : 'var(--text-secondary)' }}>
        <span>👤</span>
        <span style={{ fontWeight: 500 }}>{data.current_user || 'ยังไม่มีผู้ล็อกอิน'}</span>
      </div>

      {/* Metrics */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '4px' }}>
            <span>CPU</span><span style={{ color: 'var(--text-primary)', fontWeight: 500 }}>{data.cpu}%</span>
          </div>
          <div className="progress-track">
            <div className={`progress-fill ${cpuColor}`} style={{ width: `${data.cpu}%` }} />
          </div>
        </div>
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '4px' }}>
            <span>RAM</span><span style={{ color: 'var(--text-primary)', fontWeight: 500 }}>{data.ram}%</span>
          </div>
          <div className="progress-track">
            <div className="progress-fill progress-green" style={{ width: `${data.ram}%` }} />
          </div>
        </div>
      </div>

      {/* Actions */}
      <div style={{ display: 'flex', gap: '4px', paddingTop: '10px', borderTop: '1px solid var(--border)' }}>
        {[
          ...(loginEnabled ? [{ cmd: 'login_screen', icon: <LogIn size={14} />, color: 'var(--blue)', label: 'เปิดหน้าล็อกอิน' }] : []),
          { cmd: 'live_view', icon: <Eye size={14} />, color: 'var(--purple)', label: 'ดูหน้าจอสด' },
          { cmd: 'lock', icon: <Lock size={14} />, color: 'var(--blue)', label: 'ล็อกหน้าจอ' },
          { cmd: 'unlock', icon: <LockOpen size={14} />, color: 'var(--green)', label: 'ปลดล็อก' },
          { cmd: 'message', icon: <MessageSquare size={14} />, color: 'var(--green)', label: 'ส่งข้อความ' },
          { cmd: 'restart', icon: <RotateCcw size={14} />, color: 'var(--orange)', label: 'รีสตาร์ท' },
          { cmd: 'shutdown', icon: <Power size={14} />, color: 'var(--red)', label: 'ปิดเครื่อง' },
        ].map(({ cmd, icon, color, label }) => (
          <button
            key={cmd}
            className="btn-icon"
            title={label}
            onClick={() => onCommand(data.mac_address, cmd)}
            style={{ flex: 1 }}
            onMouseEnter={e => { (e.currentTarget as HTMLButtonElement).style.color = color; }}
            onMouseLeave={e => { (e.currentTarget as HTMLButtonElement).style.color = ''; }}
          >
            {icon}
          </button>
        ))}
        <button
          className="btn-icon"
          title={blocked ? 'เปิดเมาส์และคีย์บอร์ด' : 'ปิดเมาส์และคีย์บอร์ด'}
          onClick={() => onToggleBlock(data.mac_address, !blocked)}
          style={{ flex: 1, color: blocked ? 'var(--red)' : undefined }}
        >
          <MousePointerBan size={14} />
        </button>
      </div>
    </div>
  );
};

// ─── Sidebar ────────────────────────────────────────────────────────────────────
const Sidebar = ({ activeTab, setActiveTab, onLogout, userName }: {
  activeTab: string; setActiveTab: (t: string) => void; onLogout: () => void; userName: string;
}) => {
  const nav = [
    { id: 'computers', icon: <LayoutGrid size={16} />, label: 'เครื่องคอมพิวเตอร์' },
    { id: 'share', icon: <MonitorUp size={16} />, label: 'แชร์หน้าจอครู' },
    { id: 'students', icon: <Users size={16} />, label: 'จัดการนักเรียน' },
    { id: 'history', icon: <History size={16} />, label: 'ประวัติการใช้งาน' },
    { id: 'browser', icon: <Globe size={16} />, label: 'ควบคุมเบราว์เซอร์' },
    { id: 'policies', icon: <Shield size={16} />, label: 'นโยบายความปลอดภัย' },
  ];

  return (
    <nav className="sidebar">
      <div className="sidebar-logo">
        <div className="sidebar-logo-icon">
          <Monitor size={16} />
        </div>
        <span className="sidebar-logo-text">EduControl</span>
      </div>

      <div style={{ flex: 1, padding: '4px 0' }}>
        {nav.map(item => (
          <button
            key={item.id}
            className={`nav-item ${activeTab === item.id ? 'active' : ''}`}
            onClick={() => setActiveTab(item.id)}
          >
            {item.icon}
            {item.label}
          </button>
        ))}
      </div>

      <div style={{ padding: '0 16px', borderTop: '1px solid var(--border)', paddingTop: '16px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
        <div style={{ fontSize: '12px', color: 'var(--text-secondary)', paddingLeft: '4px' }}>
          👤 {userName}
        </div>
        <button className="btn btn-ghost btn-sm" onClick={onLogout} style={{ width: '100%' }}>
          <LogOut size={13} /> ออกจากระบบ
        </button>
      </div>
    </nav>
  );
};

// ─── Policy Panel ─────────────────────────────────────────────────────────────
const PolicyPanel = ({ socket }: { socket: Socket | null }) => {
  const [policies, setPolicies] = useState<Policy>({
    disable_usb: false, disable_cmd: false, disable_task_manager: false, disable_control_panel: false,
  });

  const toggle = (key: keyof Policy) => {
    const next = { ...policies, [key]: !policies[key] };
    setPolicies(next);
    if (socket) socket.emit('apply_policy', { target: 'all', policies: next });
  };

  const items: { key: keyof Policy; icon: React.ReactNode; label: string }[] = [
    { key: 'disable_usb', icon: <Usb size={14} />, label: 'ปิดการใช้ USB Drive' },
    { key: 'disable_cmd', icon: <Terminal size={14} />, label: 'ปิด CMD / Command Prompt' },
    { key: 'disable_task_manager', icon: <Activity size={14} />, label: 'ปิด Task Manager' },
    { key: 'disable_control_panel', icon: <Settings size={14} />, label: 'ปิด Control Panel' },
  ];

  return (
    <div className="glass" style={{ padding: '20px' }}>
      <div className="panel-header">
        <Shield size={15} color="var(--blue)" />
        <span className="panel-title">นโยบายความปลอดภัย (ทุกเครื่อง)</span>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '2px' }}>
        {items.map(({ key, icon, label }) => (
          <div key={key} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '12px 0', borderBottom: '1px solid var(--border)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', color: policies[key] ? 'var(--text-primary)' : 'var(--text-secondary)', fontSize: '13px' }}>
              <span style={{ color: policies[key] ? 'var(--blue)' : 'inherit' }}>{icon}</span>
              {label}
            </div>
            <label className="toggle">
              <input type="checkbox" checked={policies[key]} onChange={() => toggle(key)} />
              <span className="toggle-slider" />
            </label>
          </div>
        ))}
      </div>
      <p style={{ fontSize: '11px', color: 'var(--text-secondary)', marginTop: '12px' }}>
        * บางนโยบาย (เช่น USB) ต้องรัน agent ด้วยสิทธิ์ Administrator บนเครื่องนักเรียน
      </p>
    </div>
  );
};

// ─── Screen Share Panel ───────────────────────────────────────────────────────
const ScreenSharePanel = ({ sharing, onStart, onStop, onlineCount }: {
  sharing: boolean; onStart: () => void; onStop: () => void; onlineCount: number;
}) => {
  return (
    <div className="glass" style={{ padding: '24px' }}>
      <div className="panel-header">
        <ScreenShare size={15} color="var(--blue)" />
        <span className="panel-title">แชร์หน้าจอครูไปยังนักเรียน</span>
      </div>
      <p style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '20px', lineHeight: 1.7 }}>
        หน้าจอของคุณจะแสดง <b>เต็มจอ</b> บนเครื่องนักเรียนทุกเครื่อง ({onlineCount} เครื่องออนไลน์)
        โดยนักเรียน <b>ดูได้อย่างเดียว</b> — ปิดหรือคลิกออกไม่ได้จนกว่าครูจะหยุดแชร์
      </p>

      {!sharing ? (
        <button className="btn btn-primary" onClick={onStart} style={{ width: '100%', padding: '12px', fontWeight: 600 }}>
          <ScreenShare size={16} /> เริ่มแชร์หน้าจอ
        </button>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', padding: '12px 16px', background: 'rgba(220,38,38,0.06)', border: '1px solid rgba(220,38,38,0.2)', borderRadius: '10px' }}>
            <span className="status-dot status-dot-live" />
            <span style={{ fontSize: '13px', fontWeight: 600, color: 'var(--red)' }}>กำลังแชร์หน้าจอไปทุกเครื่อง...</span>
          </div>
          <button className="btn btn-danger" onClick={onStop} style={{ width: '100%', padding: '12px', fontWeight: 600 }}>
            <ScreenShareOff size={16} /> หยุดแชร์
          </button>
        </div>
      )}

      <p style={{ fontSize: '11px', color: 'var(--text-secondary)', marginTop: '16px', lineHeight: 1.6 }}>
        * เมื่อกดเริ่มแชร์ เบราว์เซอร์จะถามให้เลือกสิ่งที่จะแชร์ — แนะนำเลือก <b>"ทั้งหน้าจอ" (Entire Screen)</b>
      </p>
    </div>
  );
};

// ─── Dashboard (Main) ─────────────────────────────────────────────────────────
const Dashboard = () => {
  const [computers, setComputers] = useState<Record<string, ComputerData>>({});
  const [socket, setSocket] = useState<Socket | null>(null);
  const [viewingComputer, setViewingComputer] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState('computers');
  const [sharing, setSharing] = useState(false);
  const [latestVersion, setLatestVersion] = useState<string | null>(null);
  const [loginEnabled, setLoginEnabled] = useState(true);
  const [inputBlocked, setInputBlocked] = useState<Record<string, boolean>>({});
  const [nonAdminAgents, setNonAdminAgents] = useState<Record<string, boolean>>({});
  const streamRef = useRef<MediaStream | null>(null);
  const shareIntervalRef = useRef<number | null>(null);
  const navigate = useNavigate();
  const dialog = useDialog();
  const user = getUser();

  useEffect(() => {
    // แสดงปุ่มอัปเดตเฉพาะเมื่อมีไฟล์ .exe พร้อมดาวน์โหลดจริง
    // (ถ้ามีแต่ version.txt ปุ่มจะกดแล้วโหลดไม่ได้)
    getLatestAgentVersion()
      .then(r => setLatestVersion(r.exe_ready ? r.version : null))
      .catch(() => {});
    getSettings().then(s => setLoginEnabled(s.login_enabled)).catch(() => {});
  }, []);

  const toggleLogin = (v: boolean) => {
    setLoginEnabled(v);
    updateSettings({ login_enabled: v }).catch(() => setLoginEnabled(!v));
  };

  useEffect(() => {
    const s = io(SOCKET_URL, { auth: { token: getToken() } });
    setSocket(s);

    s.on('computer_online', (data: ComputerData) => {
      setComputers(prev => ({ ...prev, [data.mac_address]: { ...prev[data.mac_address], ...data, status: 'online' } }));
    });
    s.on('status_update', (data: ComputerData) => {
      setComputers(prev => {
        if (!prev[data.mac_address]) return prev; // ยังไม่รู้จักเครื่องนี้
        return { ...prev, [data.mac_address]: { ...prev[data.mac_address], ...data } };
      });
    });
    s.on('computer_offline', (data: { mac_address: string }) => {
      setComputers(prev => {
        const next = { ...prev };
        delete next[data.mac_address];
        return next;
      });
    });
    s.on('session_update', (data: { mac_address: string; student_name: string | null }) => {
      setComputers(prev => {
        if (!prev[data.mac_address]) return prev;
        return { ...prev, [data.mac_address]: { ...prev[data.mac_address], current_user: data.student_name } };
      });
    });

    s.on('input_state', (data: { mac_address: string; blocked: boolean; is_admin: boolean }) => {
      setInputBlocked(prev => ({ ...prev, [data.mac_address]: data.blocked }));
      setNonAdminAgents(prev => ({ ...prev, [data.mac_address]: !data.is_admin }));
    });

    return () => { s.disconnect(); };
  }, []);

  // ส่ง heartbeat ให้ agent รู้ว่าครูยังออนไลน์ ระหว่างที่มีการบล็อก/ควบคุม
  // ถ้าครูหลุด/ดับ heartbeat จะหยุด แล้ว agent จะปลดบล็อกเองภายใน 30 วิ (fail-open)
  useEffect(() => {
    if (!socket) return;
    const id = window.setInterval(() => {
      socket.emit('input_keepalive', { target: 'all' });
    }, 10000);
    return () => window.clearInterval(id);
  }, [socket]);

  const handleCommand = async (mac: string, command: string) => {
    if (command === 'live_view') {
      setViewingComputer(mac);
      return;
    }
    if (!socket) return;
    const name = computers[mac]?.hostname || mac;

    if (command === 'agent_update') {
      const ok = await dialog.confirm({
        title: 'อัปเดต Agent',
        message: `อัปเดต agent ของ ${name} เป็นเวอร์ชันล่าสุด? เครื่องจะรีสตาร์ท agent`,
        confirmText: 'อัปเดต',
      });
      if (ok) socket.emit('agent_update', { target: mac, version: latestVersion });
      return;
    }
    if (command === 'message') {
      const msg = await dialog.prompt({
        title: 'ส่งข้อความถึงนักเรียน',
        message: `ข้อความจะแสดงบนหน้าจอของ ${name}`,
        placeholder: 'พิมพ์ข้อความ...',
        confirmText: 'ส่ง',
      });
      if (!msg) return;
      socket.emit('execute_command', { target: mac, command: 'message', message: msg });
      return;
    }
    if (command === 'shutdown') {
      const ok = await dialog.confirm({
        title: 'ปิดเครื่อง',
        message: `ยืนยันปิดเครื่อง ${name}?`,
        confirmText: 'ปิดเครื่อง',
        tone: 'danger',
      });
      if (!ok) return;
    }
    socket.emit('execute_command', { target: mac, command });
  };

  const broadcast = (command: string, extra: Record<string, unknown> = {}) => {
    if (!socket) return;
    socket.emit('execute_command', { target: 'all', command, ...extra });
  };

  const online = Object.values(computers);

  const setBlock = (target: string, blocked: boolean) => {
    socket?.emit('input_block', { target, blocked });
    if (target === 'all') {
      setInputBlocked(Object.fromEntries(online.map(c => [c.mac_address, blocked])));
    }
  };

  // ---- แชร์หน้าจอครูไปทุกเครื่อง ----
  const stopShare = () => {
    if (shareIntervalRef.current) {
      clearInterval(shareIntervalRef.current);
      shareIntervalRef.current = null;
    }
    streamRef.current?.getTracks().forEach(t => t.stop());
    streamRef.current = null;
    socket?.emit('teacher_screen_share_stop', {});
    setSharing(false);
  };

  const startShare = async () => {
    if (!socket) return;
    try {
      const stream = await navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 10 }, audio: false });
      streamRef.current = stream;

      const video = document.createElement('video');
      video.srcObject = stream;
      video.muted = true;
      await video.play();

      const canvas = document.createElement('canvas');
      const ctx = canvas.getContext('2d');
      if (!ctx) { stopShare(); return; }

      // ถ้าผู้ใช้กด "Stop sharing" ของเบราว์เซอร์เอง
      stream.getVideoTracks()[0].onended = () => stopShare();

      socket.emit('teacher_screen_share_start', {});
      setSharing(true);

      shareIntervalRef.current = window.setInterval(() => {
        if (!video.videoWidth) return;
        const maxW = 1280;
        const scale = Math.min(1, maxW / video.videoWidth);
        canvas.width = Math.round(video.videoWidth * scale);
        canvas.height = Math.round(video.videoHeight * scale);
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        const b64 = canvas.toDataURL('image/jpeg', 0.5).split(',')[1];
        socket.emit('teacher_screen_frame', { image_data: b64 });
      }, 120); // ~8 FPS
    } catch {
      // ผู้ใช้ยกเลิก หรือเบราว์เซอร์ไม่อนุญาต
      setSharing(false);
    }
  };

  // หยุดแชร์เมื่อออกจากหน้า
  useEffect(() => {
    return () => {
      if (shareIntervalRef.current) clearInterval(shareIntervalRef.current);
      streamRef.current?.getTracks().forEach(t => t.stop());
    };
  }, []);

  const handleLogout = () => {
    if (sharing) stopShare();
    logout();
    socket?.disconnect();
    navigate('/login');
  };

  const onlineCount = online.length;
  const outdatedCount = latestVersion ? online.filter(c => c.version !== latestVersion).length : 0;

  const updateAllAgents = async () => {
    if (!socket || !latestVersion) return;
    const ok = await dialog.confirm({
      title: `อัปเดต Agent ทุกเครื่อง`,
      message: `อัปเดต agent ${outdatedCount} เครื่องเป็น v${latestVersion}? เครื่องนักเรียนจะรีสตาร์ท agent`,
      confirmText: 'อัปเดตทั้งหมด',
    });
    if (ok) socket.emit('agent_update', { target: 'all', version: latestVersion });
  };

  const shutdownAll = async () => {
    const ok = await dialog.confirm({
      title: 'ปิดเครื่องทั้งหมด',
      message: `ยืนยันปิดเครื่องนักเรียนทั้ง ${onlineCount} เครื่อง?`,
      confirmText: 'ปิดทั้งหมด',
      tone: 'danger',
    });
    if (ok) broadcast('shutdown');
  };

  return (
    <div className="main-layout">
      <Sidebar activeTab={activeTab} setActiveTab={setActiveTab} onLogout={handleLogout} userName={user?.name || 'ครู'} />

      <main className="main-content">
        {/* Page Header */}
        <div className="page-header animate-right">
          <div>
            <div className="page-title">
              {activeTab === 'computers' ? 'ภาพรวมห้องเรียน'
                : activeTab === 'share' ? 'แชร์หน้าจอครู'
                : activeTab === 'students' ? 'จัดการนักเรียน'
                : activeTab === 'history' ? 'ประวัติการใช้งาน'
                : activeTab === 'browser' ? 'ควบคุมเบราว์เซอร์'
                : 'นโยบายความปลอดภัย'}
            </div>
            <div className="page-subtitle">
              {onlineCount} เครื่องออนไลน์
            </div>
          </div>

          {/* ตัวบอกสถานะแชร์หน้าจอ — แสดงทุกแท็บ */}
          {sharing && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', padding: '8px 14px', background: 'rgba(220,38,38,0.06)', border: '1px solid rgba(220,38,38,0.2)', borderRadius: '99px' }}>
              <span className="status-dot status-dot-live" />
              <span style={{ fontSize: '12px', fontWeight: 600, color: 'var(--red)' }}>กำลังแชร์หน้าจอ</span>
              <button className="btn btn-danger btn-sm" onClick={stopShare} style={{ padding: '4px 10px' }}>
                <ScreenShareOff size={12} /> หยุด
              </button>
            </div>
          )}

          {activeTab === 'computers' && onlineCount > 0 && (
            <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
              {loginEnabled && (
                <>
                  <button className="btn btn-primary btn-sm" onClick={() => broadcast('login_screen')}>
                    <LogIn size={13} /> เรียกให้ล็อกอินทั้งหมด
                  </button>
                  <button className="btn btn-ghost btn-sm" onClick={() => broadcast('close_login_screen')}>
                    <Ban size={13} /> ยกเลิกการเรียกล็อกอิน
                  </button>
                </>
              )}
              <button className="btn btn-ghost btn-sm" onClick={() => broadcast('lock')}>
                <Lock size={13} /> ล็อกทั้งหมด
              </button>
              <button className="btn btn-ghost btn-sm" onClick={() => broadcast('unlock')}>
                <LockOpen size={13} /> ปลดล็อกทั้งหมด
              </button>
              <button className="btn btn-ghost btn-sm" onClick={() => setBlock('all', true)}>
                <MousePointerBan size={13} /> ปิดเมาส์/คีย์บอร์ดทั้งหมด
              </button>
              <button className="btn btn-ghost btn-sm" onClick={() => setBlock('all', false)}>
                <MousePointerClick size={13} /> เปิดคืนทั้งหมด
              </button>
              <button className="btn btn-danger btn-sm" onClick={shutdownAll}>
                <Power size={13} /> ปิดทั้งหมด
              </button>
              {outdatedCount > 0 && (
                <button className="btn btn-sm" onClick={updateAllAgents}
                  style={{ background: 'rgba(234,88,12,0.1)', color: 'var(--orange)', border: '1px solid rgba(234,88,12,0.25)' }}>
                  <Download size={13} /> อัปเดต Agent ({outdatedCount})
                </button>
              )}
            </div>
          )}
        </div>

        {activeTab === 'computers' && online.some(c => nonAdminAgents[c.mac_address]) && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '10px 14px', marginBottom: '14px', fontSize: '12px', background: 'rgba(234,88,12,0.08)', border: '1px solid rgba(234,88,12,0.25)', borderRadius: '10px', color: 'var(--orange)' }}>
            <Shield size={14} />
            บางเครื่องรัน agent โดยไม่มีสิทธิ์ administrator — บล็อกเมาส์/คีย์บอร์ดในหน้าต่างที่รันด้วยสิทธิ์ admin (เช่น Task Manager) ไม่ได้
          </div>
        )}

        {/* Computers Tab */}
        {activeTab === 'computers' && (
          onlineCount > 0 ? (
            <div className="computer-grid stagger">
              {online.map(pc => (
                <ComputerCard key={pc.mac_address} data={pc} onCommand={handleCommand}
                  latestVersion={latestVersion} loginEnabled={loginEnabled}
                  blocked={!!inputBlocked[pc.mac_address]}
                  onToggleBlock={setBlock} />
              ))}
            </div>
          ) : (
            <div className="empty-state animate-in">
              <MonitorOff size={40} color="var(--text-muted)" />
              <div style={{ fontSize: '15px', fontWeight: 600, color: 'var(--text-primary)' }}>ยังไม่มีเครื่องออนไลน์</div>
              <div style={{ fontSize: '13px', maxWidth: '380px' }}>
                เปิดโปรแกรม EduControl Agent บนเครื่องนักเรียนในวงแลนเดียวกัน แล้วเครื่องจะปรากฏที่นี่โดยอัตโนมัติ
              </div>
            </div>
          )
        )}

        {/* Students Tab */}
        {activeTab === 'students' && (
          <div className="animate-in" style={{ maxWidth: '860px' }}>
            <StudentsPanel loginEnabled={loginEnabled} onToggleLogin={toggleLogin} />
          </div>
        )}

        {/* History Tab */}
        {activeTab === 'history' && (
          <div className="animate-in" style={{ maxWidth: '900px' }}>
            <HistoryPanel />
          </div>
        )}

        {/* Screen Share Tab */}
        {activeTab === 'share' && (
          <div className="animate-in" style={{ maxWidth: '520px' }}>
            <ScreenSharePanel sharing={sharing} onStart={startShare} onStop={stopShare} onlineCount={onlineCount} />
          </div>
        )}

        {/* Browser Tab */}
        {activeTab === 'browser' && (
          <div className="animate-in" style={{ maxWidth: '560px' }}>
            <BrowserPanel socket={socket} />
          </div>
        )}

        {/* Policies Tab */}
        {activeTab === 'policies' && (
          <div className="animate-in" style={{ maxWidth: '480px' }}>
            <PolicyPanel socket={socket} />
          </div>
        )}
      </main>

      {/* Remote View Modal */}
      {viewingComputer && (
        <RemoteViewModal
          macAddress={viewingComputer}
          hostname={computers[viewingComputer]?.hostname || 'Unknown'}
          socket={socket}
          onClose={() => setViewingComputer(null)}
        />
      )}
    </div>
  );
};

export default Dashboard;
