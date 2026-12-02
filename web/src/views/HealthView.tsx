import React, { useEffect, useRef, useState } from 'react';
import { Check, Droplets, Plus, Wind } from 'lucide-react';
import { apiJson } from '../api';

interface Props {
  onRefreshShell: () => Promise<void>;
  onNotify: (msg: string) => void;
}

type HealthTab = 'overview' | 'fitness' | 'nutrition' | 'medical';

export const HealthView: React.FC<Props> = ({ onRefreshShell, onNotify }) => {
  const [data, setData] = useState<any | null>(null);
  const [tab, setTab] = useState<HealthTab>('overview');

  // Collapsible forms (progressive disclosure — keeps screen calm!)
  const [showVitalsForm, setShowVitalsForm] = useState(false);
  const [showSetForm, setShowSetForm] = useState(false);
  const [showLabParser, setShowLabParser] = useState(false);
  const [showMedForm, setShowMedForm] = useState(false);

  // Daily check-in
  const [sleepHours, setSleepHours] = useState('7.5');
  const [stepsInput, setStepsInput] = useState('8000');
  const [stressInput, setStressInput] = useState('3');
  const [coachQuestion, setCoachQuestion] = useState('');
  const [coachReply, setCoachReply] = useState<string>('');

  // Vitals
  const [weightKg, setWeightKg] = useState('');
  const [sysBp, setSysBp] = useState('118');
  const [diaBp, setDiaBp] = useState('76');
  const [heartRate, setHeartRate] = useState('66');

  // Breathwork
  const [breathActive, setBreathActive] = useState(false);
  const [breathSec, setBreathSec] = useState(0);
  const breathRef = useRef<number | null>(null);

  // Fitness
  const [goal, setGoal] = useState('hypertrophy');
  const [trainer, setTrainer] = useState<any>(null);
  const [exName, setExName] = useState('اسکات هالتر');
  const [exSets, setExSets] = useState('4');
  const [exReps, setExReps] = useState('8');
  const [exWeight, setExWeight] = useState('80');

  // Nutrition
  const [mealType, setMealType] = useState('lunch');
  const [mealTitle, setMealTitle] = useState('');
  const [mealCal, setMealCal] = useState('');

  // Medical, Labs & Simulator
  const [rawLabText, setRawLabText] = useState('');
  const [biomarker, setBiomarker] = useState('Vitamin D (25-OH)');
  const [labVal, setLabVal] = useState('');
  const [medName, setMedName] = useState('');
  const [medDose, setMedDose] = useState('');
  const [medStock, setMedStock] = useState('30');
  const [twinCalDelta, setTwinCalDelta] = useState('-300');
  const [twinSessions, setTwinSessions] = useState('4');
  const [twinWeeks, setTwinWeeks] = useState('12');
  const [twinData, setTwinData] = useState<any>(null);

  const load = async () => {
    const res = await apiJson<any>('/api/health-os/dashboard');
    setData(res);
    setSleepHours(String(res.daily_log.sleep_hours));
    setStepsInput(String(res.daily_log.steps));
    setStressInput(String(res.daily_log.stress_level));
    setWeightKg(String(res.metabolic.current_weight_kg));
    if (res.intelligence) {
      setTrainer(res.intelligence.ai_trainer);
      setTwinData(res.intelligence.digital_twin_default);
      setCoachReply(res.intelligence.multi_agent_council?.orchestrator_verdict || '');
    }
  };

  useEffect(() => {
    load();
    return () => {
      if (breathRef.current) window.clearInterval(breathRef.current);
    };
  }, []);

  const toggleBreath = async () => {
    if (breathActive) {
      if (breathRef.current) window.clearInterval(breathRef.current);
      setBreathActive(false);
      const mins = Math.max(1, Math.round(breathSec / 60));
      await apiJson('/api/health-os/mental', {
        method: 'POST',
        body: JSON.stringify({ breathwork_minutes: mins }),
      });
      setBreathSec(0);
      await load();
      onNotify(`${mins} دقیقه تمرین تنفس آرام‌سازی ثبت شد.`);
    } else {
      setBreathSec(0);
      setBreathActive(true);
      breathRef.current = window.setInterval(() => setBreathSec((s) => s + 1), 1000);
    }
  };

  if (!data) {
    return (
      <div className="page-container">
        <div className="panel">در حال بارگذاری اطلاعات سلامت...</div>
      </div>
    );
  }

  const intel = data.intelligence || {};
  const calPct = Math.min(100, Math.round((data.nutrition_today.calories_in / data.profile.calorie_goal) * 100));
  const proPct = Math.min(100, Math.round((data.nutrition_today.protein_g / data.profile.protein_goal_g) * 100));
  const waterPct = Math.min(100, Math.round((data.daily_log.water_ml / data.profile.water_goal_ml) * 100));

  return (
    <div className="page-container">
      <header className="page-header">
        <div>
          <h1 className="page-title">سلامت و ورزش</h1>
          <p className="page-subtitle">پایش روزانه بدن، برنامه تمرینی هوشمند، تغذیه و پرونده پزشکی شخصی</p>
        </div>
        <div className="header-actions">
          <button
            className="btn btn-sm"
            onClick={async () => {
              await apiJson('/api/health-os/daily', { method: 'POST', body: JSON.stringify({ add_water_ml: 250 }) });
              await load();
              await onRefreshShell();
              onNotify('یک لیوان آب (۲۵۰ میلی‌لیتر) ثبت شد.');
            }}
          >
            <Droplets size={14} color="var(--accent)" /> +۱ لیوان آب
          </button>
          <button className="btn btn-sm" onClick={() => setShowVitalsForm((v) => !v)}>
            <Plus size={14} /> ثبت وزن و فشارخون
          </button>
        </div>
      </header>

      {/* Emergency Warning Banner ONLY when triggered */}
      {intel.safety_red_flags?.triggers?.length > 0 && (
        <div className="panel" style={{ borderColor: 'var(--rose)', background: 'var(--rose-soft)' }}>
          <strong style={{ color: 'var(--rose)' }}>هشدار ایمنی سلامت</strong>
          {intel.safety_red_flags.triggers.map((t: any, idx: number) => (
            <div key={idx} style={{ fontSize: '0.85rem' }}>
              <strong>{t.title}:</strong> {t.action}
            </div>
          ))}
        </div>
      )}

      {/* Optional Vitals Drawer */}
      {showVitalsForm && (
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">ثبت علائم حیاتی</h3>
          </div>
          <div className="form-grid" style={{ alignItems: 'end' }}>
            <div className="field">
              <label className="field-label">وزن (کیلوگرم)</label>
              <input className="input ltr-num" value={weightKg} onChange={(e) => setWeightKg(e.target.value)} />
            </div>
            <div className="field">
              <label className="field-label">فشار سیستولیک</label>
              <input className="input ltr-num" value={sysBp} onChange={(e) => setSysBp(e.target.value)} />
            </div>
            <div className="field">
              <label className="field-label">فشار دیاستولیک</label>
              <input className="input ltr-num" value={diaBp} onChange={(e) => setDiaBp(e.target.value)} />
            </div>
            <div className="field">
              <label className="field-label">ضربان قلب استراحت</label>
              <input className="input ltr-num" value={heartRate} onChange={(e) => setHeartRate(e.target.value)} />
            </div>
            <button
              className="btn btn-primary"
              onClick={async () => {
                await apiJson('/api/health-os/vitals', {
                  method: 'POST',
                  body: JSON.stringify({
                    weight_kg: Number(weightKg),
                    systolic_bp: Number(sysBp),
                    diastolic_bp: Number(diaBp),
                    heart_rate_bpm: Number(heartRate),
                  }),
                });
                setShowVitalsForm(false);
                await load();
                onNotify('علائم حیاتی ذخیره شد.');
              }}
            >
              ذخیره
            </button>
          </div>
        </div>
      )}

      {/* 4 Clean Sub-Tabs */}
      <div className="seg-tabs">
        <button className={`seg-tab ${tab === 'overview' ? 'active' : ''}`} onClick={() => setTab('overview')}>
          وضعیت امروز
        </button>
        <button className={`seg-tab ${tab === 'fitness' ? 'active' : ''}`} onClick={() => setTab('fitness')}>
          ورزش و تمرین
        </button>
        <button className={`seg-tab ${tab === 'nutrition' ? 'active' : ''}`} onClick={() => setTab('nutrition')}>
          تغذیه و وعده‌ها
        </button>
        <button className={`seg-tab ${tab === 'medical' ? 'active' : ''}`} onClick={() => setTab('medical')}>
          پزشکی و آزمایش‌ها
        </button>
      </div>

      {/* TAB 1: Overview */}
      {tab === 'overview' && (
        <>
          <div className="stat-grid">
            <div className="stat-card">
              <span className="stat-label">آمادگی روزانه بدن</span>
              <div className="stat-value" style={{ color: 'var(--emerald)' }}>
                {data.readiness_score} از ۱۰۰
              </div>
              <span className="stat-hint">بر اساس خواب، فعالیت و سطح استرس</span>
            </div>

            <div className="stat-card">
              <span className="stat-label">وزن و سوخت‌وساز روزانه</span>
              <div className="stat-value">{data.metabolic.current_weight_kg} کیلوگرم</div>
              <span className="stat-hint">
                BMI {data.metabolic.bmi} • نیاز روزانه: {data.metabolic.tdee_kcal} کالری
              </span>
            </div>

            <div className="stat-card">
              <span className="stat-label">آب مصرفی امروز</span>
              <div className="stat-value">
                {data.daily_log.water_ml} / {data.profile.water_goal_ml} ml
              </div>
              <div className="progress-track" style={{ marginTop: '0.25rem' }}>
                <div className="progress-fill" style={{ width: `${waterPct}%` }} />
              </div>
            </div>

            <div className="stat-card">
              <span className="stat-label">فشارخون و ضربان استراحت</span>
              <div className="stat-value ltr-num">
                {data.latest_vital?.systolic_bp || 118}/{data.latest_vital?.diastolic_bp || 76}
              </div>
              <span className="stat-hint">{data.latest_vital?.bp_classification}</span>
            </div>
          </div>

          {/* Calm Personalized Daily Guidance */}
          <div className="panel">
            <div className="panel-header">
              <h2 className="panel-title">توصیه هوشمند امروز</h2>
              <span className="pill pill-green">تحلیل شخصی‌سازی‌شده</span>
            </div>
            <p style={{ margin: 0, color: 'var(--text-secondary)' }}>{coachReply}</p>
            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
              <input
                className="input"
                style={{ flex: 1, minWidth: 220 }}
                placeholder="سؤال یا وضعیت خود را بپرسید (مثلاً: دیشب کم خوابیدم، امروز چطور تمرین کنم؟)"
                value={coachQuestion}
                onChange={(e) => setCoachQuestion(e.target.value)}
              />
              <button
                className="btn btn-primary"
                onClick={async () => {
                  const res = await apiJson<any>('/api/health-os/council', {
                    method: 'POST',
                    body: JSON.stringify({ question: coachQuestion }),
                  });
                  setCoachReply(res.orchestrator_verdict);
                  onNotify('پاسخ مشاور سلامت بروزرسانی شد.');
                }}
              >
                بررسی
              </button>
            </div>
          </div>

          <div className="grid-2">
            {/* Daily Check-in */}
            <div className="panel">
              <h3 className="panel-title">ثبت خواب، گام‌ها و آرامش روزانه</h3>
              <div className="form-grid">
                <div className="field">
                  <label className="field-label">خواب دیشب (ساعت)</label>
                  <input className="input ltr-num" value={sleepHours} onChange={(e) => setSleepHours(e.target.value)} />
                </div>
                <div className="field">
                  <label className="field-label">گام‌های امروز</label>
                  <input className="input ltr-num" value={stepsInput} onChange={(e) => setStepsInput(e.target.value)} />
                </div>
                <div className="field">
                  <label className="field-label">استرس (۱ تا ۱۰)</label>
                  <input className="input ltr-num" value={stressInput} onChange={(e) => setStressInput(e.target.value)} />
                </div>
              </div>
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                <button
                  className="btn btn-primary"
                  onClick={async () => {
                    await apiJson('/api/health-os/daily', {
                      method: 'POST',
                      body: JSON.stringify({
                        sleep_hours: Number(sleepHours),
                        steps: Number(stepsInput),
                        stress_level: Number(stressInput),
                      }),
                    });
                    await load();
                    await onRefreshShell();
                    onNotify('وضعیت امروز ذخیره شد.');
                  }}
                >
                  ذخیره وضعیت امروز
                </button>
                <button className="btn" onClick={toggleBreath}>
                  <Wind size={14} />
                  {breathActive ? `پایان تمرین تنفس (${breathSec} ثانیه)` : 'تمرین تنفس آرام‌سازی'}
                </button>
              </div>
            </div>

            {/* Daily Habits */}
            <div className="panel">
              <div className="panel-header">
                <h3 className="panel-title">عادت‌های سالم روزانه</h3>
                <div style={{ display: 'flex', gap: '0.3rem' }}>
                  {(['14:10', '16:8'] as const).map((prot) => (
                    <button
                      key={prot}
                      className={`btn btn-sm ltr-num ${
                        data.fasting?.protocol === prot && data.fasting?.active ? 'btn-emerald' : ''
                      }`}
                      onClick={async () => {
                        await apiJson('/api/health-os/fasting', {
                          method: 'POST',
                          body: JSON.stringify({
                            protocol: prot,
                            action: data.fasting?.active && data.fasting?.protocol === prot ? 'stop' : 'start',
                          }),
                        });
                        await load();
                      }}
                    >
                      فستینگ {prot}
                    </button>
                  ))}
                </div>
              </div>
              <div className="list-stack">
                {(data.habits || []).map((hb: any) => (
                  <div key={hb.id} className="list-row">
                    <div>
                      <div style={{ fontWeight: 600 }}>{hb.title}</div>
                      <span className="stat-hint">{hb.streak} روز پیاپی</span>
                    </div>
                    <button
                      className={`btn btn-sm ${hb.done_today ? 'btn-emerald' : ''}`}
                      onClick={async () => {
                        await apiJson('/api/health-os/habits/toggle', {
                          method: 'POST',
                          body: JSON.stringify({ habit_id: hb.id }),
                        });
                        await load();
                      }}
                    >
                      {hb.done_today ? <Check size={14} /> : null}
                      {hb.done_today ? 'انجام شد' : 'ثبت امروز'}
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}

      {/* TAB 2: Fitness & Personal Trainer */}
      {tab === 'fitness' && (
        <>
          <div className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">برنامه تمرینی پیشنهادی امروز</h2>
                <p className="panel-desc">{trainer?.adaptive_plan?.xai_trace?.why}</p>
              </div>
              <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                {[
                  { id: 'hypertrophy', label: 'عضله‌سازی' },
                  { id: 'fat_loss', label: 'چربی‌سوزی' },
                  { id: 'strength', label: 'افزایش قدرت' },
                  { id: 'mobility_recovery', label: 'ریکاوری و کشش' },
                ].map((g) => (
                  <button
                    key={g.id}
                    className={`btn btn-sm ${goal === g.id ? 'btn-primary' : ''}`}
                    onClick={async () => {
                      setGoal(g.id);
                      const res = await apiJson<any>('/api/health-os/trainer/adaptive-plan', {
                        method: 'POST',
                        body: JSON.stringify({ goal: g.id }),
                      });
                      setTrainer(res);
                    }}
                  >
                    {g.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid-2">
              {(trainer?.adaptive_plan?.exercises || []).map((ex: any, idx: number) => (
                <div key={idx} className="panel-subtle">
                  <div style={{ fontWeight: 700 }}>{ex.name}</div>
                  <div className="ltr-num" style={{ color: 'var(--accent)', margin: '0.2rem 0' }}>
                    {ex.sets} × {ex.reps} • استراحت {ex.rest}
                  </div>
                  <div className="stat-hint">{ex.cue}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <h3 className="panel-title">رکوردهای شخصی و ثبت تمرین</h3>
              <button className="btn btn-sm btn-primary" onClick={() => setShowSetForm((s) => !s)}>
                <Plus size={14} /> ثبت حرکت جدید
              </button>
            </div>

            {showSetForm && (
              <div className="panel-subtle">
                <div className="form-grid" style={{ alignItems: 'end' }}>
                  <div className="field" style={{ gridColumn: 'span 2' }}>
                    <label className="field-label">نام حرکت</label>
                    <input className="input" value={exName} onChange={(e) => setExName(e.target.value)} />
                  </div>
                  <div className="field">
                    <label className="field-label">ست</label>
                    <input className="input ltr-num" value={exSets} onChange={(e) => setExSets(e.target.value)} />
                  </div>
                  <div className="field">
                    <label className="field-label">تکرار</label>
                    <input className="input ltr-num" value={exReps} onChange={(e) => setExReps(e.target.value)} />
                  </div>
                  <div className="field">
                    <label className="field-label">وزنه (کیلوگرم)</label>
                    <input className="input ltr-num" value={exWeight} onChange={(e) => setExWeight(e.target.value)} />
                  </div>
                  <button
                    className="btn btn-emerald"
                    onClick={async () => {
                      const s = await apiJson<any>('/api/health-os/trainer/sets', {
                        method: 'POST',
                        body: JSON.stringify({
                          exercise_name: exName,
                          sets_count: Number(exSets),
                          reps: Number(exReps),
                          weight_kg: Number(exWeight),
                        }),
                      });
                      setShowSetForm(false);
                      await load();
                      onNotify(`ثبت شد — رکورد یک تکرار بیشینه تخمینی: ${s.estimated_1rm} کیلوگرم`);
                    }}
                  >
                    ثبت حرکت
                  </button>
                </div>
              </div>
            )}

            <div className="list-stack">
              {(trainer?.personal_records || []).map((pr: any) => (
                <div key={pr.exercise_name} className="list-row">
                  <div>
                    <div style={{ fontWeight: 600 }}>{pr.exercise_name}</div>
                    <span className="stat-hint">بهترین ست: {pr.best_weight_kg} کیلوگرم × {pr.reps} تکرار</span>
                  </div>
                  <span className="pill pill-green ltr-num">رکورد 1RM: {pr.estimated_1rm} kg</span>
                </div>
              ))}
            </div>
          </div>
        </>
      )}

      {/* TAB 3: Nutrition */}
      {tab === 'nutrition' && (
        <>
          <div className="stat-grid">
            <div className="stat-card">
              <span className="stat-label">کالری دریافتی امروز</span>
              <div className="stat-value">
                {data.nutrition_today.calories_in} / {data.profile.calorie_goal}
              </div>
              <div className="progress-track" style={{ marginTop: '0.25rem' }}>
                <div className="progress-fill" style={{ width: `${calPct}%` }} />
              </div>
            </div>

            <div className="stat-card">
              <span className="stat-label">پروتئین دریافتی</span>
              <div className="stat-value" style={{ color: 'var(--emerald)' }}>
                {data.nutrition_today.protein_g} / {data.profile.protein_goal_g} گرم
              </div>
              <div className="progress-track" style={{ marginTop: '0.25rem' }}>
                <div className="progress-fill" style={{ width: `${proPct}%`, background: 'var(--emerald)' }} />
              </div>
            </div>

            <div className="stat-card">
              <span className="stat-label">ریزمغذی‌های کلیدی امروز</span>
              <div className="stat-value" style={{ fontSize: '1.05rem' }}>
                فیبر: {intel.ai_nutritionist?.micronutrients_today?.fiber_g || 0} گرم
              </div>
              <span className="stat-hint">
                آهن: {intel.ai_nutritionist?.micronutrients_today?.iron_mg || 0}mg • منیزیم:{' '}
                {intel.ai_nutritionist?.micronutrients_today?.magnesium_mg || 0}mg
              </span>
            </div>
          </div>

          <div className="panel">
            <h3 className="panel-title">ثبت وعده غذایی</h3>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
              {(data.food_presets || []).slice(0, 8).map((fp: string) => (
                <button
                  key={fp}
                  className="btn btn-sm"
                  onClick={async () => {
                    await apiJson('/api/health-os/meals', {
                      method: 'POST',
                      body: JSON.stringify({ meal_type: mealType, title: fp }),
                    });
                    await load();
                    onNotify(`«${fp}» ثبت شد.`);
                  }}
                >
                  + {fp}
                </button>
              ))}
            </div>

            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
              <select className="select" style={{ width: 130 }} value={mealType} onChange={(e) => setMealType(e.target.value)}>
                <option value="breakfast">صبحانه</option>
                <option value="lunch">ناهار</option>
                <option value="dinner">شام</option>
                <option value="snack">میان‌وعده</option>
              </select>
              <input
                className="input"
                style={{ flex: 1, minWidth: 200 }}
                placeholder="نام غذا یا خوراکی..."
                value={mealTitle}
                onChange={(e) => setMealTitle(e.target.value)}
              />
              <input
                className="input ltr-num"
                style={{ width: 110 }}
                placeholder="کالری (اختیاری)"
                value={mealCal}
                onChange={(e) => setMealCal(e.target.value)}
              />
              <button
                className="btn btn-primary"
                onClick={async () => {
                  if (!mealTitle.trim()) return;
                  await apiJson('/api/health-os/meals', {
                    method: 'POST',
                    body: JSON.stringify({
                      meal_type: mealType,
                      title: mealTitle,
                      calories: mealCal ? Number(mealCal) : undefined,
                    }),
                  });
                  setMealTitle('');
                  setMealCal('');
                  await load();
                }}
              >
                ثبت وعده
              </button>
            </div>

            {data.nutrition_today.meals?.length > 0 && (
              <div className="list-stack">
                {data.nutrition_today.meals.map((m: any) => (
                  <div key={m.id} className="list-row">
                    <span style={{ fontWeight: 600 }}>{m.title}</span>
                    <span className="stat-hint">
                      {m.calories} کالری • {m.protein_g} گرم پروتئین
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Food-Drug Interaction Notice */}
          {(intel.ai_nutritionist?.food_drug_interactions || []).length > 0 && (
            <div className="panel">
              <h3 className="panel-title">نکات هماهنگی غذا و داروهای شما</h3>
              <div className="list-stack">
                {intel.ai_nutritionist.food_drug_interactions.map((ix: any, i: number) => (
                  <div key={i} className="panel-subtle">
                    <div style={{ fontWeight: 700 }}>{ix.medication}</div>
                    <div className="stat-hint" style={{ margin: '0.2rem 0' }}>{ix.interaction}</div>
                    <div style={{ fontSize: '0.8rem', color: 'var(--emerald)', fontWeight: 600 }}>{ix.actionable_rule}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {/* TAB 4: Medical, Labs & 12-Week Projection */}
      {tab === 'medical' && (
        <>
          <div className="grid-2">
            {/* Medications */}
            <div className="panel">
              <div className="panel-header">
                <h3 className="panel-title">داروها و مکمل‌های روزانه</h3>
                <button className="btn btn-sm" onClick={() => setShowMedForm((s) => !s)}>
                  <Plus size={14} /> افزودن دارو
                </button>
              </div>

              {showMedForm && (
                <div className="panel-subtle">
                  <div className="form-grid" style={{ alignItems: 'end' }}>
                    <input className="input" placeholder="نام دارو یا مکمل" value={medName} onChange={(e) => setMedName(e.target.value)} />
                    <input className="input" placeholder="دوز مصرف" value={medDose} onChange={(e) => setMedDose(e.target.value)} />
                    <input className="input ltr-num" placeholder="تعداد موجود" value={medStock} onChange={(e) => setMedStock(e.target.value)} />
                    <button
                      className="btn btn-primary"
                      onClick={async () => {
                        if (!medName.trim()) return;
                        await apiJson('/api/health-os/medications', {
                          method: 'POST',
                          body: JSON.stringify({
                            name: medName,
                            dosage: medDose,
                            schedule_label: 'روزانه',
                            stock_remaining: Number(medStock),
                          }),
                        });
                        setMedName('');
                        setShowMedForm(false);
                        await load();
                      }}
                    >
                      ثبت
                    </button>
                  </div>
                </div>
              )}

              <div className="list-stack">
                {(data.medications || []).map((med: any) => (
                  <div key={med.id} className="list-row">
                    <div>
                      <div style={{ fontWeight: 600 }}>{med.name}</div>
                      <span className="stat-hint">
                        {med.dosage} • موجودی بسته: {med.stock_remaining} عدد
                      </span>
                    </div>
                    <button
                      className={`btn btn-sm ${med.taken_today ? 'btn-emerald' : ''}`}
                      onClick={async () => {
                        await apiJson(`/api/health-os/medications/${med.id}/take`, { method: 'POST' });
                        await load();
                      }}
                    >
                      {med.taken_today ? 'مصرف شد ✓' : 'ثبت مصرف'}
                    </button>
                  </div>
                ))}
              </div>
            </div>

            {/* Lab Results & Smart Parser */}
            <div className="panel">
              <div className="panel-header">
                <h3 className="panel-title">نتایج آزمایش خون</h3>
                <button className="btn btn-sm" onClick={() => setShowLabParser((s) => !s)}>
                  {showLabParser ? 'بستن فرم' : '+ ثبت آزمایش'}
                </button>
              </div>

              {showLabParser && (
                <div className="panel-subtle" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                  <div style={{ display: 'flex', gap: '0.4rem' }}>
                    <select className="select" value={biomarker} onChange={(e) => setBiomarker(e.target.value)}>
                      {Object.keys(data.lab_reference_catalog || {}).map((bm) => (
                        <option key={bm} value={bm}>{bm}</option>
                      ))}
                    </select>
                    <input className="input ltr-num" style={{ width: 100 }} placeholder="مقدار" value={labVal} onChange={(e) => setLabVal(e.target.value)} />
                    <button
                      className="btn btn-primary"
                      onClick={async () => {
                        if (!labVal) return;
                        await apiJson('/api/health-os/labs', {
                          method: 'POST',
                          body: JSON.stringify({ biomarker, value: Number(labVal) }),
                        });
                        setLabVal('');
                        await load();
                      }}
                    >
                      ثبت
                    </button>
                  </div>
                  <textarea
                    className="textarea ltr-num"
                    rows={2}
                    placeholder="یا متن کامل جواب آزمایش را اینجا جای‌گذاری کنید (مثلاً FBS: 92 | Vitamin D: 31)..."
                    value={rawLabText}
                    onChange={(e) => setRawLabText(e.target.value)}
                  />
                  {rawLabText.trim() && (
                    <button
                      className="btn btn-sm btn-primary"
                      onClick={async () => {
                        const r = await apiJson<any>('/api/health-os/labs/smart-parse', {
                          method: 'POST',
                          body: JSON.stringify({ raw_text: rawLabText }),
                        });
                        setRawLabText('');
                        setShowLabParser(false);
                        await load();
                        onNotify(`${r.extracted_count} شاخص از متن آزمایش استخراج شد.`);
                      }}
                    >
                      استخراج خودکار شاخص‌ها
                    </button>
                  )}
                </div>
              )}

              <div className="list-stack">
                {(data.lab_results || []).slice(0, 6).map((lb: any) => (
                  <div key={lb.id} className="list-row">
                    <div>
                      <div style={{ fontWeight: 600 }}>{lb.biomarker}</div>
                      <span className="stat-hint ltr-num">
                        بازه نرمال: {lb.ref_min} تا {lb.ref_max} {lb.unit}
                      </span>
                    </div>
                    <span className={`pill ${lb.status === 'normal' ? 'pill-green' : 'pill-red'} ltr-num`}>
                      {lb.value} {lb.unit}
                    </span>
                  </div>
                ))}
              </div>

              {(intel.lab_intelligence?.questions_for_doctor || []).length > 0 && (
                <div className="panel-subtle">
                  <div style={{ fontWeight: 700, fontSize: '0.82rem', marginBottom: '0.25rem' }}>
                    سؤالات پیشنهادی برای ویزیت پزشک:
                  </div>
                  {intel.lab_intelligence.questions_for_doctor.slice(0, 2).map((q: string, idx: number) => (
                    <div key={idx} className="stat-hint">• {q}</div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Clean Body Projection Simulator */}
          <div className="panel">
            <div className="panel-header">
              <div>
                <h3 className="panel-title">چشم‌انداز تغییرات بدن (شبیه‌ساز تخمینی)</h3>
                <p className="panel-desc">برآورد اثر تغییر کالری روزانه و تعداد جلسات ورزش در هفته‌های آینده</p>
              </div>
            </div>
            <div className="form-grid" style={{ alignItems: 'end' }}>
              <div className="field">
                <label className="field-label">مدت (هفته)</label>
                <input className="input ltr-num" value={twinWeeks} onChange={(e) => setTwinWeeks(e.target.value)} />
              </div>
              <div className="field">
                <label className="field-label">تغییر کالری روزانه</label>
                <input className="input ltr-num" value={twinCalDelta} onChange={(e) => setTwinCalDelta(e.target.value)} />
              </div>
              <div className="field">
                <label className="field-label">جلسات تمرین در هفته</label>
                <input className="input ltr-num" value={twinSessions} onChange={(e) => setTwinSessions(e.target.value)} />
              </div>
              <button
                className="btn btn-primary"
                onClick={async () => {
                  const res = await apiJson<any>('/api/health-os/digital-twin/simulate', {
                    method: 'POST',
                    body: JSON.stringify({
                      weeks: Number(twinWeeks),
                      daily_calorie_delta_kcal: Number(twinCalDelta),
                      strength_sessions_per_week: Number(twinSessions),
                    }),
                  });
                  setTwinData(res);
                }}
              >
                محاسبه چشم‌انداز
              </button>
            </div>

            {twinData && (
              <div className="stat-grid">
                <div className="stat-card">
                  <span className="stat-label">وزن تخمینی در پایان دوره</span>
                  <div className="stat-value ltr-num">{twinData.projected_endpoint?.weight_kg} kg</div>
                  <span className="stat-hint ltr-num">تغییر کل: {twinData.net_changes?.weight_delta_kg} kg</span>
                </div>
                <div className="stat-card">
                  <span className="stat-label">درصد چربی تخمینی</span>
                  <div className="stat-value ltr-num">{twinData.projected_endpoint?.body_fat_pct}%</div>
                  <span className="stat-hint ltr-num">تغییر چربی: {twinData.net_changes?.fat_mass_delta_kg} kg</span>
                </div>
                <div className="stat-card">
                  <span className="stat-label">آمادگی قلبی و تنفسی (VO2max)</span>
                  <div className="stat-value ltr-num" style={{ color: 'var(--emerald)' }}>
                    {twinData.projected_endpoint?.vo2max_est}
                  </div>
                  <span className="stat-hint ltr-num">بهبود: +{twinData.net_changes?.vo2max_delta}</span>
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};
