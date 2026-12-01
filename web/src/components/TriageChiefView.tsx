import React, { useCallback, useEffect, useState } from 'react';
import {
  Bot,
  CalendarClock,
  CheckCircle2,
  Compass,
  Flame,
  Radar,
  Sparkles,
  Trash2,
  Wand2,
  Zap,
} from 'lucide-react';
import { apiJson } from '../api';
import { ActiveTab, SystemState } from '../types';
import { RichMarkdown } from './RichMarkdown';

interface Props {
  lifePulse?: SystemState['life_pulse'];
  onNavigateTab?: (tab: ActiveTab) => void;
  onRefreshShell: () => void;
  onNotify: (msg: string) => void;
}

export const TriageChiefView: React.FC<Props> = ({
  lifePulse,
  onNavigateTab,
  onRefreshShell,
  onNotify,
}) => {
  const [board, setBoard] = useState<any>(null);
  const [brainDump, setBrainDump] = useState('');
  const [filter, setFilter] = useState<'open' | 'agent' | 'human' | 'verified'>('open');
  const [busyTaskId, setBusyTaskId] = useState<string | null>(null);
  const [sweeping, setSweeping] = useState(false);
  const [harvesting, setHarvesting] = useState(false);

  const loadBoard = useCallback(async () => {
    const res = await apiJson('/api/triage/board');
    setBoard(res);
  }, []);

  useEffect(() => {
    loadBoard();
  }, [loadBoard]);

  const handleBrainDump = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!brainDump.trim()) return;
    const res = await apiJson('/api/triage/brain-dump', {
      method: 'POST',
      body: JSON.stringify({ raw_text: brainDump }),
    });
    setBrainDump('');
    await loadBoard();
    onRefreshShell();
    onNotify(`🎯 ${res.captured_count} کار جدید استخراج شد و ایکاروس برای تک‌تک آن‌ها نقشهٔ تصمیم ساخت!`);
  };

  const handleAutoHarvest = async () => {
    setHarvesting(true);
    try {
      const res = await apiJson('/api/triage/harvest', { method: 'POST' });
      await loadBoard();
      onRefreshShell();
      onNotify(
        res.harvested_count > 0
          ? `🔍 ${res.harvested_count} کار جدید از کدها، تغییرات Git و پوشهٔ Inbox شکار و تریاژ شد!`
          : `🔍 ${res.scanned_files} فایل بررسی شد؛ همهٔ موارد قبلاً در رادار ثبت شده‌اند.`,
      );
    } finally {
      setHarvesting(false);
    }
  };

  const handleAutoClaimSweep = async () => {
    setSweeping(true);
    try {
      const res = await apiJson('/api/triage/auto-claim-sweep', { method: 'POST' });
      await loadBoard();
      onRefreshShell();
      onNotify(
        `⚡ خلبان خودکار ایکاروس ${res.claimed_and_completed_count} کار قابل‌واگذاری را خودش برداشت، اجرا و تأیید کرد!`,
      );
    } finally {
      setSweeping(false);
    }
  };

  const handleDecide = async (taskId: string, action: string) => {
    setBusyTaskId(taskId);
    try {
      await apiJson(`/api/triage/${taskId}/decide`, {
        method: 'POST',
        body: JSON.stringify({ action }),
      });
      await loadBoard();
      onRefreshShell();
      const labels: Record<string, string> = {
        auto_execute: '🤖 ایکاروس کار را با لشکر زیرعامل‌ها انجام داد و از گیت شواهد عبور داد!',
        accept_today: '⚡ کار به لیست اقدام عمیق امروز شما منتقل شد.',
        schedule_slot: '🗓️ بهترین بلوک زمانی آزاد در تقویم شمسی برای این کار رزرو شد.',
        drop: '🗑️ کار کم‌بازده/تکراری آرشیو شد تا تمرکزتان حفظ شود.',
      };
      onNotify(labels[action] || 'تصمیم اعمال شد.');
    } finally {
      setBusyTaskId(null);
    }
  };

  const allItems: any[] = board?.tasks || [];
  const filteredItems = allItems.filter((t) => {
    if (filter === 'verified') return t.status === 'completed';
    if (t.status === 'completed' || t.status === 'archived') return false;
    if (filter === 'agent') return t.playbook?.verdict === 'agent_delegate';
    if (filter === 'human') return t.playbook?.verdict === 'do_first';
    return true;
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.1rem' }}>
      {/* Hero Executive Chief-of-Staff Pulse Banner */}
      <div className="hero-banner">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem' }}>
          <div style={{ maxWidth: '720px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
              <span className="pulse-dot" />
              <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--accent)', letterSpacing: '0.02em' }}>
                رادار خودکار رئیس‌دفتر هوشمند (HERMES × OMH × CODEX CHIEF-OF-STAFF)
              </span>
            </div>
            <h1 style={{ margin: '0 0 0.45rem', fontSize: '1.22rem', lineHeight: 1.5 }}>
              {board?.briefing_headline || 'در حال اسکن کارها و اولویت‌های روز...'}
            </h1>
            <div style={{ fontSize: '0.83rem', color: 'var(--text-muted)' }}>
              ایکاروس به‌صورت خودکار کارهای جدید را از پیام‌ها، کدها و فایل‌ها شکار می‌کند، مسیر تخصصی هر کار (`OMH Lane`) را
              تشخیص می‌دهد و دقیقاً به شما می‌گوید کدام را خودش انجام دهد، کدام را خودتان اول وقت بزنید و کدام را حذف کنید.
            </div>
          </div>

          <div style={{ display: 'flex', gap: '0.55rem', flexWrap: 'wrap' }}>
            <button className="btn" onClick={handleAutoHarvest} disabled={harvesting}>
              <Radar size={16} color="var(--accent)" />
              {harvesting ? 'در حال اسکن...' : 'شکار خودکار کارها از کد و Inbox'}
            </button>
            <button className="btn btn-emerald" onClick={handleAutoClaimSweep} disabled={sweeping}>
              <Zap size={16} />
              {sweeping ? 'در حال اجرای دسته‌جمعی...' : 'اجرای خودکار همهٔ کارهای ایجنتی'}
            </button>
          </div>
        </div>

        {/* 4 Glowing KPI Tiles */}
        {board && (
          <div className="kpi-grid" style={{ marginTop: '1.05rem' }}>
            <div className="kpi-tile">
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>ورودی‌های منتظر تصمیم</div>
              <div className="kpi-value" style={{ color: 'var(--accent)' }}>
                {board.counts.inbox_triage}
              </div>
            </div>
            <div className="kpi-tile">
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>آمادهٔ اجرای ۱۰۰٪ خودکار ایجنت</div>
              <div className="kpi-value" style={{ color: '#a855f7' }}>
                {board.counts.agent_delegatable}
              </div>
            </div>
            <div className="kpi-tile">
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>اقدام عمیق شخصی شما</div>
              <div className="kpi-value" style={{ color: 'var(--warning)' }}>
                {board.counts.human_do_first}
              </div>
            </div>
            <div className="kpi-tile">
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>انجام و تأییدشده (Verified ✓)</div>
              <div className="kpi-value" style={{ color: 'var(--success)' }}>
                {board.counts.completed_verified}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Holistic Executive Life Pulse Ribbon (Bio-Readiness + Wealth & Runway) */}
      {lifePulse && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '0.8rem' }}>
          <div
            className="card-elevated"
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: '0.75rem',
              borderRight: '3px solid var(--success)',
            }}
          >
            <div>
              <div style={{ fontSize: '0.76rem', color: 'var(--success)', fontWeight: 700 }}>
                🩺 نبض سلامت و باتری زیستی امروز
              </div>
              <div style={{ fontSize: '0.88rem', fontWeight: 700, marginTop: '0.2rem' }}>
                آمادگی: {lifePulse.readiness_score}/۱۰۰ • خواب: {lifePulse.sleep_hours}h • آب: {lifePulse.water_ml}ml
              </div>
            </div>
            {onNavigateTab && (
              <button className="btn btn-xs" onClick={() => onNavigateTab('health')}>
                ورود به پرونده سلامت
              </button>
            )}
          </div>

          <div
            className="card-elevated"
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: '0.75rem',
              borderRight: '3px solid var(--accent)',
            }}
          >
            <div>
              <div style={{ fontSize: '0.76rem', color: 'var(--accent)', fontWeight: 700 }}>
                💰 نبض مالی و خزانهٔ شخصی (CFO)
              </div>
              <div style={{ fontSize: '0.88rem', fontWeight: 700, marginTop: '0.2rem' }}>
                ثروت خالص: {Math.round(lifePulse.net_worth_irt / 1_000_000).toLocaleString('fa-IR')} میلیون تومان • ذخیره اضطراری:{' '}
                {lifePulse.runway_months} ماه
              </div>
            </div>
            {onNavigateTab && (
              <button className="btn btn-xs" onClick={() => onNavigateTab('finance')}>
                ورود به مدیریت مالی
              </button>
            )}
          </div>
        </div>
      )}

      {/* Brain-Dump Multi-Task Smart Intake */}
      <form onSubmit={handleBrainDump} className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.4rem' }}>
          <div style={{ fontWeight: 700, fontSize: '0.94rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <Wand2 size={17} color="var(--accent)" />
            <span>ورودی هوشمند بی‌نظم (Brain-Dump ← استخراج چند کار + حکم مشاور «چیکار کنم؟»)</span>
          </div>
          <span style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>
            هر متن به‌هم‌ریخته، یادداشت جلسه یا لیست دغدغه‌ها را یک‌جا بریزید؛ ایکاروس خودش تفکیک و برنامه‌ریزی می‌کند
          </span>
        </div>

        <div style={{ display: 'flex', gap: '0.6rem', alignItems: 'stretch' }}>
          <textarea
            rows={2}
            className="textarea"
            placeholder="مثلاً: باید باگ لاگین رو فیکس کنم؛ فردا با تیم محصول جلسه دارم؛ یه پژوهش کامل درباره مدل‌های ویرایش کد می‌خوام و مستندات API رو هم بنویس..."
            value={brainDump}
            onChange={(e) => setBrainDump(e.target.value)}
          />
          <button type="submit" className="btn btn-primary" style={{ minWidth: '175px' }}>
            <Sparkles size={16} /> دریافت و تحلیل کارها
          </button>
        </div>
      </form>

      {/* Filter Bar */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
          <button className={`btn btn-xs ${filter === 'open' ? 'btn-primary' : ''}`} onClick={() => setFilter('open')}>
            <Compass size={13} /> همهٔ کارهای باز ({allItems.filter((x) => x.status !== 'completed' && x.status !== 'archived').length})
          </button>
          <button className={`btn btn-xs ${filter === 'agent' ? 'btn-primary' : ''}`} onClick={() => setFilter('agent')}>
            <Bot size={13} /> پیشنهادی برای اجرای ایجنت
          </button>
          <button className={`btn btn-xs ${filter === 'human' ? 'btn-primary' : ''}`} onClick={() => setFilter('human')}>
            <Flame size={13} /> اولویت‌های شخصی من
          </button>
          <button className={`btn btn-xs ${filter === 'verified' ? 'btn-primary' : ''}`} onClick={() => setFilter('verified')}>
            <CheckCircle2 size={13} /> تکمیل و تأییدشده (Evidence Verified)
          </button>
        </div>
      </div>

      {/* Strategic Decision Playbook Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(400px, 1fr))', gap: '0.9rem' }}>
        {filteredItems.map((t) => {
          const pb = t.playbook || {};
          const isBusy = busyTaskId === t.id;
          return (
            <div
              key={t.id}
              className="playbook-card"
              style={{ borderTop: `3px solid ${pb.lane_color || 'var(--accent)'}` }}
            >
              {/* Header Badges */}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.4rem' }}>
                <span
                  className="badge"
                  style={{
                    background: 'rgba(168, 85, 247, 0.16)',
                    color: pb.lane_color || '#c084fc',
                    border: `1px solid ${pb.lane_color || '#c084fc'}55`,
                  }}
                >
                  {pb.lane_title_fa}
                </span>
                <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center' }}>
                  <span className="badge badge-low ltr-code">{pb.evidence_stage}</span>
                  <span className={`badge badge-${t.priority}`}>اطمینان مشاور: {pb.confidence}٪</span>
                </div>
              </div>

              {/* Task Title */}
              <div style={{ fontSize: '0.98rem', fontWeight: 700, lineHeight: 1.5 }}>{t.title}</div>

              {/* Decisive Verdict Box ("چیکار کنم؟") */}
              <div
                style={{
                  padding: '0.65rem 0.8rem',
                  borderRadius: '10px',
                  background: 'var(--bg-elevated)',
                  borderRight: `3px solid ${pb.can_auto_agent ? '#a855f7' : 'var(--accent)'}`,
                }}
              >
                <div style={{ fontSize: '0.82rem', fontWeight: 700, marginBottom: '0.25rem' }}>
                  حکم ایکاروس: {pb.verdict_label}
                </div>
                <div style={{ fontSize: '0.79rem', color: 'var(--text-muted)', lineHeight: 1.6 }}>{pb.rationale}</div>
              </div>

              {/* 3-Step Concrete Action Playbook */}
              {Array.isArray(pb.steps) && pb.steps.length > 0 && t.status !== 'completed' && (
                <div>
                  <div style={{ fontSize: '0.76rem', fontWeight: 700, color: 'var(--accent)', marginBottom: '0.25rem' }}>
                    نقشهٔ گام‌به‌گام اجرا:
                  </div>
                  <ol className="playbook-steps">
                    {pb.steps.map((s: string, idx: number) => (
                      <li key={idx}>{s}</li>
                    ))}
                  </ol>
                </div>
              )}

              {/* Verified Output if Completed by Agent */}
              {pb.agent_output && (
                <details open={t.status === 'completed'} className="card-elevated" style={{ fontSize: '0.8rem' }}>
                  <summary style={{ cursor: 'pointer', fontWeight: 700, color: 'var(--success)' }}>
                    📦 مشاهدهٔ خروجی تحویل‌شده و تأییدشده توسط ایکاروس
                  </summary>
                  <div style={{ marginTop: '0.5rem' }}>
                    <RichMarkdown content={pb.agent_output} />
                  </div>
                </details>
              )}

              {/* 1-Click Decision Action Bar */}
              {t.status !== 'completed' && (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginTop: 'auto', paddingTop: '0.35rem' }}>
                  <button
                    className="btn btn-primary btn-xs"
                    disabled={isBusy}
                    onClick={() => handleDecide(t.id, 'auto_execute')}
                  >
                    <Bot size={13} />
                    {isBusy ? 'در حال اجرا توسط لشکر...' : 'بسپار خودش کامل انجام بده'}
                  </button>
                  <button className="btn btn-xs" disabled={isBusy} onClick={() => handleDecide(t.id, 'accept_today')}>
                    <Zap size={13} color="var(--warning)" /> خودم امروز انجام می‌دهم
                  </button>
                  <button className="btn btn-xs" disabled={isBusy} onClick={() => handleDecide(t.id, 'schedule_slot')}>
                    <CalendarClock size={13} color="var(--accent)" /> رزرو در تقویم شمسی
                  </button>
                  <button className="btn btn-danger btn-xs" disabled={isBusy} onClick={() => handleDecide(t.id, 'drop')}>
                    <Trash2 size={12} /> رد / آرشیو
                  </button>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
