import React, { useEffect, useRef, useState } from 'react';
import { apiJson } from '../api';

interface Props {
  onNotify: (msg: string) => void;
  onRefreshShell?: () => Promise<void> | void;
}

type HealthSubTab =
  | 'overview'
  | 'trainer'
  | 'nutrition'
  | 'labs_medical'
  | 'sleep_mental'
  | 'twin_science';

export const HealthStudioView: React.FC<Props> = ({ onNotify, onRefreshShell }) => {
  const [data, setData] = useState<any | null>(null);
  const [subTab, setSubTab] = useState<HealthSubTab>('overview');
  const [loading, setLoading] = useState(false);

  // Multi-Agent Council & Emergency Red-Flag query
  const [councilQuery, setCouncilQuery] = useState('');
  const [councilResult, setCouncilResult] = useState<any | null>(null);
  const [councilBusy, setCouncilBusy] = useState(false);

  // Daily check-in state
  const [sleepHours, setSleepHours] = useState('7.5');
  const [stepsInput, setStepsInput] = useState('8000');
  const [stressInput, setStressInput] = useState('3');

  // Vitals form
  const [weightKg, setWeightKg] = useState('');
  const [sysBp, setSysBp] = useState('118');
  const [diaBp, setDiaBp] = useState('76');
  const [heartRate, setHeartRate] = useState('66');
  const [glucose, setGlucose] = useState('90');
  const [spo2, setSpo2] = useState('98');

  // Nutrition form
  const [mealType, setMealType] = useState('lunch');
  const [mealTitle, setMealTitle] = useState('');
  const [mealCal, setMealCal] = useState('');
  const [mealPro, setMealPro] = useState('');

  // AI Personal Trainer state
  const [trainerGoal, setTrainerGoal] = useState('hypertrophy');
  const [trainerState, setTrainerState] = useState<any | null>(null);
  const [exName, setExName] = useState('اسکات هالتر از پشت (Back Squat)');
  const [exMuscle, setExMuscle] = useState('پا و سرینی');
  const [exSets, setExSets] = useState('4');
  const [exReps, setExReps] = useState('8');
  const [exWeight, setExWeight] = useState('85');
  const [exRpe, setExRpe] = useState('8.0');
  const [workoutType, setWorkoutType] = useState('running');
  const [workoutTitle, setWorkoutTitle] = useState('');
  const [workoutMin, setWorkoutMin] = useState('35');
  const [workoutInt, setWorkoutInt] = useState('moderate');

  // Posture & Biomechanics Vision state
  const [scanType, setScanType] = useState('posture_static');
  const [headDeg, setHeadDeg] = useState('9.5');
  const [shoulderSym, setShoulderSym] = useState('89');
  const [hipAlign, setHipAlign] = useState('91');

  // Labs, OCR Smart Parse, Meds & Longitudinal History
  const [rawLabText, setRawLabText] = useState(
    'FBS: 91 mg/dL | HbA1c: 5.2% | Triglycerides: 112 mg/dL | HDL: 56 mg/dL | Vitamin D: 34 ng/mL | Ferritin: 68 ng/mL | TSH: 1.9 mIU/L'
  );
  const [biomarker, setBiomarker] = useState('Vitamin D (25-OH)');
  const [labValue, setLabValue] = useState('');
  const [labNotes, setLabNotes] = useState('');
  const [medName, setMedName] = useState('');
  const [medDosage, setMedDosage] = useState('');
  const [medSchedule, setMedSchedule] = useState('صبح همراه صبحانه');
  const [medStock, setMedStock] = useState('30');
  const [hxType, setHxType] = useState('condition');
  const [hxTitle, setHxTitle] = useState('');
  const [hxCert, setHxCert] = useState('clinical_observation');
  const [hxNotes, setHxNotes] = useState('');

  // Mental, HRV, Circadian & Guided Breathwork timer
  const [moodScore, setMoodScore] = useState('8');
  const [anxietyScore, setAnxietyScore] = useState('3');
  const [burnoutScore, setBurnoutScore] = useState('3');
  const [focusScore, setFocusScore] = useState('8');
  const [hrvMs, setHrvMs] = useState('60');
  const [bedtime, setBedtime] = useState('23:20');
  const [waketime, setWaketime] = useState('07:00');
  const [breathActive, setBreathActive] = useState(false);
  const [breathSec, setBreathSec] = useState(0);
  const breathTimerRef = useRef<number | null>(null);

  // Digital Twin & Scientific Evidence & Wearables
  const [twinWeeks, setTwinWeeks] = useState('12');
  const [twinCalDelta, setTwinCalDelta] = useState('-300');
  const [twinProteinKg, setTwinProteinKg] = useState('1.9');
  const [twinStrengthWk, setTwinStrengthWk] = useState('4');
  const [twinCardioMin, setTwinCardioMin] = useState('140');
  const [twinSleepH, setTwinSleepH] = useState('7.6');
  const [twinResult, setTwinResult] = useState<any | null>(null);
  const [evidenceQuery, setEvidenceQuery] = useState('');
  const [evidenceItems, setEvidenceItems] = useState<any[]>([]);
  const [wearableDevice, setWearableDevice] = useState('Apple Watch Ultra / HealthKit');
  const [wearableProtocol, setWearableProtocol] = useState('apple_healthkit');
  const [wearableMetric, setWearableMetric] = useState('hrv_sdnn');
  const [wearableVal, setWearableVal] = useState('62');

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiJson<any>('/api/health-os/dashboard');
      setData(res);
      setSleepHours(String(res.daily_log.sleep_hours));
      setStepsInput(String(res.daily_log.steps));
      setStressInput(String(res.daily_log.stress_level));
      setWeightKg(String(res.metabolic.current_weight_kg));
      if (res.intelligence) {
        setCouncilResult(res.intelligence.multi_agent_council);
        setTrainerState(res.intelligence.ai_trainer);
        setTwinResult(res.intelligence.digital_twin_default);
        setEvidenceItems(res.intelligence.scientific_evidence || []);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    return () => {
      if (breathTimerRef.current) window.clearInterval(breathTimerRef.current);
    };
  }, []);

  const toggleBreathTimer = async () => {
    if (breathActive) {
      if (breathTimerRef.current) window.clearInterval(breathTimerRef.current);
      setBreathActive(false);
      const mins = Math.max(1, Math.round(breathSec / 60));
      await apiJson('/api/health-os/mental', {
        method: 'POST',
        body: JSON.stringify({
          mood_score: Number(moodScore),
          anxiety_level: Math.max(1, Number(anxietyScore) - 1),
          burnout_score: Number(burnoutScore),
          focus_quality: Number(focusScore),
          mental_energy: Number(focusScore),
          breathwork_minutes: mins,
        }),
      });
      setBreathSec(0);
      await load();
      onNotify(`${mins} دقیقه تمرین تنفس آرام‌سازی ثبت شد.`);
    } else {
      setBreathSec(0);
      setBreathActive(true);
      breathTimerRef.current = window.setInterval(() => {
        setBreathSec((s) => s + 1);
      }, 1000);
    }
  };

  const addWater = async (ml: number) => {
    await apiJson('/api/health-os/daily', {
      method: 'POST',
      body: JSON.stringify({ add_water_ml: ml }),
    });
    await load();
    onNotify(`${ml} میلی‌لیتر آب ثبت شد 💧`);
  };

  const saveDailyCheckin = async () => {
    await apiJson('/api/health-os/daily', {
      method: 'POST',
      body: JSON.stringify({
        sleep_hours: Number(sleepHours),
        steps: Number(stepsInput),
        stress_level: Number(stressInput),
      }),
    });
    await load();
    await onRefreshShell?.();
    onNotify('پایش روزانه خواب، گام‌ها و استرس ذخیره شد.');
  };

  const runCouncil = async () => {
    setCouncilBusy(true);
    try {
      const res = await apiJson<any>('/api/health-os/council', {
        method: 'POST',
        body: JSON.stringify({ question: councilQuery }),
      });
      setCouncilResult(res);
      onNotify('شورای ۸ عامل تخصصی سلامت تحلیل جدید را صادر کرد.');
    } finally {
      setCouncilBusy(false);
    }
  };

  if (!data) {
    return (
      <div className="card" style={{ padding: '1.5rem' }}>
        {loading ? 'در حال بارگذاری زیست‌بوم چندعاملی هوش سلامت انسان...' : 'داده سلامت در دسترس نیست.'}
      </div>
    );
  }

  const intel = data.intelligence || {};
  const waterPct = Math.min(100, Math.round((data.daily_log.water_ml / data.profile.water_goal_ml) * 100));
  const calPct = Math.min(100, Math.round((data.nutrition_today.calories_in / data.profile.calorie_goal) * 100));
  const proPct = Math.min(100, Math.round((data.nutrition_today.protein_g / data.profile.protein_goal_g) * 100));
  const breathPhase =
    breathSec % 16 < 4
      ? 'دم عمیق از بینی (۴ ثانیه)'
      : breathSec % 16 < 8
      ? 'مکث آرام (۴ ثانیه)'
      : breathSec % 16 < 12
      ? 'بازدم آرام از دهان (۴ ثانیه)'
      : 'مکث تعادلی (۴ ثانیه)';

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      {/* Hero Readiness & Privacy Banner */}
      <div
        className="card"
        style={{
          background: 'linear-gradient(135deg, rgba(16, 185, 129, 0.14), rgba(56, 189, 248, 0.09))',
          border: '1px solid rgba(16, 185, 129, 0.35)',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
              <span className="badge badge-low">🧬 زیست‌بوم ۱۲بخشی هوش سلامت (8-Agent + Digital Twin)</span>
              <span className="badge badge-high">
                🔒 {intel.privacy_mode?.strict_local_only ? 'حریم خصوصی Strict Local-Only' : 'حالت ترکیبی'}
              </span>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{data.today_jalali}</span>
            </div>
            <h2 style={{ margin: '0.35rem 0 0.2rem', fontSize: '1.14rem' }}>
              سامانه جامع هوش سلامت و عملکرد زیستی (Personal Human Health Intelligence)
            </h2>
            <p style={{ margin: 0, fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
              تفکیک شفاف مشاهدات قطعی، مدل‌های فیزیولوژیک، تخمین‌های تصویری و شواهد علمی • دستیار کمکی تصمیم‌گیری (جایگزین پزشک نیست)
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
            <a href="/api/health-os/export.csv" download className="btn btn-xs" style={{ textDecoration: 'none' }}>
              📥 خروجی CSV
            </a>
            <a href="/api/health-os/fhir-bundle.json" download="icarus-fhir-r4.json" className="btn btn-xs btn-primary" style={{ textDecoration: 'none' }}>
              🏥 استاندارد HL7 FHIR R4
            </a>
          </div>
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
            gap: '0.65rem',
            marginTop: '0.9rem',
          }}
        >
          <div className="card-elevated" style={{ borderRight: '3px solid var(--success)' }}>
            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>امتیاز آمادگی زیستی</div>
            <div style={{ fontSize: '1.3rem', fontWeight: 800, color: 'var(--success)' }}>{data.readiness_score} / ۱۰۰</div>
            <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>
              HRV پایه: {intel.personal_baseline?.hrv_ms?.latest || 59} ms
            </div>
          </div>

          <div className="card-elevated">
            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>وزن و شاخص متابولیک</div>
            <div style={{ fontSize: '1.08rem', fontWeight: 800 }}>
              {data.metabolic.current_weight_kg} kg <span className="badge badge-normal">BMI {data.metabolic.bmi}</span>
            </div>
            <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>
              BMR: {data.metabolic.bmr_kcal} • TDEE: {data.metabolic.tdee_kcal} kcal
            </div>
          </div>

          <div className="card-elevated">
            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>هیدراتاسیون امروز</div>
            <div style={{ fontSize: '1.08rem', fontWeight: 800, color: '#38bdf8' }}>
              {data.daily_log.water_ml} / {data.profile.water_goal_ml} ml
            </div>
            <div style={{ display: 'flex', gap: '0.3rem', marginTop: '0.3rem' }}>
              <button className="btn btn-xs" onClick={() => addWater(250)}>+۲۵۰ml</button>
              <button className="btn btn-xs" onClick={() => addWater(500)}>+۵۰۰ml</button>
            </div>
          </div>

          <div className="card-elevated">
            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>بار تمرین و ACWR</div>
            <div style={{ fontSize: '1.08rem', fontWeight: 800 }}>
              {data.fitness.weekly_active_minutes} دقیقه • ACWR {trainerState?.acwr ?? 1.0}
            </div>
            <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>
              فشارخون: {data.latest_vital?.systolic_bp || 118}/{data.latest_vital?.diastolic_bp || 76}
            </div>
          </div>
        </div>
      </div>

      {/* Emergency Red-Flag Safety Gate if any triggered */}
      {intel.safety_red_flags?.triggers?.length > 0 && (
        <div className="card" style={{ border: '1px solid var(--danger)', background: 'rgba(239, 68, 68, 0.12)' }}>
          <div style={{ fontWeight: 800, color: 'var(--danger)', marginBottom: '0.4rem' }}>
            🚨 هشدار فوری موتور قوانین ایمنی پزشکی (Emergency Red-Flag Gate)
          </div>
          {intel.safety_red_flags.triggers.map((t: any, i: number) => (
            <div key={i} style={{ fontSize: '0.82rem', marginBottom: '0.3rem' }}>
              <strong>{t.title}:</strong> {t.action}
            </div>
          ))}
        </div>
      )}

      {/* 6 Comprehensive Domain Sub-Tabs covering all 12 Pillars */}
      <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
        {(
          [
            { id: 'overview', label: '🧠 ۱. شورای ۸ عامل و خط پایه' },
            { id: 'trainer', label: '🏋️ ۲. مربی ورزشی تطبیقی و پوسچر' },
            { id: 'nutrition', label: '🥗 ۳. متخصص تغذیه و تداخل دارو' },
            { id: 'labs_medical', label: '🧪 ۴. آزمایشگاه هوشمند و پرونده طولی' },
            { id: 'sleep_mental', label: '😴 ۵. خواب، HRV، روان و تنفس' },
            { id: 'twin_science', label: '🔮 ۶. دوقلوی دیجیتال، شواهد علمی و گجت‌ها' },
          ] as { id: HealthSubTab; label: string }[]
        ).map((t) => (
          <button
            key={t.id}
            className={`btn btn-sm ${subTab === t.id ? 'btn-primary' : ''}`}
            onClick={() => setSubTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* TAB 1: Multi-Agent Health Intelligence Council, Personal Baseline & Habits */}
      {subTab === 'overview' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          {/* Multi-Agent Health AI Orchestrator */}
          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.98rem' }}>
                🤖 سرپرست چندعاملی هوش سلامت (Health AI Orchestrator — ۸ عامل تخصصی)
              </h3>
              <span className="badge badge-low">Explainable AI Traceable</span>
            </div>

            <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
              <input
                className="input"
                style={{ flex: 1, minWidth: '240px' }}
                placeholder="پرسش، علامت یا هدف امروز را بنویسید (مثلاً: دیشب کم خوابیدم، امروز تمرین سنگین بروم؟ یا بررسی سرگیجه...)"
                value={councilQuery}
                onChange={(e) => setCouncilQuery(e.target.value)}
              />
              <button className="btn btn-primary" disabled={councilBusy} onClick={runCouncil}>
                {councilBusy ? 'در حال هم‌اندیشی ۸ عامل...' : 'اجرای شورای سلامت'}
              </button>
            </div>

            {councilResult && (
              <>
                <div
                  className="card-elevated"
                  style={{ borderRight: '4px solid var(--accent)', fontSize: '0.83rem', lineHeight: 1.75 }}
                >
                  <strong>جمع‌بندی تلفیقی سرپرست سلامت:</strong> {councilResult.orchestrator_verdict}
                </div>

                {councilResult.safety_gate?.triggers?.length > 0 && (
                  <div className="card-elevated" style={{ borderRight: '4px solid var(--danger)', color: 'var(--danger)' }}>
                    {councilResult.safety_gate.triggers.map((tr: any, idx: number) => (
                      <div key={idx} style={{ fontSize: '0.8rem' }}>
                        🚨 <strong>{tr.title}:</strong> {tr.action}
                      </div>
                    ))}
                  </div>
                )}

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(275px, 1fr))', gap: '0.65rem' }}>
                  {(councilResult.agents || []).map((ag: any) => (
                    <div key={ag.agent_id} className="card-elevated" style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.3rem' }}>
                        <strong style={{ fontSize: '0.8rem' }}>{ag.name}</strong>
                        <span className="badge badge-normal">اطمینان {ag.confidence_pct}%</span>
                      </div>
                      <span style={{ fontSize: '0.68rem', color: 'var(--accent)' }}>طبقه معرفتی: {ag.epistemic_badge}</span>
                      <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)', lineHeight: 1.6 }}>{ag.summary}</div>
                      <div style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--success)' }}>← {ag.key_action}</div>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>

          {/* Personal Baseline & Daily Check-in */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '0.9rem' }}>
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.94rem' }}>📈 خط پایه شخصی (Personal Baseline) و هشدار زودهنگام</h3>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.45rem', fontSize: '0.78rem' }}>
                <div className="card-elevated">
                  خواب: <strong>{intel.personal_baseline?.sleep_hours?.latest}h</strong> (پایه: {intel.personal_baseline?.sleep_hours?.mean}h)
                </div>
                <div className="card-elevated">
                  ضربان استراحت: <strong>{intel.personal_baseline?.resting_hr_bpm?.latest} bpm</strong> (پایه: {intel.personal_baseline?.resting_hr_bpm?.mean})
                </div>
                <div className="card-elevated">
                  HRV: <strong>{intel.personal_baseline?.hrv_ms?.latest} ms</strong> (پایه: {intel.personal_baseline?.hrv_ms?.mean} ms)
                </div>
                <div className="card-elevated">
                  فشار سیستولیک: <strong>{intel.personal_baseline?.systolic_bp_mmhg?.latest}</strong> (پایه: {intel.personal_baseline?.systolic_bp_mmhg?.mean})
                </div>
              </div>
              {(intel.personal_baseline?.early_warnings || []).length === 0 ? (
                <div style={{ fontSize: '0.78rem', color: 'var(--success)' }}>
                  ✓ تمام شاخص‌های امروز منطبق بر خط پایه طبیعی بدن شما هستند.
                </div>
              ) : (
                intel.personal_baseline.early_warnings.map((w: any, idx: number) => (
                  <div key={idx} className="card-elevated" style={{ borderRight: '3px solid var(--warning)', fontSize: '0.77rem' }}>
                    <strong>⚠️ {w.metric}:</strong> {w.detail}
                  </div>
                ))
              )}
            </div>

            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.94rem' }}>⚡ ثبت سریع خواب، گام‌ها و استرس امروز</h3>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.5rem' }}>
                <div>
                  <label style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>خواب (ساعت)</label>
                  <input className="input ltr-code" value={sleepHours} onChange={(e) => setSleepHours(e.target.value)} />
                </div>
                <div>
                  <label style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>تعداد گام</label>
                  <input className="input ltr-code" value={stepsInput} onChange={(e) => setStepsInput(e.target.value)} />
                </div>
                <div>
                  <label style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>استرس (۱ تا ۱۰)</label>
                  <input className="input ltr-code" value={stressInput} onChange={(e) => setStressInput(e.target.value)} />
                </div>
              </div>
              <button className="btn btn-emerald" onClick={saveDailyCheckin}>بروزرسانی شاخص آمادگی امروز</button>

              {/* Fasting & Habits */}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '0.2rem' }}>
                <span style={{ fontSize: '0.78rem', fontWeight: 700 }}>⏳ روزه‌داری متناوب:</span>
                <div style={{ display: 'flex', gap: '0.3rem' }}>
                  {(['14:10', '16:8', '18:6'] as const).map((prot) => (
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
                      }}
                    >
                      {prot}
                    </button>
                  ))}
                </div>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                {(data.habits || []).map((hb: any) => (
                  <div
                    key={hb.id}
                    className="card-elevated"
                    style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.4rem 0.6rem' }}
                  >
                    <span style={{ fontSize: '0.78rem' }}>{hb.title}</span>
                    <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center' }}>
                      <span className="badge badge-high">🔥 {hb.streak}</span>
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
                        {hb.done_today ? '✓' : 'ثبت'}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: AI Personal Trainer + Strength 1RM + Vision Posture Studio */}
      {subTab === 'trainer' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          {/* Adaptive Workout Plan with XAI Trace */}
          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.96rem' }}>🏋️ برنامه تمرینی تطبیقی امروز (Adaptive AI Personal Trainer)</h3>
              <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                {[
                  { id: 'hypertrophy', label: 'عضله‌سازی' },
                  { id: 'fat_loss', label: 'چربی‌سوزی' },
                  { id: 'strength', label: 'قدرت (5x5)' },
                  { id: 'mobility_recovery', label: 'ریکاوری و انعطاف' },
                ].map((g) => (
                  <button
                    key={g.id}
                    className={`btn btn-xs ${trainerGoal === g.id ? 'btn-primary' : ''}`}
                    onClick={async () => {
                      setTrainerGoal(g.id);
                      const res = await apiJson<any>('/api/health-os/trainer/adaptive-plan', {
                        method: 'POST',
                        body: JSON.stringify({ goal: g.id }),
                      });
                      setTrainerState(res);
                    }}
                  >
                    {g.label}
                  </button>
                ))}
              </div>
            </div>

            {trainerState?.adaptive_plan && (
              <>
                <div className="card-elevated" style={{ borderRight: '3px solid var(--accent)', fontSize: '0.79rem' }}>
                  <div>
                    <strong>🔍 ردپای تصمیم هوش مصنوعی (Explainable AI):</strong> {trainerState.adaptive_plan.xai_trace.why}
                  </div>
                  <div style={{ fontSize: '0.71rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                    ورودی‌ها: {trainerState.adaptive_plan.xai_trace.inputs_used.join(' • ')} | وضعیت بار تمرین: {trainerState.load_status}
                  </div>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '0.55rem' }}>
                  {trainerState.adaptive_plan.exercises.map((ex: any, i: number) => (
                    <div key={i} className="card-elevated">
                      <div style={{ fontWeight: 700, fontSize: '0.84rem' }}>{ex.name}</div>
                      <div className="ltr-code" style={{ fontSize: '0.76rem', color: 'var(--accent)', margin: '0.2rem 0' }}>
                        {ex.sets} sets × {ex.reps} • RPE {ex.rpe} • Rest {ex.rest}
                      </div>
                      <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>نکته فرم حرکت: {ex.cue}</div>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>

          {/* Log Strength Set (1RM & Tonnage) + Cardio Session */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '0.9rem' }}>
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.93rem' }}>📊 ثبت ست، تکرار، وزنه و رکورد 1RM</h3>
              <input className="input" placeholder="نام حرکت" value={exName} onChange={(e) => setExName(e.target.value)} />
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.4rem' }}>
                <div>
                  <label style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>ست</label>
                  <input className="input ltr-code" value={exSets} onChange={(e) => setExSets(e.target.value)} />
                </div>
                <div>
                  <label style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>تکرار</label>
                  <input className="input ltr-code" value={exReps} onChange={(e) => setExReps(e.target.value)} />
                </div>
                <div>
                  <label style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>وزنه (kg)</label>
                  <input className="input ltr-code" value={exWeight} onChange={(e) => setExWeight(e.target.value)} />
                </div>
                <div>
                  <label style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>RPE</label>
                  <input className="input ltr-code" value={exRpe} onChange={(e) => setExRpe(e.target.value)} />
                </div>
              </div>
              <input className="input" placeholder="گروه عضلانی" value={exMuscle} onChange={(e) => setExMuscle(e.target.value)} />
              <button
                className="btn btn-emerald"
                onClick={async () => {
                  const s = await apiJson<any>('/api/health-os/trainer/sets', {
                    method: 'POST',
                    body: JSON.stringify({
                      exercise_name: exName,
                      muscle_group: exMuscle,
                      sets_count: Number(exSets),
                      reps: Number(exReps),
                      weight_kg: Number(exWeight),
                      rpe: Number(exRpe),
                    }),
                  });
                  await load();
                  onNotify(`ست ثبت شد! رکورد 1RM تخمینی: ${s.estimated_1rm} کیلوگرم`);
                }}
              >
                ثبت ست و محاسبه 1RM
              </button>

              <div style={{ fontSize: '0.78rem', fontWeight: 700, marginTop: '0.2rem' }}>
                رکوردهای شخصی (Estimated 1RM PRs) • حجم هفتگی: {trainerState?.weekly_tonnage_kg || 0} kg
              </div>
              {(trainerState?.personal_records || []).map((pr: any) => (
                <div key={pr.exercise_name} className="card-elevated" style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.77rem' }}>
                  <span>{pr.exercise_name}</span>
                  <strong className="ltr-code" style={{ color: 'var(--success)' }}>1RM: {pr.estimated_1rm} kg ({pr.best_weight_kg}×{pr.reps})</strong>
                </div>
              ))}
            </div>

            {/* Vision Biomechanics & Posture Studio + Cardio Log */}
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.93rem' }}>🎥 تحلیل پوسچر، دامنه حرکتی و فرم (Vision & Biomechanics)</h3>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{intel.vision_biomechanics?.disclaimer}</div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.45rem' }}>
                <select className="select" value={scanType} onChange={(e) => setScanType(e.target.value)}>
                  <option value="posture_static">پوسچر ایستاده نیم‌رخ</option>
                  <option value="squat_form">تکنیک اسکات</option>
                  <option value="deadlift_form">تکنیک ددلیفت</option>
                  <option value="running_gait">الگوی دویدن (Gait)</option>
                </select>
                <input className="input ltr-code" placeholder="زاویه جلوآمدگی سر (°)" value={headDeg} onChange={(e) => setHeadDeg(e.target.value)} />
                <input className="input ltr-code" placeholder="تقارن شانه (۰-۱۰۰)" value={shoulderSym} onChange={(e) => setShoulderSym(e.target.value)} />
                <input className="input ltr-code" placeholder="تراز لگن (۰-۱۰۰)" value={hipAlign} onChange={(e) => setHipAlign(e.target.value)} />
              </div>
              <button
                className="btn btn-primary"
                onClick={async () => {
                  await apiJson('/api/health-os/posture-scan', {
                    method: 'POST',
                    body: JSON.stringify({
                      scan_type: scanType,
                      head_forward_deg: Number(headDeg),
                      shoulder_symmetry_score: Number(shoulderSym),
                      hip_alignment_score: Number(hipAlign),
                    }),
                  });
                  await load();
                  onNotify('ارزیابی بیومکانیکی و پوسچر ذخیره شد.');
                }}
              >
                ثبت اسکن و دریافت تمرین اصلاحی
              </button>
              {intel.vision_biomechanics?.latest_scan && (
                <div className="card-elevated" style={{ fontSize: '0.78rem' }}>
                  <div>
                    امتیاز کلی فرم حرکتی: <strong style={{ color: 'var(--success)' }}>{intel.vision_biomechanics.latest_scan.overall_form_score}/100</strong>
                  </div>
                  {(intel.vision_biomechanics.latest_scan.findings || []).map((f: string, idx: number) => (
                    <div key={idx} style={{ marginTop: '0.25rem', color: 'var(--text-secondary)' }}>• {f}</div>
                  ))}
                </div>
              )}

              <hr style={{ borderColor: 'var(--border)', width: '100%' }} />
              <div style={{ fontSize: '0.8rem', fontWeight: 700 }}>ثبت جلسه هوازی / عمومی:</div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 80px auto', gap: '0.4rem' }}>
                <select className="select" value={workoutType} onChange={(e) => setWorkoutType(e.target.value)}>
                  <option value="running">دویدن</option>
                  <option value="walking">پیاده‌روی تند</option>
                  <option value="cycling">دوچرخه</option>
                  <option value="hiit">HIIT</option>
                  <option value="swimming">شنا</option>
                </select>
                <input className="input" placeholder="عنوان تمرین" value={workoutTitle} onChange={(e) => setWorkoutTitle(e.target.value)} />
                <input className="input ltr-code" placeholder="دقیقه" value={workoutMin} onChange={(e) => setWorkoutMin(e.target.value)} />
                <button
                  className="btn btn-xs btn-emerald"
                  onClick={async () => {
                    await apiJson('/api/health-os/workouts', {
                      method: 'POST',
                      body: JSON.stringify({
                        activity_type: workoutType,
                        title: workoutTitle || workoutType,
                        duration_minutes: Number(workoutMin),
                        intensity: workoutInt,
                      }),
                    });
                    setWorkoutTitle('');
                    await load();
                    onNotify('جلسه ورزشی ثبت شد.');
                  }}
                >
                  ثبت
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: AI Nutritionist, Micronutrients, Food-Drug Guard & Swaps */}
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

            <div style={{ marginTop: '0.8rem', display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
              {data.food_presets.slice(0, 10).map((fp: string) => (
                <button
                  key={fp}
                  className="btn btn-xs"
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

            <div style={{ display: 'grid', gridTemplateColumns: '120px 1fr 100px 100px auto', gap: '0.45rem', marginTop: '0.75rem' }}>
              <select className="select" value={mealType} onChange={(e) => setMealType(e.target.value)}>
                <option value="breakfast">صبحانه</option>
                <option value="lunch">ناهار</option>
                <option value="dinner">شام</option>
                <option value="snack">میان‌وعده</option>
              </select>
              <input className="input" placeholder="شرح وعده غذایی..." value={mealTitle} onChange={(e) => setMealTitle(e.target.value)} />
              <input className="input ltr-code" placeholder="kcal" value={mealCal} onChange={(e) => setMealCal(e.target.value)} />
              <input className="input ltr-code" placeholder="پروتئین g" value={mealPro} onChange={(e) => setMealPro(e.target.value)} />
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
                      protein_g: mealPro ? Number(mealPro) : undefined,
                    }),
                  });
                  setMealTitle('');
                  setMealCal('');
                  setMealPro('');
                  await load();
                }}
              >
                ثبت وعده
              </button>
            </div>
          </div>

          {/* Micronutrients & Food-Drug Interaction Guard */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '0.9rem' }}>
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.93rem' }}>🔬 تحلیل ریزمغذی‌های امروز و رژیم‌های هدفمند</h3>
              {intel.ai_nutritionist?.micronutrients_today && (
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.45rem', fontSize: '0.77rem' }}>
                  <div className="card-elevated">فیبر: <strong>{intel.ai_nutritionist.micronutrients_today.fiber_g}g</strong> / ۳۰g</div>
                  <div className="card-elevated">سدیم: <strong>{intel.ai_nutritionist.micronutrients_today.sodium_mg}mg</strong> / سقف ۲۳۰۰</div>
                  <div className="card-elevated">پتاسیم: <strong>{intel.ai_nutritionist.micronutrients_today.potassium_mg}mg</strong> / ۳۴۰۰</div>
                  <div className="card-elevated">آهن: <strong>{intel.ai_nutritionist.micronutrients_today.iron_mg}mg</strong> • منیزیم: <strong>{intel.ai_nutritionist.micronutrients_today.magnesium_mg}mg</strong></div>
                </div>
              )}
              <div style={{ fontSize: '0.78rem', fontWeight: 700, marginTop: '0.2rem' }}>جایگزین‌های غذایی هوشمند و اقتصادی ایرانی:</div>
              {(intel.ai_nutritionist?.smart_persian_swaps || []).map((sw: any, i: number) => (
                <div key={i} className="card-elevated" style={{ fontSize: '0.75rem' }}>
                  به‌جای «{sw.expensive_or_heavy}» ← <strong>{sw.smart_swap}</strong> ({sw.benefit})
                </div>
              ))}
            </div>

            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.93rem' }}>💊 پایشگر تداخل غذا و دارو/مکمل (Food-Drug Interaction Guard)</h3>
              {(intel.ai_nutritionist?.food_drug_interactions || []).length === 0 ? (
                <div style={{ fontSize: '0.79rem', color: 'var(--success)' }}>تداخل فعال بین داروها و وعده‌ها شناسایی نشد.</div>
              ) : (
                intel.ai_nutritionist.food_drug_interactions.map((ix: any, i: number) => (
                  <div
                    key={i}
                    className="card-elevated"
                    style={{
                      borderRight: `3px solid ${ix.severity === 'high' ? 'var(--danger)' : 'var(--warning)'}`,
                      fontSize: '0.77rem',
                    }}
                  >
                    <div style={{ fontWeight: 700 }}>
                      {ix.medication}{' '}
                      {ix.triggered_in_today_meals?.length > 0 && (
                        <span className="badge badge-critical">تداخل در وعده امروز: {ix.triggered_in_today_meals.join('، ')}</span>
                      )}
                    </div>
                    <div style={{ color: 'var(--text-secondary)', margin: '0.2rem 0' }}>{ix.interaction}</div>
                    <div style={{ color: 'var(--success)', fontWeight: 600 }}>✓ قاعده ایمن: {ix.actionable_rule}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: Bio-Lab Smart Extractor, Clinical Ratios, Longitudinal History & Preventive Screenings */}
      {subTab === 'labs_medical' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          {/* Smart OCR / Lab Report Text Parser */}
          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
            <h3 style={{ margin: 0, fontSize: '0.95rem' }}>
              🧬 استخراج هوشمند برگه آزمایش (PDF/OCR Text Parser + تبدیل خودکار واحد mmol/L به mg/dL)
            </h3>
            <textarea
              className="textarea ltr-code"
              rows={2}
              value={rawLabText}
              onChange={(e) => setRawLabText(e.target.value)}
              placeholder="متن کپی‌شده از جواب آزمایشگاه را اینجا قرار دهید..."
            />
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
              <span style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>
                پشتیبانی از {intel.lab_intelligence?.catalog_count || 26} شاخص آزمایشگاهی در ۶ پنل تخصصی (CBC، قند، چربی، کبد، کلیه، هورمون)
              </span>
              <button
                className="btn btn-primary"
                onClick={async () => {
                  const res = await apiJson<any>('/api/health-os/labs/smart-parse', {
                    method: 'POST',
                    body: JSON.stringify({ raw_text: rawLabText }),
                  });
                  await load();
                  onNotify(`${res.extracted_count} شاخص آزمایشگاهی استخراج، استانداردسازی و تحلیل شد.`);
                }}
              >
                استخراج و تحلیل هوشمند برگه آزمایش
              </button>
            </div>

            {/* Derived Ratios & Questions for Doctor */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '0.6rem', marginTop: '0.3rem' }}>
              <div className="card-elevated">
                <div style={{ fontWeight: 700, fontSize: '0.8rem', marginBottom: '0.35rem' }}>نسبت‌های ترکیبی بالینی:</div>
                {(intel.lab_intelligence?.derived_clinical_ratios || []).map((r: any, idx: number) => (
                  <div key={idx} style={{ fontSize: '0.76rem', marginBottom: '0.25rem' }}>
                    • <strong>{r.name}:</strong> <span className="ltr-code">{r.value}</span> (بهینه {r.optimal}) — {r.interpretation}
                  </div>
                ))}
              </div>
              <div className="card-elevated">
                <div style={{ fontWeight: 700, fontSize: '0.8rem', marginBottom: '0.35rem' }}>🩺 سؤالات پیشنهادی آماده برای پزشک شما:</div>
                {(intel.lab_intelligence?.questions_for_doctor || []).map((q: string, idx: number) => (
                  <div key={idx} style={{ fontSize: '0.75rem', marginBottom: '0.25rem', color: 'var(--text-secondary)' }}>
                    {idx + 1}. {q}
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Manual Lab Entry + Medications + Longitudinal Medical Record */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '0.9rem' }}>
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.93rem' }}>🧪 نتایج آزمایش‌ها و داروخانه شخصی</h3>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 90px auto', gap: '0.4rem' }}>
                <select className="select" value={biomarker} onChange={(e) => setBiomarker(e.target.value)}>
                  {Object.keys(data.lab_reference_catalog).map((bm) => (
                    <option key={bm} value={bm}>{bm}</option>
                  ))}
                </select>
                <input className="input ltr-code" placeholder="مقدار" value={labValue} onChange={(e) => setLabValue(e.target.value)} />
                <button
                  className="btn btn-xs btn-primary"
                  onClick={async () => {
                    if (!labValue) return;
                    await apiJson('/api/health-os/labs', {
                      method: 'POST',
                      body: JSON.stringify({ biomarker, value: Number(labValue), notes: labNotes }),
                    });
                    setLabValue('');
                    await load();
                  }}
                >
                  ثبت
                </button>
              </div>
              {data.lab_results.slice(0, 6).map((lb: any) => (
                <div key={lb.id} className="card-elevated" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.77rem' }}>
                  <span>
                    <strong>{lb.biomarker}:</strong> <span className="ltr-code">{lb.value} {lb.unit}</span> ({lb.ref_min}–{lb.ref_max})
                  </span>
                  <div style={{ display: 'flex', gap: '0.3rem', alignItems: 'center' }}>
                    <span className={`badge ${lb.status === 'normal' ? 'badge-low' : 'badge-critical'}`}>{lb.status}</span>
                    {lb.status !== 'normal' && (
                      <button
                        className="btn btn-xs"
                        onClick={async () => {
                          await apiJson('/api/health-os/followup-task', {
                            method: 'POST',
                            body: JSON.stringify({
                              title: `پیگیری پزشکی شاخص ${lb.biomarker}`,
                              rationale: `مقدار ${lb.value} ${lb.unit} خارج از محدوده مرجع (${lb.ref_min}-${lb.ref_max})`,
                            }),
                          });
                          onNotify('کار پیگیری پزشکی در لیست کارها ثبت شد.');
                        }}
                      >
                        + کار پیگیری
                      </button>
                    )}
                  </div>
                </div>
              ))}

              <hr style={{ borderColor: 'var(--border)', width: '100%' }} />
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 90px 70px auto', gap: '0.35rem' }}>
                <input className="input" placeholder="نام دارو/مکمل" value={medName} onChange={(e) => setMedName(e.target.value)} />
                <input className="input" placeholder="دوز" value={medDosage} onChange={(e) => setMedDosage(e.target.value)} />
                <input className="input ltr-code" placeholder="موجودی" value={medStock} onChange={(e) => setMedStock(e.target.value)} />
                <button
                  className="btn btn-xs btn-emerald"
                  onClick={async () => {
                    if (!medName.trim()) return;
                    await apiJson('/api/health-os/medications', {
                      method: 'POST',
                      body: JSON.stringify({ name: medName, dosage: medDosage, schedule_label: medSchedule, stock_remaining: Number(medStock) }),
                    });
                    setMedName('');
                    await load();
                  }}
                >
                  افزودن
                </button>
              </div>
              {data.medications.map((med: any) => (
                <div key={med.id} className="card-elevated" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.77rem' }}>
                  <span>{med.name} ({med.dosage}) • موجودی: {med.stock_remaining}</span>
                  <button
                    className={`btn btn-xs ${med.taken_today ? '' : 'btn-emerald'}`}
                    onClick={async () => {
                      await apiJson(`/api/health-os/medications/${med.id}/take`, { method: 'POST' });
                      await load();
                    }}
                  >
                    {med.taken_today ? '✓ مصرف شد' : 'ثبت مصرف'}
                  </button>
                </div>
              ))}
            </div>

            {/* Longitudinal Health Record & Preventive Screenings */}
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.93rem' }}>📋 پرونده سلامت طولی (Longitudinal Record) و غربالگری پیشگیرانه</h3>
              <div style={{ display: 'grid', gridTemplateColumns: '115px 1fr 135px auto', gap: '0.35rem' }}>
                <select className="select" value={hxType} onChange={(e) => setHxType(e.target.value)}>
                  <option value="condition">بیماری/شرایط</option>
                  <option value="allergy">حساسیت</option>
                  <option value="surgery">جراحی</option>
                  <option value="family_history">سابقه خانوادگی</option>
                </select>
                <input className="input" placeholder="عنوان سابقه پزشکی..." value={hxTitle} onChange={(e) => setHxTitle(e.target.value)} />
                <select className="select" value={hxCert} onChange={(e) => setHxCert(e.target.value)}>
                  <option value="confirmed_diagnosis">تشخیص پزشک</option>
                  <option value="clinical_observation">مشاهده آزمایش</option>
                  <option value="self_reported">گزارش شخصی</option>
                  <option value="hypothesis">فرضیه</option>
                </select>
                <button
                  className="btn btn-xs btn-primary"
                  onClick={async () => {
                    if (!hxTitle.trim()) return;
                    await apiJson('/api/health-os/history', {
                      method: 'POST',
                      body: JSON.stringify({ record_type: hxType, title: hxTitle, certainty_level: hxCert, notes: hxNotes }),
                    });
                    setHxTitle('');
                    await load();
                  }}
                >
                  ثبت
                </button>
              </div>
              {(intel.medical_history || []).map((hx: any) => (
                <div key={hx.id} className="card-elevated" style={{ fontSize: '0.76rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <strong>{hx.title}</strong>
                    <span className="badge badge-normal">{hx.certainty_label_fa}</span>
                  </div>
                  {hx.notes && <div style={{ color: 'var(--text-muted)', marginTop: '0.15rem' }}>{hx.notes}</div>}
                </div>
              ))}

              <div style={{ fontSize: '0.79rem', fontWeight: 700, marginTop: '0.3rem' }}>پیشنهاد چکاپ‌های پیشگیرانه متناسب با سن و پروفایل:</div>
              {(intel.preventive_screenings || []).map((sc: any, i: number) => (
                <div key={i} className="card-elevated" style={{ fontSize: '0.75rem' }}>
                  <strong>{sc.title}</strong> ({sc.cadence}) — <span style={{ color: 'var(--text-muted)' }}>{sc.reason}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB 5: Sleep, HRV, Mental Health, Breathwork & Vitals */}
      {subTab === 'sleep_mental' && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '0.9rem' }}>
          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
            <h3 style={{ margin: 0, fontSize: '0.94rem' }}>🧠 پایش سلامت روان، عملکرد شناختی، نظم خواب و HRV</h3>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.45rem', fontSize: '0.78rem' }}>
              <div className="card-elevated">
                نظم چرخه خواب شبانه‌روزی: <strong style={{ color: 'var(--success)' }}>{intel.mental_and_sleep?.circadian_regularity_score}/100</strong>
              </div>
              <div className="card-elevated">
                شاخص ریسک فرسودگی (Burnout): <strong>{intel.mental_and_sleep?.burnout_risk_pct}%</strong>
              </div>
            </div>
            <div style={{ fontSize: '0.77rem', color: 'var(--text-secondary)' }}>{intel.mental_and_sleep?.cognitive_insight}</div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.45rem' }}>
              <div>
                <label style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>خلق (۱-۱۰)</label>
                <input className="input ltr-code" value={moodScore} onChange={(e) => setMoodScore(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>تمرکز ذهنی (۱-۱۰)</label>
                <input className="input ltr-code" value={focusScore} onChange={(e) => setFocusScore(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>HRV (ms)</label>
                <input className="input ltr-code" value={hrvMs} onChange={(e) => setHrvMs(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>اضطراب (۱-۱۰)</label>
                <input className="input ltr-code" value={anxietyScore} onChange={(e) => setAnxietyScore(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>ساعت خوابیدن</label>
                <input className="input ltr-code" value={bedtime} onChange={(e) => setBedtime(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>ساعت بیداری</label>
                <input className="input ltr-code" value={waketime} onChange={(e) => setWaketime(e.target.value)} />
              </div>
            </div>
            <button
              className="btn btn-primary"
              onClick={async () => {
                await apiJson('/api/health-os/mental', {
                  method: 'POST',
                  body: JSON.stringify({
                    mood_score: Number(moodScore),
                    anxiety_level: Number(anxietyScore),
                    burnout_score: Number(burnoutScore),
                    focus_quality: Number(focusScore),
                    mental_energy: Number(focusScore),
                    hrv_ms: Number(hrvMs),
                    sleep_bedtime: bedtime,
                    sleep_waketime: waketime,
                  }),
                });
                await load();
                onNotify('وضعیت شناختی، خواب و HRV ثبت شد.');
              }}
            >
              ذخیره شاخص‌های خواب و شناخت
            </button>

            {/* Guided Breathwork Interactive Coach */}
            <div className="card-elevated" style={{ borderRight: '3px solid #38bdf8' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <strong style={{ fontSize: '0.82rem' }}>🌬️ مربی تعاملی تنفس و تنظیم سیستم عصبی</strong>
                <button className={`btn btn-xs ${breathActive ? 'btn-danger' : 'btn-emerald'}`} onClick={toggleBreathTimer}>
                  {breathActive ? `پایان و ثبت (${breathSec}s)` : 'شروع تنفس مربعی ۴-۴-۴-۴'}
                </button>
              </div>
              {breathActive ? (
                <div style={{ marginTop: '0.45rem', fontSize: '0.88rem', fontWeight: 700, color: '#38bdf8' }}>
                  {breathPhase} — زمان سپری‌شده: {breathSec} ثانیه
                </div>
              ) : (
                <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)', marginTop: '0.3rem' }}>
                  پروتکل‌های آماده: آه فیزیولوژیک (کاهش سریع کورتیزول) • تنفس مربعی (تمرکز) • ۴-۷-۸ (خواب عمیق)
                </div>
              )}
            </div>
          </div>

          {/* Vitals Logger */}
          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
            <h3 style={{ margin: 0, fontSize: '0.94rem' }}>❤️ ثبت علائم حیاتی (فشارخون، قند، ضربان، SpO2)</h3>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.45rem' }}>
              <div>
                <label style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>وزن (kg)</label>
                <input className="input ltr-code" value={weightKg} onChange={(e) => setWeightKg(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>سیستولیک</label>
                <input className="input ltr-code" value={sysBp} onChange={(e) => setSysBp(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>دیاستولیک</label>
                <input className="input ltr-code" value={diaBp} onChange={(e) => setDiaBp(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>ضربان قلب</label>
                <input className="input ltr-code" value={heartRate} onChange={(e) => setHeartRate(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>قند خون</label>
                <input className="input ltr-code" value={glucose} onChange={(e) => setGlucose(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>اکسیژن SpO2%</label>
                <input className="input ltr-code" value={spo2} onChange={(e) => setSpo2(e.target.value)} />
              </div>
            </div>
            <button
              className="btn btn-emerald"
              onClick={async () => {
                await apiJson('/api/health-os/vitals', {
                  method: 'POST',
                  body: JSON.stringify({
                    weight_kg: Number(weightKg),
                    systolic_bp: Number(sysBp),
                    diastolic_bp: Number(diaBp),
                    heart_rate_bpm: Number(heartRate),
                    blood_glucose_mg_dl: Number(glucose),
                    spo2_pct: Number(spo2),
                  }),
                });
                await load();
                onNotify('علائم حیاتی ثبت و توسط موتور ایمنی بررسی شد.');
              }}
            >
              ثبت علائم حیاتی
            </button>
            <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>
              وضعیت فشارخون فعلی: <strong>{data.latest_vital?.bp_classification}</strong>
            </div>
          </div>
        </div>
      )}

      {/* TAB 6: Digital Human Twin What-If Simulator, Scientific Evidence Engine & Wearables/FHIR */}
      {subTab === 'twin_science' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          {/* Digital Human Twin Simulator */}
          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
            <h3 style={{ margin: 0, fontSize: '0.96rem' }}>
              🔮 دوقلوی دیجیتال بدن و شبیه‌ساز سناریوهای «چه می‌شود اگر؟» (Digital Human Twin)
            </h3>
            <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>{twinResult?.disclaimer}</div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(135px, 1fr))', gap: '0.45rem' }}>
              <div>
                <label style={{ fontSize: '0.69rem', color: 'var(--text-muted)' }}>افق شبیه‌سازی (هفته)</label>
                <input className="input ltr-code" value={twinWeeks} onChange={(e) => setTwinWeeks(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.69rem', color: 'var(--text-muted)' }}>تغییر کالری روزانه</label>
                <input className="input ltr-code" value={twinCalDelta} onChange={(e) => setTwinCalDelta(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.69rem', color: 'var(--text-muted)' }}>پروتئین (g/kg)</label>
                <input className="input ltr-code" value={twinProteinKg} onChange={(e) => setTwinProteinKg(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.69rem', color: 'var(--text-muted)' }}>بدنسازی در هفته</label>
                <input className="input ltr-code" value={twinStrengthWk} onChange={(e) => setTwinStrengthWk(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.69rem', color: 'var(--text-muted)' }}>هوازی (دقیقه/هفته)</label>
                <input className="input ltr-code" value={twinCardioMin} onChange={(e) => setTwinCardioMin(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.69rem', color: 'var(--text-muted)' }}>خواب شبانه (ساعت)</label>
                <input className="input ltr-code" value={twinSleepH} onChange={(e) => setTwinSleepH(e.target.value)} />
              </div>
            </div>
            <button
              className="btn btn-primary"
              onClick={async () => {
                const res = await apiJson<any>('/api/health-os/digital-twin/simulate', {
                  method: 'POST',
                  body: JSON.stringify({
                    weeks: Number(twinWeeks),
                    daily_calorie_delta_kcal: Number(twinCalDelta),
                    protein_g_per_kg: Number(twinProteinKg),
                    strength_sessions_per_week: Number(twinStrengthWk),
                    cardio_minutes_per_week: Number(twinCardioMin),
                    sleep_hours_per_night: Number(twinSleepH),
                  }),
                });
                setTwinResult(res);
                onNotify('مدل دوقلوی دیجیتال برای سناریوی جدید اجرا شد.');
              }}
            >
              شبیه‌سازی آینده بدن در این سناریو
            </button>

            {twinResult && (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(175px, 1fr))', gap: '0.55rem' }}>
                <div className="card-elevated">
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>وزن نهایی تخمینی</div>
                  <div className="ltr-code" style={{ fontSize: '1.05rem', fontWeight: 800 }}>
                    {twinResult.projected_endpoint?.weight_kg} kg ({twinResult.net_changes?.weight_delta_kg > 0 ? '+' : ''}{twinResult.net_changes?.weight_delta_kg} kg)
                  </div>
                </div>
                <div className="card-elevated">
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>تغییر توده چربی و عضله</div>
                  <div className="ltr-code" style={{ fontSize: '0.88rem', fontWeight: 700 }}>
                    چربی: {twinResult.net_changes?.fat_mass_delta_kg}kg • عضله: +{twinResult.net_changes?.lean_mass_delta_kg}kg
                  </div>
                </div>
                <div className="card-elevated">
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>درصد چربی تخمینی</div>
                  <div className="ltr-code" style={{ fontSize: '1.05rem', fontWeight: 800, color: 'var(--accent)' }}>
                    {twinResult.baseline?.body_fat_pct_est}% → {twinResult.projected_endpoint?.body_fat_pct}%
                  </div>
                </div>
                <div className="card-elevated">
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>ظرفیت قلبی VO2max تخمینی</div>
                  <div className="ltr-code" style={{ fontSize: '1.05rem', fontWeight: 800, color: 'var(--success)' }}>
                    {twinResult.projected_endpoint?.vo2max_est} (+{twinResult.net_changes?.vo2max_delta})
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Scientific Intelligence 5-Point Evidence Engine + Wearables Hub */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '0.9rem' }}>
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.94rem' }}>📚 موتور علمی مبتنی بر شواهد (۵ محور شفافیت علمی)</h3>
              <div style={{ display: 'flex', gap: '0.4rem' }}>
                <input
                  className="input"
                  placeholder="جست‌وجوی شواهد (پروتئین، کراتین، VO2max، خواب، فستینگ...)"
                  value={evidenceQuery}
                  onChange={(e) => setEvidenceQuery(e.target.value)}
                />
                <button
                  className="btn btn-xs btn-primary"
                  onClick={async () => {
                    const res = await apiJson<any>(`/api/health-os/evidence?q=${encodeURIComponent(evidenceQuery)}`);
                    setEvidenceItems(res.items || []);
                  }}
                >
                  جست‌وجو
                </button>
              </div>
              {evidenceItems.slice(0, 3).map((ev: any) => (
                <div key={ev.id} className="card-elevated" style={{ fontSize: '0.75rem', lineHeight: 1.65 }}>
                  <div style={{ fontWeight: 800, fontSize: '0.82rem', color: 'var(--accent)' }}>{ev.topic}</div>
                  <div><strong>۱. توصیه چیست؟</strong> {ev.recommendation}</div>
                  <div><strong>۲. چرا ارائه شده؟</strong> {ev.why}</div>
                  <div><strong>۳. قدرت شواهد:</strong> <span className="badge badge-low">{ev.evidence_strength}</span></div>
                  <div><strong>۴. محدودیت‌ها:</strong> {ev.limitations}</div>
                  <div><strong>۵. زمان مراجعه به متخصص:</strong> {ev.when_to_consult_specialist}</div>
                  <div className="ltr-code" style={{ fontSize: '0.68rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                    Ref: {ev.references.join(' | ')}
                  </div>
                </div>
              ))}
            </div>

            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.94rem' }}>⌚ اتصال تجهیزات پوشیدنی و حسگرها (Wearables, CGM & FHIR)</h3>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.4rem' }}>
                <input className="input" value={wearableDevice} onChange={(e) => setWearableDevice(e.target.value)} />
                <select className="select" value={wearableProtocol} onChange={(e) => setWearableProtocol(e.target.value)}>
                  <option value="apple_healthkit">Apple HealthKit</option>
                  <option value="android_health_connect">Android Health Connect</option>
                  <option value="ble_sensor">Bluetooth Low Energy (BLE)</option>
                  <option value="cgm">سنسور قند پیوسته (CGM)</option>
                </select>
                <select className="select" value={wearableMetric} onChange={(e) => setWearableMetric(e.target.value)}>
                  <option value="hrv_sdnn">HRV (ms)</option>
                  <option value="resting_heart_rate">ضربان قلب استراحت (bpm)</option>
                  <option value="cgm_glucose">قند خون CGM (mg/dL)</option>
                  <option value="steps">گام‌های روزانه</option>
                  <option value="sleep_hours">مدت خواب (ساعت)</option>
                  <option value="weight">وزن ترازوی هوشمند (kg)</option>
                </select>
                <input className="input ltr-code" value={wearableVal} onChange={(e) => setWearableVal(e.target.value)} />
              </div>
              <button
                className="btn btn-emerald"
                onClick={async () => {
                  await apiJson('/api/health-os/wearables/ingest', {
                    method: 'POST',
                    body: JSON.stringify({
                      source_device: wearableDevice,
                      protocol: wearableProtocol,
                      metrics: [{ metric_type: wearableMetric, value: Number(wearableVal) }],
                    }),
                  });
                  await load();
                  onNotify(`داده سنسور از «${wearableDevice}» دریافت و در پرونده سلامت یکپارچه شد.`);
                }}
              >
                همگام‌سازی داده گجت پوشیدنی
              </button>

              <div style={{ fontSize: '0.77rem', fontWeight: 700 }}>آخرین جریان‌های دریافتی با حفظ منشأ و زمان سنجش:</div>
              {(intel.wearable_streams || []).slice(0, 6).map((ws: any) => (
                <div key={ws.id} className="card-elevated" style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.74rem' }}>
                  <span>{ws.source_device} ({ws.protocol})</span>
                  <strong className="ltr-code">{ws.metric_type}: {ws.value} {ws.unit}</strong>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
