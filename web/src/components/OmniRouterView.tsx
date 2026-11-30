import React, { useEffect, useState } from 'react';
import { ArrowLeft, Check, Copy, HeartPulse, KeyRound, Layers, ShieldOff, Terminal, Zap } from 'lucide-react';
import { apiJson } from '../api';
import { RouterProvider } from '../types';

interface Props {
  providers: RouterProvider[];
  rtkEnabled: boolean;
  totalRtkSaved: number;
  offlineShield: boolean;
  onRefresh: () => void;
  onNotify: (msg: string) => void;
}

export const OmniRouterView: React.FC<Props> = ({
  providers,
  rtkEnabled,
  totalRtkSaved,
  offlineShield,
  onRefresh,
  onNotify,
}) => {
  const [doctorReport, setDoctorReport] = useState<any>(null);
  const [omhLanes, setOmhLanes] = useState<Record<string, any>>({});
  const [checking, setChecking] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [keysInput, setKeysInput] = useState('');
  const [baseUrlInput, setBaseUrlInput] = useState('');
  const [modelsInput, setModelsInput] = useState('');
  const [copied, setCopied] = useState(false);
  const [activeCliTab, setActiveCliTab] = useState<'claude' | 'codex' | 'hermes' | 'cursor'>('claude');

  const gatewayUrl = `${window.location.origin}/v1`;

  useEffect(() => {
    apiJson('/api/harness/catalog').then((res) => setOmhLanes(res.omh_lanes || {}));
  }, []);

  const copyText = (txt: string, label: string) => {
    navigator.clipboard?.writeText(txt);
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
    onNotify(`${label} کپی شد!`);
  };

  const cliSnippets: Record<string, string> = {
    claude: `# اتصال مستقیم Claude Code به درگاه 9Router ایکاروس\nexport ANTHROPIC_BASE_URL="${gatewayUrl}"\nexport OPENAI_BASE_URL="${gatewayUrl}"\nexport OPENAI_API_KEY="icarus-local-router"\nclaude`,
    codex: `# اتصال مستقیم OpenAI Codex CLI به درگاه 9Router ایکاروس\nexport OPENAI_BASE_URL="${gatewayUrl}"\nexport OPENAI_API_KEY="icarus-local-router"\ncodex --model icarus-auto`,
    hermes: `# اتصال مستقیم Hermes Agent / oh-my-hermes به ایکاروس\nhermes config set provider.base_url "${gatewayUrl}"\nhermes config set provider.model "icarus-auto"\nhermes`,
    cursor: `Cursor / Cline / OpenCode Settings:\n  Base URL: ${gatewayUrl}\n  API Key:  icarus-local-router\n  Model:    icarus-auto`,
  };

  const runDoctor = async () => {
    setChecking(true);
    try {
      const rep = await apiJson('/api/router/doctor');
      setDoctorReport(rep);
      onNotify('🩺 سلامت تمامی مسیرهای ۳ لایه بررسی شد.');
    } finally {
      setChecking(false);
    }
  };

  const toggleRtk = async () => {
    await apiJson('/api/system/rtk', {
      method: 'POST',
      body: JSON.stringify({ enabled: !rtkEnabled }),
    });
    onRefresh();
  };

  const startEdit = (p: RouterProvider) => {
    setEditingId(p.id);
    setBaseUrlInput(p.base_url);
    setModelsInput(p.models.join(', '));
    setKeysInput('');
  };

  const saveProvider = async (p: RouterProvider) => {
    const payload: any = {
      id: p.id,
      name: p.name,
      tier: p.tier,
      protocol: p.protocol,
      base_url: baseUrlInput.trim(),
      models: modelsInput
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
      enabled: p.enabled ? 1 : 0,
    };
    if (keysInput.trim()) {
      payload.api_keys = keysInput
        .split('\n')
        .map((k) => k.trim())
        .filter(Boolean);
    }
    await apiJson('/api/router/providers', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    setEditingId(null);
    onRefresh();
    onNotify(`تنظیمات و کلیدهای چرخشی «${p.name}» ذخیره شد.`);
  };

  const toggleProviderEnabled = async (p: RouterProvider) => {
    await apiJson('/api/router/providers', {
      method: 'POST',
      body: JSON.stringify({ id: p.id, enabled: p.enabled ? 0 : 1 }),
    });
    onRefresh();
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.05rem' }}>
      {/* Hero 9Router Waterfall Pipeline Banner */}
      <div className="hero-banner">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem' }}>
          <div>
            <h2 style={{ margin: '0 0 0.35rem', fontSize: '1.16rem' }}>
              ⚡ درگاه هوشمند 9Router Pro + زنجیرهٔ مسیرهای تخصصی Oh-My-Hermes
            </h2>
            <div style={{ fontSize: '0.83rem', color: 'var(--text-muted)' }}>
              فشرده‌سازی خودکار ۲۰ تا ۴۰ درصد توکن با `RTK Token Saver`، چرخش چند اکانت بدون برخورد به Rate-Limit، و اتصال یکپارچهٔ تمام ابزارهای کدنویسی شما:
            </div>
          </div>

          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <button className={`btn ${rtkEnabled ? 'btn-emerald' : ''}`} onClick={toggleRtk}>
              <Zap size={15} />
              RTK Token Saver: {rtkEnabled ? 'فعال (-35%)' : 'خاموش'} ({totalRtkSaved} ذخیره)
            </button>
            <button className="btn" onClick={runDoctor} disabled={checking}>
              <HeartPulse size={15} color="var(--accent)" />
              {checking ? 'در حال تست...' : 'اجرای Doctor'}
            </button>
          </div>
        </div>

        {/* 9Router Visual 3-Tier Failover Waterfall */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: '1fr auto 1fr auto 1fr',
            alignItems: 'center',
            gap: '0.5rem',
            marginTop: '1rem',
          }}
        >
          <div className="kpi-tile">
            <div style={{ fontSize: '0.73rem', color: '#fb923c', fontWeight: 700 }}>TIER 1 • SUBSCRIPTION / FLAGSHIP</div>
            <div style={{ fontSize: '0.83rem', marginTop: '0.2rem' }}>Claude, GPT-4.1, Gemini 2.5, OpenRouter</div>
          </div>
          <ArrowLeft size={18} color="var(--text-muted)" />
          <div className="kpi-tile">
            <div style={{ fontSize: '0.73rem', color: 'var(--accent)', fontWeight: 700 }}>TIER 2 • ULTRA-FAST & ECONOMY</div>
            <div style={{ fontSize: '0.83rem', marginTop: '0.2rem' }}>DeepSeek V3/R1, Groq LPU ($0.2/1M)</div>
          </div>
          <ArrowLeft size={18} color="var(--text-muted)" />
          <div className="kpi-tile">
            <div style={{ fontSize: '0.73rem', color: 'var(--success)', fontWeight: 700 }}>TIER 3 • FREE & LOCAL ZERO-DOWNTIME</div>
            <div style={{ fontSize: '0.83rem', marginTop: '0.2rem' }}>Ollama, llama.cpp + موتور داخلی ایکاروس</div>
          </div>
        </div>
      </div>

      {offlineShield && (
        <div className="card-elevated" style={{ borderColor: 'var(--warning)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <ShieldOff size={16} color="var(--warning)" />
          <span>سپر آفلاین فعال است: فقط مسیرهای محلی Tier 3 مجاز به پاسخ‌دهی هستند.</span>
        </div>
      )}

      {/* Ready Config Snippets for Claude Code, Codex, Hermes & Cursor */}
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.65rem' }}>
          <div style={{ fontWeight: 700, fontSize: '0.94rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <Terminal size={16} color="var(--accent)" />
            <span>اتصال یک‌کلیکی ابزارهای بیرونی به درگاه 9Router داخلی ایکاروس</span>
          </div>
          <div style={{ display: 'flex', gap: '0.35rem' }}>
            {(['claude', 'codex', 'hermes', 'cursor'] as const).map((k) => (
              <button
                key={k}
                className={`btn btn-xs ltr-code ${activeCliTab === k ? 'btn-primary' : ''}`}
                onClick={() => setActiveCliTab(k)}
              >
                {k === 'claude' ? 'Claude Code' : k === 'codex' ? 'OpenAI Codex' : k === 'hermes' ? 'Hermes / OMH' : 'Cursor / Cline'}
              </button>
            ))}
          </div>
        </div>

        <div style={{ position: 'relative' }}>
          <pre
            className="ltr-code"
            style={{
              margin: 0,
              padding: '0.85rem 1rem',
              background: '#050811',
              borderRadius: '10px',
              border: '1px solid var(--border-subtle)',
              overflowX: 'auto',
            }}
          >
            {cliSnippets[activeCliTab]}
          </pre>
          <button
            className="btn btn-xs"
            style={{ position: 'absolute', top: '0.55rem', right: '0.55rem' }}
            onClick={() => copyText(cliSnippets[activeCliTab], 'کانفیگ اتصال')}
          >
            {copied ? <Check size={12} /> : <Copy size={12} />} کپی کانفیگ
          </button>
        </div>
      </div>

      {/* Oh-My-Hermes Specialized Model Lanes */}
      {Object.keys(omhLanes).length > 0 && (
        <div className="card">
          <h3 style={{ margin: '0 0 0.65rem', fontSize: '0.95rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <Layers size={16} color="#c084fc" />
            <span>مسیرهای تخصصی مدل‌ها به سبک Oh-My-Hermes (`Model Lanes`)</span>
          </h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.65rem' }}>
            {Object.entries(omhLanes).map(([laneKey, ln]: [string, any]) => (
              <div key={laneKey} className="card-elevated" style={{ borderTop: `3px solid ${ln.color}` }}>
                <div style={{ fontWeight: 700, fontSize: '0.85rem', color: ln.color }}>{ln.title_fa}</div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', margin: '0.25rem 0 0.45rem' }}>{ln.description}</div>
                <div className="ltr-code" style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                  Chain: {ln.default_chain.join(' → ')}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {doctorReport && (
        <div className="card">
          <h4 style={{ margin: '0 0 0.5rem', fontSize: '0.9rem' }}>🩺 نتیجهٔ بررسی Doctor ({doctorReport.checked_at})</h4>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '0.5rem' }}>
            {doctorReport.routes.map((r: any) => (
              <div key={r.id} className="card-elevated" style={{ fontSize: '0.78rem' }}>
                <div style={{ fontWeight: 700 }}>{r.name}</div>
                <div style={{ color: r.status === 'healthy' || r.status === 'configured_ready' ? 'var(--success)' : 'var(--text-muted)' }}>
                  وضعیت: {r.status}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Provider Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '0.85rem' }}>
        {providers.map((p) => (
          <div key={p.id} className="card" style={{ opacity: p.enabled ? 1 : 0.6 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.5rem' }}>
              <div>
                <div style={{ fontWeight: 700, fontSize: '0.92rem' }}>{p.name}</div>
                <div className="ltr-code" style={{ color: 'var(--text-muted)', fontSize: '0.73rem', marginTop: '0.15rem' }}>
                  {p.base_url} ({p.protocol})
                </div>
              </div>
              <span className={`badge ${p.tier === 1 ? 'badge-high' : p.tier === 2 ? 'badge-normal' : 'badge-green'}`}>
                Tier {p.tier} {p.is_local ? '• Local' : ''}
              </span>
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem', margin: '0.6rem 0' }}>
              {p.models.map((m) => (
                <span key={m} className="badge badge-low ltr-code">
                  {m}
                </span>
              ))}
            </div>

            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '0.6rem' }}>
              مصرف امروز: {p.used_tokens_today.toLocaleString()} / {p.daily_quota_tokens.toLocaleString()} توکن • اکانت‌های چرخشی:{' '}
              <strong>{p.configured_accounts_count}</strong>
            </div>

            {editingId === p.id ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem', marginTop: '0.5rem' }}>
                <input className="input ltr-code" value={baseUrlInput} onChange={(e) => setBaseUrlInput(e.target.value)} />
                <input className="input ltr-code" value={modelsInput} onChange={(e) => setModelsInput(e.target.value)} />
                <textarea
                  rows={3}
                  className="textarea ltr-code"
                  value={keysInput}
                  onChange={(e) => setKeysInput(e.target.value)}
                  placeholder="کلیدهای API (هر خط یک کلید برای چرخش خودکار Round-Robin)"
                />
                <div style={{ display: 'flex', gap: '0.4rem' }}>
                  <button className="btn btn-primary btn-xs" onClick={() => saveProvider(p)}>
                    ذخیره
                  </button>
                  <button className="btn btn-xs" onClick={() => setEditingId(null)}>
                    انصراف
                  </button>
                </div>
              </div>
            ) : (
              <div style={{ display: 'flex', gap: '0.4rem' }}>
                <button className="btn btn-xs" onClick={() => startEdit(p)}>
                  <KeyRound size={12} /> کلیدها و مدل‌ها
                </button>
                <button className="btn btn-xs" onClick={() => toggleProviderEnabled(p)}>
                  {p.enabled ? 'غیرفعال' : 'فعال'}
                </button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};
