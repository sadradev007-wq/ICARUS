import React, { useState } from 'react';
import { Command } from 'lucide-react';
import { ActiveTab } from '../types';

interface Props {
  open: boolean;
  onClose: () => void;
  onSelectTab: (tab: ActiveTab) => void;
  onToggleShield: () => void;
  onToggleFocus: () => void;
  onExportDatasets: () => void;
}

export const CommandPalette: React.FC<Props> = ({
  open,
  onClose,
  onSelectTab,
  onToggleShield,
  onToggleFocus,
  onExportDatasets,
}) => {
  const [query, setQuery] = useState('');
  if (!open) return null;

  const commands = [
    { id: 'triage', label: '🎯 رادار خودکار کارها و مشاور تصمیم («کارهای جدید رو چیکار کنم؟»)', run: () => onSelectTab('triage') },
    { id: 'chat', label: '💬 استودیو فرماندهی Claude Code + Codex + Hermes', run: () => onSelectTab('chat') },
    { id: 'health', label: '🩺 مدیریت جامع سلامت، انرژی زیستی، تغذیه، ورزش و آزمایش خون', run: () => onSelectTab('health') },
    { id: 'finance', label: '💰 مدیریت جامع مالی، بودجه، اقساط، پرتفوی و ثروت (CFO)', run: () => onSelectTab('finance') },
    { id: 'swarm', label: '🐝 لشکر ۵۰۰ زیرعامل و هم‌ارزی موازی (/dag-ulw)', run: () => onSelectTab('swarm') },
    { id: 'router', label: '⚡ درگاه 9Router Pro و مسیرهای تخصصی Oh-My-Hermes', run: () => onSelectTab('router') },
    { id: 'dag', label: '🕸️ معمار ایده و گراف همگام با کارها', run: () => onSelectTab('dag') },
    { id: 'calendar', label: '📅 تقویم شمسی و مربی هوشمند زمان', run: () => onSelectTab('calendar') },
    { id: 'brain', label: '🧠 مغز هرمس، مهارت‌های SKILL.md و نقشهٔ ۱۰۰۰ شاخه', run: () => onSelectTab('brain') },
    { id: 'ecosystem', label: '🔌 تلگرام، MCP، کرون، و تکامل هسته', run: () => onSelectTab('ecosystem') },
    { id: 'focus', label: '🧘 تغییر بین حالت خلوت (Focus) و مرکز فرماندهی', run: onToggleFocus },
    { id: 'shield', label: '🛡️ روشن/خاموش کردن سپر آفلاین سراسری', run: onToggleShield },
    { id: 'export', label: '📦 خروجی دیتاست آموزشی مدل بومی (ChatML / ShareGPT / DPO)', run: onExportDatasets },
  ].filter((c) => !query.trim() || c.label.toLowerCase().includes(query.toLowerCase()));

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
          <Command size={18} color="var(--accent)" />
          <strong>پالت فرمان سریع ایکاروس (Ctrl+K)</strong>
        </div>
        <input
          autoFocus
          className="input"
          placeholder="جست‌وجوی فرمان یا بخش..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <div style={{ marginTop: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.35rem', maxHeight: '340px', overflowY: 'auto' }}>
          {commands.map((c) => (
            <button
              key={c.id}
              className="btn"
              style={{ justifyContent: 'flex-start', textAlign: 'right', padding: '0.6rem 0.75rem' }}
              onClick={() => {
                c.run();
                onClose();
              }}
            >
              {c.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};
