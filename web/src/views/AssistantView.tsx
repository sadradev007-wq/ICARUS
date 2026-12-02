import React, { useEffect, useRef, useState } from 'react';
import { Lock, Plus, Send } from 'lucide-react';
import { apiJson } from '../api';
import { RichMarkdown } from '../components/RichMarkdown';

interface Props {
  onRefreshShell: () => Promise<void>;
  onNotify: (msg: string) => void;
}

const QUICK_PROMPTS = [
  { label: 'تحلیل جامع سلامت امروز من', text: '/health-council بررسی وضعیت امروز من' },
  { label: 'بررسی وضعیت مالی و بودجه ماه', text: '/finance-council تحلیل جریان نقدی و ریسک‌ها' },
  { label: 'خلاصه سریع سلامت', text: '/health' },
  { label: 'گزارش سریع دارایی و پس‌انداز', text: '/finance' },
];

export const AssistantView: React.FC<Props> = ({ onRefreshShell, onNotify }) => {
  const [messages, setMessages] = useState<any[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [input, setInput] = useState('');
  const [localOnly, setLocalOnly] = useState(true);
  const [sending, setSending] = useState(false);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    apiJson<{ conversations: any[] }>('/api/chat/conversations')
      .then((res) => {
        if (res.conversations?.length > 0) {
          const latest = res.conversations[0];
          setConversationId(latest.id);
          setMessages(latest.messages || []);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length]);

  const sendMessage = async (customText?: string) => {
    const text = (customText ?? input).trim();
    if (!text || sending) return;
    if (!customText) setInput('');
    setSending(true);
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: 'user', content: text }]);
    try {
      const res = await apiJson<any>('/api/chat/send', {
        method: 'POST',
        body: JSON.stringify({
          message: text,
          conversation_id: conversationId,
          local_only: localOnly,
        }),
      });
      setConversationId(res.conversation_id);
      setMessages((prev) => [...prev, res.assistant_message]);
      await onRefreshShell();
    } catch (err: any) {
      onNotify(`خطا در ارسال پیام: ${err.message}`);
    } finally {
      setSending(false);
    }
  };

  const startNewChat = () => {
    setConversationId(null);
    setMessages([]);
  };

  return (
    <div className="page-container" style={{ height: 'calc(100vh - 8.6rem)', gap: '0.9rem' }}>
      <header className="page-header">
        <div>
          <h1 className="page-title">دستیار هوشمند</h1>
          <p className="page-subtitle">گفتگو درباره کارهای روزانه، برنامه‌ریزی، سلامت و امور مالی</p>
        </div>
        <div className="header-actions">
          <button
            className={`btn btn-sm ${localOnly ? 'btn-primary' : ''}`}
            onClick={() => setLocalOnly((v) => !v)}
            title="عدم ارسال داده به سرویس‌های خارجی"
          >
            <Lock size={14} /> {localOnly ? 'حالت محرمانه محلی' : 'حالت عادی'}
          </button>
          <button className="btn btn-sm" onClick={startNewChat}>
            <Plus size={14} /> گفتگوی تازه
          </button>
        </div>
      </header>

      {/* Clean Message Thread */}
      <div
        className="panel"
        style={{
          flex: 1,
          minHeight: 0,
          overflowY: 'auto',
          justifyContent: messages.length === 0 ? 'center' : 'flex-start',
        }}
      >
        {messages.length === 0 ? (
          <div style={{ maxWidth: 560, margin: '0 auto', textAlign: 'center' }}>
            <h3 style={{ margin: '0 0 0.4rem', fontSize: '1.08rem' }}>چطور می‌توانم کمکتان کنم؟</h3>
            <p className="panel-desc" style={{ marginBottom: '1.1rem' }}>
              می‌توانید سؤال بپرسید، تراکنش مالی را با متن ساده ثبت کنید یا گزارش تحلیلی سلامت و بودجه بخواهید.
            </p>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', justifyContent: 'center' }}>
              {QUICK_PROMPTS.map((qp) => (
                <button key={qp.label} className="btn btn-sm" onClick={() => sendMessage(qp.text)}>
                  {qp.label}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
            {messages.map((m) => {
              const isUser = m.role === 'user';
              return (
                <div
                  key={m.id}
                  style={{
                    alignSelf: isUser ? 'flex-start' : 'stretch',
                    maxWidth: isUser ? '82%' : '100%',
                    background: isUser ? 'var(--accent-soft)' : 'var(--bg-subtle)',
                    border: '1px solid var(--border)',
                    borderRadius: '12px',
                    padding: '0.85rem 1.05rem',
                  }}
                >
                  <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--text-muted)', marginBottom: '0.3rem' }}>
                    {isUser ? 'شما' : 'دستیار ایکاروس'}
                  </div>
                  <RichMarkdown content={m.content || ''} />
                </div>
              );
            })}
            <div ref={endRef} />
          </div>
        )}
      </div>

      {/* Composer */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendMessage();
        }}
        className="panel"
        style={{ padding: '0.75rem 0.9rem' }}
      >
        <div style={{ display: 'flex', gap: '0.55rem', alignItems: 'center' }}>
          <input
            className="input"
            placeholder="پیام خود را بنویسید..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
          <button type="submit" className="btn btn-primary" disabled={sending || !input.trim()}>
            <Send size={15} /> {sending ? 'در حال پاسخ...' : 'ارسال'}
          </button>
        </div>
      </form>
    </div>
  );
};
