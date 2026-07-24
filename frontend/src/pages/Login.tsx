import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Lock, User, MonitorPlay, ArrowRight, AlertCircle } from 'lucide-react';
import { loginTeacher, saveAuth } from '../lib/api';

const Login = () => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const navigate = useNavigate();

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const data = await loginTeacher(username, password);
      saveAuth(data.token, data.user);
      navigate('/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'เข้าสู่ระบบไม่สำเร็จ');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ minHeight: '100dvh', display: 'flex', alignItems: 'center', justifyContent: 'center', position: 'relative', overflow: 'hidden', background: 'var(--bg-base)' }}>
      
      {/* Animated background */}
      <div className="bg-grid" />
      <div className="bg-noise" />
      <div className="orb orb-blue" style={{ top: '-10%', left: '-5%' }} />
      <div className="orb orb-purple" style={{ bottom: '-10%', right: '-5%' }} />

      {/* Card */}
      <div className="glass-strong animate-up" style={{ position: 'relative', zIndex: 10, width: '100%', maxWidth: '400px', margin: '16px', padding: '40px 36px' }}>
        
        {/* Logo */}
        <div style={{ textAlign: 'center', marginBottom: '36px' }}>
          <div style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'center', width: '52px', height: '52px', background: 'linear-gradient(135deg, #3b82f6, #6366f1)', borderRadius: '14px', marginBottom: '20px', boxShadow: '0 8px 24px rgba(59,130,246,0.35)' }}>
            <MonitorPlay size={24} color="#fff" />
          </div>
          <h1 style={{ fontSize: '20px', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '6px', letterSpacing: '-0.03em' }}>
            EduControl
          </h1>
          <p style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>
            Teacher & Administrator Portal
          </p>
        </div>

        {/* Form */}
        <form onSubmit={handleLogin} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          
          <div>
            <label style={{ display: 'block', fontSize: '12px', fontWeight: 500, color: 'var(--text-secondary)', marginBottom: '6px', letterSpacing: '0.02em' }}>
              USERNAME
            </label>
            <div className="input-wrapper">
              <User size={15} className="input-icon" />
              <input
                type="text"
                className="input input-with-icon"
                placeholder="Enter your username"
                value={username}
                onChange={e => setUsername(e.target.value)}
                required
              />
            </div>
          </div>

          <div>
            <label style={{ display: 'block', fontSize: '12px', fontWeight: 500, color: 'var(--text-secondary)', marginBottom: '6px', letterSpacing: '0.02em' }}>
              PASSWORD
            </label>
            <div className="input-wrapper">
              <Lock size={15} className="input-icon" />
              <input
                type="password"
                className="input input-with-icon"
                placeholder="••••••••"
                value={password}
                onChange={e => setPassword(e.target.value)}
                required
              />
            </div>
          </div>

          {error && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '10px 12px', background: 'rgba(220,38,38,0.08)', border: '1px solid rgba(220,38,38,0.2)', borderRadius: '8px', color: 'var(--red)', fontSize: '13px' }}>
              <AlertCircle size={15} /> {error}
            </div>
          )}

          <button
            type="submit"
            className="btn btn-primary"
            style={{ width: '100%', marginTop: '8px', padding: '12px', fontSize: '14px', fontWeight: 600, opacity: loading ? 0.7 : 1 }}
            disabled={loading}
          >
            {loading
              ? <><div className="spinner" style={{ width: 16, height: 16, borderWidth: 2 }} /> กำลังเข้าสู่ระบบ…</>
              : <> เข้าสู่ระบบ <ArrowRight size={16} /></>
            }
          </button>
        </form>

        <p style={{ textAlign: 'center', fontSize: '12px', color: 'var(--text-secondary)', marginTop: '24px' }}>
          นักเรียนเข้าสู่ระบบที่หน้าจอเครื่องของตนเอง
        </p>
      </div>
    </div>
  );
};

export default Login;
