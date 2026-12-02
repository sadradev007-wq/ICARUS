import React, { useCallback, useEffect, useState } from 'react';
import {
  ArrowDownLeft,
  ArrowUpRight,
  CalendarClock,
  CheckCircle2,
  CreditCard,
  Download,
  Landmark,
  PieChart,
  Plus,
  Sparkles,
  Target,
  TrendingUp,
  Wallet,
} from 'lucide-react';
import { apiJson } from '../api';

interface Props {
  onRefreshShell: () => void;
  onNotify: (msg: string) => void;
}

const fmtToman = (n: number) => `${Math.round(n).toLocaleString('fa-IR')} تومان`;

export const FinanceStudioView: React.FC<Props> = ({ onRefreshShell, onNotify }) => {
  const [data, setData] = useState<any>(null);
  const [subTab, setSubTab] = useState<
    'council' | 'ledger' | 'budgets' | 'bills' | 'portfolio' | 'goals' | 'wealth_tax_debt' | 'simulator'
  >('council');

  // Transfer & Simulator State
  const [trFrom, setTrFrom] = useState('');
  const [trTo, setTrTo] = useState('');
  const [trAmt, setTrAmt] = useState('');
  const [usdRateInput, setUsdRateInput] = useState('');
  const [goldRateInput, setGoldRateInput] = useState('');
  const [simMonthly, setSimMonthly] = useState('20000000');
  const [simRate, setSimRate] = useState('30');
  const [simYears, setSimYears] = useState('5');
  const [simLoanAmt, setSimLoanAmt] = useState('300000000');
  const [simLoanRate, setSimLoanRate] = useState('23');
  const [simLoanMonths, setSimLoanMonths] = useState('36');
  const [simResult, setSimResult] = useState<any>(null);

  // Smart SMS / NLP Quick Input
  const [smartText, setSmartText] = useState('');

  // Manual Transaction Form
  const [txType, setTxType] = useState<'expense' | 'income'>('expense');
  const [txCategory, setTxCategory] = useState('خوراک و سوپرمارکت');
  const [txAmount, setTxAmount] = useState('');
  const [txCurrency, setTxCurrency] = useState('IRT');
  const [txTitle, setTxTitle] = useState('');

  // New Account Form
  const [accName, setAccName] = useState('');
  const [accCurrency, setAccCurrency] = useState('IRT');
  const [accBal, setAccBal] = useState('');

  // Budget Form
  const [bCat, setBCat] = useState('خوراک و سوپرمارکت');
  const [bLimit, setBLimit] = useState('12000000');

  // Bill / Debt Form
  const [billKind, setBillKind] = useState('installment');
  const [billTitle, setBillTitle] = useState('');
  const [billParty, setBillParty] = useState('');
  const [billAmt, setBillAmt] = useState('');
  const [billDue, setBillDue] = useState('');

  // Investment Form
  const [invSym, setInvSym] = useState('');
  const [invName, setInvName] = useState('');
  const [invQty, setInvQty] = useState('');
  const [invBuy, setInvBuy] = useState('');
  const [invCur, setInvCur] = useState('');

  // Goal Form
  const [goalTitle, setGoalTitle] = useState('');
  const [goalTarget, setGoalTarget] = useState('');

  // 12-Agent Financial Intelligence State
  const [councilQuery, setCouncilQuery] = useState('');
  const [councilRes, setCouncilRes] = useState<any>(null);
  const [scamText, setScamText] = useState('پیشنهاد سرمایه‌گذاری با سود تضمینی ماهانه ۱۲ درصد دلاری بدون ریسک و پورسانت زیرمجموعه');
  const [scamRes, setScamRes] = useState<any>(null);
  const [extraDebtPay, setExtraDebtPay] = useState('4000000');
  const [debtRes, setDebtRes] = useState<any>(null);
  const [liabTitle, setLiabTitle] = useState('');
  const [liabLender, setLiabLender] = useState('');
  const [liabPrin, setLiabPrin] = useState('');
  const [liabApr, setLiabApr] = useState('23');
  const [liabMonths, setLiabMonths] = useState('24');
  const [taxGross, setTaxGross] = useState('850000000');
  const [taxDed, setTaxDed] = useState('140000000');
  const [scenSaving, setScenSaving] = useState('20000000');
  const [scenExp, setScenExp] = useState('35000000');
  const [scenYears, setScenYears] = useState('10');
  const [scenInf, setScenInf] = useState('32');
  const [scenNom, setScenNom] = useState('38');
  const [scenRes, setScenRes] = useState<any>(null);

  const load = useCallback(async () => {
    const res = await apiJson<any>('/api/finance/dashboard');
    setData(res);
    if (res.intelligence) {
      setCouncilRes(res.intelligence.multi_agent_council);
      setDebtRes(res.intelligence.debt_strategies);
      setScenRes(res.intelligence.wealth_scenarios);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleSmartParse = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!smartText.trim()) return;
    try {
      const tx = await apiJson('/api/finance/transactions/smart-parse', {
        method: 'POST',
        body: JSON.stringify({ raw_text: smartText }),
      });
      setSmartText('');
      await load();
      onNotify(
        `⚡ تراکنش هوشمند ثبت شد: ${tx.tx_type === 'income' ? 'درآمد' : 'هزینه'} در دستهٔ «${tx.category}» (${tx.amount.toLocaleString()} ${tx.currency})`,
      );
    } catch (err: any) {
      onNotify(`خطا در تحلیل متن مالی: ${err.message}`);
    }
  };

  const handleManualTx = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!txTitle.trim() || !txAmount) return;
    await apiJson('/api/finance/transactions', {
      method: 'POST',
      body: JSON.stringify({
        tx_type: txType,
        category: txCategory,
        amount: parseFloat(txAmount),
        currency: txCurrency,
        title: txTitle.trim(),
      }),
    });
    setTxTitle('');
    setTxAmount('');
    await load();
    onNotify('📒 تراکنش جدید ثبت شد و موجودی کیف‌پول بروزرسانی گردید.');
  };

  const handleCreateAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accName.trim()) return;
    await apiJson('/api/finance/accounts', {
      method: 'POST',
      body: JSON.stringify({
        name: accName.trim(),
        currency: accCurrency,
        balance: parseFloat(accBal) || 0,
      }),
    });
    setAccName('');
    setAccBal('');
    await load();
    onNotify('💳 حساب / کیف‌پول جدید اضافه شد.');
  };

  const handleSaveBudget = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiJson('/api/finance/budgets', {
      method: 'POST',
      body: JSON.stringify({
        category: bCat,
        monthly_limit_irt: parseFloat(bLimit) || 5000000,
      }),
    });
    await load();
    onNotify(`📊 سقف بودجهٔ ماهانهٔ «${bCat}» ذخیره شد.`);
  };

  const handleAddBill = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!billTitle.trim() || !billAmt || !billDue) return;
    await apiJson('/api/finance/bills', {
      method: 'POST',
      body: JSON.stringify({
        kind: billKind,
        title: billTitle.trim(),
        counterparty: billParty.trim(),
        amount_irt: parseFloat(billAmt),
        due_date: billDue,
      }),
    });
    setBillTitle('');
    setBillParty('');
    setBillAmt('');
    await load();
    onNotify('🧾 سررسید جدید ثبت شد.');
  };

  const handleSettleBill = async (id: string) => {
    await apiJson(`/api/finance/bills/${id}/settle`, { method: 'POST' });
    await load();
    onNotify('✅ تسویه انجام شد و سند حسابداری خودکار در دفتر کل ثبت گردید!');
  };

  const handleSyncBillTask = async (id: string) => {
    await apiJson(`/api/finance/bills/${id}/sync-task`, { method: 'POST' });
    await load();
    onRefreshShell();
    onNotify('🎯 یادآور این سررسید مالی به رادار کارهای ایکاروس اضافه شد!');
  };

  const handleAddInvestment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!invSym.trim() || !invName.trim() || !invQty || !invBuy || !invCur) return;
    await apiJson('/api/finance/investments', {
      method: 'POST',
      body: JSON.stringify({
        symbol: invSym.trim(),
        name: invName.trim(),
        asset_class: 'custom',
        quantity: parseFloat(invQty),
        avg_buy_price_irt: parseFloat(invBuy),
        current_price_irt: parseFloat(invCur),
      }),
    });
    setInvSym('');
    setInvName('');
    setInvQty('');
    setInvBuy('');
    setInvCur('');
    await load();
    onNotify('📈 دارایی سرمایه‌گذاری به سبد پرتفوی اضافه شد.');
  };

  const handleAddGoal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!goalTitle.trim() || !goalTarget) return;
    await apiJson('/api/finance/goals', {
      method: 'POST',
      body: JSON.stringify({
        title: goalTitle.trim(),
        target_amount_irt: parseFloat(goalTarget),
      }),
    });
    setGoalTitle('');
    setGoalTarget('');
    await load();
    onNotify('🎯 هدف مالی جدید ایجاد شد.');
  };

  const handleContributeGoal = async (id: string, amount: number) => {
    await apiJson(`/api/finance/goals/${id}/contribute`, {
      method: 'POST',
      body: JSON.stringify({ add_amount_irt: amount }),
    });
    await load();
    onNotify(`💰 +${fmtToman(amount)} به صندوق هدف اضافه شد!`);
  };

  if (!data) {
    return <div className="card">در حال بارگذاری خزانه و دفتر کل مالی...</div>;
  }

  const s = data.summary;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.05rem' }}>
      {/* Hero Personal CFO & Wealth Cockpit */}
      <div className="hero-banner">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', marginBottom: '0.35rem' }}>
              <Landmark size={17} color="var(--accent)" />
              <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--accent)' }}>
                مدیر مالی شخصی و خزانه‌داری چندارزی (PERSONAL CFO • ۱۰۰٪ آفلاین و محلی 🔒)
              </span>
            </div>
            <h1 style={{ margin: '0 0 0.35rem', fontSize: '1.24rem' }}>
              خالص کل ثروت (Net Worth): {fmtToman(s.net_worth_irt)}
            </h1>
            <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              نمره سلامت مالی: <strong>{s.financial_health_score} / ۱۰۰</strong> • تجمیع خودکار کارت‌های بانکی، صندوق‌ها، ارز/تتر، طلا و مطالبات منهای تعهدات
            </div>
          </div>

          <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
            <a href="/api/finance/export.csv" download className="btn btn-xs" style={{ textDecoration: 'none' }}>
              <Download size={14} color="var(--accent)" /> خروجی CSV دفتر کل
            </a>
            <a href="/api/finance/backup.json" download="icarus-finance-backup.json" className="btn btn-xs btn-primary" style={{ textDecoration: 'none' }}>
              🔒 پشتیبان رمزنگاری‌پذیر (JSON)
            </a>
          </div>
        </div>

        <div className="kpi-grid" style={{ marginTop: '1rem' }}>
          <div className="kpi-tile">
            <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>درآمد ۳۰ روز اخیر</div>
            <div className="kpi-value" style={{ color: 'var(--success)', fontSize: '1.25rem' }}>
              +{Math.round(s.month_income_irt / 1_000_000).toLocaleString('fa-IR')} میلیون
            </div>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>{fmtToman(s.month_income_irt)}</div>
          </div>

          <div className="kpi-tile">
            <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>هزینه ۳۰ روز اخیر</div>
            <div className="kpi-value" style={{ color: '#fb923c', fontSize: '1.25rem' }}>
              -{Math.round(s.month_expense_irt / 1_000_000).toLocaleString('fa-IR')} میلیون
            </div>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>{fmtToman(s.month_expense_irt)}</div>
          </div>

          <div className="kpi-tile">
            <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>نرخ پس‌انداز ماهانه</div>
            <div className="kpi-value" style={{ color: s.savings_rate_pct >= 20 ? 'var(--success)' : 'var(--warning)' }}>
              {s.savings_rate_pct}٪
            </div>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
              جریان نقد خالص: {fmtToman(s.month_net_cashflow_irt)}
            </div>
          </div>

          <div className="kpi-tile">
            <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>ذخیره اضطراری (Runway)</div>
            <div className="kpi-value" style={{ color: 'var(--accent)' }}>
              {s.runway_months} ماه
            </div>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
              دارایی نقد: {Math.round(s.liquid_assets_irt / 1_000_000).toLocaleString('fa-IR')} میلیون
            </div>
          </div>
        </div>
      </div>

      {/* Smart Persian Bank SMS & Natural Language Expense/Income Box */}
      <form onSubmit={handleSmartParse} className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.4rem' }}>
          <div style={{ fontWeight: 700, fontSize: '0.92rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <Sparkles size={16} color="var(--accent)" />
            <span>ثبت جادویی با متن فارسی یا کپی پیامک بانکی (تبدیل خودکار ریال ← تومان + تشخیص دسته‌بندی)</span>
          </div>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <input
            className="input"
            placeholder="مثلاً: خرید سوپرمارکت و میوه ۹۵۰ هزار تومان  |  واریز پروژه ۱۸.۵ میلیون تومان  |  برداشت: 4,500,000 ریال رستوران..."
            value={smartText}
            onChange={(e) => setSmartText(e.target.value)}
          />
          <button type="submit" className="btn btn-primary" style={{ whiteSpace: 'nowrap' }}>
            ثبت آنی تراکنش
          </button>
        </div>
      </form>

      {/* CFO Advisor Alerts */}
      {data.cfo_alerts?.length > 0 && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '0.65rem' }}>
          {data.cfo_alerts.map((al: any, idx: number) => (
            <div
              key={idx}
              className="card-elevated"
              style={{
                borderRight: `3px solid ${
                  al.severity === 'critical' ? 'var(--danger)' : al.severity === 'warning' ? 'var(--warning)' : 'var(--success)'
                }`,
              }}
            >
              <div style={{ fontWeight: 700, fontSize: '0.83rem' }}>{al.title}</div>
              <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>{al.advice}</div>
            </div>
          ))}
        </div>
      )}

      {/* Sub-Tabs */}
      <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
        <button className={`btn btn-xs ${subTab === 'council' ? 'btn-primary' : ''}`} onClick={() => setSubTab('council')}>
          🏦 شورای ۱۲ عامل، استرس‌تست و ضدکلاهبرداری
        </button>
        <button className={`btn btn-xs ${subTab === 'wealth_tax_debt' ? 'btn-primary' : ''}`} onClick={() => setSubTab('wealth_tax_debt')}>
          ⚖️ بهمن بدهی، بازتوازن، مالیات، تورم و سواد مالی
        </button>
        <button className={`btn btn-xs ${subTab === 'ledger' ? 'btn-primary' : ''}`} onClick={() => setSubTab('ledger')}>
          <Wallet size={13} /> حساب‌ها و دفتر تراکنش‌ها
        </button>
        <button className={`btn btn-xs ${subTab === 'budgets' ? 'btn-primary' : ''}`} onClick={() => setSubTab('budgets')}>
          <PieChart size={13} /> بودجه‌بندی ماهانه ({data.budgets.length})
        </button>
        <button className={`btn btn-xs ${subTab === 'bills' ? 'btn-primary' : ''}`} onClick={() => setSubTab('bills')}>
          <CalendarClock size={13} /> اقساط، قبوض و بدهی/طلب ({data.bills_and_debts.filter((b: any) => b.status === 'pending').length})
        </button>
        <button className={`btn btn-xs ${subTab === 'portfolio' ? 'btn-primary' : ''}`} onClick={() => setSubTab('portfolio')}>
          <TrendingUp size={13} /> سبد سرمایه‌گذاری (طلا، سهام، رمزارز)
        </button>
        <button className={`btn btn-xs ${subTab === 'goals' ? 'btn-primary' : ''}`} onClick={() => setSubTab('goals')}>
          <Target size={13} /> اهداف پس‌انداز ({data.goals.length})
        </button>
        <button className={`btn btn-xs ${subTab === 'simulator' ? 'btn-primary' : ''}`} onClick={() => setSubTab('simulator')}>
          <Sparkles size={13} /> انتقال ارز و ماشین‌حساب سریع وام
        </button>
      </div>

      {/* 0A. 12-Agent Financial Intelligence Orchestrator, 6-Vector Stress Tests & Fraud/Approval Shield */}
      {subTab === 'council' && data.intelligence && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.95rem' }}>
          {/* 8 Extra Risk/Portfolio KPIs completing the 12 Unified Dashboard Indicators */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(175px, 1fr))', gap: '0.6rem' }}>
            <div className="card-elevated">
              <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>نسبت بدهی به درآمد (DTI)</div>
              <div style={{ fontSize: '1.05rem', fontWeight: 800 }}>
                {data.intelligence.risk_and_stress.dti_pct}%{' '}
                <span className="badge badge-normal">{data.intelligence.risk_and_stress.dti_status}</span>
              </div>
            </div>
            <div className="card-elevated">
              <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>بازده حقیقی سبد (پس از تورم فیشر)</div>
              <div
                className="ltr-code"
                style={{
                  fontSize: '1.05rem',
                  fontWeight: 800,
                  color: data.intelligence.portfolio_analytics.expected_real_return_pct_model >= 0 ? 'var(--success)' : 'var(--danger)',
                }}
              >
                {data.intelligence.portfolio_analytics.expected_real_return_pct_model}% real/yr
              </div>
            </div>
            <div className="card-elevated">
              <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>نوسان و افت بیشینه (MaxDD)</div>
              <div className="ltr-code" style={{ fontSize: '0.96rem', fontWeight: 800 }}>
                σ={data.intelligence.portfolio_analytics.estimated_annual_volatility_pct}% • DD={data.intelligence.portfolio_analytics.estimated_max_drawdown_pct}%
              </div>
            </div>
            <div className="card-elevated">
              <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>امتیاز آسیب‌پذیری مالی</div>
              <div style={{ fontSize: '1.05rem', fontWeight: 800, color: 'var(--accent)' }}>
                {data.intelligence.risk_and_stress.vulnerability_score} / ۱۰۰ (هرچه کمتر، امن‌تر)
              </div>
            </div>
          </div>

          {/* Central Orchestrator + 11 Specialist Agents */}
          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.4rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.96rem' }}>
                🤖 سرپرست هوش مالی و ۱۱ ایجنت تخصصی (Universal Financial Intelligence Orchestrator)
              </h3>
              <span className="badge badge-low">بدون تضمین سود • محاسبات عددی قطعی</span>
            </div>

            <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
              <input
                className="input"
                style={{ flex: 1, minWidth: '240px' }}
                placeholder="پرسش مالی، سناریو یا پیشنهاد سرمایه‌گذاری مشکوک را برای بررسی ۱۲ ایجنت وارد کنید..."
                value={councilQuery}
                onChange={(e) => setCouncilQuery(e.target.value)}
              />
              <button
                className="btn btn-primary"
                onClick={async () => {
                  const res = await apiJson<any>('/api/finance/council', {
                    method: 'POST',
                    body: JSON.stringify({ query: councilQuery }),
                  });
                  setCouncilRes(res);
                  onNotify('شورای ۱۲عاملی هوش مالی تحلیل یکپارچه را بروزرسانی کرد.');
                }}
              >
                هم‌اندیشی ۱۲ ایجنت مالی
              </button>
            </div>

            {councilRes && (
              <>
                <div className="card-elevated" style={{ borderRight: '4px solid var(--accent)', fontSize: '0.82rem', lineHeight: 1.75 }}>
                  <strong>حکم تلفیقی سرپرست هوش مالی:</strong> {councilRes.orchestrator_verdict}
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(270px, 1fr))', gap: '0.6rem' }}>
                  {(councilRes.agents || []).map((ag: any) => (
                    <div key={ag.agent_id} className="card-elevated" style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <strong style={{ fontSize: '0.79rem' }}>{ag.name}</strong>
                        <span className="badge badge-normal">Agent {ag.code}</span>
                      </div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', lineHeight: 1.55 }}>{ag.summary}</div>
                      <div style={{ fontSize: '0.74rem', fontWeight: 600, color: 'var(--success)' }}>← {ag.action}</div>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>

          {/* Macro & Personal Stress Testing + Fraud/Phishing Scanner & Approval Gate */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(310px, 1fr))', gap: '0.9rem' }}>
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.93rem' }}>🌪️ آزمون بحران و تاب‌آوری (Stress Tests — شبیه‌سازی، نه پیش‌بینی)</h3>
              {data.intelligence.risk_and_stress.stress_tests.map((st: any) => (
                <div
                  key={st.id}
                  className="card-elevated"
                  style={{ borderRight: `3px solid ${st.survives_without_asset_fire_sale ? 'var(--success)' : 'var(--danger)'}`, fontSize: '0.76rem' }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700 }}>
                    <span>{st.title}</span>
                    <span className={`badge ${st.survives_without_asset_fire_sale ? 'badge-low' : 'badge-critical'}`}>
                      {st.survives_without_asset_fire_sale ? 'مقاوم ✓' : 'آسیب‌پذیر'}
                    </span>
                  </div>
                  <div style={{ color: 'var(--text-muted)', margin: '0.2rem 0' }}>
                    اثر شوک: {fmtToman(st.impact_irt)} • نقدینگی پس از شوک: {fmtToman(st.post_shock_liquidity_irt)}
                  </div>
                  <div style={{ color: 'var(--text-secondary)' }}>برنامه اقتضایی: {st.contingency_plan}</div>
                </div>
              ))}
            </div>

            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.93rem' }}>🛡️ سپر ضدکلاهبرداری، فیشینگ و دروازه تأیید صریح تراکنش‌ها</h3>
              <textarea
                className="textarea"
                rows={2}
                value={scamText}
                onChange={(e) => setScamText(e.target.value)}
                placeholder="متن پیامک مشکوک، لینک ابلاغیه، یا پیشنهاد سود تضمینی را اینجا بررسی کنید..."
              />
              <button
                className="btn btn-primary"
                onClick={async () => {
                  const res = await apiJson<any>('/api/finance/fraud-check', {
                    method: 'POST',
                    body: JSON.stringify({ offer_text: scamText }),
                  });
                  setScamRes(res);
                }}
              >
                بررسی ریسک کلاهبرداری / پانزی / فیشینگ
              </button>
              {scamRes && (
                <div
                  className="card-elevated"
                  style={{
                    borderRight: `3px solid ${scamRes.risk_level === 'critical' ? 'var(--danger)' : 'var(--warning)'}`,
                    fontSize: '0.77rem',
                  }}
                >
                  <div style={{ fontWeight: 800 }}>امتیاز خطر: {scamRes.risk_score}/100 — {scamRes.verdict}</div>
                  {(scamRes.red_flags || []).map((rf: string, idx: number) => (
                    <div key={idx} style={{ color: 'var(--danger)', marginTop: '0.2rem' }}>🚨 {rf}</div>
                  ))}
                </div>
              )}

              <hr style={{ borderColor: 'var(--border)', width: '100%' }} />
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <strong style={{ fontSize: '0.8rem' }}>🔐 صف مجوزهای صریح کاربر (Mandatory Explicit Authorization)</strong>
                <button
                  className="btn btn-xs"
                  onClick={async () => {
                    await apiJson('/api/finance/approvals', {
                      method: 'POST',
                      body: JSON.stringify({
                        action_type: 'rebalance_portfolio',
                        summary: 'پیشنهاد بازتوازن پله‌ای سبد به سمت تخصیص هدف پروفایل ریسک',
                        payload: { profile: data.intelligence.portfolio_analytics.target_profile },
                      }),
                    });
                    await load();
                    onNotify('پیشنهاد بازتوازن در صف تأیید صریح ثبت شد (بدون تأیید شما اجرا نمی‌شود).');
                  }}
                >
                  + ثبت پیشنهاد بازتوازن
                </button>
              </div>
              {(data.intelligence.pending_approvals || []).slice(0, 4).map((ap: any) => (
                <div key={ap.id} className="card-elevated" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.75rem' }}>
                  <span>{ap.summary} ({ap.status})</span>
                  {ap.status === 'pending_approval' && (
                    <div style={{ display: 'flex', gap: '0.3rem' }}>
                      <button
                        className="btn btn-xs btn-emerald"
                        onClick={async () => {
                          await apiJson(`/api/finance/approvals/${ap.id}/decide`, {
                            method: 'POST',
                            body: JSON.stringify({ decision: 'approve' }),
                          });
                          await load();
                          onNotify('عملیات مالی با مجوز صریح شما تأیید شد.');
                        }}
                      >
                        تأیید
                      </button>
                      <button
                        className="btn btn-xs btn-danger"
                        onClick={async () => {
                          await apiJson(`/api/finance/approvals/${ap.id}/decide`, {
                            method: 'POST',
                            body: JSON.stringify({ decision: 'reject' }),
                          });
                          await load();
                        }}
                      >
                        رد
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 0B. Debt Avalanche vs Snowball, Multi-Asset Research, Real Inflation Scenarios, Tax & Education */}
      {subTab === 'wealth_tax_debt' && data.intelligence && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.95rem' }}>
          {/* Debt Avalanche vs Snowball + Portfolio Rebalancing */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '0.9rem' }}>
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.94rem' }}>📉 مقایسه ریاضی تسویه بهمنی (Avalanche) و گلوله برفی (Snowball)</h3>
              <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                <span style={{ fontSize: '0.76rem' }}>پرداخت مازاد ماهانه (تومان):</span>
                <input className="input ltr-code" style={{ width: '140px' }} value={extraDebtPay} onChange={(e) => setExtraDebtPay(e.target.value)} />
                <button
                  className="btn btn-xs btn-primary"
                  onClick={async () => {
                    const r = await apiJson<any>('/api/finance/debt-strategies', {
                      method: 'POST',
                      body: JSON.stringify({ extra_monthly_payment_irt: Number(extraDebtPay) }),
                    });
                    setDebtRes(r);
                  }}
                >
                  مقایسه
                </button>
              </div>
              {debtRes && (
                <div className="card-elevated" style={{ fontSize: '0.77rem', lineHeight: 1.65 }}>
                  <div>• <strong>روش بهمن (Avalanche):</strong> {debtRes.avalanche.months} ماه تا بی‌بدهی • کل بهره: {fmtToman(debtRes.avalanche.total_interest_irt)}</div>
                  <div>• <strong>روش گلوله برفی (Snowball):</strong> {debtRes.snowball.months} ماه • کل بهره: {fmtToman(debtRes.snowball.total_interest_irt)}</div>
                  <div style={{ color: 'var(--success)', fontWeight: 700, marginTop: '0.2rem' }}>{debtRes.recommendation}</div>
                </div>
              )}

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 95px 65px 65px auto', gap: '0.35rem' }}>
                <input className="input" placeholder="عنوان وام" value={liabTitle} onChange={(e) => setLiabTitle(e.target.value)} />
                <input className="input ltr-code" placeholder="مانده" value={liabPrin} onChange={(e) => setLiabPrin(e.target.value)} />
                <input className="input ltr-code" placeholder="سود%" value={liabApr} onChange={(e) => setLiabApr(e.target.value)} />
                <input className="input ltr-code" placeholder="ماه" value={liabMonths} onChange={(e) => setLiabMonths(e.target.value)} />
                <button
                  className="btn btn-xs btn-emerald"
                  onClick={async () => {
                    if (!liabTitle || !liabPrin) return;
                    await apiJson('/api/finance/liabilities', {
                      method: 'POST',
                      body: JSON.stringify({
                        title: liabTitle,
                        lender: liabLender,
                        principal_balance_irt: Number(liabPrin),
                        annual_interest_rate_pct: Number(liabApr),
                        remaining_months: Number(liabMonths),
                      }),
                    });
                    setLiabTitle('');
                    setLiabPrin('');
                    await load();
                  }}
                >
                  + وام
                </button>
              </div>
            </div>

            {/* Best / Base / Worst Inflation-Adjusted Purchasing Power Scenarios */}
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.94rem' }}>🔭 شبیه‌سازی قدرت خرید واقعی با کسر تورم (Best / Base / Worst)</h3>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{scenRes?.simulation_vs_prediction_notice}</div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.4rem' }}>
                <input className="input ltr-code" placeholder="پس‌انداز ماهانه" value={scenSaving} onChange={(e) => setScenSaving(e.target.value)} />
                <input className="input ltr-code" placeholder="افق (سال)" value={scenYears} onChange={(e) => setScenYears(e.target.value)} />
                <input className="input ltr-code" placeholder="تورم سالانه %" value={scenInf} onChange={(e) => setScenInf(e.target.value)} />
              </div>
              <button
                className="btn btn-primary"
                onClick={async () => {
                  const r = await apiJson<any>('/api/finance/scenarios', {
                    method: 'POST',
                    body: JSON.stringify({
                      monthly_saving_irt: Number(scenSaving),
                      monthly_expense_today_irt: Number(scenExp),
                      years: Number(scenYears),
                      inflation_pct: Number(scenInf),
                      base_nominal_return_pct: Number(scenNom),
                    }),
                  });
                  setScenRes(r);
                }}
              >
                اجرای شبیه‌سازی ۳ سناریوی تورمی
              </button>
              {scenRes?.scenarios &&
                (['worst_case', 'base_case', 'best_case'] as const).map((k) => {
                  const sc = scenRes.scenarios[k];
                  return (
                    <div key={k} className="card-elevated" style={{ fontSize: '0.75rem' }}>
                      <div style={{ fontWeight: 700 }}>{sc.label} (بازده حقیقی: {sc.real_annual_return_pct}%)</div>
                      <div>
                        قدرت خرید واقعی به پول امروز: <strong style={{ color: 'var(--success)' }}>{fmtToman(sc.future_real_purchasing_power_irt)}</strong> • پوشش FIRE: {sc.fire_readiness_pct}%
                      </div>
                    </div>
                  );
                })}
            </div>
          </div>

          {/* Tax & Insurance + Multi-Asset Research + Financial Education */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(310px, 1fr))', gap: '0.9rem' }}>
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.93rem' }}>🧾 هوش مالیاتی و پوشش بیمه‌ای (حوزه مقرراتی: {data.intelligence.profile.jurisdiction})</h3>
              <div style={{ fontSize: '0.72rem', color: 'var(--warning)' }}>{data.intelligence.tax_and_insurance.legal_disclaimer}</div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr auto', gap: '0.4rem' }}>
                <input className="input ltr-code" placeholder="درآمد ناخالص سالانه" value={taxGross} onChange={(e) => setTaxGross(e.target.value)} />
                <input className="input ltr-code" placeholder="هزینه‌های قابل‌قبول" value={taxDed} onChange={(e) => setTaxDed(e.target.value)} />
                <button
                  className="btn btn-xs btn-primary"
                  onClick={async () => {
                    await apiJson('/api/finance/tax', {
                      method: 'POST',
                      body: JSON.stringify({
                        gross_amount_irt: Number(taxGross),
                        deductible_amount_irt: Number(taxDed),
                      }),
                    });
                    await load();
                    onNotify('برآورد اولیه مالیاتی در پرونده ثبت شد.');
                  }}
                >
                  برآورد مالیات
                </button>
              </div>
              {(data.intelligence.tax_and_insurance.tax_records || []).slice(0, 3).map((tr: any) => (
                <div key={tr.id} className="card-elevated" style={{ fontSize: '0.75rem' }}>
                  سال {tr.tax_year}: ناخالص {fmtToman(tr.gross_amount_irt)} ← برآورد مالیات: <strong>{fmtToman(tr.estimated_tax_irt)}</strong>
                </div>
              ))}
            </div>

            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.93rem' }}>🎓 آکادمی سواد مالی و پژوهش دارایی‌ها (۱۰ شاخص ریسک و بازده)</h3>
              {(data.intelligence.education_modules || []).map((ed: any) => {
                const done = (data.intelligence.profile.completed_education_ids || []).includes(ed.id);
                return (
                  <div key={ed.id} className="card-elevated" style={{ fontSize: '0.75rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <strong>{ed.title}</strong>
                      <button
                        className={`btn btn-xs ${done ? 'btn-emerald' : ''}`}
                        onClick={async () => {
                          await apiJson(`/api/finance/education/${ed.id}/complete`, { method: 'POST' });
                          await load();
                        }}
                      >
                        {done ? '✓ تکمیل شد' : 'ثبت یادگیری'}
                      </button>
                    </div>
                    <div style={{ color: 'var(--text-secondary)', marginTop: '0.2rem' }}>{ed.concept}</div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* 1. Multi-Currency Wallets + Full Ledger */}
      {subTab === 'ledger' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          {/* Accounts Row */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '0.65rem' }}>
            {data.accounts.map((acc: any) => (
              <div key={acc.id} className="card-elevated" style={{ borderTop: '3px solid var(--accent)' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontWeight: 700, fontSize: '0.86rem' }}>{acc.name}</span>
                  <span className="badge badge-normal ltr-code">{acc.currency}</span>
                </div>
                <div style={{ fontSize: '1.08rem', fontWeight: 800, marginTop: '0.35rem' }}>
                  {acc.balance.toLocaleString()} {acc.currency}
                </div>
                {acc.currency !== 'IRT' && (
                  <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>معادل: {fmtToman(acc.balance_irt)}</div>
                )}
              </div>
            ))}

            <form onSubmit={handleCreateAccount} className="card-elevated" style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
              <div style={{ fontSize: '0.78rem', fontWeight: 700 }}>
                <CreditCard size={13} /> افزودن کارت یا کیف‌پول
              </div>
              <input className="input" placeholder="نام حساب (مثلاً کارت سامان)" value={accName} onChange={(e) => setAccName(e.target.value)} />
              <div style={{ display: 'flex', gap: '0.35rem' }}>
                <select className="select ltr-code" style={{ width: '90px' }} value={accCurrency} onChange={(e) => setAccCurrency(e.target.value)}>
                  <option value="IRT">IRT</option>
                  <option value="USD">USD</option>
                  <option value="USDT">USDT</option>
                </select>
                <input className="input ltr-code" placeholder="موجودی اولیه" value={accBal} onChange={(e) => setAccBal(e.target.value)} />
                <button type="submit" className="btn btn-primary btn-xs">
                  <Plus size={14} />
                </button>
              </div>
            </form>
          </div>

          {/* Structured Manual Tx Form */}
          <form onSubmit={handleManualTx} className="card" style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap', alignItems: 'flex-end' }}>
            <select className="select" style={{ width: '110px' }} value={txType} onChange={(e) => setTxType(e.target.value as any)}>
              <option value="expense">هزینه (-)</option>
              <option value="income">درآمد (+)</option>
            </select>
            <select className="select" style={{ width: '175px' }} value={txCategory} onChange={(e) => setTxCategory(e.target.value)}>
              <option value="خوراک و سوپرمارکت">خوراک و سوپرمارکت</option>
              <option value="مسکن و قبوض">مسکن و قبوض</option>
              <option value="حمل‌ونقل و خودرو">حمل‌ونقل و خودرو</option>
              <option value="سلامت و درمان">سلامت و درمان</option>
              <option value="تکنولوژی و ابزار کار">تکنولوژی و ابزار کار</option>
              <option value="تفریح و پوشاک">تفریح و پوشاک</option>
              <option value="حقوق و پروژه">حقوق و پروژه</option>
            </select>
            <input className="input" style={{ flex: 1, minWidth: '180px' }} placeholder="شرح تراکنش..." value={txTitle} onChange={(e) => setTxTitle(e.target.value)} />
            <input className="input ltr-code" style={{ width: '140px' }} placeholder="مبلغ" value={txAmount} onChange={(e) => setTxAmount(e.target.value)} />
            <select className="select ltr-code" style={{ width: '90px' }} value={txCurrency} onChange={(e) => setTxCurrency(e.target.value)}>
              <option value="IRT">IRT</option>
              <option value="USD">USD</option>
              <option value="USDT">USDT</option>
            </select>
            <button type="submit" className="btn btn-primary">
              ثبت سند
            </button>
          </form>

          {/* Transactions List */}
          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
            <h3 style={{ margin: '0 0 0.35rem', fontSize: '0.94rem' }}>آخرین تراکنش‌های ثبت‌شده</h3>
            {data.transactions.map((tx: any) => (
              <div
                key={tx.id}
                className="card-elevated"
                style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.6rem 0.85rem' }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                  {tx.tx_type === 'income' ? (
                    <ArrowDownLeft size={17} color="var(--success)" />
                  ) : (
                    <ArrowUpRight size={17} color="#fb923c" />
                  )}
                  <div>
                    <div style={{ fontWeight: 700, fontSize: '0.84rem' }}>{tx.title}</div>
                    <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>
                      {tx.category} • {tx.jalali_date}
                    </div>
                  </div>
                </div>
                <div
                  style={{
                    fontWeight: 800,
                    fontSize: '0.88rem',
                    color: tx.tx_type === 'income' ? 'var(--success)' : 'var(--text-main)',
                  }}
                >
                  {tx.tx_type === 'income' ? '+' : '-'}
                  {fmtToman(tx.amount_irt)}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 2. Monthly Category Budgets */}
      {subTab === 'budgets' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          <form onSubmit={handleSaveBudget} className="card" style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
            <input className="input" style={{ width: '210px' }} value={bCat} onChange={(e) => setBCat(e.target.value)} placeholder="نام دسته‌بندی" />
            <input className="input ltr-code" style={{ width: '170px' }} value={bLimit} onChange={(e) => setBLimit(e.target.value)} placeholder="سقف ماهانه (تومان)" />
            <button type="submit" className="btn btn-primary">
              تنظیم سقف بودجه ماهانه
            </button>
          </form>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(310px, 1fr))', gap: '0.75rem' }}>
            {data.budgets.map((b: any) => {
              const barColor = b.state === 'over' ? 'var(--danger)' : b.state === 'warn' ? 'var(--warning)' : 'var(--success)';
              return (
                <div key={b.category} className="card">
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700, fontSize: '0.88rem' }}>
                    <span>{b.category}</span>
                    <span style={{ color: barColor }}>{b.usage_pct}٪ مصرف‌شده</span>
                  </div>
                  <div style={{ height: 9, background: 'var(--bg-elevated)', borderRadius: 99, margin: '0.55rem 0', overflow: 'hidden' }}>
                    <div style={{ width: `${Math.min(100, b.usage_pct)}%`, height: '100%', background: barColor }} />
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                    <span>خرج‌شده: {fmtToman(b.spent_irt)}</span>
                    <span>سقف: {fmtToman(b.limit_irt)}</span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* 3. Bills, Installments, Subscriptions & Debts/Receivables */}
      {subTab === 'bills' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          <form onSubmit={handleAddBill} className="card" style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap', alignItems: 'flex-end' }}>
            <select className="select" style={{ width: '140px' }} value={billKind} onChange={(e) => setBillKind(e.target.value)}>
              <option value="installment">قسط وام</option>
              <option value="bill">قبض / اجاره</option>
              <option value="subscription">اشتراک ماهانه</option>
              <option value="debt">بدهی شخصی من</option>
              <option value="receivable">طلب من از دیگران</option>
            </select>
            <input className="input" style={{ flex: 1, minWidth: '170px' }} placeholder="عنوان قسط یا طلب..." value={billTitle} onChange={(e) => setBillTitle(e.target.value)} />
            <input className="input" style={{ width: '135px' }} placeholder="طرف حساب / بانک" value={billParty} onChange={(e) => setBillParty(e.target.value)} />
            <input className="input ltr-code" style={{ width: '140px' }} placeholder="مبلغ (تومان)" value={billAmt} onChange={(e) => setBillAmt(e.target.value)} />
            <input type="date" className="input ltr-code" style={{ width: '145px' }} value={billDue} onChange={(e) => setBillDue(e.target.value)} />
            <button type="submit" className="btn btn-primary">
              افزودن سررسید
            </button>
          </form>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '0.75rem' }}>
            {data.bills_and_debts.map((b: any) => (
              <div key={b.id} className="card-elevated" style={{ opacity: b.status === 'paid' ? 0.62 : 1 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontWeight: 700, fontSize: '0.88rem' }}>{b.title}</span>
                  <span className={`badge ${b.kind === 'receivable' ? 'badge-green' : 'badge-high'}`}>
                    {b.kind === 'receivable' ? 'طلب دریافتنی' : b.kind === 'installment' ? 'قسط' : 'تعهد پرداختنی'}
                  </span>
                </div>
                <div style={{ fontSize: '0.96rem', fontWeight: 800, margin: '0.35rem 0' }}>{fmtToman(b.amount_irt)}</div>
                <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)', marginBottom: '0.55rem' }}>
                  طرف حساب: {b.counterparty || '—'} • سررسید: <span className="ltr-code">{b.due_date}</span>
                </div>
                {b.status === 'pending' ? (
                  <div style={{ display: 'flex', gap: '0.4rem' }}>
                    <button className="btn btn-emerald btn-xs" onClick={() => handleSettleBill(b.id)}>
                      <CheckCircle2 size={12} /> {b.kind === 'receivable' ? 'دریافت شد' : 'پرداخت شد'}
                    </button>
                    <button className="btn btn-xs" onClick={() => handleSyncBillTask(b.id)}>
                      <Sparkles size={12} color="var(--accent)" /> ارسال یادآور به رادار کارها
                    </button>
                  </div>
                ) : (
                  <span className="badge badge-green">✓ تسویه‌شده</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 4. Investment Portfolio */}
      {subTab === 'portfolio' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          <form onSubmit={handleAddInvestment} className="card" style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
            <input className="input ltr-code" style={{ width: '105px' }} placeholder="نماد (GOLD)" value={invSym} onChange={(e) => setInvSym(e.target.value)} />
            <input className="input" style={{ flex: 1, minWidth: '170px' }} placeholder="نام دارایی..." value={invName} onChange={(e) => setInvName(e.target.value)} />
            <input className="input ltr-code" style={{ width: '95px' }} placeholder="تعداد/گرم" value={invQty} onChange={(e) => setInvQty(e.target.value)} />
            <input className="input ltr-code" style={{ width: '140px' }} placeholder="میانگین خرید (تومان)" value={invBuy} onChange={(e) => setInvBuy(e.target.value)} />
            <input className="input ltr-code" style={{ width: '140px' }} placeholder="قیمت روز (تومان)" value={invCur} onChange={(e) => setInvCur(e.target.value)} />
            <button type="submit" className="btn btn-primary">
              افزودن به پرتفوی
            </button>
          </form>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '0.75rem' }}>
            {data.investments.map((inv: any) => (
              <div key={inv.id} className="card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <strong>{inv.name}</strong>
                  <span className="badge badge-normal ltr-code">{inv.symbol}</span>
                </div>
                <div style={{ fontSize: '1.05rem', fontWeight: 800, margin: '0.4rem 0' }}>
                  ارزش روز: {fmtToman(inv.market_value_irt)}
                </div>
                <div style={{ fontSize: '0.77rem', color: inv.pnl_irt >= 0 ? 'var(--success)' : 'var(--danger)', fontWeight: 700 }}>
                  سود/زیان باز: {inv.pnl_irt >= 0 ? '+' : ''}
                  {fmtToman(inv.pnl_irt)} ({inv.pnl_pct}٪)
                </div>
                <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)', marginTop: '0.25rem' }}>
                  مقدار: {inv.quantity} واحد • میانگین خرید: {fmtToman(inv.avg_buy_price_irt)}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 5. Savings Goals */}
      {subTab === 'goals' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          <form onSubmit={handleAddGoal} className="card" style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <input className="input" style={{ flex: 1 }} placeholder="عنوان هدف مالی (مثلاً سفر یا خرید تجهیزات)..." value={goalTitle} onChange={(e) => setGoalTitle(e.target.value)} />
            <input className="input ltr-code" style={{ width: '180px' }} placeholder="مبلغ هدف (تومان)" value={goalTarget} onChange={(e) => setGoalTarget(e.target.value)} />
            <button type="submit" className="btn btn-primary">
              ساخت هدف پس‌انداز
            </button>
          </form>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '0.75rem' }}>
            {data.goals.map((g: any) => (
              <div key={g.id} className="card">
                <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700 }}>
                  <span>{g.title}</span>
                  <span style={{ color: 'var(--accent)' }}>{g.progress_pct}٪</span>
                </div>
                <div style={{ height: 10, background: 'var(--bg-elevated)', borderRadius: 99, margin: '0.55rem 0', overflow: 'hidden' }}>
                  <div
                    style={{
                      width: `${g.progress_pct}%`,
                      height: '100%',
                      background: 'linear-gradient(90deg, #0ea5e9, #10b981)',
                    }}
                  />
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', color: 'var(--text-muted)', marginBottom: '0.6rem' }}>
                  <span>ذخیره‌شده: {fmtToman(g.current_amount_irt)}</span>
                  <span>هدف: {fmtToman(g.target_amount_irt)}</span>
                </div>
                <div style={{ display: 'flex', gap: '0.4rem' }}>
                  <button className="btn btn-xs btn-primary" onClick={() => handleContributeGoal(g.id, 2_000_000)}>
                    + ۲ میلیون تومان واریز
                  </button>
                  <button className="btn btn-xs" onClick={() => handleContributeGoal(g.id, 5_000_000)}>
                    + ۵ میلیون تومان واریز
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 6. Multi-Currency Transfer, FX Rates & FIRE/Loan Wealth Simulator */}
      {subTab === 'simulator' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '0.85rem' }}>
            {/* Multi-Currency Account Transfer */}
            <form
              className="card"
              style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}
              onSubmit={async (e) => {
                e.preventDefault();
                if (!trFrom || !trTo || !trAmt) return;
                try {
                  const res = await apiJson('/api/finance/transfer', {
                    method: 'POST',
                    body: JSON.stringify({
                      from_account_id: trFrom,
                      to_account_id: trTo,
                      amount: parseFloat(trAmt),
                    }),
                  });
                  setTrAmt('');
                  await load();
                  onNotify(`🔄 انتقال انجام شد: ${res.debited} ${res.debited_currency} ← ${res.credited} ${res.credited_currency}`);
                } catch (err: any) {
                  onNotify(`خطا در انتقال: ${err.message}`);
                }
              }}
            >
              <h3 style={{ margin: 0, fontSize: '0.95rem' }}>🔄 انتقال وجه آنی بین حساب‌ها (با تبدیل خودکار ارز)</h3>
              <select className="select" value={trFrom} onChange={(e) => setTrFrom(e.target.value)}>
                <option value="">انتخاب حساب مبدأ...</option>
                {data.accounts.map((a: any) => (
                  <option key={a.id} value={a.id}>
                    {a.name} ({a.balance.toLocaleString()} {a.currency})
                  </option>
                ))}
              </select>
              <select className="select" value={trTo} onChange={(e) => setTrTo(e.target.value)}>
                <option value="">انتخاب حساب مقصد...</option>
                {data.accounts.map((a: any) => (
                  <option key={a.id} value={a.id}>
                    {a.name} ({a.currency})
                  </option>
                ))}
              </select>
              <div style={{ display: 'flex', gap: '0.45rem' }}>
                <input className="input ltr-code" placeholder="مبلغ به ارز حساب مبدأ" value={trAmt} onChange={(e) => setTrAmt(e.target.value)} />
                <button type="submit" className="btn btn-primary">
                  انتقال
                </button>
              </div>
            </form>

            {/* Live FX & Gold Reference Rates */}
            <form
              className="card"
              style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}
              onSubmit={async (e) => {
                e.preventDefault();
                const patch: Record<string, number> = {};
                if (usdRateInput) {
                  patch.USD = parseFloat(usdRateInput);
                  patch.USDT = parseFloat(usdRateInput);
                }
                if (goldRateInput) patch.GOLD_18K = parseFloat(goldRateInput);
                await apiJson('/api/finance/fx-rates', {
                  method: 'POST',
                  body: JSON.stringify(patch),
                });
                setUsdRateInput('');
                setGoldRateInput('');
                await load();
                onNotify('💱 نرخ‌های مرجع ارز و طلا بروزرسانی شد و ارزش کل ثروت بازمحاسبه گردید.');
              }}
            >
              <h3 style={{ margin: 0, fontSize: '0.95rem' }}>💱 تنظیم نرخ مرجع ارز و طلای ۱۸ عیار (تومان)</h3>
              <div style={{ fontSize: '0.77rem', color: 'var(--text-muted)' }}>
                نرخ فعلی دلار/تتر: <strong>{fmtToman(data.fx_rates.USD)}</strong> • طلای ۱۸ عیار:{' '}
                <strong>{fmtToman(data.fx_rates.GOLD_18K)}</strong>
              </div>
              <input
                className="input ltr-code"
                placeholder={`نرخ جدید دلار/تتر (فعلی: ${data.fx_rates.USD})`}
                value={usdRateInput}
                onChange={(e) => setUsdRateInput(e.target.value)}
              />
              <div style={{ display: 'flex', gap: '0.45rem' }}>
                <input
                  className="input ltr-code"
                  placeholder={`نرخ هر گرم طلا ۱۸ عیار (فعلی: ${data.fx_rates.GOLD_18K})`}
                  value={goldRateInput}
                  onChange={(e) => setGoldRateInput(e.target.value)}
                />
                <button type="submit" className="btn btn-primary">
                  ذخیره نرخ
                </button>
              </div>
            </form>
          </div>

          {/* Compound Wealth, FIRE & Loan Amortization Calculator */}
          <form
            className="card"
            style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}
            onSubmit={async (e) => {
              e.preventDefault();
              const res = await apiJson('/api/finance/simulate', {
                method: 'POST',
                body: JSON.stringify({
                  monthly_saving_irt: parseFloat(simMonthly) || 0,
                  annual_return_pct: parseFloat(simRate) || 0,
                  years: parseInt(simYears, 10) || 5,
                  loan_principal_irt: parseFloat(simLoanAmt) || 0,
                  loan_annual_rate_pct: parseFloat(simLoanRate) || 0,
                  loan_months: parseInt(simLoanMonths, 10) || 12,
                }),
              });
              setSimResult(res);
            }}
          >
            <h3 style={{ margin: 0, fontSize: '0.96rem' }}>
              🧮 شبیه‌ساز بهره مرکب، عدد استقلال مالی (FIRE) و محاسبهٔ دقیق قسط وام
            </h3>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.5rem' }}>
              <div>
                <label style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>پس‌انداز ماهانه (تومان)</label>
                <input className="input ltr-code" value={simMonthly} onChange={(e) => setSimMonthly(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>بازده سالانه پرتفوی (%)</label>
                <input className="input ltr-code" value={simRate} onChange={(e) => setSimRate(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>افق سرمایه‌گذاری (سال)</label>
                <input className="input ltr-code" value={simYears} onChange={(e) => setSimYears(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>مبلغ وام درخواستی (تومان)</label>
                <input className="input ltr-code" value={simLoanAmt} onChange={(e) => setSimLoanAmt(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>سود سالانه وام (%)</label>
                <input className="input ltr-code" value={simLoanRate} onChange={(e) => setSimLoanRate(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>تعداد اقساط (ماه)</label>
                <input className="input ltr-code" value={simLoanMonths} onChange={(e) => setSimLoanMonths(e.target.value)} />
              </div>
            </div>
            <button type="submit" className="btn btn-primary" style={{ alignSelf: 'flex-start' }}>
              محاسبه و شبیه‌سازی مالی
            </button>

            {simResult && (
              <div className="kpi-grid" style={{ marginTop: '0.4rem' }}>
                <div className="kpi-tile">
                  <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>ثروت پیش‌بینی‌شده در پایان افق</div>
                  <div style={{ fontWeight: 800, color: 'var(--success)', marginTop: '0.25rem' }}>
                    {fmtToman(simResult.projected_final_irt)}
                  </div>
                </div>
                <div className="kpi-tile">
                  <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>هدف استقلال مالی (25x FIRE)</div>
                  <div style={{ fontWeight: 800, color: 'var(--accent)', marginTop: '0.25rem' }}>
                    {fmtToman(simResult.fire_target_irt)}
                  </div>
                </div>
                <div className="kpi-tile">
                  <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>مبلغ هر قسط ماهانه وام</div>
                  <div style={{ fontWeight: 800, color: 'var(--warning)', marginTop: '0.25rem' }}>
                    {fmtToman(simResult.loan.monthly_installment_irt)}
                  </div>
                </div>
                <div className="kpi-tile">
                  <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>کل سود پرداختی وام</div>
                  <div style={{ fontWeight: 800, color: '#f87171', marginTop: '0.25rem' }}>
                    {fmtToman(simResult.loan.total_interest_irt)}
                  </div>
                </div>
              </div>
            )}
          </form>
        </div>
      )}
    </div>
  );
};
