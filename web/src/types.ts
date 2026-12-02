export type WorkspaceSection =
  | 'today'
  | 'assistant'
  | 'planner'
  | 'life'
  | 'notes'
  | 'settings';

export type LifeDomain = 'health' | 'finance';

export interface DualDateInfo {
  iso_date: string;
  jy: number;
  jm: number;
  jd: number;
  jm_name: string;
  weekday_index: number;
  weekday_fa: string;
  jalali_formatted: string;
  jalali_persian_digits: string;
  occasion?: string | null;
  is_holiday: boolean;
}

export interface TaskItem {
  id: string;
  title: string;
  description: string;
  priority: 'critical' | 'high' | 'normal' | 'low';
  status: 'inbox' | 'next' | 'in_progress' | 'waiting' | 'completed' | 'archived';
  due_at?: string | null;
  due_jalali?: string | null;
  estimated_minutes: number;
  local_only: boolean;
  tags: string[];
  created_at: string;
  updated_at: string;
}

export interface SystemState {
  version: string;
  today: DualDateInfo;
  offline_shield: boolean;
  task_counts: {
    active_tasks: number;
    critical_or_high_tasks: number;
    pending_execution_events: number;
  };
  life_pulse?: {
    readiness_score: number;
    sleep_hours: number;
    water_ml: number;
    health_alerts_count: number;
    financial_health_score: number;
    net_worth_irt: number;
    runway_months: number;
    savings_rate_pct: number;
    finance_alerts_count: number;
  };
  next_action?: { task: TaskItem; reason: string } | null;
}
