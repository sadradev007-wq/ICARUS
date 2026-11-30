import React from 'react';
import { Activity, AlertTriangle, RotateCcw, ShieldAlert, ShieldCheck } from 'lucide-react';
import { apiJson } from '../api';
import { ApprovalItem, SwarmRun, SystemState } from '../types';

interface Props {
  systemState: SystemState | null;
  latestSwarm: SwarmRun | null;
  memories: Array<{ id: string; scope: string; content: string; local_only: number }>;
  onOpenRedZone: (approval: ApprovalItem) => void;
  onRefresh: () => void;
  onNotify: (msg: string) => void;
}

export const RightAgentInspector: React.FC<Props> = ({
  systemState,
  latestSwarm,
  memories,
  onOpenRedZone,
  onRefresh,
  onNotify,
}) => {
  const handleQuickApprove = async (a: ApprovalItem) => {
    if (a.tier === 'RED' || a.step_count_required >= 2) {
      onOpenRedZone(a);
      return;
    }
    await apiJson(`/api/security/approvals/${a.id}/confirm`, {
      method: 'POST',
      body: JSON.stringify({ decision: 'approve' }),
    });
    onRefresh();
    onNotify(`مجوز «${a.title}» تأیید شد.`);
  };

  const handleReject = async (id: string) => {
    await apiJson(`/api/security/approvals/${id}/confirm`, {
      method: 'POST',
      body: JSON.stringify({ decision: 'reject' }),
    });
    onRefresh();
    onNotify('درخواست رد شد.');
  };

  const handleUndoCheckpoint = async (chkId: string) => {
    await apiJson(`/api/security/checkpoints/${chkId}/undo`, { method: 'POST' });
    onRefresh();
    onNotify('⏪ تغییرات با موفقیت به وضعیت قبل بازگردانده شد (Undo).');
  };

  return (
    <aside className="right-inspector" aria-label="بازرس زندهٔ ایجنت‌ها و امنیت">
      <div
        style={{
          padding: '0.75rem 0.9rem',
          borderBottom: '1px solid var(--border-subtle)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontWeight: 700, fontSize: '0.88rem' }}>
          <Activity size={16} color="var(--accent)" />
          <span>ناظر زندهٔ ایجنت و ممیزی</span>
        </div>
        {systemState?.audit_chain.valid && (
          <span className="badge badge-green" title="زنجیرهٔ هش ژورنال ممیزی معتبر است">
            <ShieldCheck size={12} /> Audit #{systemState.audit_chain.entries}
          </span>
        )}
      </div>

      <div style={{ padding: '0.8rem', display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
        {/* Live Swarm Telemetry */}
        <div className="card-elevated">
          <div style={{ fontSize: '0.78rem', fontWeight: 700, marginBottom: '0.4rem', color: 'var(--accent)' }}>
            🐝 تله‌متری لشکر ایجنت‌ها (سقف ۵۰۰)
          </div>
          {latestSwarm ? (
            <div style={{ fontSize: '0.78rem', display: 'flex', flexDirection: 'column', gap: '0.28rem' }}>
              <div>
                وضعیت: <strong>{latestSwarm.status}</strong>
              </div>
              <div>
                متولدشده: <strong>{latestSwarm.total_spawned}</strong> | منهدم‌شده (GC):{' '}
                <strong style={{ color: 'var(--success)' }}>{latestSwarm.total_destroyed}</strong>
              </div>
              <div>
                زیرعامل‌های فعال لحظه‌ای: <strong>{latestSwarm.active_subagents}</strong>
              </div>
            </div>
          ) : (
            <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>آمادهٔ احضار تا ۵۰۰ زیرعامل موقت.</div>
          )}
        </div>

        {/* Pending 4-Tier Approvals */}
        <div className="card-elevated">
          <div style={{ fontSize: '0.78rem', fontWeight: 700, marginBottom: '0.45rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
            <AlertTriangle size={14} color="var(--warning)" />
            <span>مجوزهای در انتظار تأیید ({systemState?.pending_approvals.length || 0})</span>
          </div>
          {!systemState?.pending_approvals.length ? (
            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>درخواست معلقی وجود ندارد.</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              {systemState.pending_approvals.map((a) => (
                <div
                  key={a.id}
                  style={{
                    padding: '0.55rem',
                    borderRadius: '8px',
                    background: a.tier === 'RED' ? 'rgba(239,68,68,0.12)' : 'rgba(249,115,22,0.12)',
                    border: `1px solid ${a.tier === 'RED' ? 'rgba(239,68,68,0.4)' : 'rgba(249,115,22,0.4)'}`,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', fontWeight: 700 }}>
                    <span>{a.title}</span>
                    <span className="badge badge-critical">{a.tier}</span>
                  </div>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', margin: '0.25rem 0 0.45rem' }}>
                    {a.risk_summary}
                  </div>
                  <div style={{ display: 'flex', gap: '0.35rem' }}>
                    <button className="btn btn-primary btn-xs" onClick={() => handleQuickApprove(a)}>
                      <ShieldAlert size={12} />
                      {a.tier === 'RED' ? 'تأیید دو مرحله‌ای' : 'تأیید اجرا'}
                    </button>
                    <button className="btn btn-danger btn-xs" onClick={() => handleReject(a.id)}>
                      رد
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Instant Undo Checkpoints Stack */}
        <div className="card-elevated">
          <div style={{ fontSize: '0.78rem', fontWeight: 700, marginBottom: '0.45rem' }}>
            ⏪ چک‌پوینت‌های برگشت‌پذیر (Undo)
          </div>
          {!systemState?.recent_checkpoints.length ? (
            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>هنوز چک‌پوینتی ثبت نشده است.</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
              {systemState.recent_checkpoints.slice(0, 6).map((c) => (
                <div
                  key={c.id}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '0.4rem',
                    fontSize: '0.74rem',
                    paddingBottom: '0.35rem',
                    borderBottom: '1px solid var(--border-subtle)',
                  }}
                >
                  <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{c.label}</span>
                  <button className="btn btn-xs" onClick={() => handleUndoCheckpoint(c.id)}>
                    <RotateCcw size={11} /> لغو
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Active Context Memories */}
        <div className="card-elevated">
          <div style={{ fontSize: '0.78rem', fontWeight: 700, marginBottom: '0.4rem' }}>
            🧠 حافظه‌های فعال در زمینه ({memories.length})
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            {memories.slice(0, 5).map((m) => (
              <div key={m.id} style={{ fontSize: '0.73rem', color: 'var(--text-muted)', lineHeight: 1.45 }}>
                • {m.local_only ? '🔒 ' : ''}
                {m.content.slice(0, 85)}
              </div>
            ))}
          </div>
        </div>
      </div>
    </aside>
  );
};
