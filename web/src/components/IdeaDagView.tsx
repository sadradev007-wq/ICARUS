import React, { useEffect, useState } from 'react';
import { GitBranch, Plus } from 'lucide-react';
import { apiJson } from '../api';
import { DagProject } from '../types';

interface Props {
  onRefreshTasks: () => void;
  onNotify: (msg: string) => void;
}

export const IdeaDagView: React.FC<Props> = ({ onRefreshTasks, onNotify }) => {
  const [projects, setProjects] = useState<DagProject[]>([]);
  const [title, setTitle] = useState('');
  const [goal, setGoal] = useState('');

  const load = async () => {
    const res = await apiJson<{ projects: DagProject[] }>('/api/dag');
    setProjects(res.projects);
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !goal.trim()) return;
    await apiJson('/api/dag', {
      method: 'POST',
      body: JSON.stringify({ title: title.trim(), goal: goal.trim() }),
    });
    setTitle('');
    setGoal('');
    await load();
    onRefreshTasks();
    onNotify('🕸️ گراف پروژه ساخته شد و گام‌های آماده خودکار به پنل چپ اضافه شدند!');
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <form onSubmit={handleCreate} className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
        <h2 style={{ margin: 0, fontSize: '1.08rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
          <GitBranch size={18} color="var(--accent)" />
          <span>معمار ایده (Idea Architect — همگام‌سازی زندهٔ دوطرفه با کارهای پنل چپ)</span>
        </h2>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr auto', gap: '0.55rem' }}>
          <input
            className="input"
            placeholder="عنوان پروژه یا محصول..."
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
          <input
            className="input"
            placeholder="شرح هدف کلان برای تجزیه به گراف وابستگی (DAG)..."
            value={goal}
            onChange={(e) => setGoal(e.target.value)}
          />
          <button type="submit" className="btn btn-primary">
            <Plus size={15} /> معماری و شکستن به DAG
          </button>
        </div>
      </form>

      {projects.map((p) => (
        <div key={p.id} className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <div>
              <h3 style={{ margin: 0, fontSize: '1rem' }}>{p.title}</h3>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>{p.goal}</div>
            </div>
            <span className="badge badge-green">پیشرفت: {p.progress_pct}٪</span>
          </div>

          {/* Interactive Topological DAG Nodes */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '0.65rem' }}>
            {p.nodes.map((n) => (
              <div
                key={n.id}
                className="card-elevated"
                style={{
                  borderLeft: `4px solid ${
                    n.status === 'completed' ? 'var(--success)' : n.status === 'ready' ? 'var(--accent)' : 'var(--text-muted)'
                  }`,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.74rem', marginBottom: '0.3rem' }}>
                  <span className="ltr-code">{n.id}</span>
                  <span
                    className={`badge ${
                      n.status === 'completed' ? 'badge-green' : n.status === 'ready' ? 'badge-normal' : 'badge-low'
                    }`}
                  >
                    {n.status === 'completed' ? 'تکمیل‌شده' : n.status === 'ready' ? 'آماده در پنل چپ' : 'منتظر پیش‌نیاز'}
                  </span>
                </div>
                <div style={{ fontWeight: 600, fontSize: '0.84rem', lineHeight: 1.5 }}>{n.title}</div>
                <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '0.4rem' }}>
                  فاز: {n.phase} • زمان تخمینی: {n.estimated_minutes} دقیقه
                  {n.depends_on.length > 0 && ` • وابسته به: ${n.depends_on.join(', ')}`}
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
};
