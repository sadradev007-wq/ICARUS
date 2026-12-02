import React from 'react';
import { HeartPulse, Landmark } from 'lucide-react';
import { LifeDomain, SystemState } from '../types';
import { HealthView } from './HealthView';
import { FinanceView } from './FinanceView';

interface Props {
  domain: LifeDomain;
  onChangeDomain: (d: LifeDomain) => void;
  sysState: SystemState | null;
  onRefreshShell: () => Promise<void>;
  onNotify: (msg: string) => void;
}

const fmtShort = (val?: number) => {
  if (!val) return '۰ تومان';
  if (Math.abs(val) >= 1_000_000) {
    return `${Math.round(val / 1_000_000).toLocaleString('fa-IR')} میلیون تومان`;
  }
  return `${Math.round(val).toLocaleString('fa-IR')} تومان`;
};

export const LifeDomainsView: React.FC<Props> = ({
  domain,
  onChangeDomain,
  sysState,
  onRefreshShell,
  onNotify,
}) => {
  const pulse = sysState?.life_pulse;

  return (
    <div className="page-container">
      <header className="page-header">
        <div>
          <h1 className="page-title">بخش‌های زندگی</h1>
          <p className="page-subtitle">مدیریت متمرکز سلامت، تناسب اندام و امور مالی شخصی در یکجا</p>
        </div>
      </header>

      {/* Clean Unified Domain Switcher: Health vs Finance */}
      <div className="domain-switcher">
        <button
          type="button"
          className={`domain-card ${domain === 'health' ? 'active-health' : ''}`}
          onClick={() => onChangeDomain('health')}
        >
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: 800, fontSize: '1.02rem' }}>
              <HeartPulse size={19} color="var(--emerald)" />
              <span>سلامت و ورزش</span>
            </div>
            <div className="stat-hint" style={{ marginTop: '0.25rem' }}>
              {pulse
                ? `آمادگی بدن: ${pulse.readiness_score} از ۱۰۰ • خواب: ${pulse.sleep_hours} ساعت`
                : 'وضعیت روزانه، برنامه تمرینی، تغذیه و آزمایش‌ها'}
            </div>
          </div>
          <span className={`pill ${domain === 'health' ? 'pill-green' : ''}`}>
            {domain === 'health' ? 'بخش فعال' : 'مشاهده'}
          </span>
        </button>

        <button
          type="button"
          className={`domain-card ${domain === 'finance' ? 'active-finance' : ''}`}
          onClick={() => onChangeDomain('finance')}
        >
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: 800, fontSize: '1.02rem' }}>
              <Landmark size={19} color="var(--accent)" />
              <span>امور مالی و دارایی</span>
            </div>
            <div className="stat-hint" style={{ marginTop: '0.25rem' }}>
              {pulse
                ? `خالص دارایی: ${fmtShort(pulse.net_worth_irt)} • پس‌انداز: ${pulse.savings_rate_pct}٪`
                : 'حساب‌ها و تراکنش‌ها، بودجه، سرمایه‌گذاری و آینده‌نگری'}
            </div>
          </div>
          <span className={`pill ${domain === 'finance' ? 'pill-blue' : ''}`}>
            {domain === 'finance' ? 'بخش فعال' : 'مشاهده'}
          </span>
        </button>
      </div>

      {/* Selected Life Domain Content */}
      {domain === 'health' ? (
        <HealthView embedded onRefreshShell={onRefreshShell} onNotify={onNotify} />
      ) : (
        <FinanceView embedded onRefreshShell={onRefreshShell} onNotify={onNotify} />
      )}
    </div>
  );
};
