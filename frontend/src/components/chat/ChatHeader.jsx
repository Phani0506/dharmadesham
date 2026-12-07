import React from 'react';
import { ArrowLeft, MoreHorizontal } from 'lucide-react';
import LanguageToggle from '../common/LanguageToggle';
import { useLanguage } from '../../i18n/LanguageContext';

export default function ChatHeader({
  currentTextType,
  onSelectTextType,
  onBack,
  onOpenHistoryDrawer
}) {
  const { t } = useLanguage();
  const scriptures = [
    { id: 'GITA', label: t.scriptureGita },
    { id: 'RAMAYANA', label: t.scriptureRamayana },
    { id: 'MAHABHARATA', label: t.scriptureMahabharata }
  ];

  return (
    <div>
      <div className="dd-chat-topbar">
        <button
          type="button"
          className="dd-icon-btn"
          aria-label="Back to Home"
          onClick={onBack}
          style={{ border: 'none', background: 'transparent', boxShadow: 'none' }}
        >
          <ArrowLeft size={20} strokeWidth={2.2} />
        </button>

        <div className="dd-chat-identity">
          <img
            src="/assets/dharmadeva-avatar.jpg"
            alt={t.companionName}
            className="dd-avatar"
          />
          <div className="dd-chat-title-wrap">
            <h2>{t.companionName}</h2>
            <p>{t.companionSub}</p>
          </div>
        </div>

        <div style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
          <LanguageToggle />
          <button
            type="button"
            className="dd-icon-btn"
            aria-label="Chat history and options"
            onClick={onOpenHistoryDrawer}
            style={{ border: 'none', background: 'transparent', boxShadow: 'none' }}
          >
            <MoreHorizontal size={20} />
          </button>
        </div>
      </div>

      {/* Active Scripture Context Selector (Preserves Backend text_type parameter) */}
      <div className="dd-scripture-selector" role="tablist" aria-label="Scripture context">
        {scriptures.map((sc) => (
          <button
            key={sc.id}
            type="button"
            role="tab"
            aria-selected={currentTextType === sc.id}
            className={`dd-scripture-chip ${currentTextType === sc.id ? 'active' : ''}`}
            onClick={() => onSelectTextType(sc.id)}
          >
            {sc.label}
          </button>
        ))}
      </div>
    </div>
  );
}

