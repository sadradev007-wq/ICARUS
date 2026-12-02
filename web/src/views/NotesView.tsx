import React, { useEffect, useState } from 'react';
import { Plus, Search } from 'lucide-react';
import { apiJson } from '../api';
import { RichMarkdown } from '../components/RichMarkdown';

interface Props {
  onNotify: (msg: string) => void;
}

export const NotesView: React.FC<Props> = ({ onNotify }) => {
  const [tab, setTab] = useState<'notes' | 'preferences'>('notes');
  const [docs, setDocs] = useState<any[]>([]);
  const [memories, setMemories] = useState<any[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<any | null>(null);

  const [query, setQuery] = useState('');
  const [searchHits, setSearchHits] = useState<any[] | null>(null);

  const [showNewNote, setShowNewNote] = useState(false);
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');

  const [prefKey, setPrefKey] = useState('');
  const [prefVal, setPrefVal] = useState('');

  const load = async () => {
    const [dRes, mRes] = await Promise.all([
      apiJson<{ documents: any[] }>('/api/knowledge/documents'),
      apiJson<{ memories: any[] }>('/api/memory'),
    ]);
    setDocs(dRes.documents || []);
    setMemories(mRes.memories || []);
    if (!selectedDoc && dRes.documents?.length) {
      setSelectedDoc(dRes.documents[0]);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const runSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) {
      setSearchHits(null);
      return;
    }
    const res = await apiJson<{ results: any[] }>(`/api/knowledge/search?q=${encodeURIComponent(query)}`);
    setSearchHits(res.results || []);
  };

  return (
    <div className="page-container">
      <header className="page-header">
        <div>
          <h1 className="page-title">یادداشت‌ها و اسناد</h1>
          <p className="page-subtitle">دفترچه دانش شخصی، جزوه‌ها و ترجیحات ذخیره‌شده برای دستیار</p>
        </div>
        <div className="header-actions">
          {tab === 'notes' && (
            <button className="btn btn-primary" onClick={() => setShowNewNote((s) => !s)}>
              <Plus size={15} /> یادداشت جدید
            </button>
          )}
        </div>
      </header>

      <div className="seg-tabs">
        <button className={`seg-tab ${tab === 'notes' ? 'active' : ''}`} onClick={() => setTab('notes')}>
          یادداشت‌ها و نوشته‌ها
        </button>
        <button className={`seg-tab ${tab === 'preferences' ? 'active' : ''}`} onClick={() => setTab('preferences')}>
          ترجیحات شخصی دستیار
        </button>
      </div>

      {tab === 'notes' && (
        <>
          {showNewNote && (
            <div className="panel">
              <h3 className="panel-title">ایجاد یادداشت تازه</h3>
              <input className="input" placeholder="عنوان یادداشت..." value={title} onChange={(e) => setTitle(e.target.value)} />
              <textarea
                className="textarea"
                rows={5}
                placeholder="متن یادداشت خود را اینجا بنویسید..."
                value={content}
                onChange={(e) => setContent(e.target.value)}
              />
              <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'flex-end' }}>
                <button className="btn" onClick={() => setShowNewNote(false)}>
                  انصراف
                </button>
                <button
                  className="btn btn-primary"
                  onClick={async () => {
                    if (!title.trim() || !content.trim()) return;
                    const res = await apiJson<any>('/api/knowledge/documents', {
                      method: 'POST',
                      body: JSON.stringify({ title: title.trim(), content: content.trim(), doc_type: 'note' }),
                    });
                    setTitle('');
                    setContent('');
                    setShowNewNote(false);
                    await load();
                    if (res.document) setSelectedDoc(res.document);
                    onNotify('یادداشت ذخیره شد.');
                  }}
                >
                  ذخیره یادداشت
                </button>
              </div>
            </div>
          )}

          {/* Search Bar */}
          <form onSubmit={runSearch} className="panel" style={{ padding: '0.85rem 1.1rem' }}>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <input
                className="input"
                placeholder="جست‌وجو در میان یادداشت‌ها و اسناد..."
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  if (!e.target.value.trim()) setSearchHits(null);
                }}
              />
              <button type="submit" className="btn">
                <Search size={15} /> جست‌وجو
              </button>
            </div>
          </form>

          {searchHits !== null ? (
            <div className="panel">
              <div className="panel-header">
                <h3 className="panel-title">نتایج جست‌وجو ({searchHits.length.toLocaleString('fa-IR')})</h3>
                <button className="btn btn-sm btn-ghost" onClick={() => setSearchHits(null)}>
                  بستن نتایج
                </button>
              </div>
              {searchHits.length === 0 ? (
                <div className="empty-state">موردی یافت نشد.</div>
              ) : (
                <div className="list-stack">
                  {searchHits.map((h, i) => (
                    <div key={i} className="panel-subtle">
                      <strong>{h.title}</strong>
                      <p className="panel-desc" style={{ marginTop: '0.25rem' }}>{h.snippet}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="grid-2">
              <div className="panel">
                <h3 className="panel-title">فهرست نوشته‌ها</h3>
                {docs.length === 0 ? (
                  <div className="empty-state">هنوز یادداشتی ثبت نشده است.</div>
                ) : (
                  <div className="list-stack">
                    {docs.map((d) => (
                      <div
                        key={d.id}
                        className="list-row"
                        style={{
                          cursor: 'pointer',
                          borderColor: selectedDoc?.id === d.id ? 'var(--accent)' : undefined,
                        }}
                        onClick={() => setSelectedDoc(d)}
                      >
                        <div>
                          <div style={{ fontWeight: 600 }}>{d.title}</div>
                          <span className="stat-hint">{String(d.updated_at || '').slice(0, 10)}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="panel">
                {selectedDoc ? (
                  <>
                    <div className="panel-header">
                      <h3 className="panel-title">{selectedDoc.title}</h3>
                    </div>
                    <div style={{ color: 'var(--text-secondary)' }}>
                      <RichMarkdown content={selectedDoc.content || ''} />
                    </div>
                  </>
                ) : (
                  <div className="empty-state">یک یادداشت را برای مطالعه انتخاب کنید.</div>
                )}
              </div>
            </div>
          )}
        </>
      )}

      {tab === 'preferences' && (
        <div className="panel">
          <div>
            <h3 className="panel-title">نکات و ترجیحات شخصی شما</h3>
            <p className="panel-desc">
              اطلاعاتی که می‌خواهید دستیار در مکالمات آینده به خاطر داشته باشد (مثل ساعت کاری، حساسیت غذایی یا سبک پاسخ‌دهی).
            </p>
          </div>

          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <input
              className="input"
              style={{ width: 200 }}
              placeholder="موضوع (مثلاً: ساعت خواب)"
              value={prefKey}
              onChange={(e) => setPrefKey(e.target.value)}
            />
            <input
              className="input"
              style={{ flex: 1, minWidth: 220 }}
              placeholder="توضیح (مثلاً: ترجیح می‌دهم بعد از ساعت ۱۱ شب اعلان کاری نداشته باشم)"
              value={prefVal}
              onChange={(e) => setPrefVal(e.target.value)}
            />
            <button
              className="btn btn-primary"
              onClick={async () => {
                if (!prefKey.trim() || !prefVal.trim()) return;
                await apiJson('/api/memory', {
                  method: 'POST',
                  body: JSON.stringify({ category: 'preference', key: prefKey.trim(), value: prefVal.trim() }),
                });
                setPrefKey('');
                setPrefVal('');
                await load();
                onNotify('ترجیح شخصی ذخیره شد.');
              }}
            >
              افزودن
            </button>
          </div>

          <div className="list-stack">
            {memories.map((m) => (
              <div key={m.id} className="list-row">
                <div>
                  <div style={{ fontWeight: 600 }}>{m.key}</div>
                  <span className="stat-hint">{m.value}</span>
                </div>
                <span className="pill">{m.category === 'preference' ? 'ترجیح شخصی' : 'خاطره'}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
