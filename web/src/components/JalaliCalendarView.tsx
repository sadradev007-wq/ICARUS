import React, { useEffect, useState } from 'react';
import { CalendarDays, ChevronLeft, ChevronRight, Download, Moon, RefreshCw, Sparkles } from 'lucide-react';
import { apiJson } from '../api';

interface Props {
  onRefreshShell: () => void;
  onNotify: (msg: string) => void;
}

const WEEKDAYS_FA = ['شنبه', 'یکشنبه', 'دوشنبه', 'سه‌شنبه', 'چهارشنبه', 'پنجشنبه', 'جمعه'];

export const JalaliCalendarView: React.FC<Props> = ({ onRefreshShell, onNotify }) => {
  const [jy, setJy] = useState<number | null>(null);
  const [jm, setJm] = useState<number | null>(null);
  const [grid, setGrid] = useState<any>(null);
  const [events, setEvents] = useState<any[]>([]);
  const [advisorWarning, setAdvisorWarning] = useState<string | null>(null);
  const [gcalToken, setGcalToken] = useState('');
  const [newTitle, setNewTitle] = useState('');
  const [newDateIso, setNewDateIso] = useState('');

  const loadMonth = async (targetY?: number, targetM?: number) => {
    const q = targetY && targetM ? `?jy=${targetY}&jm=${targetM}` : '';
    const res = await apiJson(`/api/calendar/month${q}`);
    setGrid(res.grid);
    setEvents(res.events || []);
    setJy(res.grid.jy);
    setJm(res.grid.jm);
    if (!newDateIso && res.grid.days?.length) {
      setNewDateIso(res.grid.days[0].iso_date);
    }
  };

  useEffect(() => {
    loadMonth();
  }, []);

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
    loadMonth(ny, nm);
  };

  const handleAutoTimeBlock = async () => {
    const res = await apiJson('/api/calendar/time-block', { method: 'POST' });
    setAdvisorWarning(res.critical_advisor_warning || null);
    await loadMonth(jy || undefined, jm || undefined);
    onRefreshShell();
    onNotify(`🎯 ${res.scheduled_count} بلوک تمرکز خودکار در وقت‌های آزاد امروز چیده شد!`);
  };

  const handleNightlyReview = async () => {
    const res = await apiJson('/api/calendar/nightly-review', { method: 'POST' });
    await loadMonth(jy || undefined, jm || undefined);
    onRefreshShell();
    onNotify(`🌙 مرور شبانه: ${res.rescheduled_count} کار ناتمام به ${res.new_target_jalali} منتقل شد.`);
  };

  const handleGoogleSync = async () => {
    const res = await apiJson('/api/calendar/google-sync', {
      method: 'POST',
      body: JSON.stringify({ access_token: gcalToken || null }),
    });
    if (res.ok) {
      await loadMonth(jy || undefined, jm || undefined);
      onNotify(`✅ همگام‌سازی با تقویم گوگل انجام شد (${res.pulled_events} رویداد جدید).`);
    } else {
      onNotify(res.message || res.reason || res.error || 'خطا در اتصال به تقویم گوگل');
    }
  };

  const handleAddEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim() || !newDateIso) return;
    await apiJson('/api/calendar/events', {
      method: 'POST',
      body: JSON.stringify({
        title: newTitle.trim(),
        start_at: `${newDateIso}T10:00:00Z`,
        end_at: `${newDateIso}T11:00:00Z`,
      }),
    });
    setNewTitle('');
    await loadMonth(jy || undefined, jm || undefined);
    onNotify('رویداد جدید در تقویم دوزبانه ثبت شد.');
  };

  const todayIso = new Date().toISOString().slice(0, 10);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      {/* Calendar Header & Time Coach Controls */}
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <CalendarDays size={20} color="var(--accent)" />
          <button className="btn btn-xs" onClick={() => shiftMonth(-1)}>
            <ChevronRight size={15} /> ماه قبل
          </button>
          <h2 style={{ margin: 0, fontSize: '1.1rem', minWidth: '140px', textAlign: 'center' }}>
            {grid?.title_fa || '...'}
          </h2>
          <button className="btn btn-xs" onClick={() => shiftMonth(1)}>
            ماه بعد <ChevronLeft size={15} />
          </button>
        </div>

        <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
          <button className="btn btn-primary" onClick={handleAutoTimeBlock}>
            <Sparkles size={14} /> چینش خودکار بلوک‌های تمرکز امروز
          </button>
          <button className="btn" onClick={handleNightlyReview}>
            <Moon size={14} /> مرور شبانه و انتقال کارهای عقب‌افتاده
          </button>
          <a className="btn" href="/api/calendar/export.ics" download="icarus-calendar.ics" style={{ textDecoration: 'none' }}>
            <Download size={14} /> خروجی .ics
          </a>
        </div>
      </div>

      {advisorWarning && (
        <div
          className="card-elevated"
          style={{
            background: 'rgba(245, 158, 11, 0.14)',
            borderColor: 'var(--warning)',
            fontSize: '0.85rem',
            lineHeight: 1.65,
          }}
        >
          {advisorWarning}
        </div>
      )}

      {/* Quick Event & Google Calendar Sync Bar */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '0.8rem' }}>
        <form onSubmit={handleAddEvent} className="card" style={{ display: 'flex', gap: '0.45rem', alignItems: 'center' }}>
          <input
            className="input"
            placeholder="ثبت رویداد یا جلسه در تقویم..."
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
          />
          <input
            type="date"
            className="input ltr-code"
            style={{ width: '155px' }}
            value={newDateIso}
            onChange={(e) => setNewDateIso(e.target.value)}
          />
          <button type="submit" className="btn btn-primary">
            ثبت
          </button>
        </form>

        <div className="card" style={{ display: 'flex', gap: '0.45rem', alignItems: 'center' }}>
          <input
            className="input ltr-code"
            placeholder="Google Calendar OAuth Access Token..."
            value={gcalToken}
            onChange={(e) => setGcalToken(e.target.value)}
          />
          <button className="btn" onClick={handleGoogleSync}>
            <RefreshCw size={14} /> همگام‌سازی Google Calendar
          </button>
        </div>
      </div>

      {/* Dual Jalali + Gregorian Grid (Week starts Saturday) */}
      {grid && (
        <div>
          <div className="jalali-grid" style={{ marginBottom: '0.4rem' }}>
            {WEEKDAYS_FA.map((w) => (
              <div
                key={w}
                style={{
                  textAlign: 'center',
                  fontSize: '0.8rem',
                  fontWeight: 700,
                  color: w === 'جمعه' ? '#f87171' : 'var(--text-muted)',
                  padding: '0.3rem',
                }}
              >
                {w}
              </div>
            ))}
          </div>

          <div className="jalali-grid">
            {Array.from({ length: grid.start_weekday_sat_index }).map((_, idx) => (
              <div key={`empty-${idx}`} />
            ))}

            {grid.days.map((d: any) => {
              const dayEvents = events.filter((ev) => String(ev.start_at).slice(0, 10) === d.iso_date);
              return (
                <div
                  key={d.iso_date}
                  className={`jalali-day ${d.iso_date === todayIso ? 'today' : ''} ${d.is_holiday ? 'holiday' : ''}`}
                  onClick={() => setNewDateIso(d.iso_date)}
                  style={{ cursor: 'pointer' }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                    <span style={{ fontWeight: 800, fontSize: '0.96rem', color: d.is_holiday ? '#f87171' : 'var(--text-main)' }}>
                      {d.jd}
                    </span>
                    <span className="ltr-code" style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>
                      {d.iso_date.slice(5)}
                    </span>
                  </div>

                  {d.occasion && (
                    <div style={{ fontSize: '0.66rem', color: '#fb923c', marginTop: '0.15rem' }}>{d.occasion}</div>
                  )}

                  <div style={{ display: 'flex', flexDirection: 'column', gap: '2px', marginTop: '0.25rem' }}>
                    {dayEvents.slice(0, 3).map((ev) => (
                      <div
                        key={ev.id}
                        style={{
                          fontSize: '0.68rem',
                          padding: '2px 4px',
                          borderRadius: '4px',
                          background: ev.is_focus_block ? 'rgba(56,189,248,0.2)' : 'rgba(99,102,241,0.2)',
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                        }}
                      >
                        {ev.title}
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
