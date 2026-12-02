import React, { useEffect, useState } from 'react';
import { Check, Download, KeyRound, Moon, Shield, Sun } from 'lucide-react';
import { apiJson } from '../api';
import {
  FinanceDomainLogo,
  HealthDomainLogo,
  IcarusLogo,
  ProviderLogo,
} from '../components/BrandLogos';
import { SystemState } from '../types';

interface Props {
  sysState: SystemState | null;
  theme: 'dark' | 'light';
  onSetTheme: (theme: 'dark' | 'light') => void;
  onRefreshShell: () => Promise<void>;
  onNotify: (msg: string) => void;
}

type SettingsTab = 'general' | 'profiles' | 'ai' | 'privacy';

const FRIENDLY_PROVIDER_NAMES: Record<string, { title: string; subtitle: string }> = {
  'openrouter-tier1': {
    title: 'OpenRouter',
    subtitle: 'دسترسی یکجا به مدل‌های Claude، GPT و Gemini با یک کلید',
  },
  'openai-tier1': {
    title: 'OpenAI (GPT)',
    subtitle: 'اتصال مستقیم به خانواده مدل‌های GPT-4.1 و o4-mini',
  },
  'anthropic-tier1': {
    title: 'Anthropic Claude',
    subtitle: 'اتصال مستقیم به مدل‌های Claude Sonnet و Haiku',
  },
  'gemini-tier1': {
    title: 'Google Gemini',
    subtitle: 'اتصال مستقیم به مدل‌های سریع Gemini 2.5 Pro و Flash',
  },
  'ollama-local': {
    title: 'مدل محلی روی دستگاه (Ollama)',
    subtitle: 'پردازش ۱۰۰٪ آفلاین روی سیستم شخصی بدون نیاز به اینترنت',
  },
};

