import React, { useCallback, useEffect, useState } from 'react';
import {
  BookOpen,
  CalendarCheck2,
  Compass,
  Layers,
  MessageSquare,
  Moon,
  Search,
  Settings,
  Sun,
} from 'lucide-react';
import { apiJson } from './api';
import { IcarusLogo } from './components/BrandLogos';
import { LifeDomain, SystemState, TaskItem, WorkspaceSection } from './types';
import { TodayView } from './views/TodayView';
import { AssistantView } from './views/AssistantView';
import { PlannerView } from './views/PlannerView';
import { LifeDomainsView } from './views/LifeDomainsView';
import { NotesView } from './views/NotesView';
import { SettingsView } from './views/SettingsView';

const DOCK_ITEMS: Array<{
  id: WorkspaceSection;
  label: string;
  icon: React.ReactNode;
}> = [
  { id: 'today', label: 'امروز', icon: <Compass size={18} /> },
  { id: 'assistant', label: 'دستیار هوشمند', icon: <MessageSquare size={18} /> },
  { id: 'planner', label: 'کارها و تقویم', icon: <CalendarCheck2 size={18} /> },
  { id: 'life', label: 'بخش‌های زندگی', icon: <Layers size={18} /> },
  { id: 'notes', label: 'یادداشت‌ها', icon: <BookOpen size={18} /> },
  { id: 'settings', label: 'تنظیمات', icon: <Settings size={18} /> },
];

const QUICK_JUMP_TARGETS: Array<{
  key: string;
  label: string;
  section: WorkspaceSection;
  domain?: LifeDomain;
}> = [
  { key: 'today', label: 'میز کار امروز', section: 'today' },
  { key: 'assistant', label: 'دستیار هوشمند', section: 'assistant' },
  { key: 'planner', label: 'کارها و تقویم شمسی', section: 'planner' },
  { key: 'life-health', label: 'بخش‌های زندگی • سلامت و ورزش', section: 'life', domain: 'health' },
  { key: 'life-finance', label: 'بخش‌های زندگی • امور مالی و دارایی', section: 'life', domain: 'finance' },
  { key: 'notes', label: 'یادداشت‌ها و اسناد', section: 'notes' },
  { key: 'settings', label: 'تنظیمات و حریم خصوصی', section: 'settings' },
];

export const App: React.FC = () => {
  const [section, setSection] = useState<WorkspaceSection>('today');
  const [lifeDomain, setLifeDomain] = useState<LifeDomain>('health');
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');
  const [sysState, setSysState] = useState<SystemState | null>(null);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [toast, setToast] = useState<string | null>(null);
  const [quickOpen, setQuickOpen] = useState(false);
  const [quickQuery, setQuickQuery] = useState('');

  const handleNavigate = useCallback((sec: WorkspaceSection, domain?: LifeDomain) => {
    setSection(sec);
    if (domain) {
      setLifeDomain(domain);
    }
  }, []);

  const notify = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => {
      setToast((cur) => (cur === msg ? null : cur));
    }, 3200);
  }, []);

  const refreshAll = useCallback(async () => {
    try {
      const [st, tk] = await Promise.all([
        apiJson<SystemState>('/api/system/state'),
        apiJson<{ tasks: TaskItem[] }>('/api/tasks'),
      ]);
      setSysState(st);
      setTasks(tk.tasks || []);
    } catch {
      // silent retry on background refresh
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme === 'light' ? 'light' : 'dark');
  }, [theme]);

  // Ctrl+K Quick Navigation
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setQuickOpen((o) => !o);
      } else if (e.key === 'Escape') {
        setQuickOpen(false);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  // Quiet background live sync via WebSocket
  useEffect(() => {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/events`);
    ws.onmessage = () => {
      refreshAll();
    };
    return () => ws.close();
  }, [refreshAll]);

  const openTaskCount = tasks.filter((t) => t.status !== 'completed' && t.status !== 'archived').length;

  const filteredQuickItems = QUICK_JUMP_TARGETS.filter((it) =>
    !quickQuery.trim() ? true : it.label.includes(quickQuery.trim())
  );

  return (
    <div className="app-layout">
      {/* Spacious Full-Width Main Workspace */}
      <main className="workspace">
        {section === 'today' && (
          <TodayView
            sysState={sysState}
            tasks={tasks}
            onNavigate={handleNavigate}
            onRefresh={refreshAll}
            onNotify={notify}
          />
        )}
        {section === 'assistant' && <AssistantView onRefreshShell={refreshAll} onNotify={notify} />}
        {section === 'planner' && <PlannerView tasks={tasks} onRefresh={refreshAll} onNotify={notify} />}
        {section === 'life' && (
          <LifeDomainsView
            domain={lifeDomain}
            onChangeDomain={setLifeDomain}
            sysState={sysState}
            onRefreshShell={refreshAll}
            onNotify={notify}
          />
        )}
        {section === 'notes' && <NotesView onNotify={notify} />}
        {section === 'settings' && (
          <SettingsView
            sysState={sysState}
            theme={theme}
            onSetTheme={setTheme}
            onRefreshShell={refreshAll}
            onNotify={notify}
          />
        )}
      </main>

      {/* Anchored Bottom Navigation Dock */}
      <div className="bottom-nav-wrap">
        <nav className="bottom-nav" aria-label="منوی اصلی">
          <button
            type="button"
            className="dock-icon-btn"
            onClick={() => setSection('today')}
            title="ایکاروس — میز کار امروز"
            style={{ width: 38, height: 38 }}
          >
            <IcarusLogo size={28} />
          </button>

          <div className="dock-divider" />

          {DOCK_ITEMS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`dock-btn ${section === item.id ? 'active' : ''}`}
              onClick={() => setSection(item.id)}
            >
              {item.icon}
              <span>{item.label}</span>
              {item.id === 'planner' && openTaskCount > 0 && (
                <span className="dock-badge">{openTaskCount.toLocaleString('fa-IR')}</span>
              )}
            </button>
          ))}

          <div className="dock-divider" />

          <button
            type="button"
            className="dock-icon-btn"
            onClick={() => setQuickOpen(true)}
            title="پرش سریع به بخش‌ها (Ctrl+K)"
          >
            <Search size={17} />
          </button>

          <button
            type="button"
            className="dock-icon-btn"
            onClick={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
            title={theme === 'dark' ? 'حالت روشن' : 'حالت تیره'}
          >
            {theme === 'dark' ? <Sun size={17} /> : <Moon size={17} />}
          </button>
        </nav>
      </div>

      {/* Quick Switcher Modal (Ctrl+K) */}
      {quickOpen && (
        <div className="modal-backdrop" onClick={() => setQuickOpen(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <input
              className="input"
              placeholder="رفتن سریع به بخش موردنظر..."
              value={quickQuery}
              onChange={(e) => setQuickQuery(e.target.value)}
              autoFocus
            />
            <div className="list-stack" style={{ marginTop: '0.75rem' }}>
              {filteredQuickItems.map((it) => (
                <button
                  key={it.key}
                  type="button"
                  className="dock-btn"
                  style={{ width: '100%', justifyContent: 'flex-start' }}
                  onClick={() => {
                    handleNavigate(it.section, it.domain);
                    setQuickOpen(false);
                    setQuickQuery('');
                  }}
                >
                  <span>{it.label}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Calm Toast */}
      {toast && <div className="toast">{toast}</div>}
    </div>
  );
};

export default App;
