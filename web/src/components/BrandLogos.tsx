import React from 'react';

export const IcarusLogo: React.FC<{ size?: number }> = ({ size = 32 }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 64 64"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    style={{ flexShrink: 0, display: 'block' }}
    aria-label="لگوی ایکاروس"
  >
    <defs>
      <linearGradient id="icBgGrad" x1="8" y1="6" x2="56" y2="58" gradientUnits="userSpaceOnUse">
        <stop offset="0%" stopColor="#1E3A8A" />
        <stop offset="55%" stopColor="#2563EB" />
        <stop offset="100%" stopColor="#0EA5E9" />
      </linearGradient>
      <linearGradient id="icSunGrad" x1="24" y1="15" x2="40" y2="31" gradientUnits="userSpaceOnUse">
        <stop offset="0%" stopColor="#FDE68A" />
        <stop offset="100%" stopColor="#F59E0B" />
      </linearGradient>
    </defs>
    <rect x="4" y="4" width="56" height="56" rx="16" fill="url(#icBgGrad)" />
    <circle cx="32" cy="22.5" r="6.5" fill="url(#icSunGrad)" />
    <path
      d="M13 26C19.5 26 24.5 29.2 28.5 34.5L32 39L35.5 34.5C39.5 29.2 44.5 26 51 26C48.8 34.2 43.2 41.2 35.2 45.2L32 46.8L28.8 45.2C20.8 41.2 15.2 34.2 13 26Z"
      fill="#FFFFFF"
    />
    <path
      d="M17.5 34.5C22.2 35.4 26.2 38 29.6 42L32 44.8L34.4 42C37.8 38 41.8 35.4 46.5 34.5C44.1 40.2 39.2 45 32 48.2C24.8 45 19.9 40.2 17.5 34.5Z"
      fill="#BAE6FD"
      fillOpacity="0.78"
    />
  </svg>
);

export const HealthDomainLogo: React.FC<{ size?: number }> = ({ size = 38 }) => (
  <svg width={size} height={size} viewBox="0 0 48 48" fill="none" style={{ flexShrink: 0 }}>
    <rect width="48" height="48" rx="13" fill="rgba(16, 185, 129, 0.16)" />
    <path
      d="M24 36.5C24 36.5 12.5 29.2 12.5 20.4C12.5 16.5 15.6 13.5 19.3 13.5C21.6 13.5 23.4 14.7 24 16.2C24.6 14.7 26.4 13.5 28.7 13.5C32.4 13.5 35.5 16.5 35.5 20.4C35.5 29.2 24 36.5 24 36.5Z"
      stroke="#10B981"
      strokeWidth="2.2"
      strokeLinejoin="round"
    />
    <path
      d="M16.5 23.5H20.5L22.4 19.5L25.4 27.2L27.5 23.5H31.5"
      stroke="#10B981"
      strokeWidth="2.2"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
);

export const FinanceDomainLogo: React.FC<{ size?: number }> = ({ size = 38 }) => (
  <svg width={size} height={size} viewBox="0 0 48 48" fill="none" style={{ flexShrink: 0 }}>
    <rect width="48" height="48" rx="13" fill="rgba(59, 130, 246, 0.16)" />
    <rect x="12" y="15" width="24" height="19" rx="4" stroke="#3B82F6" strokeWidth="2.2" />
    <path d="M12 21H36" stroke="#3B82F6" strokeWidth="2.2" />
    <circle cx="29.5" cy="27.5" r="2" fill="#3B82F6" />
    <path d="M16.5 28H22.5" stroke="#3B82F6" strokeWidth="2.2" strokeLinecap="round" />
  </svg>
);

export const ProviderLogo: React.FC<{ providerId: string; size?: number }> = ({
  providerId,
  size = 36,
}) => {
  const id = providerId.toLowerCase();

  if (id.includes('openai')) {
    return (
      <svg width={size} height={size} viewBox="0 0 40 40" fill="none" style={{ flexShrink: 0 }}>
        <rect width="40" height="40" rx="11" fill="#10A37F" fillOpacity="0.16" />
        <circle cx="20" cy="20" r="9.5" stroke="#10A37F" strokeWidth="2.1" />
        <path d="M20 10.5V29.5M11.8 15.2L28.2 24.8M28.2 15.2L11.8 24.8" stroke="#10A37F" strokeWidth="1.8" />
      </svg>
    );
  }

  if (id.includes('anthropic') || id.includes('claude')) {
    return (
      <svg width={size} height={size} viewBox="0 0 40 40" fill="none" style={{ flexShrink: 0 }}>
        <rect width="40" height="40" rx="11" fill="#D97757" fillOpacity="0.18" />
        <path
          d="M16.2 27.5L20 13.5L23.8 27.5M14.2 27.5L18.2 13.5M21.8 13.5L25.8 27.5M15.8 23.2H24.2"
          stroke="#D97757"
          strokeWidth="2.1"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    );
  }

  if (id.includes('gemini') || id.includes('google')) {
    return (
      <svg width={size} height={size} viewBox="0 0 40 40" fill="none" style={{ flexShrink: 0 }}>
        <rect width="40" height="40" rx="11" fill="#4F46E5" fillOpacity="0.16" />
        <path
          d="M20 10.5C20.9 15.8 24.2 19.1 29.5 20C24.2 20.9 20.9 24.2 20 29.5C19.1 24.2 15.8 20.9 10.5 20C15.8 19.1 19.1 15.8 20 10.5Z"
          fill="#6366F1"
        />
      </svg>
    );
  }

  if (id.includes('openrouter')) {
    return (
      <svg width={size} height={size} viewBox="0 0 40 40" fill="none" style={{ flexShrink: 0 }}>
        <rect width="40" height="40" rx="11" fill="#8B5CF6" fillOpacity="0.16" />
        <path
          d="M12 20H20L24.5 14.5H29M20 20L24.5 25.5H29"
          stroke="#8B5CF6"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx="12" cy="20" r="2.2" fill="#8B5CF6" />
        <circle cx="29" cy="14.5" r="2.2" fill="#8B5CF6" />
        <circle cx="29" cy="25.5" r="2.2" fill="#8B5CF6" />
      </svg>
    );
  }

  if (id.includes('ollama') || id.includes('local')) {
    return (
      <svg width={size} height={size} viewBox="0 0 40 40" fill="none" style={{ flexShrink: 0 }}>
        <rect width="40" height="40" rx="11" fill="#10B981" fillOpacity="0.16" />
        <rect x="12" y="13" width="16" height="14" rx="3.5" stroke="#10B981" strokeWidth="2.1" />
        <circle cx="17" cy="19.5" r="1.5" fill="#10B981" />
        <circle cx="23" cy="19.5" r="1.5" fill="#10B981" />
        <path d="M16 27V30M24 27V30" stroke="#10B981" strokeWidth="2.1" strokeLinecap="round" />
      </svg>
    );
  }

  return (
    <svg width={size} height={size} viewBox="0 0 40 40" fill="none" style={{ flexShrink: 0 }}>
      <rect width="40" height="40" rx="11" fill="#0EA5E9" fillOpacity="0.16" />
      <circle cx="20" cy="20" r="8" stroke="#0EA5E9" strokeWidth="2.2" />
      <circle cx="20" cy="20" r="3" fill="#0EA5E9" />
    </svg>
  );
};
