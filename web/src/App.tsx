import React, { useCallback, useEffect, useState } from 'react';
import {
  BookOpen,
  CalendarCheck2,
  Compass,
  HeartPulse,
  Landmark,
  MessageSquare,
  Moon,
  PanelRightClose,
  PanelRightOpen,
  Search,
  Settings,
  Sun,
} from 'lucide-react';
import { apiJson } from './api';
import { SystemState, TaskItem, WorkspaceSection } from './types';
import { TodayView } from './views/TodayView';
import { AssistantView } from './views/AssistantView';
import { PlannerView } from './views/PlannerView';
import { HealthView } from './views/HealthView';
import { FinanceView } from './views/FinanceView';
import { NotesView } from './views/NotesView';
import { SettingsView } from './views/SettingsView';

const NAV_GROUPS: Array<{
  title: string;
  items: Array<{ id: WorkspaceSection; label: string; icon: React.ReactNode }>;
}> = [
  {
    title: 'برنامه روزانه',
    items: [
      { id: 'today', label: 'میز کار امروز', icon: <Compass size={17} /> },
      { id: 'assistant', label: 'دستیار هوشمند', icon: <MessageSquare size={17} /> },
      { id: 'planner', label: 'کارها و تقویم', icon: <CalendarCheck2 size={17} /> },
    ],
  },
  {
    title: 'زندگی شخصی',
    items: [
      { id: 'health', label: 'سلامت و ورزش', icon: <HeartPulse size={17} /> },
      { id: 'finance', label: 'امور مالی', icon: <Landmark size={17} /> },
    ],
  },
  {
    title: 'دانش و سامانه',
    items: [
      { id: 'notes', label: 'یادداشت‌ها و اسناد', icon: <BookOpen size={17} /> },
      { id: 'settings', label: 'تنظیمات', icon: <Settings size={17} /> },
    ],
  },
];

export const App: React.FC = () => {
  const [section, setSection] = useState<WorkspaceSection>('today');
  const [collapsed, setCollapsed] = useState(false);
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');
  const [sysState, setSysState] = useState<SystemState | null>(null);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [toast, setToast] = useState<string | null>(null);
  const [quickOpen, setQuickOpen] = useState(false);
  const [quickQuery, setQuickQuery] = useState('');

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

  const allNavItems = NAV_GROUPS.flatMap((g) => g.items);
  const filteredQuickItems = allNavItems.filter((it) =>
    !quickQuery.trim() ? true : it.label.includes(quickQuery.trim())
  );

  return (
    <div className="app-layout">
      {/* Single Cohesive RTL Sidebar */}
      <aside className={`sidebar ${collapsed ? 'collapsed' : ''}`}>
        <div className="sidebar-brand">
          <div className="brand-mark">ا</div>
          {!collapsed && (
            <div className="brand-copy">
              <div className="brand-title">ایکاروس</div>
              <div className="brand-sub">دستیار هوشمند زندگی شخصی</div>
            </div>
          )}
        </div>

        <nav className="nav-groups">
          {NAV_GROUPS.map((grp) => (
            <div key={grp.title} className="nav-group">
              <div className="nav-group-label">{grp.title}</div>
              {grp.items.map((item) => (
                <button
                  key={item.id}
                  className={`nav-btn ${section === item.id ? 'active' : ''}`}
                  onClick={() => setSection(item.id)}
                  title={collapsed ? item.label : undefined}
                >
                  {item.icon}
                  {!collapsed && <span>{item.label}</span>}
                  {!collapsed && item.id === 'planner' && openTaskCount > 0 && (
                    <span className="nav-badge">{openTaskCount.toLocaleString('fa-IR')}</span>
                  )}
                </button>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-footer">
          {!collapsed && sysState?.today && (
            <div className="sidebar-date-box">
              <strong>
                {sysState.today.weekday_fa} {sysState.today.jd} {sysState.today.jm_name}
              </strong>
              <div className="ltr-num">{sysState.today.iso_date}</div>
            </div>
          )}

          <div style={{ display: 'flex', gap: '0.35rem', justifyContent: collapsed ? 'center' : 'space-between' }}>
            {!collapsed && (
              <button className="btn btn-ghost btn-sm" onClick={() => setQuickOpen(true)} title="جست‌وجوی سریع (Ctrl+K)">
                <Search size={15} /> پرش سریع
              </button>
            )}
            <div style={{ display: 'flex', gap: '0.25rem' }}>
              {!collapsed && (
                <button
                  className="btn btn-ghost btn-sm"
                  onClick={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
                  title="تغییر حالت روشن/تیره"
                >
                  {theme === 'dark' ? <Sun size={15} /> : <Moon size={15} />}
                </button>
              )}
              <button
                className="btn btn-ghost btn-sm"
                onClick={() => setCollapsed((c) => !c)}
                title={collapsed ? 'باز کردن منو' : 'جمع کردن منو'}
              >
                {collapsed ? <PanelRightOpen size={16} /> : <PanelRightClose size={16} />}
              </button>
            </div>
          </div>
        </div>
      </aside>

      {/* Spacious Single Main Workspace */}
      <main className="workspace">
        {section === 'today' && (
          <TodayView
            sysState={sysState}
            tasks={tasks}
            onNavigate={setSection}
            onRefresh={refreshAll}
            onNotify={notify}
          />
        )}
        {section === 'assistant' && <AssistantView onRefreshShell={refreshAll} onNotify={notify} />}
        {section === 'planner' && <PlannerView tasks={tasks} onRefresh={refreshAll} onNotify={notify} />}
        {section === 'health' && <HealthView onRefreshShell={refreshAll} onNotify={notify} />}
        {section === 'finance' && <FinanceView onRefreshShell={refreshAll} onNotify={notify} />}
        {section === 'notes' && <NotesView onNotify={notify} />}
        {section === 'settings' && (
          <SettingsView
            sysState={sysState}
            theme={theme}
            onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
            onRefreshShell={refreshAll}
            onNotify={notify}
          />
        )}
      </main>

      {/* Quick Switcher Modal (Ctrl+K) */}
      {quickOpen && (
        <div className="modal-backdrop" onClick={() => setQuickOpen(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <input
              className="input"
              placeholder="رفتن به بخش موردنظر..."
              value={quickQuery}
              onChange={(e) => setQuickQuery(e.target.value)}
              autoFocus
            />
            <div className="list-stack" style={{ marginTop: '0.75rem' }}>
              {filteredQuickItems.map((it) => (
                <button
                  key={it.id}
                  className="nav-btn"
                  onClick={() => {
                    setSection(it.id);
                    setQuickOpen(false);
                    setQuickQuery('');
                  }}
                >
                  {it.icon}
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
