import React, { useEffect, useState } from 'react';
import { Clock, Cpu, Database, GitPullRequest, Play, Plug, Send, ShieldAlert } from 'lucide-react';
import { apiJson } from '../api';

interface Props {
  onRefreshShell: () => void;
  onNotify: (msg: string) => void;
}

export const EcosystemEvolutionView: React.FC<Props> = ({ onRefreshShell, onNotify }) => {
  const [mcpServers, setMcpServers] = useState<any[]>([]);
  const [connectors, setConnectors] = useState<any>(null);
  const [cronJobs, setCronJobs] = useState<any[]>([]);
  const [evolutionItems, setEvolutionItems] = useState<any[]>([]);
  const [datasetStats, setDatasetStats] = useState<any>(null);
  const [exportedInfo, setExportedInfo] = useState<any>(null);

  // Forms
  const [mcpName, setMcpName] = useState('');
  const [mcpCmd, setMcpCmd] = useState('');
  const [tgToken, setTgToken] = useState('');
  const [tgChatId, setTgChatId] = useState('');
  const [evoTitle, setEvoTitle] = useState('');
  const [evoModule, setEvoModule] = useState('icarus/swarm.py');

  const load = async () => {
    const [mcp, conn, cron, evo, ds] = await Promise.all([
      apiJson('/api/mcp/servers'),
      apiJson('/api/connectors/status'),
      apiJson('/api/cron'),
      apiJson('/api/evolution'),
      apiJson('/api/datasets/stats'),
    ]);
    setMcpServers(mcp.servers || []);
    setConnectors(conn);
    setCronJobs(cron.jobs || []);
    setEvolutionItems(evo.items || []);
    setDatasetStats(ds);
    if (conn.telegram?.allowed_chat_id) setTgChatId(conn.telegram.allowed_chat_id);
  };

  useEffect(() => {
    load();
  }, []);

  const handleAddMcp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mcpName.trim() || !mcpCmd.trim()) return;
    await apiJson('/api/mcp/servers', {
      method: 'POST',
      body: JSON.stringify({
        name: mcpName.trim(),
        transport: mcpCmd.startsWith('http') ? 'sse' : 'stdio',
        command_or_url: mcpCmd.trim(),
      }),
    });
    setMcpName('');
    setMcpCmd('');
    await load();
    onNotify('🔌 سرور MCP ثبت و ابزارهای آن کاوش شد.');
  };

  const handleSaveTelegram = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!tgChatId.trim()) return;
    await apiJson('/api/connectors/telegram', {
      method: 'POST',
      body: JSON.stringify({
        bot_token: tgToken.trim() || null,
        allowed_chat_id: tgChatId.trim(),
        enabled: true,
      }),
    });
    setTgToken('');
    await load();
    onNotify('📱 ربات تلگرام شخصی (محدود به آیدی عددی شما + پشتیبانی ویس) ذخیره شد.');
  };

  const handleRunCron = async (jobId: string) => {
    const res = await apiJson(`/api/cron/${jobId}/run`, { method: 'POST' });
    await load();
    onRefreshShell();
    onNotify(res.summary || 'وظیفهٔ پس‌زمینه اجرا شد.');
  };

  const handleProposeCoreEvo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!evoTitle.trim()) return;
    await apiJson('/api/evolution/propose-core', {
      method: 'POST',
      body: JSON.stringify({
        title: evoTitle.trim(),
        rationale: 'پیشنهاد تکاملی برای بهینه‌سازی کارایی هسته در شاخهٔ ایزوله',
        target_module: evoModule,
        proposed_diff: `--- a/${evoModule}\n+++ b/${evoModule}\n@@ -1,2 +1,3 @@\n+# Self-evolution optimization`,
      }),
    });
    setEvoTitle('');
    await load();
    onRefreshShell();
    onNotify('🛡️ پیشنهاد ارتقای هستهٔ ایکاروس ثبت شد و در پنل راست منتظر تأیید دو مرحله‌ای (Red-Zone) است!');
  };

  const handleExportDataset = async () => {
    const res = await apiJson('/api/datasets/export', { method: 'POST' });
    setExportedInfo(res);
    onNotify('📦 دیتاست‌های استاندارد ChatML، ShareGPT و DPO با حذف اسرار خروجی گرفته شدند!');
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      {/* Row 1: MCP Client + Personal Telegram & GitHub Connectors */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(330px, 1fr))', gap: '0.9rem' }}>
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
          <h3 style={{ margin: 0, fontSize: '0.96rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Plug size={16} color="var(--accent)" />
            <span>کلاینت استاندارد MCP (Model Context Protocol)</span>
          </h3>
          <form onSubmit={handleAddMcp} style={{ display: 'flex', gap: '0.4rem' }}>
            <input
              className="input"
              placeholder="نام سرور (مثلاً Filesystem)"
              value={mcpName}
              onChange={(e) => setMcpName(e.target.value)}
            />
            <input
              className="input ltr-code"
              placeholder="npx ... یا https://.../sse"
              value={mcpCmd}
              onChange={(e) => setMcpCmd(e.target.value)}
            />
            <button type="submit" className="btn btn-primary">
              اتصال
            </button>
          </form>
          {mcpServers.length === 0 ? (
            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
              هر سرور MCP محلی (`stdio`) یا راه دور (`SSE`) را بدون کدنویسی به ایکاروس متصل کنید.
            </div>
          ) : (
            mcpServers.map((s) => (
              <div key={s.id} className="card-elevated" style={{ fontSize: '0.8rem' }}>
                <strong>{s.name}</strong> (<code className="ltr-code">{s.transport}</code>) — {s.command_or_url}
              </div>
            ))
          )}
        </div>

        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
          <h3 style={{ margin: 0, fontSize: '0.96rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Send size={16} color="#38bdf8" />
            <span>ربات تلگرام شخصی امن + وضعیت GitHub</span>
          </h3>
          <form onSubmit={handleSaveTelegram} style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
            <input
              className="input ltr-code"
              style={{ flex: 1 }}
              placeholder="Bot Token (از BotFather)"
              value={tgToken}
              onChange={(e) => setTgToken(e.target.value)}
            />
            <input
              className="input ltr-code"
              style={{ width: '140px' }}
              placeholder="Chat ID عددی شما"
              value={tgChatId}
              onChange={(e) => setTgChatId(e.target.value)}
            />
            <button type="submit" className="btn btn-primary">
              ذخیره
            </button>
          </form>
          {connectors?.github?.ok && (
            <div className="card-elevated" style={{ fontSize: '0.78rem', display: 'flex', justifyContent: 'space-between' }}>
              <span>
                <GitPullRequest size={13} style={{ verticalAlign: 'middle' }} /> شاخهٔ فعال Git:{' '}
                <code className="ltr-code">{connectors.github.branch}</code>
              </span>
              <span>فایل‌های تغییریافته: {connectors.github.modified_files_count}</span>
            </div>
          )}
        </div>
      </div>

      {/* Row 2: Proactive Background Daemon & Cron Triggers */}
      <div className="card">
        <h3 style={{ margin: '0 0 0.65rem', fontSize: '0.96rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          <Clock size={16} color="var(--warning)" />
          <span>موتور پیش‌قدم پس‌زمینه (گزارش استراتژیک صبحگاهی، مرور شبانه و پایش پوشهٔ Inbox)</span>
        </h3>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '0.65rem' }}>
          {cronJobs.map((j) => (
            <div key={j.id} className="card-elevated" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: '0.5rem' }}>
              <div>
                <div style={{ fontWeight: 700, fontSize: '0.84rem' }}>{j.name}</div>
                <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                  زمان‌بندی: {j.next_run_hint} (<code className="ltr-code">{j.schedule_expr}</code>)
                </div>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                  {j.last_run_at ? `آخرین اجرا: ${j.last_run_at.slice(11, 19)}` : 'آمادهٔ اجرا'}
                </span>
                <button className="btn btn-xs" onClick={() => handleRunCron(j.id)}>
                  <Play size={11} /> اجرای فوری اکنون
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Row 3: Dual Self-Evolution + Local LLM Training Dataset Studio */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(330px, 1fr))', gap: '0.9rem' }}>
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
          <h3 style={{ margin: 0, fontSize: '0.96rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <ShieldAlert size={16} color="#f87171" />
            <span>تکامل دوگانه: درس‌آموخته‌ها و پیشنهاد ارتقای هسته (Red-Zone)</span>
          </h3>
          <form onSubmit={handleProposeCoreEvo} style={{ display: 'flex', gap: '0.4rem' }}>
            <input
              className="input"
              placeholder="پیشنهاد بهینه‌سازی هستهٔ ایکاروس..."
              value={evoTitle}
              onChange={(e) => setEvoTitle(e.target.value)}
            />
            <input
              className="input ltr-code"
              style={{ width: '135px' }}
              value={evoModule}
              onChange={(e) => setEvoModule(e.target.value)}
            />
            <button type="submit" className="btn btn-danger">
              ثبت پیشنهاد
            </button>
          </form>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', maxHeight: '170px', overflowY: 'auto' }}>
            {evolutionItems.map((it) => (
              <div key={it.id} className="card-elevated" style={{ fontSize: '0.78rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <strong>{it.title}</strong>
                  <span className="badge badge-low">{it.kind}</span>
                </div>
                <div style={{ color: 'var(--text-muted)', marginTop: '0.2rem' }}>{it.content}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="card" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: '0.65rem' }}>
          <div>
            <h3 style={{ margin: 0, fontSize: '0.96rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <Database size={16} color="var(--success)" />
              <span>استودیو پالایش داده و ساخت دیتاست مدل اختصاصی (SFT / DPO)</span>
            </h3>
            {datasetStats && (
              <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginTop: '0.5rem', lineHeight: 1.7 }}>
                <div>
                  • گفت‌وگوهای ثبت‌شده: <strong>{datasetStats.conversations_count}</strong> ({datasetStats.messages_count} پیام)
                </div>
                <div>
                  • سنتزهای تکمیل‌شدهٔ لشکر ایجنت‌ها: <strong>{datasetStats.completed_swarms_count}</strong>
                </div>
                <div>
                  • رکوردهای قبلی Coding Harness: <strong>{datasetStats.legacy_harness_records_count}</strong>
                </div>
                <div style={{ fontSize: '0.74rem', marginTop: '0.3rem', color: 'var(--accent)' }}>
                  <Cpu size={12} style={{ verticalAlign: 'middle' }} /> {datasetStats.target_architecture_note}
                </div>
              </div>
            )}
          </div>

          <div>
            <button className="btn btn-primary" style={{ width: '100%' }} onClick={handleExportDataset}>
              تولید و خروجی دیتاست‌های استاندارد (ChatML + ShareGPT + DPO JSONL)
            </button>
            {exportedInfo && (
              <div className="ltr-code" style={{ fontSize: '0.72rem', color: 'var(--success)', marginTop: '0.45rem' }}>
                Exported: {exportedInfo.chatml_examples} ChatML, {exportedInfo.dpo_pairs} DPO pairs → .icarus_data/datasets/
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
