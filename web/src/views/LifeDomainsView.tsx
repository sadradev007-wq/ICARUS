import React from 'react';
import { FinanceDomainLogo, HealthDomainLogo } from '../components/BrandLogos';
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

      {/* Clean Unified Domain Switcher: Health vs Finance with Custom Emblems */}
      <div className="domain-switcher">
        <button
          type="button"
          className={`domain-card ${domain === 'health' ? 'active-health' : ''}`}
          onClick={() => onChangeDomain('health')}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
            <HealthDomainLogo size={42} />
            <div>
              <div style={{ fontWeight: 800, fontSize: '1.02rem' }}>سلامت و ورزش</div>
              <div className="stat-hint" style={{ marginTop: '0.18rem' }}>
                {pulse
                  ? `آمادگی بدن: ${pulse.readiness_score} از ۱۰۰ • خواب: ${pulse.sleep_hours} ساعت`
                  : 'وضعیت روزانه، برنامه تمرینی، تغذیه و آزمایش‌ها'}
              </div>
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
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
            <FinanceDomainLogo size={42} />
            <div>
              <div style={{ fontWeight: 800, fontSize: '1.02rem' }}>امور مالی و دارایی</div>
              <div className="stat-hint" style={{ marginTop: '0.18rem' }}>
                {pulse
                  ? `خالص دارایی: ${fmtShort(pulse.net_worth_irt)} • پس‌انداز: ${pulse.savings_rate_pct}٪`
                  : 'حساب‌ها و تراکنش‌ها، بودجه، سرمایه‌گذاری و آینده‌نگری'}
              </div>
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
