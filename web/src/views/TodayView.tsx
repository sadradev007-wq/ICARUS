import React, { useState } from 'react';
import { ArrowLeft, CheckCircle2, Clock, HeartPulse, Landmark, ListChecks, Plus } from 'lucide-react';
import { apiJson } from '../api';
import { IcarusLogo } from '../components/BrandLogos';
import { LifeDomain, SystemState, TaskItem, WorkspaceSection } from '../types';

interface Props {
  sysState: SystemState | null;
  tasks: TaskItem[];
  onNavigate: (sec: WorkspaceSection, domain?: LifeDomain) => void;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string) => void;
}

const fmtTomanShort = (val?: number) => {
  if (!val) return '۰ تومان';
  if (Math.abs(val) >= 1_000_000) {
    return `${Math.round(val / 1_000_000).toLocaleString('fa-IR')} میلیون تومان`;
  }
  return `${Math.round(val).toLocaleString('fa-IR')} تومان`;
};

export const TodayView: React.FC<Props> = ({ sysState, tasks, onNavigate, onRefresh, onNotify }) => {
  const [quickText, setQuickText] = useState('');
  const [busy, setBusy] = useState(false);

  const openTasks = tasks.filter((t) => t.status !== 'completed' && t.status !== 'archived');
  const priorityTasks = openTasks.slice(0, 6);
  const pulse = sysState?.life_pulse;

  const handleQuickCapture = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickText.trim() || busy) return;
    setBusy(true);
    try {
      await apiJson('/api/tasks', {
        method: 'POST',
        body: JSON.stringify({
          title: quickText.trim(),
          priority: 'high',
          local_only: true,
        }),
      });
      setQuickText('');
      await onRefresh();
      onNotify('در لیست کارهای امروز ثبت شد.');
    } finally {
      setBusy(false);
    }
  };

  const completeTask = async (id: string) => {
    await apiJson(`/api/tasks/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status: 'completed' }),
    });
    await onRefresh();
    onNotify('کار انجام شد.');
  };

  const snoozeTask = async (id: string) => {
    await apiJson(`/api/tasks/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ snooze_days: 1 }),
    });
    await onRefresh();
    onNotify('به فردا منتقل شد.');
  };

  return (
    <div className="page-container">
      <header className="page-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
          <IcarusLogo size={44} />
          <div>
            <h1 className="page-title">میز کار امروز</h1>
            <p className="page-subtitle">
              {sysState?.today
                ? `${sysState.today.weekday_fa}، ${sysState.today.jd} ${sysState.today.jm_name} ${sysState.today.jy}`
                : 'نمای کلی کارها و بخش‌های زندگی امروز'}
              {sysState?.today?.occasion ? ` • ${sysState.today.occasion}` : ''}
            </p>
          </div>
        </div>
        <div className="header-actions">
          <button className="btn btn-primary" onClick={() => onNavigate('assistant')}>
            گفتگو با دستیار هوشمند
          </button>
        </div>
      </header>

      {/* 3 Calm Summary Cards */}
      <div className="stat-grid">
        <div className="stat-card" style={{ cursor: 'pointer' }} onClick={() => onNavigate('planner')}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span className="stat-label">کارهای باز</span>
            <ListChecks size={17} color="var(--accent)" />
          </div>
          <div className="stat-value">{openTasks.length.toLocaleString('fa-IR')} مورد</div>
          <div className="stat-hint">
            {sysState?.next_action?.task
              ? `اولویت اول: ${sysState.next_action.task.title.slice(0, 38)}`
              : 'همه کارها منظم هستند'}
          </div>
        </div>

        <div className="stat-card" style={{ cursor: 'pointer' }} onClick={() => onNavigate('life', 'health')}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span className="stat-label">بخش‌های زندگی • سلامت</span>
            <HeartPulse size={17} color="var(--emerald)" />
          </div>
          <div className="stat-value">{pulse ? `${pulse.readiness_score} از ۱۰۰` : '—'}</div>
          <div className="stat-hint">
            {pulse ? `خواب: ${pulse.sleep_hours} ساعت • آب: ${pulse.water_ml} میلی‌لیتر` : 'مشاهده سلامت و ورزش'}
          </div>
        </div>

        <div className="stat-card" style={{ cursor: 'pointer' }} onClick={() => onNavigate('life', 'finance')}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span className="stat-label">بخش‌های زندگی • امور مالی</span>
            <Landmark size={17} color="var(--amber)" />
          </div>
          <div className="stat-value">{fmtTomanShort(pulse?.net_worth_irt)}</div>
          <div className="stat-hint">
            {pulse ? `پس‌انداز ماه: ${pulse.savings_rate_pct}٪ • ذخیره اضطراری: ${pulse.runway_months} ماه` : 'مشاهده امور مالی'}
          </div>
        </div>
      </div>

      {/* Clean Quick Capture */}
      <form onSubmit={handleQuickCapture} className="panel" style={{ padding: '0.95rem 1.15rem' }}>
        <div style={{ display: 'flex', gap: '0.6rem', alignItems: 'center' }}>
          <input
            className="input"
            placeholder="کار جدید یا یادآوری امروز را بنویسید (مثلاً: تماس با پزشک ساعت ۵ عصر)..."
            value={quickText}
            onChange={(e) => setQuickText(e.target.value)}
          />
          <button type="submit" className="btn btn-primary" disabled={busy}>
            <Plus size={16} /> افزودن
          </button>
        </div>
      </form>

      {/* Priority Tasks & Quick Shortcuts */}
      <div className="grid-2">
        <section className="panel">
          <div className="panel-header">
            <h2 className="panel-title">اولویت‌های امروز</h2>
            <button className="btn btn-ghost btn-sm" onClick={() => onNavigate('planner')}>
              همه کارها <ArrowLeft size={14} />
            </button>
          </div>

          {priorityTasks.length === 0 ? (
            <div className="empty-state">هیچ کار بازی برای امروز ثبت نشده است.</div>
          ) : (
            <div className="list-stack">
              {priorityTasks.map((t) => (
                <div key={t.id} className="list-row">
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.18rem', minWidth: 0 }}>
                    <span style={{ fontWeight: 600 }}>{t.title}</span>
                    <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center', flexWrap: 'wrap' }}>
                      <span
                        className={`pill ${
                          t.priority === 'critical'
                            ? 'pill-red'
                            : t.priority === 'high'
                            ? 'pill-amber'
                            : 'pill'
                        }`}
                      >
                        {t.priority === 'critical' ? 'فوری' : t.priority === 'high' ? 'مهم' : 'عادی'}
                      </span>
                      {t.due_jalali && <span className="stat-hint">{t.due_jalali}</span>}
                    </div>
                  </div>
                  <div style={{ display: 'flex', gap: '0.35rem', flexShrink: 0 }}>
                    <button className="btn btn-sm" onClick={() => snoozeTask(t.id)} title="انتقال به فردا">
                      <Clock size={14} /> فردا
                    </button>
                    <button className="btn btn-sm btn-emerald" onClick={() => completeTask(t.id)}>
                      <CheckCircle2 size={14} /> انجام شد
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="panel">
          <div className="panel-header">
            <h2 className="panel-title">دسترسی سریع</h2>
          </div>
          <div className="list-stack">
            <div className="list-row" style={{ cursor: 'pointer' }} onClick={() => onNavigate('life', 'health')}>
              <div>
                <div style={{ fontWeight: 600 }}>بخش‌های زندگی • سلامت و ورزش</div>
                <div className="stat-hint">ثبت خواب، برنامه تمرینی، تغذیه و آزمایش خون</div>
              </div>
              <ArrowLeft size={16} color="var(--text-muted)" />
            </div>

            <div className="list-row" style={{ cursor: 'pointer' }} onClick={() => onNavigate('life', 'finance')}>
              <div>
                <div style={{ fontWeight: 600 }}>بخش‌های زندگی • امور مالی و دارایی</div>
                <div className="stat-hint">ثبت با پیامک بانکی، بودجه، سرمایه‌گذاری و آینده‌نگری</div>
              </div>
              <ArrowLeft size={16} color="var(--text-muted)" />
            </div>

            <div className="list-row" style={{ cursor: 'pointer' }} onClick={() => onNavigate('planner')}>
              <div>
                <div style={{ fontWeight: 600 }}>تقویم شمسی و زمان‌بندی روزانه</div>
                <div className="stat-hint">نمای ماهانه تقویم جلالی، مناسبت‌ها و تایمر تمرکز</div>
              </div>
              <ArrowLeft size={16} color="var(--text-muted)" />
            </div>

            <div className="list-row" style={{ cursor: 'pointer' }} onClick={() => onNavigate('notes')}>
              <div>
                <div style={{ fontWeight: 600 }}>دفترچه یادداشت‌ها و اسناد شخصی</div>
                <div className="stat-hint">جست‌وجوی سریع در یادداشت‌ها و نکات ذخیره‌شده</div>
              </div>
              <ArrowLeft size={16} color="var(--text-muted)" />
            </div>
          </div>
        </section>
      </div>
    </div>
  );
};
