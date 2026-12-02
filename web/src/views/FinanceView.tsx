import React, { useCallback, useEffect, useState } from 'react';
import { ArrowLeftRight, CheckCircle2, Plus, ShieldAlert } from 'lucide-react';
import { apiJson } from '../api';

interface Props {
  onRefreshShell: () => Promise<void>;
  onNotify: (msg: string) => void;
}

type FinanceTab = 'ledger' | 'budgets_bills' | 'investments' | 'planning';

const fmtToman = (val: number) => `${Math.round(val || 0).toLocaleString('fa-IR')} تومان`;

export const FinanceView: React.FC<Props> = ({ onRefreshShell, onNotify }) => {
  const [data, setData] = useState<any | null>(null);
  const [tab, setTab] = useState<FinanceTab>('ledger');

  // Progressive disclosure toggles
  const [showTransfer, setShowTransfer] = useState(false);
  const [showNewAccount, setShowNewAccount] = useState(false);
  const [showNewBill, setShowNewBill] = useState(false);
  const [showNewInv, setShowNewInv] = useState(false);
  const [showScamCheck, setShowScamCheck] = useState(false);

  // Smart SMS / Text entry
  const [smartText, setSmartText] = useState('');

  // Account & Transfer
  const [accName, setAccName] = useState('');
  const [accCur, setAccCur] = useState('IRT');
  const [accBal, setAccBal] = useState('');
  const [trFrom, setTrFrom] = useState('');
  const [trTo, setTrTo] = useState('');
  const [trAmt, setTrAmt] = useState('');

  // Bills & Budgets
  const [billTitle, setBillTitle] = useState('');
  const [billAmt, setBillAmt] = useState('');
  const [billDue, setBillDue] = useState('');
  const [budgetCat, setBudgetCat] = useState('خوراک و سوپرمارکت');
  const [budgetLimit, setBudgetLimit] = useState('');

  // Investments, Goals & Scam Check
  const [invName, setInvName] = useState('');
  const [invSym, setInvSym] = useState('');
  const [invQty, setInvQty] = useState('');
  const [invBuy, setInvBuy] = useState('');
  const [invCur, setInvCur] = useState('');
  const [goalTitle, setGoalTitle] = useState('');
  const [goalTarget, setGoalTarget] = useState('');
  const [scamInput, setScamInput] = useState('');
  const [scamResult, setScamResult] = useState<any>(null);

  // Planning, Scenarios & Tax
  const [scenSaving, setScenSaving] = useState('20000000');
  const [scenYears, setScenYears] = useState('10');
  const [scenInf, setScenInf] = useState('32');
  const [scenData, setScenData] = useState<any>(null);
  const [taxGross, setTaxGross] = useState('750000000');
  const [taxDed, setTaxDed] = useState('120000000');

  const load = useCallback(async () => {
    const res = await apiJson<any>('/api/finance/dashboard');
    setData(res);
    if (res.accounts?.length >= 2 && !trFrom) {
      setTrFrom(res.accounts[0].id);
      setTrTo(res.accounts[1].id);
    }
    if (res.intelligence?.wealth_scenarios) {
      setScenData(res.intelligence.wealth_scenarios);
    }
  }, [trFrom]);

  useEffect(() => {
    load();
  }, [load]);

  const submitSmartSms = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!smartText.trim()) return;
    try {
      const tx = await apiJson<any>('/api/finance/transactions/smart-parse', {
        method: 'POST',
        body: JSON.stringify({ raw_text: smartText }),
      });
      setSmartText('');
      await load();
      await onRefreshShell();
      onNotify(
        `ثبت شد: ${tx.tx_type === 'income' ? 'درآمد' : 'هزینه'} در دسته «${tx.category}» (${tx.amount.toLocaleString('fa-IR')} ${tx.currency})`
      );
    } catch (err: any) {
      onNotify(`لطفاً مبلغ تراکنش را مشخص کنید.`);
    }
  };

  if (!data) {
    return (
      <div className="page-container">
        <div className="panel">در حال بارگذاری اطلاعات مالی...</div>
      </div>
    );
  }

  const s = data.summary;
  const intel = data.intelligence || {};

  return (
    <div className="page-container">
      <header className="page-header">
        <div>
          <h1 className="page-title">امور مالی و دارایی</h1>
          <p className="page-subtitle">مدیریت حساب‌ها، هزینه و درآمد، بودجه ماهانه، سرمایه‌گذاری و آینده‌نگری</p>
        </div>
        <div className="header-actions">
          <button className="btn btn-sm" onClick={() => setShowTransfer((v) => !v)}>
            <ArrowLeftRight size={14} /> انتقال بین حساب‌ها
          </button>
          <button className="btn btn-sm" onClick={() => setShowNewAccount((v) => !v)}>
            <Plus size={14} /> حساب جدید
          </button>
        </div>
      </header>

      {/* Collapsible Transfer Drawer */}
      {showTransfer && (
        <div className="panel">
          <h3 className="panel-title">انتقال وجه بین حساب‌ها (با تبدیل خودکار ارز)</h3>
          <div className="form-grid" style={{ alignItems: 'end' }}>
            <div className="field">
              <label className="field-label">از حساب</label>
              <select className="select" value={trFrom} onChange={(e) => setTrFrom(e.target.value)}>
                {data.accounts.map((a: any) => (
                  <option key={a.id} value={a.id}>
                    {a.name} ({a.currency})
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label className="field-label">به حساب</label>
              <select className="select" value={trTo} onChange={(e) => setTrTo(e.target.value)}>
                {data.accounts.map((a: any) => (
                  <option key={a.id} value={a.id}>
                    {a.name} ({a.currency})
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label className="field-label">مبلغ (به واحد حساب مبدأ)</label>
              <input className="input ltr-num" value={trAmt} onChange={(e) => setTrAmt(e.target.value)} />
            </div>
            <button
              className="btn btn-primary"
              onClick={async () => {
                if (!trAmt) return;
                await apiJson('/api/finance/transfer', {
                  method: 'POST',
                  body: JSON.stringify({
                    from_account_id: trFrom,
                    to_account_id: trTo,
                    amount: Number(trAmt),
                  }),
                });
                setTrAmt('');
                setShowTransfer(false);
                await load();
                await onRefreshShell();
                onNotify('انتقال بین حساب‌ها ثبت شد.');
              }}
            >
              ثبت انتقال
            </button>
          </div>
        </div>
      )}

      {/* Collapsible New Account Drawer */}
      {showNewAccount && (
        <div className="panel">
          <h3 className="panel-title">افزودن حساب یا کیف‌پول جدید</h3>
          <div className="form-grid" style={{ alignItems: 'end' }}>
            <div className="field">
              <label className="field-label">نام حساب</label>
              <input className="input" placeholder="مثلاً: کارت سامان" value={accName} onChange={(e) => setAccName(e.target.value)} />
            </div>
            <div className="field">
              <label className="field-label">واحد ارز</label>
              <select className="select" value={accCur} onChange={(e) => setAccCur(e.target.value)}>
                <option value="IRT">تومان (IRT)</option>
                <option value="USD">دلار (USD)</option>
                <option value="USDT">تتر (USDT)</option>
              </select>
            </div>
            <div className="field">
              <label className="field-label">موجودی فعلی</label>
              <input className="input ltr-num" value={accBal} onChange={(e) => setAccBal(e.target.value)} />
            </div>
            <button
              className="btn btn-primary"
              onClick={async () => {
                if (!accName.trim()) return;
                await apiJson('/api/finance/accounts', {
                  method: 'POST',
                  body: JSON.stringify({
                    name: accName,
                    account_type: accCur === 'IRT' ? 'card' : 'crypto_fx',
                    currency: accCur,
                    balance: Number(accBal || 0),
                  }),
                });
                setAccName('');
                setAccBal('');
                setShowNewAccount(false);
                await load();
                onNotify('حساب جدید اضافه شد.');
              }}
            >
              ایجاد حساب
            </button>
          </div>
        </div>
      )}

      {/* 4 Clean Sub-Tabs */}
      <div className="seg-tabs">
        <button className={`seg-tab ${tab === 'ledger' ? 'active' : ''}`} onClick={() => setTab('ledger')}>
          حساب‌ها و تراکنش‌ها
        </button>
        <button className={`seg-tab ${tab === 'budgets_bills' ? 'active' : ''}`} onClick={() => setTab('budgets_bills')}>
          بودجه و سررسیدها
        </button>
        <button className={`seg-tab ${tab === 'investments' ? 'active' : ''}`} onClick={() => setTab('investments')}>
          سرمایه‌گذاری و اهداف
        </button>
        <button className={`seg-tab ${tab === 'planning' ? 'active' : ''}`} onClick={() => setTab('planning')}>
          وام، مالیات و آینده‌نگری
        </button>
      </div>

      {/* TAB 1: Accounts & Transactions */}
      {tab === 'ledger' && (
        <>
          <div className="stat-grid">
            <div className="stat-card">
              <span className="stat-label">خالص دارایی‌ها</span>
              <div className="stat-value">{fmtToman(s.net_worth_irt)}</div>
              <span className="stat-hint">نمره سلامت مالی: {s.financial_health_score} از ۱۰۰</span>
            </div>

            <div className="stat-card">
              <span className="stat-label">درآمد ۳۰ روز گذشته</span>
              <div className="stat-value" style={{ color: 'var(--emerald)' }}>
                {fmtToman(s.month_income_irt)}
              </div>
              <span className="stat-hint">نرخ پس‌انداز: {s.savings_rate_pct}٪</span>
            </div>

            <div className="stat-card">
              <span className="stat-label">هزینه ۳۰ روز گذشته</span>
              <div className="stat-value">{fmtToman(s.month_expense_irt)}</div>
              <span className="stat-hint">جریان نقد خالص: {fmtToman(s.month_net_cashflow_irt)}</span>
            </div>

            <div className="stat-card">
              <span className="stat-label">ذخیره اضطراری در دسترس</span>
              <div className="stat-value" style={{ color: 'var(--accent)' }}>
                {s.runway_months} ماه
              </div>
              <span className="stat-hint">نقدینگی آزاد: {fmtToman(s.liquid_assets_irt)}</span>
            </div>
          </div>

          {/* Clean Smart SMS / Natural Text Bar */}
          <form onSubmit={submitSmartSms} className="panel" style={{ padding: '0.95rem 1.15rem' }}>
            <div style={{ display: 'flex', gap: '0.6rem', alignItems: 'center' }}>
              <input
                className="input"
                placeholder="ثبت با متن ساده یا پیامک بانکی (مثلاً: خرید سوپرمارکت ۸۵۰ هزار تومان | برداشت: 4,500,000 ریال رستوران)..."
                value={smartText}
                onChange={(e) => setSmartText(e.target.value)}
              />
              <button type="submit" className="btn btn-primary">
                ثبت تراکنش
              </button>
            </div>
          </form>

          {/* Accounts + Recent Transactions */}
          <div className="grid-2">
            <div className="panel">
              <h3 className="panel-title">موجودی حساب‌ها</h3>
              <div className="list-stack">
                {data.accounts.map((acc: any) => (
                  <div key={acc.id} className="list-row">
                    <div>
                      <div style={{ fontWeight: 600 }}>{acc.name}</div>
                      <span className="stat-hint">معادل تومانی: {fmtToman(acc.balance_irt)}</span>
                    </div>
                    <strong className="ltr-num">
                      {acc.balance.toLocaleString()} {acc.currency}
                    </strong>
                  </div>
                ))}
              </div>
            </div>

            <div className="panel">
              <h3 className="panel-title">آخرین تراکنش‌ها</h3>
              <div className="list-stack">
                {data.transactions.slice(0, 8).map((tx: any) => (
                  <div key={tx.id} className="list-row">
                    <div>
                      <div style={{ fontWeight: 600 }}>{tx.title}</div>
                      <span className="stat-hint">
                        {tx.category} • {tx.tx_date}
                      </span>
                    </div>
                    <strong style={{ color: tx.tx_type === 'income' ? 'var(--emerald)' : 'var(--text-primary)' }}>
                      {tx.tx_type === 'income' ? '+' : '-'}
                      {fmtToman(tx.amount_irt || tx.amount)}
                    </strong>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}

      {/* TAB 2: Budgets & Bills */}
      {tab === 'budgets_bills' && (
        <div className="grid-2">
          <div className="panel">
            <h3 className="panel-title">بودجه ماهانه دسته‌ها</h3>
            <div className="list-stack">
              {data.budgets.map((b: any) => (
                <div key={b.category} className="panel-subtle" style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <strong>{b.category}</strong>
                    <span className={`pill ${b.state === 'over' ? 'pill-red' : b.state === 'warn' ? 'pill-amber' : 'pill-green'}`}>
                      {b.usage_pct}٪ مصرف‌شده
                    </span>
                  </div>
                  <div className="progress-track">
                    <div
                      className="progress-fill"
                      style={{
                        width: `${Math.min(100, b.usage_pct)}%`,
                        background: b.state === 'over' ? 'var(--rose)' : b.state === 'warn' ? 'var(--amber)' : 'var(--accent)',
                      }}
                    />
                  </div>
                  <div className="stat-hint" style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span>هزینه‌شده: {fmtToman(b.spent_irt)}</span>
                    <span>سقف: {fmtToman(b.limit_irt)}</span>
                  </div>
                </div>
              ))}
            </div>

            <div style={{ display: 'flex', gap: '0.45rem', marginTop: '0.3rem' }}>
              <input className="input" placeholder="نام دسته" value={budgetCat} onChange={(e) => setBudgetCat(e.target.value)} />
              <input className="input ltr-num" placeholder="سقف جدید (تومان)" value={budgetLimit} onChange={(e) => setBudgetLimit(e.target.value)} />
              <button
                className="btn btn-sm btn-primary"
                onClick={async () => {
                  if (!budgetLimit) return;
                  await apiJson('/api/finance/budgets', {
                    method: 'POST',
                    body: JSON.stringify({ category: budgetCat, monthly_limit_irt: Number(budgetLimit) }),
                  });
                  setBudgetLimit('');
                  await load();
                  onNotify('سقف بودجه بروزرسانی شد.');
                }}
              >
                تنظیم
              </button>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <h3 className="panel-title">قبوض، اقساط و مطالبات پیش‌رو</h3>
              <button className="btn btn-sm" onClick={() => setShowNewBill((s) => !s)}>
                <Plus size={14} /> افزودن سررسید
              </button>
            </div>

            {showNewBill && (
              <div className="panel-subtle" style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                <input className="input" placeholder="عنوان (مثلاً: قسط وام مسکن)" value={billTitle} onChange={(e) => setBillTitle(e.target.value)} />
                <div style={{ display: 'flex', gap: '0.4rem' }}>
                  <input className="input ltr-num" placeholder="مبلغ (تومان)" value={billAmt} onChange={(e) => setBillAmt(e.target.value)} />
                  <input type="date" className="input ltr-num" value={billDue} onChange={(e) => setBillDue(e.target.value)} />
                  <button
                    className="btn btn-primary"
                    onClick={async () => {
                      if (!billTitle || !billAmt || !billDue) return;
                      await apiJson('/api/finance/bills', {
                        method: 'POST',
                        body: JSON.stringify({
                          kind: 'installment',
                          title: billTitle,
                          amount_irt: Number(billAmt),
                          due_date: billDue,
                        }),
                      });
                      setBillTitle('');
                      setBillAmt('');
                      setShowNewBill(false);
                      await load();
                    }}
                  >
                    ثبت
                  </button>
                </div>
              </div>
            )}

            <div className="list-stack">
              {data.bills_and_debts.map((b: any) => (
                <div key={b.id} className="list-row">
                  <div>
                    <div style={{ fontWeight: 600 }}>{b.title}</div>
                    <span className="stat-hint">
                      سررسید: {b.due_date} • {fmtToman(b.amount_irt)}
                    </span>
                  </div>
                  {b.status === 'pending' ? (
                    <button
                      className="btn btn-sm btn-emerald"
                      onClick={async () => {
                        await apiJson(`/api/finance/bills/${b.id}/settle`, { method: 'POST' });
                        await load();
                        onNotify('پرداخت ثبت و تسویه شد.');
                      }}
                    >
                      <CheckCircle2 size={14} /> تسویه شد
                    </button>
                  ) : (
                    <span className="pill pill-green">پرداخت‌شده</span>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: Investments, Goals & Anti-Scam Check */}
      {tab === 'investments' && (
        <>
          <div className="grid-2">
            <div className="panel">
              <div className="panel-header">
                <div>
                  <h3 className="panel-title">سبد سرمایه‌گذاری</h3>
                  <p className="panel-desc">ارزش کل بازار: {fmtToman(s.investments_market_irt)}</p>
                </div>
                <button className="btn btn-sm" onClick={() => setShowNewInv((s) => !s)}>
                  <Plus size={14} /> دارایی جدید
                </button>
              </div>

              {showNewInv && (
                <div className="panel-subtle">
                  <div className="form-grid" style={{ alignItems: 'end' }}>
                    <input className="input ltr-num" placeholder="نماد (GOLD18)" value={invSym} onChange={(e) => setInvSym(e.target.value)} />
                    <input className="input" placeholder="نام دارایی" value={invName} onChange={(e) => setInvName(e.target.value)} />
                    <input className="input ltr-num" placeholder="تعداد/مقدار" value={invQty} onChange={(e) => setInvQty(e.target.value)} />
                    <input className="input ltr-num" placeholder="قیمت خرید" value={invBuy} onChange={(e) => setInvBuy(e.target.value)} />
                    <input className="input ltr-num" placeholder="قیمت روز" value={invCur} onChange={(e) => setInvCur(e.target.value)} />
                    <button
                      className="btn btn-primary"
                      onClick={async () => {
                        if (!invSym || !invName || !invQty) return;
                        await apiJson('/api/finance/investments', {
                          method: 'POST',
                          body: JSON.stringify({
                            symbol: invSym,
                            name: invName,
                            asset_class: 'gold',
                            quantity: Number(invQty),
                            avg_buy_price_irt: Number(invBuy),
                            current_price_irt: Number(invCur),
                          }),
                        });
                        setShowNewInv(false);
                        await load();
                      }}
                    >
                      افزودن
                    </button>
                  </div>
                </div>
              )}

              <div className="list-stack">
                {data.investments.map((inv: any) => (
                  <div key={inv.id} className="list-row">
                    <div>
                      <div style={{ fontWeight: 600 }}>{inv.name}</div>
                      <span className="stat-hint">ارزش روز: {fmtToman(inv.market_value_irt)}</span>
                    </div>
                    <span className={`pill ${inv.pnl_irt >= 0 ? 'pill-green' : 'pill-red'} ltr-num`}>
                      {inv.pnl_pct >= 0 ? '+' : ''}
                      {inv.pnl_pct}%
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="panel">
              <h3 className="panel-title">اهداف پس‌انداز</h3>
              <div className="list-stack">
                {data.goals.map((g: any) => (
                  <div key={g.id} className="panel-subtle" style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <strong>{g.title}</strong>
                      <span className="pill pill-blue">{g.progress_pct}٪</span>
                    </div>
                    <div className="progress-track">
                      <div className="progress-fill" style={{ width: `${g.progress_pct}%`, background: 'var(--emerald)' }} />
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span className="stat-hint">
                        {fmtToman(g.current_amount_irt)} از {fmtToman(g.target_amount_irt)}
                      </span>
                      <button
                        className="btn btn-sm"
                        onClick={async () => {
                          await apiJson(`/api/finance/goals/${g.id}/contribute`, {
                            method: 'POST',
                            body: JSON.stringify({ add_amount_irt: 5_000_000 }),
                          });
                          await load();
                          onNotify('۵ میلیون تومان به هدف پس‌انداز اضافه شد.');
                        }}
                      >
                        +۵ میلیون واریز
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              <div style={{ display: 'flex', gap: '0.45rem', marginTop: '0.3rem' }}>
                <input className="input" placeholder="عنوان هدف جدید" value={goalTitle} onChange={(e) => setGoalTitle(e.target.value)} />
                <input className="input ltr-num" placeholder="مبلغ هدف (تومان)" value={goalTarget} onChange={(e) => setGoalTarget(e.target.value)} />
                <button
                  className="btn btn-sm btn-primary"
                  onClick={async () => {
                    if (!goalTitle || !goalTarget) return;
                    await apiJson('/api/finance/goals', {
                      method: 'POST',
                      body: JSON.stringify({ title: goalTitle, target_amount_irt: Number(goalTarget) }),
                    });
                    setGoalTitle('');
                    setGoalTarget('');
                    await load();
                  }}
                >
                  ایجاد
                </button>
              </div>
            </div>
          </div>

          {/* Practical Anti-Scam Checker */}
          <div className="panel">
            <div className="panel-header">
              <div>
                <h3 className="panel-title">بررسی امنیت پیشنهاد مالی یا پیامک مشکوک</h3>
                <p className="panel-desc">تشخیص وعده‌های سود تضمینی غیرواقعی، طرح‌های پانزی و لینک‌های فیشینگ</p>
              </div>
              <button className="btn btn-sm" onClick={() => setShowScamCheck((s) => !s)}>
                <ShieldAlert size={14} /> {showScamCheck ? 'بستن' : 'بررسی پیام مشکوک'}
              </button>
            </div>

            {showScamCheck && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                <div style={{ display: 'flex', gap: '0.5rem' }}>
                  <input
                    className="input"
                    placeholder="متن پیامک یا پیشنهاد سرمایه‌گذاری را وارد کنید..."
                    value={scamInput}
                    onChange={(e) => setScamInput(e.target.value)}
                  />
                  <button
                    className="btn btn-primary"
                    onClick={async () => {
                      const res = await apiJson<any>('/api/finance/fraud-check', {
                        method: 'POST',
                        body: JSON.stringify({ offer_text: scamInput }),
                      });
                      setScamResult(res);
                    }}
                  >
                    بررسی
                  </button>
                </div>
                {scamResult && (
                  <div className="panel-subtle">
                    <strong>{scamResult.verdict}</strong>
                    {(scamResult.red_flags || []).map((rf: string, idx: number) => (
                      <div key={idx} className="stat-hint" style={{ color: 'var(--rose)', marginTop: '0.25rem' }}>
                        • {rf}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </>
      )}

      {/* TAB 4: Loans, Tax, Stress Resilience & Real Purchasing Power */}
      {tab === 'planning' && (
        <>
          <div className="panel">
            <div className="panel-header">
              <div>
                <h3 className="panel-title">چشم‌انداز قدرت خرید واقعی با احتساب تورم</h3>
                <p className="panel-desc">محاسبه ارزش واقعی پس‌انداز به پول امروز در ۳ سناریوی مختلف</p>
              </div>
            </div>
            <div className="form-grid" style={{ alignItems: 'end' }}>
              <div className="field">
                <label className="field-label">پس‌انداز ماهانه (تومان)</label>
                <input className="input ltr-num" value={scenSaving} onChange={(e) => setScenSaving(e.target.value)} />
              </div>
              <div className="field">
                <label className="field-label">افق زمانی (سال)</label>
                <input className="input ltr-num" value={scenYears} onChange={(e) => setScenYears(e.target.value)} />
              </div>
              <div className="field">
                <label className="field-label">تورم سالانه مفروض (%)</label>
                <input className="input ltr-num" value={scenInf} onChange={(e) => setScenInf(e.target.value)} />
              </div>
              <button
                className="btn btn-primary"
                onClick={async () => {
                  const res = await apiJson<any>('/api/finance/scenarios', {
                    method: 'POST',
                    body: JSON.stringify({
                      monthly_saving_irt: Number(scenSaving),
                      monthly_expense_today_irt: Math.max(15_000_000, s.month_expense_irt),
                      years: Number(scenYears),
                      inflation_pct: Number(scenInf),
                    }),
                  });
                  setScenData(res);
                }}
              >
                بروزرسانی شبیه‌سازی
              </button>
            </div>

            {scenData?.scenarios && (
              <div className="stat-grid">
                {(['worst_case', 'base_case', 'best_case'] as const).map((k) => {
                  const sc = scenData.scenarios[k];
                  return (
                    <div key={k} className="stat-card">
                      <span className="stat-label">{sc.label}</span>
                      <div className="stat-value" style={{ fontSize: '1.12rem' }}>
                        {fmtToman(sc.future_real_purchasing_power_irt)}
                      </div>
                      <span className="stat-hint">
                        ارزش واقعی به پول امروز • پوشش بازنشستگی: {sc.fire_readiness_pct}٪
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          <div className="grid-2">
            {/* Debt Strategy Summary */}
            <div className="panel">
              <h3 className="panel-title">مدیریت وام‌ها و ترتیب بهینه تسویه</h3>
              {intel.debt_strategies?.liabilities?.length > 0 ? (
                <>
                  <p className="panel-desc">{intel.debt_strategies.recommendation}</p>
                  <div className="list-stack">
                    {intel.debt_strategies.liabilities.map((lb: any) => (
                      <div key={lb.id} className="list-row">
                        <div>
                          <div style={{ fontWeight: 600 }}>{lb.title}</div>
                          <span className="stat-hint">
                            نرخ سود: {lb.annual_interest_rate_pct}٪ • قسط ماهانه: {fmtToman(lb.minimum_payment_irt)}
                          </span>
                        </div>
                        <strong>{fmtToman(lb.principal_balance_irt)}</strong>
                      </div>
                    ))}
                  </div>
                </>
              ) : (
                <div className="empty-state">وام فعالی ثبت نشده است.</div>
              )}
            </div>

            {/* Tax & Emergency Resilience */}
            <div className="panel">
              <h3 className="panel-title">برآورد مالیات سالانه و تاب‌آوری اضطراری</h3>
              <div className="form-grid" style={{ alignItems: 'end' }}>
                <div className="field">
                  <label className="field-label">درآمد ناخالص سال (تومان)</label>
                  <input className="input ltr-num" value={taxGross} onChange={(e) => setTaxGross(e.target.value)} />
                </div>
                <div className="field">
                  <label className="field-label">هزینه‌های کاری قابل‌کسر</label>
                  <input className="input ltr-num" value={taxDed} onChange={(e) => setTaxDed(e.target.value)} />
                </div>
                <button
                  className="btn btn-sm btn-primary"
                  onClick={async () => {
                    await apiJson('/api/finance/tax', {
                      method: 'POST',
                      body: JSON.stringify({
                        gross_amount_irt: Number(taxGross),
                        deductible_amount_irt: Number(taxDed),
                      }),
                    });
                    await load();
                    onNotify('برآورد اولیه مالیاتی محاسبه شد.');
                  }}
                >
                  محاسبه
                </button>
              </div>
              {(intel.tax_and_insurance?.tax_records || []).slice(0, 2).map((tr: any) => (
                <div key={tr.id} className="list-row">
                  <span>برآورد مالیات سال {tr.tax_year}</span>
                  <strong>{fmtToman(tr.estimated_tax_irt)}</strong>
                </div>
              ))}
              <div className="stat-hint">
                نسبت اقساط به درآمد ماهانه: <strong>{intel.risk_and_stress?.dti_pct || 0}٪</strong> ({intel.risk_and_stress?.dti_status})
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
