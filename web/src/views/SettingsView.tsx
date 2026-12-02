import React, { useEffect, useState } from 'react';
import { Download, Moon, Shield, Sun } from 'lucide-react';
import { apiJson } from '../api';
import { SystemState } from '../types';

interface Props {
  sysState: SystemState | null;
  theme: 'dark' | 'light';
  onToggleTheme: () => void;
  onRefreshShell: () => Promise<void>;
  onNotify: (msg: string) => void;
}

export const SettingsView: React.FC<Props> = ({
  sysState,
  theme,
  onToggleTheme,
  onRefreshShell,
  onNotify,
}) => {
  // Health profile
  const [heightCm, setHeightCm] = useState('176');
  const [targetWeight, setTargetWeight] = useState('74');
  const [calGoal, setCalGoal] = useState('2200');
  const [proGoal, setProGoal] = useState('140');

  // Finance rates
  const [usdRate, setUsdRate] = useState('68000');
  const [goldRate, setGoldRate] = useState('4650000');
  const [infRate, setInfRate] = useState('32');

  useEffect(() => {
    apiJson<any>('/api/health-os/dashboard')
      .then((h) => {
        if (h.profile) {
          setHeightCm(String(h.profile.height_cm));
          setTargetWeight(String(h.profile.target_weight_kg));
          setCalGoal(String(h.profile.calorie_goal));
          setProGoal(String(h.profile.protein_goal_g));
        }
      })
      .catch(() => {});

    apiJson<any>('/api/finance/dashboard')
      .then((f) => {
        if (f.profile) {
          setUsdRate(String(f.profile.usd_rate_irt));
          setGoldRate(String(f.profile.gold_gram_irt));
          setInfRate(String(f.profile.expected_inflation_pct));
        }
      })
      .catch(() => {});
  }, []);

  const offline = Boolean(sysState?.offline_shield);

  return (
    <div className="page-container">
      <header className="page-header">
        <div>
          <h1 className="page-title">تنظیمات و حریم خصوصی</h1>
          <p className="page-subtitle">شخصی‌سازی ظاهر، مشخصات پایه سلامت و مالی، حریم خصوصی و دریافت نسخه پشتیبان</p>
        </div>
      </header>

      <div className="grid-2">
        {/* Appearance & Privacy */}
        <div className="panel">
          <h3 className="panel-title">ظاهر و حریم خصوصی</h3>

          <div className="list-row">
            <div>
              <div style={{ fontWeight: 600 }}>پوسته نمایش</div>
              <span className="stat-hint">تغییر بین حالت تیره و حالت روشن روز</span>
            </div>
            <button className="btn btn-sm" onClick={onToggleTheme}>
              {theme === 'dark' ? <Sun size={14} /> : <Moon size={14} />}
              {theme === 'dark' ? 'حالت روشن' : 'حالت تیره'}
            </button>
          </div>

          <div className="list-row">
            <div>
              <div style={{ fontWeight: 600 }}>سپر حریم خصوصی آفلاین</div>
              <span className="stat-hint">نگهداری تمام داده‌ها و پردازش‌ها صرفاً روی دستگاه شما</span>
            </div>
            <button
              className={`btn btn-sm ${offline ? 'btn-emerald' : ''}`}
              onClick={async () => {
                await apiJson('/api/system/offline-shield', {
                  method: 'POST',
                  body: JSON.stringify({ enabled: !offline }),
                });
                await onRefreshShell();
                onNotify(!offline ? 'حالت آفلاین کامل فعال شد.' : 'ارتباط شبکه مجاز شد.');
              }}
            >
              <Shield size={14} />
              {offline ? 'فعال (کاملاً محلی)' : 'عادی'}
            </button>
          </div>
        </div>

        {/* Data Ownership & Exports */}
        <div className="panel">
          <h3 className="panel-title">مالکیت داده‌ها و دریافت فایل پشتیبان</h3>
          <p className="panel-desc">تمام اطلاعات شما در پایگاه‌داده محلی ذخیره می‌شود و هر زمان قابل دریافت است.</p>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            <a href="/api/finance/export/transactions.csv" download className="btn btn-sm" style={{ justifyContent: 'space-between' }}>
              <span>دریافت جدول تراکنش‌های مالی (فرمت اکسل CSV)</span>
              <Download size={14} />
            </a>
            <a href="/api/finance/export/snapshot.json" download className="btn btn-sm" style={{ justifyContent: 'space-between' }}>
              <span>نسخه پشتیبان کامل پرونده مالی (JSON)</span>
              <Download size={14} />
            </a>
            <a href="/api/health-os/export/fhir" download className="btn btn-sm" style={{ justifyContent: 'space-between' }}>
              <span>پرونده استاندارد سلامت و آزمایش‌ها (FHIR JSON)</span>
              <Download size={14} />
            </a>
          </div>
        </div>
      </div>

      <div className="grid-2">
        {/* Health Baseline Profile */}
        <div className="panel">
          <h3 className="panel-title">مشخصات پایه سلامت و اهداف روزانه</h3>
          <div className="form-grid">
            <div className="field">
              <label className="field-label">قد (سانتی‌متر)</label>
              <input className="input ltr-num" value={heightCm} onChange={(e) => setHeightCm(e.target.value)} />
            </div>
            <div className="field">
              <label className="field-label">وزن هدف (کیلوگرم)</label>
              <input className="input ltr-num" value={targetWeight} onChange={(e) => setTargetWeight(e.target.value)} />
            </div>
            <div className="field">
              <label className="field-label">هدف کالری روزانه</label>
              <input className="input ltr-num" value={calGoal} onChange={(e) => setCalGoal(e.target.value)} />
            </div>
            <div className="field">
              <label className="field-label">هدف پروتئین روزانه (گرم)</label>
              <input className="input ltr-num" value={proGoal} onChange={(e) => setProGoal(e.target.value)} />
            </div>
          </div>
          <div>
            <button
              className="btn btn-primary"
              onClick={async () => {
                await apiJson('/api/health-os/profile', {
                  method: 'POST',
                  body: JSON.stringify({
                    height_cm: Number(heightCm),
                    target_weight_kg: Number(targetWeight),
                    calorie_goal: Number(calGoal),
                    protein_goal_g: Number(proGoal),
                  }),
                });
                onNotify('مشخصات پایه سلامت بروزرسانی شد.');
              }}
            >
              ذخیره مشخصات سلامت
            </button>
          </div>
        </div>

        {/* Financial Rates */}
        <div className="panel">
          <h3 className="panel-title">نرخ‌های مرجع مالی</h3>
          <div className="form-grid">
            <div className="field">
              <label className="field-label">نرخ دلار (تومان)</label>
              <input className="input ltr-num" value={usdRate} onChange={(e) => setUsdRate(e.target.value)} />
            </div>
            <div className="field">
              <label className="field-label">گرم طلای ۱۸ عیار (تومان)</label>
              <input className="input ltr-num" value={goldRate} onChange={(e) => setGoldRate(e.target.value)} />
            </div>
            <div className="field">
              <label className="field-label">تورم سالانه مفروض (%)</label>
              <input className="input ltr-num" value={infRate} onChange={(e) => setInfRate(e.target.value)} />
            </div>
          </div>
          <div>
            <button
              className="btn btn-primary"
              onClick={async () => {
                await apiJson('/api/finance/profile', {
                  method: 'POST',
                  body: JSON.stringify({
                    usd_rate_irt: Number(usdRate),
                    gold_gram_irt: Number(goldRate),
                    expected_inflation_pct: Number(infRate),
                  }),
                });
                await onRefreshShell();
                onNotify('نرخ‌های مرجع مالی ذخیره شد.');
              }}
            >
              ذخیره نرخ‌های مالی
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
