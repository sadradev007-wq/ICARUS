import React, { useEffect, useState } from 'react';
import { BookOpen, Brain, Sparkles, Search, Trash2, Upload, UserCheck } from 'lucide-react';
import { apiJson } from '../api';
import { RichMarkdown } from './RichMarkdown';

interface Props {
  onRefreshShell: () => void;
  onNotify: (msg: string) => void;
}

export const KnowledgeBrainView: React.FC<Props> = ({ onRefreshShell, onNotify }) => {
  const [query, setQuery] = useState('');
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [knowledgeMap, setKnowledgeMap] = useState<any>(null);
  const [memories, setMemories] = useState<any[]>([]);
  const [hermesSkills, setHermesSkills] = useState<any[]>([]);
  const [userProfileMd, setUserProfileMd] = useState<string>('');

  const [docTitle, setDocTitle] = useState('');
  const [docContent, setDocContent] = useState('');
  const [memInput, setMemInput] = useState('');
  const [memScope, setMemScope] = useState<'global' | 'project'>('global');

  const [skillName, setSkillName] = useState('');
  const [skillDesc, setSkillDesc] = useState('');
  const [skillBody, setSkillBody] = useState('');

  const loadAll = async () => {
    const [mRes, kMap, sRes, catRes] = await Promise.all([
      apiJson('/api/memory'),
      apiJson('/api/knowledge/map'),
      apiJson('/api/knowledge/search?q='),
      apiJson('/api/harness/catalog'),
    ]);
    setMemories(mRes.memories || []);
    setKnowledgeMap(kMap);
    setSearchResults(sRes.results || []);
    setHermesSkills(catRes.skills || []);
    setUserProfileMd(catRes.user_profile_md || '');
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiJson(`/api/knowledge/search?q=${encodeURIComponent(query)}`);
    setSearchResults(res.results || []);
  };

  const handleIngestText = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!docTitle.trim() || !docContent.trim()) return;
    await apiJson('/api/knowledge/ingest', {
      method: 'POST',
      body: JSON.stringify({ title: docTitle.trim(), content: docContent.trim() }),
    });
    setDocTitle('');
    setDocContent('');
    await loadAll();
    onNotify('📚 سند در موتور هیبریدی RAG ایندکس و در ۱۰۰۰ زیرشاخهٔ فارسی دسته‌بندی شد.');
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const fd = new FormData();
    fd.append('file', f);
    await apiJson('/api/knowledge/upload', { method: 'POST', body: fd });
    await loadAll();
    onNotify(`📄 فایل «${f.name}» استخراج و ایندکس شد!`);
  };

  const handleAddMemory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!memInput.trim()) return;
    await apiJson('/api/memory', {
      method: 'POST',
      body: JSON.stringify({ content: memInput.trim(), scope: memScope }),
    });
    setMemInput('');
    await loadAll();
    onRefreshShell();
    onNotify('🧠 گزارهٔ جدید در حافظهٔ پایدار ثبت شد.');
  };

  const handleDeleteMemory = async (id: string) => {
    await apiJson(`/api/memory/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ active: false }),
    });
    await loadAll();
    onRefreshShell();
  };

  const handleCreateSkill = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!skillName.trim() || !skillBody.trim()) return;
    await apiJson('/api/harness/skills', {
      method: 'POST',
      body: JSON.stringify({
        name: skillName.trim(),
        description: skillDesc.trim() || 'مهارت سفارشی هرمس',
        body_md: skillBody.trim(),
      }),
    });
    setSkillName('');
    setSkillDesc('');
    setSkillBody('');
    await loadAll();
    onNotify('🧬 فایل مهارت استاندارد SKILL.md (سازگار با هرمس) ذخیره شد!');
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.05rem' }}>
      {/* Hermes Closed Learning Loop: SKILL.md Library + Dialectic USER.md */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '0.9rem' }}>
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
          <h3 style={{ margin: 0, fontSize: '0.98rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <Sparkles size={17} color="#c084fc" />
            <span>کتابخانهٔ مهارت‌های خودآموز هرمس (`SKILL.md` — agentskills.io)</span>
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem', maxHeight: '190px', overflowY: 'auto' }}>
            {hermesSkills.map((sk) => (
              <div key={sk.id} className="card-elevated" style={{ padding: '0.55rem 0.75rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem', fontWeight: 700 }}>
                  <span>{sk.name}</span>
                  <code className="ltr-code" style={{ color: 'var(--accent)', fontSize: '0.72rem' }}>
                    {sk.slug}.SKILL.md
                  </code>
                </div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>{sk.description}</div>
              </div>
            ))}
          </div>

          <form onSubmit={handleCreateSkill} style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', marginTop: '0.3rem' }}>
            <div style={{ display: 'flex', gap: '0.4rem' }}>
              <input
                className="input"
                placeholder="نام مهارت جدید (مثلاً: دیباگ FastAPI)"
                value={skillName}
                onChange={(e) => setSkillName(e.target.value)}
              />
              <input
                className="input"
                placeholder="توضیح کوتاه..."
                value={skillDesc}
                onChange={(e) => setSkillDesc(e.target.value)}
              />
            </div>
            <div style={{ display: 'flex', gap: '0.4rem' }}>
              <input
                className="input ltr-code"
                placeholder="# دستورالعمل اجرای مهارت به فرمت Markdown..."
                value={skillBody}
                onChange={(e) => setSkillBody(e.target.value)}
              />
              <button type="submit" className="btn btn-primary">
                ساخت مهارت
              </button>
            </div>
          </form>
        </div>

        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
          <h3 style={{ margin: 0, fontSize: '0.98rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <UserCheck size={17} color="var(--success)" />
            <span>مدل شناختی زندهٔ شما (`USER.md` به سبک Hermes / Honcho)</span>
          </h3>
          <div className="card-elevated" style={{ maxHeight: '260px', overflowY: 'auto' }}>
            <RichMarkdown content={userProfileMd} />
          </div>
        </div>
      </div>

      {/* Hybrid Search & Multi-Format File Upload */}
      <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
          <h2 style={{ margin: 0, fontSize: '1.05rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <BookOpen size={18} color="var(--accent)" />
            <span>پایگاه دانش هیبریدی (SQLite FTS5 + Cosine Reranker)</span>
          </h2>
          <label className="btn btn-primary" style={{ cursor: 'pointer' }}>
            <Upload size={15} /> آپلود فایل (PDF, DOCX, Markdown, CSV, JSON, Code)
            <input type="file" style={{ display: 'none' }} onChange={handleFileUpload} />
          </label>
        </div>

        <form onSubmit={handleSearch} style={{ display: 'flex', gap: '0.5rem' }}>
          <input
            className="input"
            placeholder="جست‌وجوی ترکیبی واژگانی و معنایی در اسناد، کدها و یادداشت‌ها..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button type="submit" className="btn">
            <Search size={15} /> جست‌وجو
          </button>
        </form>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '0.65rem' }}>
          {searchResults.map((r) => (
            <div key={r.id} className="card-elevated">
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem', fontWeight: 700 }}>
                <span>{r.title}</span>
                <span className="badge badge-normal">{r.doc_type}</span>
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)', marginTop: '0.35rem', lineHeight: 1.55 }}>
                {r.snippet}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Add Document + Manage 2-Layer Memories */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '0.9rem' }}>
        <form onSubmit={handleIngestText} className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
          <h3 style={{ margin: 0, fontSize: '0.95rem' }}>➕ افزودن مستقیم یادداشت یا مقاله به پایگاه دانش</h3>
          <input className="input" placeholder="عنوان یادداشت یا سند..." value={docTitle} onChange={(e) => setDocTitle(e.target.value)} />
          <textarea rows={3} className="textarea" placeholder="متن کامل..." value={docContent} onChange={(e) => setDocContent(e.target.value)} />
          <button type="submit" className="btn btn-primary">
            ثبت و دسته‌بندی خودکار در ۱۰۰۰ زیرشاخه
          </button>
        </form>

        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
          <h3 style={{ margin: 0, fontSize: '0.95rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Brain size={16} color="#818cf8" />
            <span>حافظهٔ دولایهٔ ایکاروس (سراسری + پروژه‌ای)</span>
          </h3>
          <form onSubmit={handleAddMemory} style={{ display: 'flex', gap: '0.4rem' }}>
            <input className="input" placeholder="ثبت حقیقت یا قانون کاری..." value={memInput} onChange={(e) => setMemInput(e.target.value)} />
            <select className="select" style={{ width: '115px' }} value={memScope} onChange={(e) => setMemScope(e.target.value as any)}>
              <option value="global">سراسری</option>
              <option value="project">پروژه‌ای</option>
            </select>
            <button type="submit" className="btn btn-primary">
              ثبت
            </button>
          </form>

          <div style={{ maxHeight: '165px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
            {memories.map((m) => (
              <div key={m.id} className="card-elevated" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.5rem 0.65rem' }}>
                <span style={{ fontSize: '0.8rem' }}>
                  <span className="badge badge-low" style={{ marginLeft: '0.35rem' }}>
                    {m.scope}
                  </span>
                  {m.content}
                </span>
                <button className="btn btn-xs" onClick={() => handleDeleteMemory(m.id)}>
                  <Trash2 size={12} color="#f87171" />
                </button>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* 50-Domain / 1,000-Subtopic Persian Knowledge Map */}
      {knowledgeMap && (
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.7rem' }}>
            <h3 style={{ margin: 0, fontSize: '0.98rem' }}>🗺️ نقشهٔ دانش شخصی شما (۵۰ حوزه و ۱۰۰۰ زیرموضوع فارسی)</h3>
            <span className="badge badge-green">
              حوزه‌های فعال: {knowledgeMap.populated_domains_count} از {knowledgeMap.total_domains}
            </span>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(175px, 1fr))', gap: '0.45rem', maxHeight: '240px', overflowY: 'auto' }}>
            {knowledgeMap.domains.map((d: any) => (
              <div
                key={d.id}
                className="card-elevated"
                style={{
                  padding: '0.5rem 0.65rem',
                  borderColor: d.items_count > 0 ? 'var(--border-strong)' : 'var(--border-subtle)',
                  background: d.items_count > 0 ? 'rgba(56,189,248,0.1)' : 'var(--bg-elevated)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.78rem', fontWeight: 600 }}>
                  <span>{d.title}</span>
                  {d.items_count > 0 && <span className="badge badge-normal">{d.items_count}</span>}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
