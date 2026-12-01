import React, { useEffect, useState } from 'react';
import {
  CheckSquare,
  Code2,
  FileDiff,
  ImagePlus,
  Lock,
  Mic,
  Play,
  RotateCcw,
  Search,
  Send,
  Terminal,
  Volume2,
} from 'lucide-react';
import { apiJson } from '../api';
import { RouterProvider } from '../types';
import { RichMarkdown } from './RichMarkdown';

interface Props {
  providers: RouterProvider[];
  focusMode: boolean;
  onRefreshShell: () => void;
  onNotify: (msg: string) => void;
}

export const CommandChatView: React.FC<Props> = ({
  providers,
  focusMode,
  onRefreshShell,
  onNotify,
}) => {
  const [messages, setMessages] = useState<any[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [input, setInput] = useState('');
  const [selectedProvider, setSelectedProvider] = useState<string>('');
  const [localOnly, setLocalOnly] = useState(false);
  const [imageNote, setImageNote] = useState<string>('');
  const [sending, setSending] = useState(false);
  const [listening, setListening] = useState(false);

  const [slashCatalog, setSlashCatalog] = useState<any[]>([]);
  const [todos, setTodos] = useState<any[]>([]);
  const [codexMode, setCodexMode] = useState<'suggest' | 'auto-edit' | 'full-auto'>('auto-edit');

  // Sub-tools: Chat | Diff | Python | Grep
  const [subMode, setSubMode] = useState<'chat' | 'diff' | 'python' | 'grep'>('chat');
  const [pyCode, setPyCode] = useState('import statistics\nlatencies = [12, 18, 9, 14, 11]\nprint("Median latency (ms):", statistics.median(latencies))');
  const [pyResult, setPyResult] = useState<any>(null);

  const [patchPath, setPatchPath] = useState('notes/architecture_note.md');
  const [patchContent, setPatchContent] = useState('# یادداشت مهندسی ایکاروس\n\n- یکپارچه‌سازی الگوهای Hermes + Claude Code + Codex + 9Router\n- تست گیت شواهد (Evidence Gate)\n');
  const [proposedPatch, setProposedPatch] = useState<any>(null);

  const [grepQuery, setGrepQuery] = useState('OmniRouter');
  const [grepHits, setGrepHits] = useState<any[]>([]);

  const loadHarnessData = async () => {
    const [convRes, catRes] = await Promise.all([
      apiJson<{ conversations: any[] }>('/api/chat/conversations'),
      apiJson('/api/harness/catalog'),
    ]);
    if (convRes.conversations.length > 0) {
      const latest = convRes.conversations[0];
      setConversationId(latest.id);
      setMessages(latest.messages || []);
    }
    setSlashCatalog(catRes.slash_commands || []);
    setTodos(catRes.todos || []);
  };

  useEffect(() => {
    loadHarnessData();
  }, []);

  const handleSend = async (overrideMsg?: string) => {
    const text = (overrideMsg ?? input).trim();
    if (!text || sending) return;
    if (!overrideMsg) setInput('');
    setSending(true);
    const optimisticUser = { id: `tmp-${Date.now()}`, role: 'user', content: text, metadata: {} };
    setMessages((prev) => [...prev, optimisticUser]);
    try {
      const res = await apiJson('/api/chat/send', {
        method: 'POST',
        body: JSON.stringify({
          message: text,
          conversation_id: conversationId,
          preferred_provider_id: selectedProvider || null,
          local_only: localOnly,
          image_note: imageNote || null,
        }),
      });
      setConversationId(res.conversation_id);
      setMessages((prev) => [...prev, res.assistant_message]);
      setImageNote('');
      const catRes = await apiJson('/api/harness/catalog');
      setTodos(catRes.todos || []);
      onRefreshShell();
    } catch (err: any) {
      onNotify(`خطا: ${err.message}`);
    } finally {
      setSending(false);
    }
  };

  const toggleTodoStatus = async (idx: number) => {
    const updated = todos.map((t, i) => {
      if (i !== idx) return t;
      const next = t.status === 'completed' ? 'pending' : 'completed';
      return { ...t, status: next };
    });
    const res = await apiJson('/api/harness/todos', {
      method: 'POST',
      body: JSON.stringify({ items: updated }),
    });
    setTodos(res.todos || []);
  };

  const runGrep = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!grepQuery.trim()) return;
    const res = await apiJson(`/api/harness/grep?q=${encodeURIComponent(grepQuery)}`);
    setGrepHits(res.hits || []);
  };

  const toggleVoiceMic = () => {
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      onNotify('مرورگر فعلی از Web Speech پشتیبانی نمی‌کند.');
      return;
    }
    const rec = new SpeechRec();
    rec.lang = 'fa-IR';
    rec.interimResults = false;
    setListening(true);
    rec.onresult = (ev: any) => {
      const transcript = ev.results?.[0]?.[0]?.transcript || '';
      setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
      setListening(false);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  };

  const speakText = (text: string) => {
    if (!('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text.replace(/[#*`_]/g, ''));
    u.lang = 'fa-IR';
    window.speechSynthesis.speak(u);
  };

  const handleUndoMemory = async (chkId: string) => {
    await apiJson(`/api/security/checkpoints/${chkId}/undo`, { method: 'POST' });
    onRefreshShell();
    onNotify('⏪ ثبت خودکار حافظه لغو شد.');
  };

  const handleRunPython = async () => {
    const res = await apiJson('/api/tools/python', {
      method: 'POST',
      body: JSON.stringify({ code: pyCode }),
    });
    setPyResult(res);
    onRefreshShell();
  };

  const handleProposePatch = async () => {
    const res = await apiJson('/api/tools/patch/propose', {
      method: 'POST',
      body: JSON.stringify({
        relative_path: patchPath,
        new_content: patchContent,
        description: `ویرایش فایل ${patchPath}`,
      }),
    });
    setProposedPatch(res);
  };

  const handleApplyPatch = async () => {
    if (!proposedPatch) return;
    const res = await apiJson('/api/tools/patch/apply', {
      method: 'POST',
      body: JSON.stringify({ patch_id: proposedPatch.patch_id }),
    });
    if (res.applied) {
      onNotify(`✅ پچ روی ${proposedPatch.relative_path} با چک‌پوینت خودکار اعمال شد.`);
      setProposedPatch(null);
    } else {
      onNotify('⚠️ این تغییر نیازمند تأیید امنیتی در پنل سمت راست است.');
    }
    onRefreshShell();
  };

  const showSlashSuggestions = input.startsWith('/');
  const matchingSlash = slashCatalog.filter((s) => s.cmd.startsWith(input.split(' ')[0].toLowerCase()));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: '0.85rem' }}>
      {/* Top Studio Bar: Claude Code / Codex / OMH Modes */}
      {!focusMode && (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.55rem' }}>
          <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
            <button className={`btn btn-xs ${subMode === 'chat' ? 'btn-primary' : ''}`} onClick={() => setSubMode('chat')}>
              <Terminal size={13} /> استودیو کلاود-کد و هرمس
            </button>
            <button className={`btn btn-xs ${subMode === 'grep' ? 'btn-primary' : ''}`} onClick={() => setSubMode('grep')}>
              <Search size={13} /> کاوشگر کد (Grep)
            </button>
            <button className={`btn btn-xs ${subMode === 'diff' ? 'btn-primary' : ''}`} onClick={() => setSubMode('diff')}>
              <FileDiff size={13} /> پچ و Side-by-Side Diff
            </button>
            <button className={`btn btn-xs ${subMode === 'python' ? 'btn-primary' : ''}`} onClick={() => setSubMode('python')}>
              <Code2 size={13} /> مفسر پایتون ایزوله
            </button>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', flexWrap: 'wrap' }}>
            {/* OpenAI Codex 3-Mode Pill */}
            <select
              className="select"
              style={{ width: 'auto', padding: '0.28rem 0.55rem', fontSize: '0.76rem' }}
              value={codexMode}
              onChange={(e) => setCodexMode(e.target.value as any)}
              title="حالت اجرای سبک OpenAI Codex"
            >
              <option value="suggest">Codex: Suggest (پیشنهاد)</option>
              <option value="auto-edit">Codex: Auto-Edit (ویرایش با چک‌پوینت)</option>
              <option value="full-auto">Codex: Full-Auto (خودکار در سندباکس)</option>
            </select>

            <select
              className="select"
              style={{ width: 'auto', padding: '0.28rem 0.55rem', fontSize: '0.76rem' }}
              value={selectedProvider}
              onChange={(e) => setSelectedProvider(e.target.value)}
            >
              <option value="">⚡ روتر هوشمند خودکار (9Router Auto)</option>
              {providers
                .filter((p) => p.enabled)
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    [Tier {p.tier}] {p.name}
                  </option>
                ))}
            </select>

            <button
              className="btn btn-xs"
              onClick={() => {
                setConversationId(null);
                setMessages([]);
              }}
            >
              نشست تازه
            </button>
          </div>
        </div>
      )}

      {subMode === 'chat' && (
        <>
          {/* Live Claude Code `TodoWrite` Checklist Bar */}
          {todos.length > 0 && !focusMode && (
            <div
              className="card-elevated"
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '0.8rem',
                flexWrap: 'wrap',
                padding: '0.6rem 0.9rem',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontSize: '0.78rem', fontWeight: 700, color: 'var(--accent)' }}>
                <CheckSquare size={15} />
                <span>چک‌لیست زندهٔ اجرا (Claude Code TodoWrite):</span>
              </div>
              <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap', flex: 1 }}>
                {todos.map((td, idx) => (
                  <button
                    key={td.id || idx}
                    className="btn btn-xs"
                    onClick={() => toggleTodoStatus(idx)}
                    style={{
                      borderColor: td.status === 'completed' ? 'rgba(16,185,129,0.4)' : td.status === 'in_progress' ? 'var(--border-strong)' : undefined,
                      opacity: td.status === 'completed' ? 0.72 : 1,
                    }}
                  >
                    <span>{td.status === 'completed' ? '✓' : td.status === 'in_progress' ? '●' : '○'}</span>
                    <span style={{ textDecoration: td.status === 'completed' ? 'line-through' : 'none' }}>{td.content}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Conversation Stream */}
          <div
            className="card"
            style={{
              flex: 1,
              overflowY: 'auto',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.9rem',
              padding: '1.1rem',
            }}
          >
            {messages.length === 0 ? (
              <div style={{ margin: 'auto', textAlign: 'center', maxWidth: '620px' }}>
                <h2 style={{ margin: '0 0 0.45rem', fontSize: '1.22rem' }}>
                  استودیو فرماندهی یکپارچه (Hermes × Claude Code × Codex × 9Router)
                </h2>
                <p style={{ color: 'var(--text-muted)', fontSize: '0.86rem', lineHeight: 1.75 }}>
                  از فرمان‌های سریع اسلش (`/`) برای تریاژ کارها، اسکن کد، اجرای گراف موازی `/dag-ulw` یا فشرده‌سازی `/compact`
                  استفاده کنید، یا مستقیم با مشاور استراتژیک خود گفت‌وگو نمایید:
                </p>
                <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: '0.45rem', marginTop: '0.9rem' }}>
                  {slashCatalog.map((sc) => (
                    <button
                      key={sc.cmd}
                      className="btn btn-xs"
                      onClick={() => handleSend(sc.cmd)}
                      title={sc.desc}
                    >
                      <code className="ltr-code" style={{ color: 'var(--accent)', fontWeight: 700 }}>
                        {sc.cmd}
                      </code>
                      <span>{sc.title_fa}</span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m) => {
                const meta = m.metadata || {};
                return (
                  <div
                    key={m.id}
                    style={{
                      alignSelf: m.role === 'user' ? 'flex-start' : 'stretch',
                      maxWidth: m.role === 'user' ? '82%' : '100%',
                      background: m.role === 'user' ? 'rgba(56, 189, 248, 0.14)' : 'var(--bg-elevated)',
                      border: `1px solid ${m.role === 'user' ? 'var(--border-strong)' : 'var(--border-subtle)'}`,
                      borderRadius: '13px',
                      padding: '0.85rem 1.05rem',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
                      <span style={{ fontSize: '0.75rem', fontWeight: 700, color: m.role === 'user' ? 'var(--accent)' : '#a5b4fc' }}>
                        {m.role === 'user' ? 'شما' : `ایکاروس (${meta.provider_name || 'Strategic Core'})`}
                      </span>
                      {m.role === 'assistant' && (
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                          {meta.latency_ms !== undefined && (
                            <span className="badge badge-low ltr-code">
                              {meta.model} • {meta.latency_ms}ms • {meta.tokens_used} tok
                            </span>
                          )}
                          <button className="btn btn-xs" onClick={() => speakText(m.content)} title="خواندن صوتی پاسخ">
                            <Volume2 size={13} />
                          </button>
                        </div>
                      )}
                    </div>

                    <RichMarkdown content={m.content} />

                    {meta.captured_memory && (
                      <div
                        style={{
                          marginTop: '0.65rem',
                          padding: '0.45rem 0.65rem',
                          borderRadius: '8px',
                          background: 'rgba(16, 185, 129, 0.12)',
                          border: '1px solid rgba(16, 185, 129, 0.3)',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          fontSize: '0.76rem',
                        }}
                      >
                        <span>🧠 در حافظهٔ بلندمدت ثبت شد: «{meta.captured_memory.content.slice(0, 65)}»</span>
                        {meta.captured_memory.checkpoint_id && (
                          <button className="btn btn-xs" onClick={() => handleUndoMemory(meta.captured_memory.checkpoint_id)}>
                            <RotateCcw size={11} /> لغو فوری
                          </button>
                        )}
                      </div>
                    )}

                    {Array.isArray(meta.trace_steps) && meta.trace_steps.length > 0 && (
                      <details style={{ marginTop: '0.6rem', fontSize: '0.76rem', color: 'var(--text-muted)' }}>
                        <summary style={{ cursor: 'pointer', fontWeight: 600 }}>
                          🔍 مشاهدهٔ زنجیرهٔ مهندسی و ابزارها ({meta.trace_steps.length} گام)
                        </summary>
                        <div style={{ marginTop: '0.4rem', display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                          {meta.trace_steps.map((st: any, idx: number) => (
                            <div key={idx} style={{ padding: '0.35rem 0.55rem', background: 'var(--bg-base)', borderRadius: '6px' }}>
                              <strong>{st.label}</strong> — <span>{st.detail}</span>
                            </div>
                          ))}
                        </div>
                      </details>
                    )}
                  </div>
                );
              })
            )}
          </div>

          {/* Slash Command Autocomplete Popup + Input Dock */}
          <div className="card" style={{ padding: '0.75rem', position: 'relative' }}>
            {showSlashSuggestions && matchingSlash.length > 0 && (
              <div
                className="card-elevated"
                style={{
                  marginBottom: '0.55rem',
                  display: 'flex',
                  flexWrap: 'wrap',
                  gap: '0.4rem',
                  borderColor: 'var(--border-strong)',
                }}
              >
                {matchingSlash.map((sc) => (
                  <button
                    key={sc.cmd}
                    type="button"
                    className="btn btn-xs"
                    onClick={() => setInput(`${sc.cmd} `)}
                  >
                    <code className="ltr-code" style={{ color: 'var(--accent)', fontWeight: 700 }}>
                      {sc.cmd}
                    </code>
                    <span>{sc.title_fa}</span>
                  </button>
                ))}
              </div>
            )}

            {/* Quick Slash Ribbon */}
            <div style={{ display: 'flex', gap: '0.35rem', overflowX: 'auto', marginBottom: '0.45rem' }}>
              {['/triage', '/scan', '/health', '/finance', '/dag-ulw', '/plan', '/review', '/compact', '/doctor'].map((cmd) => (
                <button key={cmd} type="button" className="btn btn-xs ltr-code" onClick={() => handleSend(cmd)}>
                  {cmd}
                </button>
              ))}
            </div>

            {imageNote && (
              <div style={{ fontSize: '0.75rem', color: 'var(--accent)', marginBottom: '0.4rem' }}>
                🖼️ تصویر پیوست‌شده برای Vision: {imageNote}
              </div>
            )}

            <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-end' }}>
              <textarea
                rows={2}
                className="textarea"
                placeholder="پیام یا فرمان اسلش (مثلاً /triage یا /dag-ulw طراحی سرویس کش)..."
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleSend();
                  }
                }}
              />
              <button type="button" className={`btn ${listening ? 'btn-danger' : ''}`} onClick={toggleVoiceMic} title="تایپ صوتی">
                <Mic size={17} />
              </button>
              <label className="btn" title="پیوست تصویر Vision" style={{ cursor: 'pointer' }}>
                <ImagePlus size={17} />
                <input
                  type="file"
                  accept="image/*"
                  style={{ display: 'none' }}
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) setImageNote(`${f.name} (${Math.round(f.size / 1024)} KB)`);
                  }}
                />
              </label>
              <button type="button" className="btn btn-primary" disabled={sending} onClick={() => handleSend()}>
                <Send size={16} />
                {sending ? 'در حال اجرا...' : 'ارسال'}
              </button>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: '0.45rem', fontSize: '0.74rem', color: 'var(--text-muted)' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', cursor: 'pointer' }}>
                <input type="checkbox" checked={localOnly} onChange={(e) => setLocalOnly(e.target.checked)} />
                <Lock size={12} /> حالت محرمانه (ارسال صرفاً به مدل‌های لوکال)
              </label>
              <span>پالت فرمان سراسری: Ctrl + K</span>
            </div>
          </div>
        </>
      )}

      {subMode === 'grep' && (
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.8rem' }}>
          <h3 style={{ margin: 0, fontSize: '1rem' }}>🔎 کاوشگر سریع کدهای مخزن (سبک Claude Code Grep)</h3>
          <form onSubmit={runGrep} style={{ display: 'flex', gap: '0.5rem' }}>
            <input
              className="input ltr-code"
              value={grepQuery}
              onChange={(e) => setGrepQuery(e.target.value)}
              placeholder="عبارت یا Regex برای جست‌وجو در کدها..."
            />
            <button type="submit" className="btn btn-primary">
              جست‌وجو
            </button>
          </form>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem', maxHeight: '420px', overflowY: 'auto' }}>
            {grepHits.map((h, i) => (
              <div key={i} className="card-elevated ltr-code">
                <div style={{ color: 'var(--accent)', fontWeight: 700, fontSize: '0.78rem' }}>
                  {h.file}:{h.line}
                </div>
                <div style={{ color: 'var(--text-muted)', marginTop: '0.2rem' }}>{h.snippet}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {subMode === 'diff' && (
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.8rem' }}>
          <h3 style={{ margin: 0, fontSize: '1rem' }}>🛠️ استودیو پچ، پیش‌نمایش Side-by-Side Diff و چک‌پوینت خودکار</h3>
          <div style={{ display: 'flex', gap: '0.6rem' }}>
            <input
              className="input ltr-code"
              value={patchPath}
              onChange={(e) => setPatchPath(e.target.value)}
              placeholder="مسیر نسبی فایل"
            />
            <button className="btn btn-primary" onClick={handleProposePatch}>
              تولید پیش‌نمایش Diff
            </button>
          </div>
          <textarea rows={7} className="textarea ltr-code" value={patchContent} onChange={(e) => setPatchContent(e.target.value)} />
          {proposedPatch && (
            <div className="card-elevated">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.55rem' }}>
                <span className="ltr-code">
                  {proposedPatch.relative_path} (+{proposedPatch.added_lines} / -{proposedPatch.removed_lines})
                </span>
                <button className="btn btn-primary btn-xs" onClick={handleApplyPatch}>
                  اعمال پچ با ایجاد چک‌پوینت برگشت‌پذیر
                </button>
              </div>
              <div style={{ maxHeight: '260px', overflowY: 'auto', border: '1px solid var(--border-subtle)', borderRadius: 8 }}>
                <table className="diff-table">
                  <tbody>
                    {proposedPatch.side_by_side.map((r: any, i: number) => (
                      <tr key={i}>
                        <td style={{ width: '36px', color: 'var(--text-muted)' }}>{r.left_line ?? ''}</td>
                        <td className={r.type === 'delete' || r.type === 'replace' ? 'diff-del' : ''} style={{ width: '50%' }}>
                          {r.left_text}
                        </td>
                        <td style={{ width: '36px', color: 'var(--text-muted)' }}>{r.right_line ?? ''}</td>
                        <td className={r.type === 'insert' || r.type === 'replace' ? 'diff-add' : ''} style={{ width: '50%' }}>
                          {r.right_text}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {subMode === 'python' && (
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.8rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h3 style={{ margin: 0, fontSize: '1rem' }}>🐍 مفسر کد پایتون ایزوله</h3>
            <button className="btn btn-primary" onClick={handleRunPython}>
              <Play size={14} /> اجرای ایزوله
            </button>
          </div>
          <textarea rows={8} className="textarea ltr-code" value={pyCode} onChange={(e) => setPyCode(e.target.value)} />
          {pyResult && (
            <div className="card-elevated ltr-code">
              <div style={{ marginBottom: '0.35rem', color: pyResult.ok ? 'var(--success)' : 'var(--danger)' }}>
                Exit Code: {pyResult.exit_code} • Sandbox: {pyResult.sandbox_driver}
              </div>
              <pre style={{ margin: 0, whiteSpace: 'pre-wrap' }}>{pyResult.stdout || pyResult.stderr}</pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
