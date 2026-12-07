import React from 'react';
import { useLanguage } from '../../i18n/LanguageContext';

export default function LanguageToggle() {
  const { lang, setLang } = useLanguage();

  return (
    <div
      role="group"
      aria-label="Language selector"
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        background: 'rgba(255, 248, 239, 0.92)',
        border: '1px solid #e2c6a8',
        borderRadius: 999,
        padding: 2,
        gap: 2,
        boxShadow: '0 1px 4px rgba(113, 48, 15, 0.08)'
      }}
    >
      <button
        type="button"
        onClick={() => setLang('en')}
        aria-pressed={lang === 'en'}
        style={{
          padding: '3px 9px',
          borderRadius: 999,
          fontSize: 11,
          fontWeight: 700,
          lineHeight: 1.2,
          background: lang === 'en' ? '#c85a17' : 'transparent',
          color: lang === 'en' ? '#fff8ef' : '#7a5236',
          transition: 'all 0.15s ease'
        }}
      >
        EN
      </button>
      <button
        type="button"
        onClick={() => setLang('te')}
        aria-pressed={lang === 'te'}
        style={{
          padding: '3px 9px',
          borderRadius: 999,
          fontSize: 11,
          fontWeight: 700,
          lineHeight: 1.2,
          background: lang === 'te' ? '#c85a17' : 'transparent',
          color: lang === 'te' ? '#fff8ef' : '#7a5236',
          transition: 'all 0.15s ease'
        }}
      >
        తెలుగు
      </button>
    </div>
  );
}

