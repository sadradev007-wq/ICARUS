import React, { useState } from 'react';
import { ShieldAlert } from 'lucide-react';
import { apiJson } from '../api';
import { ApprovalItem } from '../types';

interface Props {
  approval: ApprovalItem | null;
  onClose: () => void;
  onCompleted: () => void;
}

export const RedZoneModal: React.FC<Props> = ({ approval, onClose, onCompleted }) => {
  const [step, setStep] = useState<number>(approval?.steps_confirmed || 0);
  const [tokenInput, setTokenInput] = useState('');
  const [error, setError] = useState('');

  if (!approval) return null;

  const handleStep1 = async () => {
    setError('');
    try {
      const res = await apiJson<ApprovalItem>(`/api/security/approvals/${approval.id}/confirm`, {
        method: 'POST',
        body: JSON.stringify({ decision: 'approve' }),
      });
      setStep(res.steps_confirmed);
      if (res.status === 'approved') {
        onCompleted();
        onClose();
      }
    } catch (e: any) {
      setError(e.message);
    }
  };

  const handleStep2 = async () => {
    setError('');
    try {
      await apiJson(`/api/security/approvals/${approval.id}/confirm`, {
        method: 'POST',
        body: JSON.stringify({
          decision: 'approve',
          challenge_token: tokenInput || approval.challenge_token,
        }),
      });
      onCompleted();
      onClose();
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', color: '#f87171', marginBottom: '0.75rem' }}>
          <ShieldAlert size={24} />
          <h3 style={{ margin: 0, fontSize: '1.05rem' }}>تأیید دو مرحله‌ای عملیات سطح قرمز (Red-Zone Gate)</h3>
        </div>

        <div className="card-elevated" style={{ marginBottom: '0.9rem' }}>
          <div style={{ fontWeight: 700, marginBottom: '0.35rem' }}>{approval.title}</div>
          <div style={{ fontSize: '0.83rem', color: 'var(--text-muted)', lineHeight: 1.6 }}>{approval.risk_summary}</div>
        </div>

        {step === 0 ? (
          <div>
            <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
              گام ۱ از ۲: لطفاً ریسک بالا را مطالعه کرده و در صورت اطمینان از صحت عملیات، وارد گام تأیید نهایی شوید.
            </p>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '1rem' }}>
              <button className="btn" onClick={onClose}>
                انصراف
              </button>
              <button className="btn btn-danger" onClick={handleStep1}>
                گام اول: متوجه ریسک هستم، ادامه بده
              </button>
            </div>
          </div>
        ) : (
          <div>
            <p style={{ fontSize: '0.84rem' }}>
              گام ۲ از ۲: برای باز کردن قفل نهایی، کد چالش امنیتی{' '}
              <code className="ltr-code" style={{ background: 'rgba(239,68,68,0.2)', padding: '2px 6px', borderRadius: 4 }}>
                {approval.challenge_token}
              </code>{' '}
              را تأیید نمایید:
            </p>
            <input
              className="input ltr-code"
              placeholder={approval.challenge_token || 'CHALLENGE'}
              value={tokenInput}
              onChange={(e) => setTokenInput(e.target.value)}
            />
            {error && <div style={{ color: '#f87171', fontSize: '0.8rem', marginTop: '0.4rem' }}>{error}</div>}
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '1rem' }}>
              <button className="btn" onClick={onClose}>
                بستن
              </button>
              <button className="btn btn-primary" onClick={handleStep2}>
                تأیید نهایی و صدور مجوز سطح قرمز
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
