import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Clock,
  Lock,
  PanelLeftClose,
  PanelLeftOpen,
  Play,
  Plus,
  Sparkles,
  Timer,
  Zap,
} from 'lucide-react';
import { apiJson } from '../api';
import { TaskItem } from '../types';

interface Props {
  collapsed: boolean;
  onToggle: () => void;
  tasks: TaskItem[];
  nextAction?: { task: TaskItem; reason: string } | null;
  onRefresh: () => void;
  onNotify: (msg: string) => void;
}

const PRIORITY_LABELS: Record<string, string> = {
  critical: 'بحرانی',
  high: 'بالا',
  normal: 'معمولی',
  low: 'پایین',
};

export const LeftTaskDrawer: React.FC<Props> = ({
  collapsed,
  onToggle,
  tasks,
  nextAction,
  onRefresh,
  onNotify,
}) => {
  const [newTitle, setNewTitle] = useState('');
  const [newPriority, setNewPriority] = useState<'critical' | 'high' | 'normal' | 'low'>('high');
  const [localOnly, setLocalOnly] = useState(false);
  const [delegatingId, setDelegatingId] = useState<string | null>(null);

  // Built-in Pomodoro Focus Timer (25:00)
  const [secondsLeft, setSecondsLeft] = useState(25 * 60);
  const [timerRunning, setTimerRunning] = useState(false);
  const [focusTaskTitle, setFocusTaskTitle] = useState<string>('');

  useEffect(() => {
    if (!timerRunning) return;
    const id = window.setInterval(() => {
      setSecondsLeft((prev) => {
        if (prev <= 1) {
          setTimerRunning(false);
          onNotify('🎯 جلسهٔ تمرکز عمیق (Pomodoro) با موفقیت تکمیل شد!');
          return 25 * 60;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [timerRunning, onNotify]);

  const activeTasks = tasks.filter((t) => t.status !== 'completed' && t.status !== 'archived');

  if (collapsed) {
    return (
      <aside className="left-drawer collapsed" aria-label="پنل وظایف بسته">
        <button className="btn btn-xs" onClick={onToggle} title="باز کردن پنل کارها">
          <PanelLeftOpen size={16} />
        </button>
        <div
          style={{
            marginTop: '0.8rem',
            background: 'rgba(56,189,248,0.2)',
            color: 'var(--accent)',
            borderRadius: '999px',
            padding: '0.2rem 0.45rem',
            fontSize: '0.75rem',
            fontWeight: 700,
          }}
          title="کارهای فعال"
        >
          {activeTasks.length}
        </div>
      </aside>
    );
  }

  const handleQuickAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    await apiJson('/api/tasks', {
      method: 'POST',
      body: JSON.stringify({
        title: newTitle.trim(),
        priority: newPriority,
        local_only: localOnly,
      }),
    });
    setNewTitle('');
    onRefresh();
    onNotify('کار جدید در موتور واحد ثبت شد.');
  };

  const handleComplete = async (id: string) => {
    await apiJson(`/api/tasks/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status: 'completed' }),
    });
    onRefresh();
    onNotify('✅ کار تکمیل شد و گراف وابستگی بروزرسانی گردید.');
  };

  const handleSnooze = async (id: string) => {
    await apiJson(`/api/tasks/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ snooze_days: 1 }),
    });
    onRefresh();
    onNotify('⏳ کار به فردا منتقل شد.');
  };

  const handleDelegate = async (t: TaskItem) => {
    setDelegatingId(t.id);
    try {
      await apiJson(`/api/tasks/${t.id}/delegate`, { method: 'POST' });
      onRefresh();
      onNotify(`⚡ لشکر ایجنت‌های ایکاروس روی «${t.title.slice(0, 35)}» اجرا شد!`);
    } finally {
      setDelegatingId(null);
    }
  };

  const mm = String(Math.floor(secondsLeft / 60)).padStart(2, '0');
  const ss = String(secondsLeft % 60).padStart(2, '0');

  return (
    <aside className="left-drawer" aria-label="پنل دائمی همراه وظایف">
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '0.75rem 0.9rem',
          borderBottom: '1px solid var(--border-subtle)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontWeight: 700, fontSize: '0.9rem' }}>
          <Sparkles size={16} color="var(--accent)" />
          <span>همراه وظایف سراسری</span>
          <span className="badge badge-normal">{activeTasks.length}</span>
        </div>
        <button className="btn btn-xs" onClick={onToggle} title="جمع کردن پنل چپ">
          <PanelLeftClose size={15} />
        </button>
      </div>

      {/* Pomodoro Deep Work Bar */}
      <div
        style={{
          margin: '0.65rem 0.75rem 0',
          padding: '0.55rem 0.7rem',
          borderRadius: '9px',
          background: 'rgba(99, 102, 241, 0.12)',
          border: '1px solid rgba(99, 102, 241, 0.3)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.78rem' }}>
          <Timer size={15} color="#818cf8" />
          <span style={{ fontWeight: 600 }}>{focusTaskTitle ? focusTaskTitle.slice(0, 18) + '…' : 'تایمر کار عمیق'}</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          <span className="ltr-code" style={{ fontWeight: 700 }}>
            {mm}:{ss}
          </span>
          <button
            className="btn btn-xs"
            onClick={() => setTimerRunning((r) => !r)}
            title={timerRunning ? 'توقف تایمر' : 'شروع تمرکز ۲۵ دقیقه‌ای'}
          >
            <Play size={12} />
            {timerRunning ? 'توقف' : 'شروع'}
          </button>
        </div>
      </div>

      {/* Quick Add Task */}
      <form onSubmit={handleQuickAdd} style={{ padding: '0.65rem 0.75rem', borderBottom: '1px solid var(--border-subtle)' }}>
        <div style={{ display: 'flex', gap: '0.35rem' }}>
          <input
            className="input"
            placeholder="ثبت کار سریع (مثلاً: دیباگ روتر فردا)..."
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
          />
          <button type="submit" className="btn btn-primary btn-xs" title="افزودن سریع">
            <Plus size={15} />
          </button>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: '0.4rem', fontSize: '0.74rem' }}>
          <select
            className="select"
            style={{ width: 'auto', padding: '0.2rem 0.45rem', fontSize: '0.74rem' }}
            value={newPriority}
            onChange={(e) => setNewPriority(e.target.value as any)}
          >
            <option value="critical">اولویت: بحرانی</option>
            <option value="high">اولویت: بالا</option>
            <option value="normal">اولویت: معمولی</option>
            <option value="low">اولویت: پایین</option>
          </select>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', cursor: 'pointer', color: 'var(--text-muted)' }}>
            <input type="checkbox" checked={localOnly} onChange={(e) => setLocalOnly(e.target.checked)} />
            <Lock size={12} /> فقط لوکال
          </label>
        </div>
      </form>

      {/* Scrollable Tasks List */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '0.7rem 0.75rem', display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
        {nextAction && (
          <div
            style={{
              padding: '0.7rem',
              borderRadius: '10px',
              background: 'linear-gradient(135deg, rgba(56,189,248,0.15), rgba(99,102,241,0.12))',
              border: '1px solid var(--border-strong)',
            }}
          >
            <div style={{ fontSize: '0.72rem', color: 'var(--accent)', fontWeight: 700, marginBottom: '0.25rem' }}>
              🎯 اکنون انجام بده (پیشنهاد هوشمند)
            </div>
            <div style={{ fontSize: '0.84rem', fontWeight: 600 }}>{nextAction.task.title}</div>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>{nextAction.reason}</div>
          </div>
        )}

        {activeTasks.length === 0 ? (
          <div style={{ textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.82rem', padding: '1.5rem 0' }}>
            هیچ کار فعالی در صف نیست.
          </div>
        ) : (
          activeTasks.map((t) => (
            <div key={t.id} className="card-elevated" style={{ padding: '0.65rem' }}>
              <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '0.4rem' }}>
                <span style={{ fontSize: '0.83rem', fontWeight: 600, lineHeight: 1.45 }}>
                  {t.local_only && '🔒 '}
                  {t.title}
                </span>
                <span className={`badge badge-${t.priority}`}>{PRIORITY_LABELS[t.priority] || t.priority}</span>
              </div>

              {t.due_jalali && (
                <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '0.3rem', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                  <Clock size={11} /> {t.due_jalali}
                </div>
              )}

              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem', marginTop: '0.5rem' }}>
                <button className="btn btn-xs" onClick={() => handleComplete(t.id)} title="تکمیل کار">
                  <CheckCircle2 size={12} color="var(--success)" /> انجام شد
                </button>
                <button className="btn btn-xs" onClick={() => handleSnooze(t.id)} title="تعویق به فردا">
                  تعویق
                </button>
                <button
                  className="btn btn-xs"
                  onClick={() => {
                    setFocusTaskTitle(t.title);
                    setSecondsLeft(25 * 60);
                    setTimerRunning(true);
                  }}
                >
                  تمرکز
                </button>
                <button
                  className="btn btn-primary btn-xs"
                  disabled={delegatingId === t.id}
                  onClick={() => handleDelegate(t)}
                  title="واگذاری اجرای این کار به لشکر ایجنت‌های ایکاروس"
                >
                  <Zap size={12} />
                  {delegatingId === t.id ? 'در حال اجرا...' : 'بسپار به ایکاروس'}
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </aside>
  );
};
