import React, { useState } from 'react';
import { Lock, Pause, Play, Rocket, Trash2 } from 'lucide-react';
import { apiJson } from '../api';
import { SwarmRun } from '../types';

interface Props {
  masterAgents: Record<string, { title_fa: string; role_desc: string }>;
  runs: SwarmRun[];
  onRefresh: () => void;
  onNotify: (msg: string) => void;
}

export const SwarmMatrixView: React.FC<Props> = ({ masterAgents, runs, onRefresh, onNotify }) => {
  const [goal, setGoal] = useState('');
  const [agentCount, setAgentCount] = useState(64);
  const [localOnly, setLocalOnly] = useState(false);
  const [launching, setLaunching] = useState(false);

  const activeOrLatest = runs[0] || null;

  const handleLaunch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!goal.trim() || launching) return;
    setLaunching(true);
    try {
      const res = await apiJson<SwarmRun>('/api/swarm/launch', {
        method: 'POST',
        body: JSON.stringify({
          goal: goal.trim(),
          subagent_count: agentCount,
          local_only: localOnly,
          create_dag: true,
        }),
      });
      setGoal('');
      onRefresh();
      onNotify(
        `🐝 مأموریت لشکر تکمیل شد: ${res.total_spawned} زیرعامل موقت متولد، اجرا و پس از برداشت نتیجه منهدم شدند!`,
      );
    } finally {
      setLaunching(false);
    }
  };

  const handlePause = async (id: string) => {
    await apiJson(`/api/swarm/runs/${id}/pause`, { method: 'POST' });
    onRefresh();
    onNotify('⏸️ اجرای لشکر در نقطهٔ چک‌پوینت متوقف شد.');
  };

  const handleResume = async (id: string) => {
    await apiJson(`/api/swarm/runs/${id}/resume`, { method: 'POST' });
    onRefresh();
    onNotify('▶️ اجرای لشکر از آخرین گام ناتمام ادامه یافت و تکمیل شد.');
  };

  // Render up to 500 visual cells representing the ephemeral sub-agent pool
  const displayTotal = activeOrLatest ? Math.max(activeOrLatest.total_spawned, agentCount) : agentCount;
  const cells = Array.from({ length: Math.min(500, displayTotal) }, (_, i) => {
    if (!activeOrLatest) return 'idle';
    if (i < activeOrLatest.total_destroyed) return 'destroyed';
    if (i < activeOrLatest.total_spawned) return 'active';
    return 'idle';
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      {/* 5 Permanent Core Master Agents */}
      <div className="card">
        <h2 style={{ margin: '0 0 0.7rem', fontSize: '1.08rem' }}>
          👑 شورای ۵ ایجنت اصلی دائمی (فرماندهان لشکر تا ۵۰۰ زیرعامل موقت)
        </h2>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(195px, 1fr))', gap: '0.65rem' }}>
          {Object.entries(masterAgents).map(([key, info]) => (
            <div key={key} className="card-elevated">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.3rem' }}>
                <span style={{ fontWeight: 700, fontSize: '0.86rem', color: 'var(--accent)' }}>{info.title_fa}</span>
                <span className="badge badge-low ltr-code">{key}</span>
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)', lineHeight: 1.5 }}>{info.role_desc}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Swarm Mission Launcher (1 to 500 Ephemeral Sub-Agents) */}
      <form onSubmit={handleLaunch} className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
          <h3 style={{ margin: 0, fontSize: '1rem' }}>🚀 احضار لشکر زیرعامل‌های موقت (Spawn → Execute → Destroy)</h3>
          <span className="badge badge-normal">
            تعداد زیرعامل‌های موقت: <strong>{agentCount}</strong> از ۵۰۰
          </span>
        </div>

        <input
          className="input"
          placeholder="هدف بزرگ را وارد کنید (مثلاً: ممیزی کامل امنیتی، طراحی معماری و زمان‌بندی سامانه پرداخت)..."
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
        />

        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
          <div style={{ flex: 1, minWidth: '220px' }}>
            <input
              type="range"
              min={1}
              max={500}
              value={agentCount}
              onChange={(e) => setAgentCount(Number(e.target.value))}
              style={{ width: '100%' }}
            />
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: 'var(--text-muted)' }}>
              <span>۱ ایجنت</span>
              <span>۱۰۰ ایجنت</span>
              <span>۲۵۰ ایجنت</span>
              <span>۵۰۰ ایجنت موقت (حداکثر)</span>
            </div>
          </div>

          <label style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', fontSize: '0.8rem', cursor: 'pointer' }}>
            <input type="checkbox" checked={localOnly} onChange={(e) => setLocalOnly(e.target.checked)} />
            <Lock size={13} /> قرنطینهٔ محلی (Local-Only)
          </label>

          <button type="submit" className="btn btn-primary" disabled={launching}>
            <Rocket size={16} />
            {launching ? `در حال احضار و اجرای ${agentCount} ایجنت...` : `اعزام ${agentCount} ایجنت موقت`}
          </button>
        </div>
      </form>

      {/* Visual Matrix of up to 500 Ephemeral Sub-Agents */}
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.6rem', flexWrap: 'wrap', gap: '0.5rem' }}>
          <div style={{ fontSize: '0.9rem', fontWeight: 700 }}>
            ماتریس زندهٔ چرخهٔ حیات زیرعامل‌های موقت ({cells.length} سلول)
          </div>
          <div style={{ display: 'flex', gap: '0.8rem', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
            <span>⬜ آماده</span>
            <span style={{ color: 'var(--accent)' }}>🟦 فعال در موج جاری</span>
            <span style={{ color: 'var(--success)' }}>🟩 مأموریت انجام شد و منهدم گردید (GC)</span>
          </div>
        </div>
        <div className="swarm-grid-500">
          {cells.map((st, idx) => (
            <div key={idx} className={`swarm-cell ${st}`} title={`Ephemeral Sub-Agent #${idx + 1}: ${st}`} />
          ))}
        </div>
      </div>

      {/* Runs History & Durable Pause/Resume */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
        {runs.map((r) => (
          <div key={r.id} className="card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
              <div>
                <span style={{ fontWeight: 700, fontSize: '0.94rem' }}>{r.goal}</span>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                  شناسه: <code className="ltr-code">{r.id}</code> • متولدشده: {r.total_spawned} •{' '}
                  <Trash2 size={11} style={{ verticalAlign: 'middle' }} /> نابودشده پس از اجرا: {r.total_destroyed} • گام:{' '}
                  {r.current_step}/{r.total_steps}
                </div>
              </div>
              <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                <span className={`badge ${r.status === 'completed' ? 'badge-green' : 'badge-high'}`}>{r.status}</span>
                {r.status === 'running' && (
                  <button className="btn btn-xs" onClick={() => handlePause(r.id)}>
                    <Pause size={12} /> توقف (Pause)
                  </button>
                )}
                {r.status === 'paused' && (
                  <button className="btn btn-primary btn-xs" onClick={() => handleResume(r.id)}>
                    <Play size={12} /> ادامه از چک‌پوینت (Resume)
                  </button>
                )}
              </div>
            </div>
            {r.final_synthesis && (
              <div
                className="card-elevated"
                style={{ marginTop: '0.7rem', whiteSpace: 'pre-wrap', fontSize: '0.85rem', lineHeight: 1.7 }}
              >
                {r.final_synthesis}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};
