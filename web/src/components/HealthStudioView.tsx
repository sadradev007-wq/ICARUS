import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Apple,
  CheckCircle2,
  Droplets,
  Dumbbell,
  FlaskConical,
  HeartPulse,
  Moon,
  Pill,
  Plus,
  Sparkles,
} from 'lucide-react';
import { apiJson } from '../api';

interface Props {
  onRefreshShell: () => void;
  onNotify: (msg: string) => void;
}

export const HealthStudioView: React.FC<Props> = ({ onRefreshShell, onNotify }) => {
  const [data, setData] = useState<any>(null);
  const [subTab, setSubTab] = useState<'overview' | 'nutrition' | 'fitness' | 'vitals' | 'meds_labs'>('overview');

  // Forms
  const [sleepHours, setSleepHours] = useState('7.5');
  const [stepsInput, setStepsInput] = useState('8000');
  const [stressInput, setStressInput] = useState('3');

  const [mealType, setMealType] = useState('lunch');
  const [mealTitle, setMealTitle] = useState('');
  const [mealCal, setMealCal] = useState('');
  const [mealPro, setMealPro] = useState('');

  const [wrkType, setWrkType] = useState('strength');
  const [wrkTitle, setWrkTitle] = useState('');
  const [wrkMins, setWrkMins] = useState('45');
  const [wrkIntensity, setWrkIntensity] = useState('moderate');

  const [vitWeight, setVitWeight] = useState('');
  const [vitSys, setVitSys] = useState('118');
  const [vitDia, setVitDia] = useState('76');
  const [vitHr, setVitHr] = useState('65');
  const [vitGlu, setVitGlu] = useState('');

  const [medName, setMedName] = useState('');
  const [medDose, setMedDose] = useState('');
  const [medSched, setMedSched] = useState('صبح همراه صبحانه');
  const [medStock, setMedStock] = useState('30');

  const [labMarker, setLabMarker] = useState('Vitamin D (25-OH)');
  const [labVal, setLabVal] = useState('');
  const [labNotes, setLabNotes] = useState('');

  const load = useCallback(async () => {
    const res = await apiJson('/api/health-os/dashboard');
    setData(res);
    if (res?.daily_log) {
      setSleepHours(String(res.daily_log.sleep_hours));
      setStepsInput(String(res.daily_log.steps));
      setStressInput(String(res.daily_log.stress_level));
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const addWater = async (ml: number) => {
    await apiJson('/api/health-os/daily', {
      method: 'POST',
      body: JSON.stringify({ add_water_ml: ml }),
    });
    await load();
    onNotify(`💧 +${ml} میلی‌لیتر آب ثبت شد!`);
  };

  const saveDailyCheckin = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiJson('/api/health-os/daily', {
      method: 'POST',
      body: JSON.stringify({
        sleep_hours: parseFloat(sleepHours) || 7.5,
        steps: parseInt(stepsInput, 10) || 0,
        stress_level: parseInt(stressInput, 10) || 3,
      }),
    });
    await load();
    onNotify('✅ وضعیت خواب، گام‌ها و استرس امروز بروزرسانی شد.');
  };

  const handleAddMeal = async (e: React.FormEvent, presetTitle?: string) => {
    e.preventDefault();
    const title = (presetTitle ?? mealTitle).trim();
    if (!title) return;
    await apiJson('/api/health-os/meals', {
      method: 'POST',
      body: JSON.stringify({
        meal_type: mealType,
        title,
        calories: mealCal ? parseInt(mealCal, 10) : null,
        protein_g: mealPro ? parseFloat(mealPro) : null,
      }),
    });
    if (!presetTitle) {
      setMealTitle('');
      setMealCal('');
      setMealPro('');
    }
    await load();
    onNotify(`🥗 وعدهٔ «${title}» به کارنامهٔ تغذیه امروز اضافه شد.`);
  };

  const handleAddWorkout = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!wrkTitle.trim()) return;
    await apiJson('/api/health-os/workouts', {
      method: 'POST',
      body: JSON.stringify({
        activity_type: wrkType,
        title: wrkTitle.trim(),
        duration_minutes: parseInt(wrkMins, 10) || 30,
        intensity: wrkIntensity,
      }),
    });
    setWrkTitle('');
    await load();
    onNotify('🏋️ جلسهٔ ورزشی ثبت و کالری‌سوزی محاسبه شد!');
  };

  const handleAddVital = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiJson('/api/health-os/vitals', {
      method: 'POST',
      body: JSON.stringify({
        weight_kg: vitWeight ? parseFloat(vitWeight) : null,
        systolic_bp: vitSys ? parseInt(vitSys, 10) : null,
        diastolic_bp: vitDia ? parseInt(vitDia, 10) : null,
        heart_rate_bpm: vitHr ? parseInt(vitHr, 10) : null,
        blood_glucose_mg_dl: vitGlu ? parseFloat(vitGlu) : null,
      }),
    });
    setVitWeight('');
    setVitGlu('');
    await load();
    onNotify('❤️ علائم حیاتی در پروندهٔ محرمانهٔ محلی ثبت شد.');
  };

  const handleAddMedication = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!medName.trim()) return;
    await apiJson('/api/health-os/medications', {
      method: 'POST',
      body: JSON.stringify({
        name: medName.trim(),
        dosage: medDose.trim(),
        schedule_label: medSched,
        stock_remaining: parseInt(medStock, 10) || 30,
      }),
    });
    setMedName('');
    setMedDose('');
    await load();
    onNotify('💊 دارو / مکمل به برنامهٔ روزانه اضافه شد.');
  };

  const handleTakeMed = async (id: string, name: string) => {
    await apiJson(`/api/health-os/medications/${id}/take`, { method: 'POST' });
    await load();
    onNotify(`✓ مصرف نوبت امروز «${name}» ثبت شد.`);
  };

  const handleAddLab = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!labVal) return;
    await apiJson('/api/health-os/labs', {
      method: 'POST',
      body: JSON.stringify({
        biomarker: labMarker,
        value: parseFloat(labVal),
        notes: labNotes,
      }),
    });
    setLabVal('');
    setLabNotes('');
    await load();
    onNotify('🧪 نتیجهٔ آزمایش خون تحلیل و در پرونده ذخیره شد.');
  };

  const createFollowupTask = async (title: string, rationale: string) => {
    await apiJson('/api/health-os/followup-task', {
      method: 'POST',
      body: JSON.stringify({ title: `🩺 ${title}`, rationale }),
    });
    onRefreshShell();
    onNotify('🎯 کار پیگیری سلامت به رادار کارهای ایکاروس اضافه شد!');
  };

  if (!data) {
    return <div className="card">در حال بارگذاری پروندهٔ سلامت محلی...</div>;
  }

  const waterPct = Math.min(100, Math.round((data.daily_log.water_ml / data.profile.water_goal_ml) * 100));
  const calPct = Math.min(100, Math.round((data.nutrition_today.calories_in / data.profile.calorie_goal) * 100));
  const proPct = Math.min(100, Math.round((data.nutrition_today.protein_g / data.profile.protein_goal_g) * 100));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.05rem' }}>
      {/* Hero Bio-Readiness & Metabolic Cockpit */}
      <div className="hero-banner">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', marginBottom: '0.35rem' }}>
              <HeartPulse size={17} color="var(--success)" />
              <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--success)' }}>
                پروندهٔ جامع سلامت، بیومتریک و انرژی زیستی (۱۰۰٪ خصوصی و محلی 🔒)
              </span>
            </div>
            <h1 style={{ margin: '0 0 0.35rem', fontSize: '1.2rem' }}>
              باتری زیستی و آمادگی امروز شما: {data.readiness_score} از ۱۰۰
            </h1>
            <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              محاسبهٔ ترکیبی از کیفیت خواب، هیدراتاسیون، تحرک، سطح استرس و علائم حیاتی • پایش تندرستی جایگزین تشخیص پزشک نیست.
            </div>
          </div>

          <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
            <button className="btn btn-primary" onClick={() => addWater(250)}>
              <Droplets size={15} /> +۱ لیوان آب (۲۵۰ml)
            </button>
            <button className="btn" onClick={() => addWater(500)}>
              <Droplets size={15} color="var(--accent)" /> +قمقمه (۵۰۰ml)
            </button>
            <a href="/api/health-os/export.csv" download className="btn" style={{ textDecoration: 'none' }}>
              خروجی CSV پرونده سلامت
            </a>
          </div>
        </div>

        <div className="kpi-grid" style={{ marginTop: '1rem' }}>
          <div className="kpi-tile">
            <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>وزن و شاخص توده بدنی (BMI)</div>
            <div className="kpi-value" style={{ color: 'var(--accent)' }}>
              {data.metabolic.current_weight_kg} kg <span style={{ fontSize: '0.85rem' }}>({data.metabolic.bmi})</span>
            </div>
            <div style={{ fontSize: '0.73rem', color: 'var(--success)', marginTop: '0.2rem' }}>{data.metabolic.bmi_label}</div>
          </div>

          <div className="kpi-tile">
            <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>سوخت‌وساز پایه و روزانه (TDEE)</div>
            <div className="kpi-value" style={{ color: '#c084fc' }}>
              {data.metabolic.tdee_kcal.toLocaleString()} <span style={{ fontSize: '0.82rem' }}>kcal</span>
            </div>
            <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
              BMR پایه: {data.metabolic.bmr_kcal} kcal
            </div>
          </div>

          <div className="kpi-tile">
            <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>هیدراتاسیون امروز ({waterPct}٪)</div>
            <div className="kpi-value" style={{ color: '#38bdf8' }}>
              {data.daily_log.water_ml} <span style={{ fontSize: '0.82rem' }}>/ {data.profile.water_goal_ml} ml</span>
            </div>
            <div style={{ height: 6, background: 'rgba(148,163,184,0.2)', borderRadius: 99, marginTop: '0.4rem' }}>
              <div style={{ width: `${waterPct}%`, height: '100%', background: '#38bdf8', borderRadius: 99 }} />
            </div>
          </div>

          <div className="kpi-tile">
            <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>فعالیت ورزشی ۷ روز اخیر</div>
            <div className="kpi-value" style={{ color: 'var(--success)' }}>
              {data.fitness.weekly_active_minutes} <span style={{ fontSize: '0.82rem' }}>/ ۱۵۰ دقیقه</span>
            </div>
            <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
              فشار خون: {data.latest_vital.systolic_bp || '—'}/{data.latest_vital.diastolic_bp || '—'}
            </div>
          </div>
        </div>
      </div>

      {/* Proactive Health Coach Alerts */}
      {data.coach_alerts?.length > 0 && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '0.65rem' }}>
          {data.coach_alerts.map((al: any, idx: number) => (
            <div
              key={idx}
              className="card-elevated"
              style={{
                borderRight: `3px solid ${al.severity === 'critical' ? 'var(--danger)' : al.severity === 'warning' ? 'var(--warning)' : 'var(--accent)'}`,
                display: 'flex',
                flexDirection: 'column',
                gap: '0.35rem',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.4rem' }}>
                <strong style={{ fontSize: '0.84rem' }}>{al.title}</strong>
                <button
                  className="btn btn-xs"
                  onClick={() => createFollowupTask(al.title, al.advice)}
                  title="افزودن به رادار کارهای ایکاروس"
                >
                  <Sparkles size={11} color="var(--accent)" /> ثبت کار پیگیری
                </button>
              </div>
              <div style={{ fontSize: '0.77rem', color: 'var(--text-muted)', lineHeight: 1.55 }}>{al.advice}</div>
            </div>
          ))}
        </div>
      )}

      {/* Sub-Navigation Bar */}
      <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
        <button className={`btn btn-xs ${subTab === 'overview' ? 'btn-primary' : ''}`} onClick={() => setSubTab('overview')}>
          <Moon size={13} /> خواب، گام‌ها و روند وزنی
        </button>
        <button className={`btn btn-xs ${subTab === 'nutrition' ? 'btn-primary' : ''}`} onClick={() => setSubTab('nutrition')}>
          <Apple size={13} /> تغذیه، کالری و پروتئین
        </button>
        <button className={`btn btn-xs ${subTab === 'fitness' ? 'btn-primary' : ''}`} onClick={() => setSubTab('fitness')}>
          <Dumbbell size={13} /> ورزش و کالری‌سوزی
        </button>
        <button className={`btn btn-xs ${subTab === 'vitals' ? 'btn-primary' : ''}`} onClick={() => setSubTab('vitals')}>
          <Activity size={13} /> علائم حیاتی (فشار، قند، ضربان)
        </button>
        <button className={`btn btn-xs ${subTab === 'meds_labs' ? 'btn-primary' : ''}`} onClick={() => setSubTab('meds_labs')}>
          <FlaskConical size={13} /> داروها، مکمل‌ها و آزمایش خون
        </button>
      </div>

      {/* 1. Overview: Daily Sleep/Steps/Stress + 7-Day Trend Bars */}
      {subTab === 'overview' && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '0.9rem' }}>
          <form onSubmit={saveDailyCheckin} className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
            <h3 style={{ margin: 0, fontSize: '0.96rem' }}>🌙 ثبت وضعیت خواب، تحرک و استرس امروز</h3>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.5rem' }}>
              <div>
                <label style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>ساعت خواب دیشب</label>
                <input className="input ltr-code" value={sleepHours} onChange={(e) => setSleepHours(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>تعداد گام امروز</label>
                <input className="input ltr-code" value={stepsInput} onChange={(e) => setStepsInput(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>سطح استرس (۱ تا ۱۰)</label>
                <input className="input ltr-code" value={stressInput} onChange={(e) => setStressInput(e.target.value)} />
              </div>
            </div>
            <button type="submit" className="btn btn-primary">
              بروزرسانی شاخص آمادگی امروز
            </button>
          </form>

          <div className="card">
            <h3 style={{ margin: '0 0 0.65rem', fontSize: '0.96rem' }}>📈 روند ۷ روزهٔ خواب و پیاده‌روی</h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
              {data.daily_history.slice(-7).map((d: any) => (
                <div key={d.iso_date} style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', fontSize: '0.77rem' }}>
                  <span className="ltr-code" style={{ width: '85px', color: 'var(--text-muted)' }}>
                    {d.iso_date.slice(5)}
                  </span>
                  <div style={{ flex: 1, height: 8, background: 'var(--bg-elevated)', borderRadius: 99, overflow: 'hidden' }}>
                    <div
                      style={{
                        width: `${Math.min(100, (d.steps / data.profile.steps_goal) * 100)}%`,
                        height: '100%',
                        background: 'linear-gradient(90deg, #38bdf8, #10b981)',
                      }}
                    />
                  </div>
                  <span className="ltr-code" style={{ width: '115px', textAlign: 'left' }}>
                    {d.sleep_hours}h • {d.steps} گام
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Intermittent Fasting & Daily Bio-Habits Streak */}
          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.4rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.95rem' }}>⏳ روزه‌داری متناوب (Fasting) و عادت‌های پیوسته</h3>
              <div style={{ display: 'flex', gap: '0.35rem' }}>
                {(['16:8', '18:6', '14:10'] as const).map((prot) => (
                  <button
                    key={prot}
                    className={`btn btn-xs ltr-code ${data.fasting?.protocol === prot && data.fasting?.active ? 'btn-emerald' : ''}`}
                    onClick={async () => {
                      await apiJson('/api/health-os/fasting', {
                        method: 'POST',
                        body: JSON.stringify({
                          protocol: prot,
                          action: data.fasting?.active && data.fasting?.protocol === prot ? 'stop' : 'start',
                        }),
                      });
                      await load();
                      onNotify(`پروتکل فستینگ ${prot} بروزرسانی شد.`);
                    }}
                  >
                    {prot}
                  </button>
                ))}
              </div>
            </div>

            {data.fasting && (
              <div className="card-elevated" style={{ fontSize: '0.79rem' }}>
                وضعیت فستینگ ({data.fasting.protocol}):{' '}
                <strong style={{ color: data.fasting.active ? 'var(--success)' : 'var(--text-muted)' }}>
                  {data.fasting.active
                    ? `فعال (${data.fasting.elapsed_hours} از ${data.fasting.target_hours} ساعت)`
                    : 'غیرفعال — برای شروع پروتکل بالا را بزنید'}
                </strong>
              </div>
            )}

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
              {(data.habits || []).map((hb: any) => (
                <div
                  key={hb.id}
                  className="card-elevated"
                  style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.5rem 0.7rem' }}
                >
                  <span style={{ fontSize: '0.82rem', fontWeight: 600 }}>{hb.title}</span>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                    <span className="badge badge-high">🔥 {hb.streak} روز</span>
                    <button
                      className={`btn btn-xs ${hb.done_today ? 'btn-emerald' : ''}`}
                      onClick={async () => {
                        await apiJson('/api/health-os/habits/toggle', {
                          method: 'POST',
                          body: JSON.stringify({ habit_id: hb.id }),
                        });
                        await load();
                      }}
                    >
                      {hb.done_today ? '✓ انجام شد' : 'ثبت امروز'}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 2. Nutrition & Macros */}
      {subTab === 'nutrition' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          <div className="card">
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.8rem' }}>
              <div>
                <div style={{ fontSize: '0.78rem', fontWeight: 700 }}>
                  کالری دریافتی: {data.nutrition_today.calories_in} / {data.profile.calorie_goal} kcal
                </div>
                <div style={{ height: 8, background: 'var(--bg-elevated)', borderRadius: 99, marginTop: '0.35rem' }}>
                  <div style={{ width: `${calPct}%`, height: '100%', background: 'var(--accent)', borderRadius: 99 }} />
                </div>
              </div>
              <div>
                <div style={{ fontSize: '0.78rem', fontWeight: 700 }}>
                  پروتئین: {data.nutrition_today.protein_g} / {data.profile.protein_goal_g} گرم
                </div>
                <div style={{ height: 8, background: 'var(--bg-elevated)', borderRadius: 99, marginTop: '0.35rem' }}>
                  <div style={{ width: `${proPct}%`, height: '100%', background: 'var(--success)', borderRadius: 99 }} />
                </div>
              </div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', alignSelf: 'center' }}>
                کربوهیدرات: <strong>{data.nutrition_today.carbs_g}g</strong> • چربی: <strong>{data.nutrition_today.fat_g}g</strong> • خالص پس از ورزش:{' '}
                <strong>{data.nutrition_today.net_calories} kcal</strong>
              </div>
            </div>

            <div style={{ marginTop: '0.85rem' }}>
              <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)', marginBottom: '0.4rem' }}>
                ثبت سریع غذاهای رایج ایرانی با تخمین خودکار درشت‌مغذی‌ها:
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
                {data.food_presets.slice(0, 10).map((fp: string) => (
                  <button key={fp} className="btn btn-xs" onClick={(ev) => handleAddMeal(ev as any, fp)}>
                    <Plus size={11} /> {fp}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <form onSubmit={handleAddMeal} className="card" style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'flex-end' }}>
            <select className="select" style={{ width: '130px' }} value={mealType} onChange={(e) => setMealType(e.target.value)}>
              <option value="breakfast">صبحانه</option>
              <option value="lunch">ناهار</option>
              <option value="dinner">شام</option>
              <option value="snack">میان‌وعده</option>
            </select>
            <input
              className="input"
              style={{ flex: 2, minWidth: '200px' }}
              placeholder="نام غذا یا وعده..."
              value={mealTitle}
              onChange={(e) => setMealTitle(e.target.value)}
            />
            <input
              className="input ltr-code"
              style={{ width: '115px' }}
              placeholder="کالری (اختیاری)"
              value={mealCal}
              onChange={(e) => setMealCal(e.target.value)}
            />
            <input
              className="input ltr-code"
              style={{ width: '115px' }}
              placeholder="پروتئین g"
              value={mealPro}
              onChange={(e) => setMealPro(e.target.value)}
            />
            <button type="submit" className="btn btn-primary">
              ثبت وعده
            </button>
          </form>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '0.65rem' }}>
            {data.nutrition_today.meals.map((m: any) => (
              <div key={m.id} className="card-elevated">
                <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700, fontSize: '0.84rem' }}>
                  <span>{m.title}</span>
                  <span className="badge badge-normal ltr-code">{m.calories} kcal</span>
                </div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.3rem' }}>
                  پروتئین: {m.protein_g}g • کربوهیدرات: {m.carbs_g}g • چربی: {m.fat_g}g
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 3. Fitness & Workouts */}
      {subTab === 'fitness' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          <form onSubmit={handleAddWorkout} className="card" style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'flex-end' }}>
            <select className="select" style={{ width: '150px' }} value={wrkType} onChange={(e) => setWrkType(e.target.value)}>
              <option value="strength">بدنسازی / مقاومتی</option>
              <option value="running">دویدن</option>
              <option value="walking">پیاده‌روی تند</option>
              <option value="hiit">تمرین تناوبی HIIT</option>
              <option value="cycling">دوچرخه‌سواری</option>
              <option value="swimming">شنا</option>
              <option value="yoga">یوگا و کششی</option>
            </select>
            <input
              className="input"
              style={{ flex: 2, minWidth: '200px' }}
              placeholder="عنوان تمرین (مثلاً: تمرین زیربغل و بازو)..."
              value={wrkTitle}
              onChange={(e) => setWrkTitle(e.target.value)}
            />
            <input
              className="input ltr-code"
              style={{ width: '100px' }}
              placeholder="مدت (دقیقه)"
              value={wrkMins}
              onChange={(e) => setWrkMins(e.target.value)}
            />
            <select className="select" style={{ width: '125px' }} value={wrkIntensity} onChange={(e) => setWrkIntensity(e.target.value)}>
              <option value="low">شدت سبک</option>
              <option value="moderate">شدت متوسط</option>
              <option value="high">شدت بالا</option>
            </select>
            <button type="submit" className="btn btn-primary">
              ثبت تمرین
            </button>
          </form>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '0.65rem' }}>
            {data.fitness.workouts.map((w: any) => (
              <div key={w.id} className="card-elevated">
                <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700, fontSize: '0.85rem' }}>
                  <span>{w.title}</span>
                  <span className="badge badge-green ltr-code">-{w.calories_burned} kcal</span>
                </div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.3rem' }}>
                  مدت: {w.duration_minutes} دقیقه • شدت: {w.intensity} • تاریخ: {w.iso_date}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 4. Vitals & Biometrics */}
      {subTab === 'vitals' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          <form onSubmit={handleAddVital} className="card" style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'flex-end' }}>
            <input className="input ltr-code" style={{ width: '120px' }} placeholder="وزن (kg)" value={vitWeight} onChange={(e) => setVitWeight(e.target.value)} />
            <input className="input ltr-code" style={{ width: '125px' }} placeholder="فشار سیستولیک" value={vitSys} onChange={(e) => setVitSys(e.target.value)} />
            <input className="input ltr-code" style={{ width: '125px' }} placeholder="فشار دیاستولیک" value={vitDia} onChange={(e) => setVitDia(e.target.value)} />
            <input className="input ltr-code" style={{ width: '120px' }} placeholder="ضربان قلب BPM" value={vitHr} onChange={(e) => setVitHr(e.target.value)} />
            <input className="input ltr-code" style={{ width: '130px' }} placeholder="قند خون mg/dL" value={vitGlu} onChange={(e) => setVitGlu(e.target.value)} />
            <button type="submit" className="btn btn-primary">
              ثبت علائم حیاتی
            </button>
          </form>

          <div className="card">
            <div style={{ fontWeight: 700, marginBottom: '0.6rem', fontSize: '0.9rem' }}>
              آخرین وضعیت فشار خون: <span style={{ color: 'var(--success)' }}>{data.latest_vital.bp_classification}</span>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.55rem' }}>
              {data.vitals_history.slice(-6).reverse().map((v: any) => (
                <div key={v.id} className="card-elevated" style={{ fontSize: '0.78rem' }}>
                  <div className="ltr-code" style={{ color: 'var(--text-muted)', fontSize: '0.71rem' }}>
                    {v.recorded_at.slice(0, 10)}
                  </div>
                  <div style={{ marginTop: '0.25rem', fontWeight: 600 }}>
                    وزن: {v.weight_kg ?? '—'} kg | فشار: {v.systolic_bp ?? '—'}/{v.diastolic_bp ?? '—'} | ضربان: {v.heart_rate_bpm ?? '—'}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 5. Medications, Supplements & Lab Blood Tests */}
      {subTab === 'meds_labs' && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '0.9rem' }}>
          {/* Medications & Supplements */}
          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
            <h3 style={{ margin: 0, fontSize: '0.95rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <Pill size={16} color="var(--accent)" /> برنامهٔ داروها و مکمل‌های روزانه
            </h3>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
              {data.medications.map((med: any) => (
                <div key={med.id} className="card-elevated" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: '0.84rem' }}>
                      {med.name} <span style={{ color: 'var(--text-muted)', fontWeight: 400 }}>({med.dosage})</span>
                    </div>
                    <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>
                      زمان: {med.schedule_label} • موجودی:{' '}
                      <strong style={{ color: med.stock_remaining <= 7 ? 'var(--danger)' : 'var(--text-main)' }}>
                        {med.stock_remaining} عدد
                      </strong>
                    </div>
                  </div>
                  <button
                    className={`btn btn-xs ${med.taken_today ? 'btn-emerald' : 'btn-primary'}`}
                    onClick={() => handleTakeMed(med.id, med.name)}
                  >
                    <CheckCircle2 size={12} />
                    {med.taken_today ? 'امروز مصرف شد' : 'ثبت مصرف'}
                  </button>
                </div>
              ))}
            </div>

            <form onSubmit={handleAddMedication} style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', marginTop: '0.35rem' }}>
              <div style={{ display: 'flex', gap: '0.4rem' }}>
                <input className="input" placeholder="نام دارو یا مکمل..." value={medName} onChange={(e) => setMedName(e.target.value)} />
                <input className="input" style={{ width: '120px' }} placeholder="دوز مصرف" value={medDose} onChange={(e) => setMedDose(e.target.value)} />
              </div>
              <div style={{ display: 'flex', gap: '0.4rem' }}>
                <input className="input" placeholder="زمان مصرف..." value={medSched} onChange={(e) => setMedSched(e.target.value)} />
                <input className="input ltr-code" style={{ width: '90px' }} placeholder="موجودی" value={medStock} onChange={(e) => setMedStock(e.target.value)} />
                <button type="submit" className="btn btn-primary">
                  افزودن
                </button>
              </div>
            </form>
          </div>

          {/* Lab Blood Panel Vault */}
          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
            <h3 style={{ margin: 0, fontSize: '0.95rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <FlaskConical size={16} color="#c084fc" /> تحلیلگر آزمایش‌های پزشکی و چکاپ خون
            </h3>

            <form onSubmit={handleAddLab} style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
              <select className="select" style={{ flex: 1, minWidth: '170px' }} value={labMarker} onChange={(e) => setLabMarker(e.target.value)}>
                {Object.keys(data.lab_reference_catalog).map((mk) => (
                  <option key={mk} value={mk}>
                    {mk} ({data.lab_reference_catalog[mk].fa})
                  </option>
                ))}
              </select>
              <input className="input ltr-code" style={{ width: '95px' }} placeholder="مقدار عدد" value={labVal} onChange={(e) => setLabVal(e.target.value)} />
              <button type="submit" className="btn btn-primary">
                ثبت و تحلیل
              </button>
            </form>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
              {data.lab_results.map((lb: any) => (
                <div key={lb.id} className="card-elevated" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: '0.83rem' }}>{lb.biomarker}</div>
                    <div className="ltr-code" style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>
                      Ref: {lb.ref_min} – {lb.ref_max} {lb.unit} ({lb.test_date})
                    </div>
                  </div>
                  <span className={`badge ${lb.status === 'normal' ? 'badge-green' : 'badge-critical'} ltr-code`}>
                    {lb.value} {lb.unit} ({lb.status === 'normal' ? 'نرمال ✓' : lb.status === 'low' ? 'کمبود ↓' : 'بالا ↑'})
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
