import React from 'react';
import { ArrowLeft, MoreHorizontal } from 'lucide-react';

export default function ChatHeader({
  currentTextType,
  onSelectTextType,
  onBack,
  onOpenHistoryDrawer
}) {
  const scriptures = [
    { id: 'GITA', label: 'Bhagavad Gita' },
    { id: 'RAMAYANA', label: 'Ramayana' },
    { id: 'MAHABHARATA', label: 'Mahabharata' }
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
            alt="Dharmadeva"
            className="dd-avatar"
          />
          <div className="dd-chat-title-wrap">
            <h2>Dharmadeva</h2>
            <p>Your Dharma Companion</p>
          </div>
        </div>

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