export const SettingsView: React.FC<Props> = ({
  sysState,
  theme,
  onSetTheme,
  onRefreshShell,
  onNotify,
}) => {
  const [tab, setTab] = useState<SettingsTab>('general');

  // Health Profile State
  const [age, setAge] = useState('30');
  const [sex, setSex] = useState('male');
  const [activityLevel, setActivityLevel] = useState('moderate');
  const [heightCm, setHeightCm] = useState('178');
  const [weightKg, setWeightKg] = useState('76.5');
  const [targetWeight, setTargetWeight] = useState('74');
  const [calGoal, setCalGoal] = useState('2250');
  const [proGoal, setProGoal] = useState('140');
  const [waterGoal, setWaterGoal] = useState('2500');

  // Finance FX & Profile State
  const [usdRate, setUsdRate] = useState('82000');
  const [usdtRate, setUsdtRate] = useState('82200');
  const [goldRate, setGoldRate] = useState('5850000');
  const [infRate, setInfRate] = useState('32');
  const [horizonYears, setHorizonYears] = useState('7');
  const [riskTol, setRiskTol] = useState('balanced');

  // Privacy State
  const [strictHealthLocal, setStrictHealthLocal] = useState(true);
  const [anonExports, setAnonExports] = useState(true);

  // AI Providers State
  const [providers, setProviders] = useState<any[]>([]);
  const [editingProvId, setEditingProvId] = useState<string | null>(null);
  const [apiKeyInput, setApiKeyInput] = useState('');

  const loadSettingsData = async () => {
    try {
      const [h, f, r] = await Promise.all([
        apiJson<any>('/api/health-os/dashboard'),
        apiJson<any>('/api/finance/dashboard'),
        apiJson<any>('/api/router/providers'),
      ]);

      if (h?.profile) {
        setAge(String(h.profile.age ?? 30));
        setSex(String(h.profile.sex ?? 'male'));
        setActivityLevel(String(h.profile.activity_level ?? 'moderate'));
        setHeightCm(String(h.profile.height_cm ?? 178));
        setWeightKg(String(h.profile.weight_kg ?? 76.5));
        setTargetWeight(String(h.profile.target_weight_kg ?? 74));
        setCalGoal(String(h.profile.calorie_goal ?? 2250));
        setProGoal(String(h.profile.protein_goal_g ?? 140));
        setWaterGoal(String(h.profile.water_goal_ml ?? 2500));
      }
      if (h?.intelligence?.privacy_governance) {
        setStrictHealthLocal(Boolean(h.intelligence.privacy_governance.strict_local_only ?? true));
        setAnonExports(Boolean(h.intelligence.privacy_governance.anonymize_exports ?? true));
      }

      if (f?.fx_rates) {
        setUsdRate(String(f.fx_rates.USD ?? 82000));
        setUsdtRate(String(f.fx_rates.USDT ?? 82200));
        setGoldRate(String(f.fx_rates.GOLD_18K ?? 5850000));
      }
      if (f?.intelligence?.profile) {
        const fp = f.intelligence.profile;
        setInfRate(String(fp.assumed_annual_inflation_pct ?? 32));
        setHorizonYears(String(fp.investment_horizon_years ?? 7));
        setRiskTol(String(fp.risk_tolerance ?? 'balanced'));
      }

      if (r?.providers) {
        setProviders(r.providers);
      }
    } catch {
      // ignore transient load issue
    }
  };

  useEffect(() => {
    loadSettingsData();
  }, []);

  const offline = Boolean(sysState?.offline_shield);

  const visibleProviders = providers.filter(
    (p) =>
      p.id in FRIENDLY_PROVIDER_NAMES ||
      p.id.includes('openai') ||
      p.id.includes('anthropic') ||
      p.id.includes('gemini') ||
      p.id.includes('openrouter') ||
      p.is_local
  );

  return (
    <div className="page-container">
      <header className="page-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
          <IcarusLogo size={44} />
          <div>
            <h1 className="page-title">تنظیمات سامانه</h1>
            <p className="page-subtitle">شخصی‌سازی ظاهر، مشخصات بخش‌های زندگی، اتصال هوش مصنوعی و حریم خصوصی</p>
          </div>
        </div>
      </header>

      {/* 4 Organized Settings Tabs */}
      <div className="seg-tabs">
        <button className={`seg-tab ${tab === 'general' ? 'active' : ''}`} onClick={() => setTab('general')}>
          ظاهر و عمومی
        </button>
        <button className={`seg-tab ${tab === 'profiles' ? 'active' : ''}`} onClick={() => setTab('profiles')}>
          پروفایل بخش‌های زندگی
        </button>
        <button className={`seg-tab ${tab === 'ai' ? 'active' : ''}`} onClick={() => setTab('ai')}>
          اتصال هوش مصنوعی
        </button>
        <button className={`seg-tab ${tab === 'privacy' ? 'active' : ''}`} onClick={() => setTab('privacy')}>
          حریم خصوصی و پشتیبان
        </button>
      </div>

      {/* TAB 1: General & Appearance */}
      {tab === 'general' && (
        <>
          <div className="panel">
            <h3 className="panel-title">انتخاب پوسته نمایش</h3>
            <p className="panel-desc">نمای ظاهری برنامه را متناسب با نور محیط خود انتخاب کنید.</p>

            <div className="domain-switcher">
              <button
                type="button"
                className={`domain-card ${theme === 'dark' ? 'active-finance' : ''}`}
                onClick={() => onSetTheme('dark')}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.8rem' }}>
                  <div
                    style={{
                      width: 40,
                      height: 40,
                      borderRadius: 11,
                      background: '#0b0d13',
                      border: '1px solid rgba(255,255,255,0.16)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      color: '#60a5fa',
                    }}
                  >
                    <Moon size={19} />
                  </div>
                  <div>
                    <div style={{ fontWeight: 700 }}>حالت تیره (شب)</div>
                    <div className="stat-hint">کاهش خستگی چشم در کار طولانی‌مدت</div>
                  </div>
                </div>
                {theme === 'dark' && (
                  <span className="pill pill-blue">
                    <Check size={13} /> فعال
                  </span>
                )}
              </button>

              <button
                type="button"
                className={`domain-card ${theme === 'light' ? 'active-finance' : ''}`}
                onClick={() => onSetTheme('light')}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.8rem' }}>
                  <div
                    style={{
                      width: 40,
                      height: 40,
                      borderRadius: 11,
                      background: '#f8fafc',
                      border: '1px solid rgba(15,23,42,0.14)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      color: '#f59e0b',
                    }}
                  >
                    <Sun size={19} />
                  </div>
                  <div>
                    <div style={{ fontWeight: 700 }}>حالت روشن (روز)</div>
                    <div className="stat-hint">خوانایی بالا در محیط‌های پرنور</div>
                  </div>
                </div>
                {theme === 'light' && (
                  <span className="pill pill-blue">
                    <Check size={13} /> فعال
                  </span>
                )}
              </button>
            </div>
          </div>

          <div className="panel">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.9rem' }}>
                <IcarusLogo size={48} />
                <div>
                  <div style={{ fontWeight: 800, fontSize: '1.05rem' }}>ایکاروس — دستیار هوشمند شخصی</div>
                  <div className="stat-hint">
                    نسخه {sysState?.version || '3.1'} • تقویم رسمی هجری شمسی و میلادی • ذخیره‌سازی محلی امن
                  </div>
                </div>
              </div>
              <span className="pill pill-green">سامانه فعال و آماده</span>
            </div>
          </div>
        </>
      )}

      {/* TAB 2: Health & Finance Life Profiles */}
      {tab === 'profiles' && (
        <div className="grid-2">
          {/* Health Profile */}
          <div className="panel">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
              <HealthDomainLogo size={40} />
              <div>
                <h3 className="panel-title">پروفایل پایه سلامت و ورزش</h3>
                <p className="panel-desc">مبنای محاسبه متابولیسم، کالری، آب و برنامه ورزشی</p>
              </div>
            </div>

            <div className="form-grid">
              <div className="field">
                <label className="field-label">سن</label>
                <input className="input ltr-num" value={age} onChange={(e) => setAge(e.target.value)} />
              </div>
              <div className="field">
                <label className="field-label">جنسیت فیزیولوژیک</label>
                <select className="select" value={sex} onChange={(e) => setSex(e.target.value)}>
                  <option value="male">مرد</option>
                  <option value="female">زن</option>
                </select>
              </div>
              <div className="field">
                <label className="field-label">سطح فعالیت روزانه</label>
                <select className="select" value={activityLevel} onChange={(e) => setActivityLevel(e.target.value)}>
                  <option value="sedentary">کم‌تحرک (پشت میز)</option>
                  <option value="light">تحرک سبک (۱ تا ۲ جلسه)</option>
                  <option value="moderate">متوسط (۳ تا ۴ جلسه)</option>
                  <option value="active">پرتحرک (۵ جلسه یا بیشتر)</option>
                </select>
              </div>
              <div className="field">
                <label className="field-label">قد (سانتی‌متر)</label>
                <input className="input ltr-num" value={heightCm} onChange={(e) => setHeightCm(e.target.value)} />
              </div>
              <div className="field">
                <label className="field-label">وزن فعلی (کیلوگرم)</label>
                <input className="input ltr-num" value={weightKg} onChange={(e) => setWeightKg(e.target.value)} />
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
                <label className="field-label">هدف پروتئین (گرم)</label>
                <input className="input ltr-num" value={proGoal} onChange={(e) => setProGoal(e.target.value)} />
              </div>
              <div className="field">
                <label className="field-label">هدف آب روزانه (ml)</label>
                <input className="input ltr-num" value={waterGoal} onChange={(e) => setWaterGoal(e.target.value)} />
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
              <button
                className="btn btn-emerald"
                onClick={async () => {
                  await apiJson('/api/health-os/profile', {
                    method: 'POST',
                    body: JSON.stringify({
                      age: Number(age),
                      sex,
                      activity_level: activityLevel,
                      height_cm: Number(heightCm),
                      weight_kg: Number(weightKg),
                      target_weight_kg: Number(targetWeight),
                      calorie_goal: Number(calGoal),
                      protein_goal_g: Number(proGoal),
                      water_goal_ml: Number(waterGoal),
                    }),
                  });
                  await onRefreshShell();
                  onNotify('پروفایل سلامت با موفقیت ذخیره شد.');
                }}
              >
                ذخیره پروفایل سلامت
              </button>
            </div>
          </div>

          {/* Finance Profile & FX Rates */}
          <div className="panel">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
              <FinanceDomainLogo size={40} />
              <div>
                <h3 className="panel-title">نرخ‌های مرجع و پروفایل مالی</h3>
                <p className="panel-desc">نرخ تبدیل دارایی‌های ارزی و مفروضات آینده‌نگری تورمی</p>
              </div>
            </div>

            <div className="form-grid">
              <div className="field">
                <label className="field-label">نرخ دلار آزاد (تومان)</label>
                <input className="input ltr-num" value={usdRate} onChange={(e) => setUsdRate(e.target.value)} />
              </div>
              <div className="field">
                <label className="field-label">نرخ تتر USDT (تومان)</label>
                <input className="input ltr-num" value={usdtRate} onChange={(e) => setUsdtRate(e.target.value)} />
              </div>
              <div className="field">
                <label className="field-label">گرم طلای ۱۸ عیار (تومان)</label>
                <input className="input ltr-num" value={goldRate} onChange={(e) => setGoldRate(e.target.value)} />
              </div>
              <div className="field">
                <label className="field-label">تورم سالانه مفروض (%)</label>
                <input className="input ltr-num" value={infRate} onChange={(e) => setInfRate(e.target.value)} />
              </div>
              <div className="field">
                <label className="field-label">افق سرمایه‌گذاری (سال)</label>
                <input className="input ltr-num" value={horizonYears} onChange={(e) => setHorizonYears(e.target.value)} />
              </div>
              <div className="field">
                <label className="field-label">روحیه ریسک‌پذیری</label>
                <select className="select" value={riskTol} onChange={(e) => setRiskTol(e.target.value)}>
                  <option value="conservative">محتاط (حفظ اصل سرمایه)</option>
                  <option value="balanced">متعادل</option>
                  <option value="growth">رشدگرا (بلندمدت)</option>
                </select>
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
              <button
                className="btn btn-primary"
                onClick={async () => {
                  await Promise.all([
                    apiJson('/api/finance/fx-rates', {
                      method: 'POST',
                      body: JSON.stringify({
                        USD: Number(usdRate),
                        USDT: Number(usdtRate),
                        GOLD_18K: Number(goldRate),
                      }),
                    }),
                    apiJson('/api/finance/profile', {
                      method: 'POST',
                      body: JSON.stringify({
                        assumed_annual_inflation_pct: Number(infRate),
                        investment_horizon_years: Number(horizonYears),
                        risk_tolerance: riskTol,
                      }),
                    }),
                  ]);
                  await onRefreshShell();
                  onNotify('نرخ‌های مرجع و پروفایل مالی ذخیره شدند.');
                }}
              >
                ذخیره تنظیمات مالی
              </button>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: Clean AI Service Connections with Official Emblems */}
      {tab === 'ai' && (
        <div className="panel">
          <div>
            <h3 className="panel-title">سرویس‌های هوش مصنوعی دستیار</h3>
            <p className="panel-desc">
              ایکاروس به‌صورت پیش‌فرض بدون نیاز به کلید خارجی کار می‌کند؛ در صورت تمایل می‌توانید کلید سرویس دلخواهتان را متصل کنید.
            </p>
          </div>

          <div className="list-stack">
            {visibleProviders.map((prov) => {
              const meta = FRIENDLY_PROVIDER_NAMES[prov.id] || {
                title: prov.name,
                subtitle: prov.is_local ? 'اجرای محلی روی دستگاه شما' : prov.base_url,
              };
              const isEditing = editingProvId === prov.id;
              const ready = Boolean(prov.has_credentials || prov.is_local);

              return (
                <div key={prov.id} className="panel-subtle" style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.75rem', flexWrap: 'wrap' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.8rem' }}>
                      <ProviderLogo providerId={prov.id} size={38} />
                      <div>
                        <div style={{ fontWeight: 700 }}>{meta.title}</div>
                        <div className="stat-hint">{meta.subtitle}</div>
                      </div>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                      <span className={`pill ${ready ? 'pill-green' : ''}`}>
                        {prov.is_local ? 'آماده (محلی)' : ready ? 'کلید ثبت‌شده' : 'کلید ثبت نشده'}
                      </span>
                      {!prov.is_local && (
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => {
                            setEditingProvId(isEditing ? null : prov.id);
                            setApiKeyInput('');
                          }}
                        >
                          <KeyRound size={13} /> {isEditing ? 'بستن' : 'ثبت کلید API'}
                        </button>
                      )}
                    </div>
                  </div>

                  {isEditing && (
                    <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                      <input
                        type="password"
                        className="input ltr-num"
                        style={{ flex: 1, minWidth: 220 }}
                        placeholder="sk-..."
                        value={apiKeyInput}
                        onChange={(e) => setApiKeyInput(e.target.value)}
                      />
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={async () => {
                          if (!apiKeyInput.trim()) return;
                          await apiJson('/api/router/providers', {
                            method: 'POST',
                            body: JSON.stringify({
                              id: prov.id,
                              name: prov.name,
                              api_keys: [apiKeyInput.trim()],
                              enabled: 1,
                            }),
                          });
                          setEditingProvId(null);
                          setApiKeyInput('');
                          await loadSettingsData();
                          onNotify(`کلید سرویس ${meta.title} با موفقیت ذخیره شد.`);
                        }}
                      >
                        ذخیره کلید
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* TAB 4: Privacy & Verified Data Exports */}
      {tab === 'privacy' && (
        <div className="grid-2">
          <div className="panel">
            <h3 className="panel-title">کنترل حریم خصوصی و امنیت داده‌ها</h3>

            <div className="list-row">
              <div>
                <div style={{ fontWeight: 600 }}>سپر آفلاین کامل سامانه</div>
                <span className="stat-hint">قطع کامل ارسال هرگونه درخواست به سرویس‌های ابری</span>
              </div>
              <button
                className={`btn btn-sm ${offline ? 'btn-emerald' : ''}`}
                onClick={async () => {
                  await apiJson('/api/system/offline-shield', {
                    method: 'POST',
                    body: JSON.stringify({ enabled: !offline }),
                  });
                  await onRefreshShell();
                  onNotify(!offline ? 'سپر آفلاین فعال شد.' : 'حالت آنلاین مجاز شد.');
                }}
              >
                <Shield size={14} /> {offline ? 'فعال (آفلاین)' : 'غیرفعال'}
              </button>
            </div>

            <div className="list-row">
              <div>
                <div style={{ fontWeight: 600 }}>محرمانگی سخت‌گیرانه پرونده سلامت</div>
                <span className="stat-hint">نگهداری جواب آزمایش‌ها و علائم حیاتی صرفاً روی دستگاه</span>
              </div>
              <button
                className={`btn btn-sm ${strictHealthLocal ? 'btn-emerald' : ''}`}
                onClick={async () => {
                  const next = !strictHealthLocal;
                  setStrictHealthLocal(next);
                  await apiJson('/api/health-os/privacy', {
                    method: 'POST',
                    body: JSON.stringify({ strict_local_only: next }),
                  });
                  onNotify('تنظیمات محرمانگی سلامت بروزرسانی شد.');
                }}
              >
                {strictHealthLocal ? 'فعال ✓' : 'عادی'}
              </button>
            </div>

            <div className="list-row">
              <div>
                <div style={{ fontWeight: 600 }}>حذف مشخصات هویتی در فایل‌های خروجی</div>
                <span className="stat-hint">ناشناس‌سازی خودکار هنگام اشتراک‌گذاری گزارش‌ها</span>
              </div>
              <button
                className={`btn btn-sm ${anonExports ? 'btn-emerald' : ''}`}
                onClick={async () => {
                  const next = !anonExports;
                  setAnonExports(next);
                  await apiJson('/api/health-os/privacy', {
                    method: 'POST',
                    body: JSON.stringify({ anonymize_exports: next }),
                  });
                  onNotify('تنظیمات خروجی ناشناس ذخیره شد.');
                }}
              >
                {anonExports ? 'فعال ✓' : 'غیرفعال'}
              </button>
            </div>
          </div>

          <div className="panel">
            <h3 className="panel-title">دریافت نسخه پشتیبان اطلاعات شخصی</h3>
            <p className="panel-desc">
              تمام داده‌های شما بدون قفل‌شدگی (No Lock-in) در قالب فایل‌های استاندارد اکسل و JSON قابل دریافت است.
            </p>

            <div className="list-stack">
              <a
                href="/api/finance/export.csv"
                download="icarus-finance-ledger.csv"
                className="list-row"
                style={{ textDecoration: 'none', color: 'inherit' }}
              >
                <div>
                  <div style={{ fontWeight: 600 }}>جدول تراکنش‌های مالی (CSV)</div>
                  <span className="stat-hint">قابل باز شدن مستقیم در اکسل و Google Sheets</span>
                </div>
                <span className="btn btn-sm">
                  <Download size={14} /> دانلود
                </span>
              </a>

              <a
                href="/api/finance/backup.json"
                download="icarus-finance-backup.json"
                className="list-row"
                style={{ textDecoration: 'none', color: 'inherit' }}
              >
                <div>
                  <div style={{ fontWeight: 600 }}>پشتیبان کامل پرونده مالی و دارایی‌ها (JSON)</div>
                  <span className="stat-hint">شامل حساب‌ها، بودجه‌ها، اهداف و سرمایه‌گذاری‌ها</span>
                </div>
                <span className="btn btn-sm">
                  <Download size={14} /> دانلود
                </span>
              </a>

              <a
                href="/api/health-os/export.csv"
                download="icarus-health-records.csv"
                className="list-row"
                style={{ textDecoration: 'none', color: 'inherit' }}
              >
                <div>
                  <div style={{ fontWeight: 600 }}>گزارش جامع پرونده سلامت (CSV)</div>
                  <span className="stat-hint">تاریخچه خواب، علائم حیاتی، فعالیت و تغذیه روزانه</span>
                </div>
                <span className="btn btn-sm">
                  <Download size={14} /> دانلود
                </span>
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
