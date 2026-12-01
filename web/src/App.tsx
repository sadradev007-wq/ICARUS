import React, { useCallback, useEffect, useState } from 'react';
import {
  Brain,
  Calendar,
  Command,
  Compass,
  Cpu,
  Eye,
  GitBranch,
  HeartPulse,
  Landmark,
  MessageSquare,
  Moon,
  Plug,
  Shield,
  Sun,
  Users,
} from 'lucide-react';
import { apiJson } from './api';
import { ActiveTab, ApprovalItem, RouterProvider, SwarmRun, SystemState, TaskItem } from './types';
import { LeftTaskDrawer } from './components/LeftTaskDrawer';
import { RightAgentInspector } from './components/RightAgentInspector';
import { TriageChiefView } from './components/TriageChiefView';
import { CommandChatView } from './components/CommandChatView';
import { HealthStudioView } from './components/HealthStudioView';
import { FinanceStudioView } from './components/FinanceStudioView';
import { SwarmMatrixView } from './components/SwarmMatrixView';
import { OmniRouterView } from './components/OmniRouterView';
import { IdeaDagView } from './components/IdeaDagView';
import { JalaliCalendarView } from './components/JalaliCalendarView';
import { KnowledgeBrainView } from './components/KnowledgeBrainView';
import { EcosystemEvolutionView } from './components/EcosystemEvolutionView';
import { RedZoneModal } from './components/RedZoneModal';
import { CommandPalette } from './components/CommandPalette';

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<ActiveTab>('triage');
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');
  const [focusMode, setFocusMode] = useState(false);
  const [drawerCollapsed, setDrawerCollapsed] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);

  const [sysState, setSysState] = useState<SystemState | null>(null);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [providers, setProviders] = useState<RouterProvider[]>([]);
  const [swarmRuns, setSwarmRuns] = useState<SwarmRun[]>([]);
  const [memories, setMemories] = useState<Array<{ id: string; scope: string; content: string; local_only: number }>>([]);
  const [redModalApproval, setRedModalApproval] = useState<ApprovalItem | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 4000);
  }, []);

  const refreshShell = useCallback(async () => {
    try {
      const [st, tk, pr, sw, mm] = await Promise.all([
        apiJson<SystemState>('/api/system/state'),
        apiJson<{ tasks: TaskItem[] }>('/api/tasks?include_completed=true'),
        apiJson<{ providers: RouterProvider[] }>('/api/router/providers'),
        apiJson<{ runs: SwarmRun[] }>('/api/swarm/runs'),
        apiJson<{ memories: any[] }>('/api/memory'),
      ]);
      setSysState(st);
      setTasks(tk.tasks || []);
      setProviders(pr.providers || []);
      setSwarmRuns(sw.runs || []);
      setMemories(mm.memories || []);
    } catch {
      // retry silently
    }
  }, []);

  useEffect(() => {
    refreshShell();
  }, [refreshShell]);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  useEffect(() => {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/events`);
    ws.onmessage = () => {
      refreshShell();
    };
    return () => ws.close();
  }, [refreshShell]);

  useEffect(() => {
    const onKey = (ev: KeyboardEvent) => {
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'k') {
        ev.preventDefault();
        setPaletteOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const toggleOfflineShield = async () => {
    if (!sysState) return;
    const next = !sysState.offline_shield;
    await apiJson('/api/system/offline-shield', {
      method: 'POST',
      body: JSON.stringify({ enabled: next }),
    });
    await refreshShell();
    showToast(next ? '🛡️ سپر آفلاین فعال شد؛ تمام ارتباطات ابری مسدود هستند.' : '🌐 سپر آفلاین غیرفعال شد.');
  };

  const handleExportDatasets = async () => {
    const res = await apiJson('/api/datasets/export', { method: 'POST' });
    showToast(`📦 دیتاست ChatML/ShareGPT/DPO استخراج شد (${res.conversations_exported} مکالمه).`);
  };

  const inboxBadge = sysState?.triage_summary?.inbox_triage ?? 0;

  const navItems: { id: ActiveTab; label: string; icon: React.ReactNode; count?: number }[] = [
    { id: 'triage', label: 'رادار و تریاژ', icon: <Compass size={15} />, count: inboxBadge },
    { id: 'chat', label: 'استودیو کد', icon: <MessageSquare size={15} /> },
    { id: 'health', label: 'مدیریت سلامت', icon: <HeartPulse size={15} /> },
    { id: 'finance', label: 'مدیریت مالی', icon: <Landmark size={15} /> },
    { id: 'swarm', label: 'لشکر ۵۰۰', icon: <Users size={15} /> },
    { id: 'router', label: 'درگاه 9Router', icon: <Cpu size={15} /> },
    { id: 'dag', label: 'معمار گراف', icon: <GitBranch size={15} /> },
    { id: 'calendar', label: 'تقویم شمسی', icon: <Calendar size={15} /> },
    { id: 'brain', label: 'مغز هرمس و دانش', icon: <Brain size={15} /> },
    { id: 'ecosystem', label: 'تلگرام و تکامل', icon: <Plug size={15} /> },
  ];

  return (
    <div className="app-root">
      {/* Top Hyperion Cockpit Bar */}
      <header className="top-header">
        <div className="brand-cluster">
          <div className="brand-orb">I</div>
          <div>
            <div style={{ fontWeight: 800, fontSize: '0.94rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <span>ICARUS OS</span>
              <span className="badge badge-normal" style={{ fontSize: '0.66rem' }}>
                v3.0 Hyper-Agent
              </span>
            </div>
            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
              {sysState?.today?.jalali_formatted || 'در حال بارگذاری...'}
            </div>
          </div>
        </div>

        <nav className="nav-tabs">
          {navItems.map((item) => (
            <button
              key={item.id}
              className={`nav-tab ${activeTab === item.id ? 'active' : ''}`}
              onClick={() => setActiveTab(item.id)}
            >
              {item.icon}
              <span>{item.label}</span>
              {typeof item.count === 'number' && item.count > 0 && (
                <span className="badge badge-high" style={{ padding: '0.05rem 0.42rem', fontSize: '0.67rem' }}>
                  {item.count}
                </span>
              )}
            </button>
          ))}
        </nav>

        <div className="header-controls">
          <button
            className={`btn btn-xs ${sysState?.offline_shield ? 'btn-danger' : ''}`}
            onClick={toggleOfflineShield}
            title="سپر آفلاین سراسری"
          >
            <Shield size={14} />
            {sysState?.offline_shield ? 'آفلاین مطلق' : 'آنلاین امن'}
          </button>

          <button className={`btn btn-xs ${focusMode ? 'btn-primary' : ''}`} onClick={() => setFocusMode((f) => !f)}>
            <Eye size={14} />
            {focusMode ? 'خروج از خلوت' : 'خلوت'}
          </button>

          <button className="btn btn-xs" onClick={() => setPaletteOpen(true)} title="Ctrl+K">
            <Command size={14} />
          </button>

          <button className="btn btn-xs" onClick={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}>
            {theme === 'dark' ? <Sun size={14} /> : <Moon size={14} />}
          </button>
        </div>
      </header>

      {toast && (
        <div
          style={{
            position: 'fixed',
            bottom: '1.2rem',
            left: '50%',
            transform: 'translateX(-50%)',
            background: 'linear-gradient(135deg, #0284c7, #4f46e5)',
            color: '#fff',
            padding: '0.6rem 1.15rem',
            borderRadius: '999px',
            fontWeight: 700,
            fontSize: '0.83rem',
            zIndex: 90,
            boxShadow: '0 12px 32px rgba(2, 132, 199, 0.45)',
          }}
        >
          {toast}
        </div>
      )}

      {/* 3-Column Master Shell */}
      <div className="shell-columns">
        {!focusMode && (
          <LeftTaskDrawer
            tasks={tasks}
            collapsed={drawerCollapsed}
            onToggle={() => setDrawerCollapsed((c) => !c)}
            nextAction={sysState?.next_action}
            onRefresh={refreshShell}
            onNotify={showToast}
          />
        )}

        <main className="center-stage">
          {activeTab === 'triage' && (
            <TriageChiefView
              lifePulse={sysState?.life_pulse}
              onNavigateTab={(tb) => setActiveTab(tb)}
              onRefreshShell={refreshShell}
              onNotify={showToast}
            />
          )}
          {activeTab === 'chat' && (
            <CommandChatView
              providers={providers}
              focusMode={focusMode}
              onRefreshShell={refreshShell}
              onNotify={showToast}
            />
          )}
          {activeTab === 'health' && (
            <HealthStudioView onRefreshShell={refreshShell} onNotify={showToast} />
          )}
          {activeTab === 'finance' && (
            <FinanceStudioView onRefreshShell={refreshShell} onNotify={showToast} />
          )}
          {activeTab === 'swarm' && (
            <SwarmMatrixView
              masterAgents={sysState?.master_agents || {}}
              runs={swarmRuns}
              onRefresh={refreshShell}
              onNotify={showToast}
            />
          )}
          {activeTab === 'router' && (
            <OmniRouterView
              providers={providers}
              rtkEnabled={sysState?.rtk_token_saver ?? true}
              totalRtkSaved={sysState?.total_rtk_tokens_saved ?? 0}
              offlineShield={sysState?.offline_shield ?? false}
              onRefresh={refreshShell}
              onNotify={showToast}
            />
          )}
          {activeTab === 'dag' && (
            <IdeaDagView onRefreshTasks={refreshShell} onNotify={showToast} />
          )}
          {activeTab === 'calendar' && (
            <JalaliCalendarView onRefreshShell={refreshShell} onNotify={showToast} />
          )}
          {activeTab === 'brain' && (
            <KnowledgeBrainView onRefreshShell={refreshShell} onNotify={showToast} />
          )}
          {activeTab === 'ecosystem' && (
            <EcosystemEvolutionView onRefreshShell={refreshShell} onNotify={showToast} />
          )}
        </main>

        {!focusMode && (
          <RightAgentInspector
            systemState={sysState}
            latestSwarm={swarmRuns[0] || null}
            memories={memories}
            onOpenRedZone={(ap) => setRedModalApproval(ap)}
            onRefresh={refreshShell}
            onNotify={showToast}
          />
        )}
      </div>

      <RedZoneModal
        approval={redModalApproval}
        onClose={() => setRedModalApproval(null)}
        onCompleted={() => {
          setRedModalApproval(null);
          refreshShell();
          showToast('🔐 عملیات سطح قرمز تأیید و اجرا شد.');
        }}
      />

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        onSelectTab={(tb) => setActiveTab(tb)}
        onToggleShield={toggleOfflineShield}
        onToggleFocus={() => setFocusMode((f) => !f)}
        onExportDatasets={handleExportDatasets}
      />
    </div>
  );
};
