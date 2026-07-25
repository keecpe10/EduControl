import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { AlertTriangle, HelpCircle, MessageSquare } from 'lucide-react';

type Tone = 'default' | 'danger';

interface ConfirmOptions {
  title: string;
  message?: string;
  confirmText?: string;
  cancelText?: string;
  tone?: Tone;
}

interface PromptOptions extends ConfirmOptions {
  placeholder?: string;
  defaultValue?: string;
}

interface DialogApi {
  confirm: (opts: ConfirmOptions) => Promise<boolean>;
  prompt: (opts: PromptOptions) => Promise<string | null>;
}

const DialogContext = createContext<DialogApi | null>(null);

export function useDialog(): DialogApi {
  const ctx = useContext(DialogContext);
  if (!ctx) throw new Error('useDialog ต้องอยู่ภายใน <DialogProvider>');
  return ctx;
}

interface DialogState {
  kind: 'confirm' | 'prompt';
  opts: PromptOptions;
  resolve: (value: boolean | string | null) => void;
}

export const DialogProvider = ({ children }: { children: React.ReactNode }) => {
  const [state, setState] = useState<DialogState | null>(null);
  const [value, setValue] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);
  const confirmBtnRef = useRef<HTMLButtonElement>(null);

  const confirm = useCallback((opts: ConfirmOptions) => {
    return new Promise<boolean>(resolve => {
      setValue('');
      setState({ kind: 'confirm', opts, resolve: v => resolve(!!v) });
    });
  }, []);

  const prompt = useCallback((opts: PromptOptions) => {
    return new Promise<string | null>(resolve => {
      setValue(opts.defaultValue || '');
      setState({ kind: 'prompt', opts, resolve: v => resolve(typeof v === 'string' ? v : null) });
    });
  }, []);

  const close = useCallback((result: boolean | string | null) => {
    setState(prev => {
      prev?.resolve(result);
      return null;
    });
  }, []);

  const onCancel = useCallback(() => close(state?.kind === 'prompt' ? null : false), [close, state]);

  const onConfirm = useCallback(() => {
    if (!state) return;
    if (state.kind === 'prompt') {
      const v = value.trim();
      if (!v) return; // ห้ามส่งค่าว่าง
      close(v);
    } else {
      close(true);
    }
  }, [state, value, close]);

  // โฟกัสอัตโนมัติ + คีย์ลัด Esc / Enter
  useEffect(() => {
    if (!state) return;
    const t = setTimeout(() => {
      if (state.kind === 'prompt') inputRef.current?.focus();
      else confirmBtnRef.current?.focus();
    }, 50);

    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.preventDefault(); onCancel(); }
      if (e.key === 'Enter' && state.kind === 'confirm') { e.preventDefault(); onConfirm(); }
    };
    window.addEventListener('keydown', onKey);
    return () => { clearTimeout(t); window.removeEventListener('keydown', onKey); };
  }, [state, onCancel, onConfirm]);

  const danger = state?.opts.tone === 'danger';
  const accent = danger ? 'var(--red)' : 'var(--blue)';
  const accentBg = danger ? 'rgba(220,38,38,0.1)' : 'var(--blue-dim)';

  return (
    <DialogContext.Provider value={{ confirm, prompt }}>
      {children}

      {state && (
        <div className="overlay" onClick={e => { if (e.target === e.currentTarget) onCancel(); }}>
          <div className="modal" style={{ maxWidth: '420px' }} role="dialog" aria-modal="true">
            <div style={{ padding: '26px 26px 20px' }}>
              {/* ไอคอน + หัวข้อ */}
              <div style={{ display: 'flex', gap: '14px', alignItems: 'flex-start' }}>
                <div style={{ width: '40px', height: '40px', borderRadius: '10px', background: accentBg, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                  {danger
                    ? <AlertTriangle size={19} color={accent} />
                    : state.kind === 'prompt'
                      ? <MessageSquare size={19} color={accent} />
                      : <HelpCircle size={19} color={accent} />}
                </div>
                <div style={{ flex: 1, paddingTop: '2px' }}>
                  <div style={{ fontSize: '15px', fontWeight: 600, color: 'var(--text-primary)', letterSpacing: '-0.01em' }}>
                    {state.opts.title}
                  </div>
                  {state.opts.message && (
                    <div style={{ fontSize: '13px', color: 'var(--text-secondary)', marginTop: '5px', lineHeight: 1.6, whiteSpace: 'pre-line' }}>
                      {state.opts.message}
                    </div>
                  )}
                </div>
              </div>

              {/* ช่องกรอก (เฉพาะ prompt) */}
              {state.kind === 'prompt' && (
                <input
                  ref={inputRef}
                  className="input"
                  style={{ marginTop: '16px' }}
                  placeholder={state.opts.placeholder}
                  value={value}
                  onChange={e => setValue(e.target.value)}
                  onKeyDown={e => {
                    if (e.key === 'Enter') { e.preventDefault(); onConfirm(); }
                  }}
                />
              )}
            </div>

            {/* ปุ่ม */}
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '8px', padding: '14px 22px', borderTop: '1px solid var(--border)', background: 'var(--bg-hover)' }}>
              <button className="btn btn-ghost btn-sm" onClick={onCancel}>
                {state.opts.cancelText || 'ยกเลิก'}
              </button>
              <button
                ref={confirmBtnRef}
                className={`btn btn-sm ${danger ? 'btn-danger' : 'btn-primary'}`}
                onClick={onConfirm}
                disabled={state.kind === 'prompt' && !value.trim()}
                style={state.kind === 'prompt' && !value.trim() ? { opacity: 0.5, cursor: 'not-allowed' } : undefined}
              >
                {state.opts.confirmText || 'ยืนยัน'}
              </button>
            </div>
          </div>
        </div>
      )}
    </DialogContext.Provider>
  );
};

export default DialogProvider;
