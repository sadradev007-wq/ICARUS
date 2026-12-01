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
  scheduled_start?: string | null;
  scheduled_end?: string | null;
  estimated_minutes: number;
  project_id?: string | null;
  dag_node_id?: string | null;
  local_only: boolean;
  tags: string[];
  created_at: string;
  updated_at: string;
}

export interface ApprovalItem {
  id: string;
  tier: 'GREEN' | 'YELLOW' | 'ORANGE' | 'RED';
  action_type: string;
  title: string;
  risk_summary: string;
  challenge_token?: string | null;
  step_count_required: number;
  steps_confirmed: number;
  status: string;
  created_at: string;
}

export interface CheckpointItem {
  id: string;
  label: string;
  tier: string;
  action_type: string;
  target_path?: string | null;
  undone: number;
  created_at: string;
}

export interface SystemState {
  version: string;
  today: DualDateInfo;
  execution_mode: 'chat_only' | 'supervised' | 'trusted_autopilot';
  offline_shield: boolean;
  rtk_token_saver: boolean;
  total_rtk_tokens_saved: number;
  max_ephemeral_agents: number;
  master_agents: Record<string, { title_fa: string; role_desc: string }>;
  sandbox: {
    os: string;
    bubblewrap_installed: boolean;
    docker_installed: boolean;
    active_driver: string;
  };
  audit_chain: { valid: boolean; entries: number; head_hash?: string };
  task_counts: {
    active_tasks: number;
    critical_or_high_tasks: number;
    pending_execution_events: number;
  };
  triage_summary?: {
    inbox_triage: number;
    agent_delegatable: number;
    human_do_first: number;
    completed_verified: number;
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
  pending_approvals: ApprovalItem[];
  recent_checkpoints: CheckpointItem[];
}

export interface RouterProvider {
  id: string;
  name: string;
  tier: number;
  protocol: 'openai' | 'anthropic' | 'gemini';
  base_url: string;
  api_key_env: string;
  configured_accounts_count: number;
  has_credentials: boolean;
  models: string[];
  is_local: boolean;
  enabled: boolean;
  daily_quota_tokens: number;
  used_tokens_today: number;
  cooldown_until?: string | null;
  priority_order: number;
}

export interface SwarmRun {
  id: string;
  goal: string;
  status: 'running' | 'paused' | 'completed';
  project_id?: string | null;
  local_only: boolean;
  total_spawned: number;
  total_destroyed: number;
  active_subagents: number;
  current_step: number;
  total_steps: number;
  final_synthesis: string;
  tokens_saved_rtk: number;
  created_at: string;
  recent_ephemeral_agents?: Array<{
    id: string;
    parent_master: string;
    role: string;
    status: string;
    result_summary: string;
  }>;
}

export interface DagProject {
  id: string;
  title: string;
  goal: string;
  local_only: boolean;
  status: string;
  progress_pct: number;
  nodes: Array<{
    id: string;
    title: string;
    phase: string;
    depends_on: string[];
    estimated_minutes: number;
    priority: string;
    status: 'ready' | 'blocked' | 'completed';
  }>;
  edges: Array<{ from: string; to: string }>;
}

export type ActiveTab =
  | 'triage'
  | 'chat'
  | 'health'
  | 'finance'
  | 'swarm'
  | 'router'
  | 'dag'
  | 'calendar'
  | 'brain'
  | 'ecosystem';
