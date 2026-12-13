import React, { useEffect, useState } from 'react';
import { CheckCircle2, ChevronLeft, ChevronRight, Clock, Download, Pause, Play, Plus, RefreshCw, RotateCcw, ShieldAlert } from 'lucide-react';
import { apiJson } from '../api';
import { ExecutionEvent, TaskApiSnapshot, TaskItem } from '../types';

interface Props {
  tasks: TaskItem[];
  onRefresh: () => Promise<void>;
  onNotify: (msg: string) => void;
}

const WEEKDAYS_FA = ['شنبه', 'یکشنبه', 'دوشنبه', 'سه‌شنبه', 'چهارشنبه', 'پنجشنبه', 'جمعه'];

export const PlannerView: React.FC<Props> = ({ tasks, onRefresh, onNotify }) => {
  const [mode, setMode] = useState<'tasks' | 'calendar' | 'focus'>('tasks');
  const [filter, setFilter] = useState<'open' | 'important' | 'done'>('open');
  const [showAddTask, setShowAddTask] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newPriority, setNewPriority] = useState<'critical' | 'high' | 'normal' | 'low'>('normal');

  const [pendingExecutionEvents, setPendingExecutionEvents] = useState<ExecutionEvent[]>([]);
  const [eventsLoading, setEventsLoading] = useState(false);
  const [eventsError, setEventsError] = useState<string | null>(null);

  const loadPendingExecutionEvents = async () => {
    setEventsLoading(true);
    setEventsError(null);
    try {
      const snapshot = await apiJson<TaskApiSnapshot>('/api/v2/tasks');
      setPendingExecutionEvents(snapshot.pending_execution_events || []);
    } catch (error) {
      setEventsError(error instanceof Error ? error.message : 'دریافت پیشنهادهای اجرا ناموفق بود.');
    } finally {
      setEventsLoading(false);
    }
  };


  // Calendar state
  const [jy, setJy] = useState<number | null>(null);
  const [jm, setJm] = useState<number | null>(null);
  const [grid, setGrid] = useState<any>(null);
  const [events, setEvents] = useState<any[]>([]);
  const [eventTitle, setEventTitle] = useState('');
  const [eventDateIso, setEventDateIso] = useState('');

  // Focus Pomodoro state
  const [secondsLeft, setSecondsLeft] = useState(25 * 60);
  const [running, setRunning] = useState(false);

  const loadCalendar = async (y?: number, m?: number) => {
    const q = y && m ? `?jy=${y}&jm=${m}` : '';
    const res = await apiJson<any>(`/api/calendar/month${q}`);
    setGrid(res.grid);
    setEvents(res.events || []);
    setJy(res.grid.jy);
    setJm(res.grid.jm);
    if (!eventDateIso && res.grid.days?.length) {
      const todayCell = res.grid.days.find((d: any) => d.is_today) || res.grid.days[0];
      setEventDateIso(todayCell.iso_date);
    }
  };

  useEffect(() => {
    void loadPendingExecutionEvents();
  }, []);

  useEffect(() => {
    if (mode === 'calendar' && !grid) {
      loadCalendar();
    }
  }, [mode]);

  useEffect(() => {
    if (!running) return;
    const id = window.setInterval(() => {
      setSecondsLeft((s) => {
        if (s <= 1) {
          setRunning(false);
          onNotify('نوبت تمرکز ۲۵ دقیقه‌ای به پایان رسید.');
          return 25 * 60;
        }
        return s - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [running, onNotify]);

  const shiftMonth = (delta: number) => {
    if (!jy || !jm) return;
    let ny = jy;
    let nm = jm + delta;
    if (nm > 12) {
      nm = 1;
      ny += 1;
    } else if (nm < 1) {
      nm = 12;
      ny -= 1;
    }
    loadCalendar(ny, nm);
  };

  const filteredTasks = tasks.filter((t) => {
    if (filter === 'done') return t.status === 'completed';
    if (filter === 'important') return t.status !== 'completed' && (t.priority === 'critical' || t.priority === 'high');
    return t.status !== 'completed' && t.status !== 'archived';
  });

  const createTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    await apiJson('/api/tasks', {
      method: 'POST',
      body: JSON.stringify({ title: newTitle.trim(), priority: newPriority, local_only: true }),
    });
    setNewTitle('');
    setShowAddTask(false);
    await onRefresh();
    onNotify('کار جدید ثبت شد.');
  };

  const mm = String(Math.floor(secondsLeft / 60)).padStart(2, '0');
  const ss = String(secondsLeft % 60).padStart(2, '0');

  return (
    <div className="page-container">
      <header className="page-header">
        <div>
          <h1 className="page-title">کارها و تقویم</h1>
          <p className="page-subtitle">مدیریت یکپارچه کارهای روزانه، تقویم شمسی و زمان تمرکز</p>
        </div>
        <div className="header-actions">
          {mode === 'tasks' && (
            <button className="btn btn-primary" onClick={() => setShowAddTask((s) => !s)}>
              <Plus size={15} /> کار جدید
            </button>
          )}
          {mode === 'calendar' && (
            <a href="/api/calendar/export.ics" download className="btn btn-sm">
              <Download size={14} /> دریافت فایل تقویم (.ics)
            </a>
          )}
        </div>
      </header>

      <div className="seg-tabs">
        <button className={`seg-tab ${mode === 'tasks' ? 'active' : ''}`} onClick={() => setMode('tasks')}>
          لیست کارها
        </button>
        <button className={`seg-tab ${mode === 'calendar' ? 'active' : ''}`} onClick={() => setMode('calendar')}>
          تقویم ماهانه شمسی
        </button>
        <button className={`seg-tab ${mode === 'focus' ? 'active' : ''}`} onClick={() => setMode('focus')}>
          تایمر تمرکز
        </button>
      </div>

      {/* 1. Tasks Mode */}
      {mode === 'tasks' && (
        <>
          {showAddTask && (
            <form onSubmit={createTask} className="panel">
              <div className="form-grid" style={{ alignItems: 'end' }}>
                <div className="field" style={{ gridColumn: 'span 2' }}>
                  <label className="field-label">عنوان کار</label>
                  <input
                    className="input"
                    placeholder="چه کاری باید انجام شود؟"
                    value={newTitle}
                    onChange={(e) => setNewTitle(e.target.value)}
                    autoFocus
                  />
                </div>
                <div className="field">
                  <label className="field-label">اهمیت</label>
                  <select className="select" value={newPriority} onChange={(e) => setNewPriority(e.target.value as any)}>
                    <option value="critical">فوری</option>
                    <option value="high">مهم</option>
                    <option value="normal">عادی</option>
                    <option value="low">کم‌اهمیت</option>
                  </select>
                </div>
                <button type="submit" className="btn btn-primary">
                  ذخیره کار
                </button>
              </div>
            </form>
          )}


          <section className="panel" aria-labelledby="harness-events-title" style={{ marginBottom: '1rem' }}>
            <div className="panel-header">
              <div>
                <h2 id="harness-events-title" style={{ margin: 0, fontSize: '1rem' }}>
                  پیشنهادهای اجرای Coding Harness
                </h2>
                <span className="stat-hint">
                  {pendingExecutionEvents.length.toLocaleString('fa-IR')} پیشنهاد در انتظار بررسی
                </span>
              </div>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => void loadPendingExecutionEvents()}
                disabled={eventsLoading}
                aria-label="تازه‌سازی پیشنهادهای اجرای هارنس"
              >
                <RefreshCw size={14} /> تازه‌سازی
              </button>
            </div>
            {eventsLoading && <div className="empty-state">در حال دریافت پیشنهادها...</div>}
            {eventsError && <div className="empty-state" role="alert">دریافت پیشنهادها ممکن نشد: {eventsError}</div>}
            {!eventsLoading && !eventsError && pendingExecutionEvents.length === 0 && (
              <div className="empty-state">پیشنهاد اجرای در انتظاری وجود ندارد.</div>
            )}
            {!eventsLoading && !eventsError && pendingExecutionEvents.length > 0 && (
              <div className="list-stack">
                {pendingExecutionEvents.map((event) => {
                  const task = tasks.find((item) => item.id === event.task_id);
                  return (
                    <article key={event.event_id} className="list-row">
                      <div style={{ minWidth: 0, display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                        <strong>{task?.title || `کار ${event.task_id}`}</strong>
                        <span className="stat-hint">
                          {event.run_status === 'completed' ? 'اجرای کامل' : 'توقف در سقف گام‌ها'}
                          {' · '}
                          پیشنهاد وضعیت: {event.proposed_status === 'completed' ? 'انجام‌شده' : 'در حال انجام'}
                        </span>
                        <p style={{ margin: 0, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{event.summary}</p>
                        <span className="stat-hint ltr-num">{event.created_at}</span>
                      </div>
                      <span className="pill pill-amber" style={{ flexShrink: 0 }}>
                        <ShieldAlert size={12} /> نیازمند بررسی
                      </span>
                    </article>
                  );
                })}
              </div>
            )}
            <p className="stat-hint" style={{ marginBottom: 0 }}>
              این پیشنهادها فقط گزارش اجرای هارنس هستند و تا زمان تصمیم مستقل کاربر، وضعیت هیچ کاری را تغییر نمی‌دهند.
            </p>
          </section>

          <div className="panel">
            <div className="panel-header">
              <div style={{ display: 'flex', gap: '0.4rem' }}>
                <button className={`btn btn-sm ${filter === 'open' ? 'btn-primary' : 'btn-ghost'}`} onClick={() => setFilter('open')}>
                  کارهای باز
                </button>
                <button className={`btn btn-sm ${filter === 'important' ? 'btn-primary' : 'btn-ghost'}`} onClick={() => setFilter('important')}>
                  فوری و مهم
                </button>
                <button className={`btn btn-sm ${filter === 'done' ? 'btn-primary' : 'btn-ghost'}`} onClick={() => setFilter('done')}>
                  انجام‌شده
                </button>
              </div>
              <span className="stat-hint">{filteredTasks.length.toLocaleString('fa-IR')} مورد</span>
            </div>

            {filteredTasks.length === 0 ? (
              <div className="empty-state">موردی در این فهرست وجود ندارد.</div>
            ) : (
              <div className="list-stack">
                {filteredTasks.map((t) => (
                  <div key={t.id} className="list-row">
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                      <span
                        style={{
                          fontWeight: 600,
                          textDecoration: t.status === 'completed' ? 'line-through' : 'none',
                          color: t.status === 'completed' ? 'var(--text-muted)' : 'var(--text-primary)',
                        }}
                      >
                        {t.title}
                      </span>
                      <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                        <span
                          className={`pill ${
                            t.priority === 'critical' ? 'pill-red' : t.priority === 'high' ? 'pill-amber' : ''
                          }`}
                        >
                          {t.priority === 'critical' ? 'فوری' : t.priority === 'high' ? 'مهم' : 'عادی'}
                        </span>
                        {t.due_jalali && <span className="stat-hint">{t.due_jalali}</span>}
                      </div>
                    </div>

                    {t.status !== 'completed' && (
                      <div style={{ display: 'flex', gap: '0.35rem' }}>
                        <button
                          className="btn btn-sm"
                          onClick={async () => {
                            await apiJson(`/api/tasks/${t.id}`, {
                              method: 'PATCH',
                              body: JSON.stringify({ snooze_days: 1 }),
                            });
                            await onRefresh();
                            onNotify('به فردا موکول شد.');
                          }}
                        >
                          <Clock size={14} /> فردا
                        </button>
                        <button
                          className="btn btn-sm btn-emerald"
                          onClick={async () => {
                            await apiJson(`/api/tasks/${t.id}`, {
                              method: 'PATCH',
                              body: JSON.stringify({ status: 'completed' }),
                            });
                            await onRefresh();
                            onNotify('کار تکمیل شد.');
                          }}
                        >
                          <CheckCircle2 size={14} /> انجام شد
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}

      {/* 2. Jalali Calendar Mode */}
      {mode === 'calendar' && (
        <div className="panel">
          <div className="panel-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <button className="btn btn-sm" onClick={() => shiftMonth(-1)}>
                <ChevronRight size={15} /> ماه قبل
              </button>
              <strong style={{ fontSize: '1rem', padding: '0 0.5rem' }}>
                {grid ? `${grid.jm_name} ${grid.jy}` : 'در حال بارگذاری...'}
              </strong>
              <button className="btn btn-sm" onClick={() => shiftMonth(1)}>
                ماه بعد <ChevronLeft size={15} />
              </button>
            </div>

            <button
              className="btn btn-sm"
              onClick={async () => {
                const res = await apiJson<any>('/api/calendar/time-block', { method: 'POST' });
                await loadCalendar(jy || undefined, jm || undefined);
                onNotify(`${res.scheduled_count} نوبت کاری در تقویم امروز تنظیم شد.`);
              }}
            >
              چیدمان خودکار برنامه امروز
            </button>
          </div>

          {grid && (
            <>
              <div className="calendar-grid" style={{ marginBottom: '0.2rem' }}>
                {WEEKDAYS_FA.map((w) => (
                  <div key={w} style={{ textAlign: 'center', fontSize: '0.76rem', color: 'var(--text-muted)', fontWeight: 700 }}>
                    {w}
                  </div>
                ))}
              </div>
              <div className="calendar-grid">
                {Array.from({ length: grid.first_weekday_offset || 0 }).map((_, idx) => (
                  <div key={`pad-${idx}`} />
                ))}
                {(grid.days || []).map((d: any) => (
                  <div
                    key={d.iso_date}
                    className={`calendar-cell ${d.is_today ? 'today' : ''} ${d.is_holiday ? 'holiday' : ''}`}
                    onClick={() => setEventDateIso(d.iso_date)}
                    style={{ cursor: 'pointer' }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span className="cal-day-num">{d.jd}</span>
                      <span className="ltr-num" style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>
                        {d.iso_date.slice(8)}
                      </span>
                    </div>
                    {d.occasion && (
                      <div style={{ fontSize: '0.66rem', color: 'var(--text-secondary)', lineHeight: 1.35 }}>
                        {d.occasion}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </>
          )}

          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!eventTitle.trim() || !eventDateIso) return;
              await apiJson('/api/calendar/events', {
                method: 'POST',
                body: JSON.stringify({
                  title: eventTitle.trim(),
                  start_at: `${eventDateIso}T10:00:00Z`,
                  end_at: `${eventDateIso}T11:00:00Z`,
                }),
              });
              setEventTitle('');
              await loadCalendar(jy || undefined, jm || undefined);
              onNotify('رویداد جدید در تقویم ثبت شد.');
            }}
            style={{ display: 'flex', gap: '0.5rem', marginTop: '0.5rem', flexWrap: 'wrap' }}
          >
            <input
              className="input"
              style={{ flex: 1, minWidth: 220 }}
              placeholder="عنوان قرار ملاقات یا رویداد..."
              value={eventTitle}
              onChange={(e) => setEventTitle(e.target.value)}
            />
            <input
              type="date"
              className="input ltr-num"
              style={{ width: 165 }}
              value={eventDateIso}
              onChange={(e) => setEventDateIso(e.target.value)}
            />
            <button type="submit" className="btn btn-primary">
              ثبت رویداد
            </button>
          </form>

          {events.length > 0 && (
            <div className="list-stack">
              {events.slice(0, 6).map((ev: any) => (
                <div key={ev.id} className="list-row">
                  <span style={{ fontWeight: 600 }}>{ev.title}</span>
                  <span className="stat-hint ltr-num">{String(ev.start_at).slice(0, 10)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* 3. Calm Focus Timer */}
      {mode === 'focus' && (
        <div className="panel" style={{ alignItems: 'center', padding: '2.5rem 1.5rem', textAlign: 'center' }}>
          <span className="pill pill-blue">نوبت تمرکز عمیق ۲۵ دقیقه‌ای</span>
          <div className="ltr-num" style={{ fontSize: '3.6rem', fontWeight: 800, letterSpacing: '0.04em', margin: '0.5rem 0' }}>
            {mm}:{ss}
          </div>
          <p className="panel-desc" style={{ maxWidth: 420 }}>
            در طول این بازه اعلان‌ها را کنار بگذارید و فقط روی یک کار اصلی تمرکز کنید.
          </p>
          <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.5rem' }}>
            <button className="btn btn-primary" onClick={() => setRunning((r) => !r)}>
              {running ? <Pause size={15} /> : <Play size={15} />}
              {running ? 'توقف موقت' : 'شروع تمرکز'}
            </button>
            <button
              className="btn"
              onClick={() => {
                setRunning(false);
                setSecondsLeft(25 * 60);
              }}
            >
              <RotateCcw size={15} /> بازنشانی
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
