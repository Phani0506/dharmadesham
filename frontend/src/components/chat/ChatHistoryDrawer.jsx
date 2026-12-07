import React from 'react';
import { X, MessageSquare, PlusCircle, Sparkles } from 'lucide-react';
import { useLanguage } from '../../i18n/LanguageContext';

export default function ChatHistoryDrawer({
  isOpen,
  onClose,
  chatHistory,
  currentChatId,
  onSelectChat,
  onStartNewChat,
  onLoadDemoThread
}) {
  const { t } = useLanguage();
  if (!isOpen) return null;

  return (
    <div className="dd-modal-backdrop" onClick={onClose}>
      <div className="dd-modal-sheet" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
          <h3 style={{ fontFamily: 'var(--font-serif)', fontSize: 18 }}>{t.conversationsTitle}</h3>
          <button type="button" className="dd-icon-btn" onClick={onClose} aria-label="Close drawer">
            <X size={16} />
          </button>
        </div>

        {/* New Chat Creation Buttons */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 6, marginBottom: 12 }}>
          <button
            type="button"
            className="dd-action-chip"
            style={{ justifyContent: 'center', padding: '8px 6px' }}
            onClick={() => onStartNewChat('GITA')}
          >
            <PlusCircle size={13} /> {t.newGitaChat}
          </button>
          <button
            type="button"
            className="dd-action-chip"
            style={{ justifyContent: 'center', padding: '8px 6px' }}
            onClick={() => onStartNewChat('RAMAYANA')}
          >
            <PlusCircle size={13} /> {t.newRamayanaChat}
          </button>
          <button
            type="button"
            className="dd-action-chip"
            style={{ justifyContent: 'center', padding: '8px 6px' }}
            onClick={() => onStartNewChat('MAHABHARATA')}
          >
            <PlusCircle size={13} /> {t.newMahabharataChat}
          </button>
        </div>

        <button
          type="button"
          className="dd-primary-btn"
          style={{ marginBottom: 14, padding: '10px 14px', fontSize: 11.5 }}
          onClick={onLoadDemoThread}
        >
          <Sparkles size={14} /> {t.viewDemoThread}
        </button>

        <h4 style={{ fontSize: 12, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: 0.4, marginBottom: 8 }}>
          {t.savedSessionsTitle} ({chatHistory.length})
        </h4>

        {chatHistory.length === 0 ? (
          <p style={{ fontSize: 12, color: 'var(--muted)', padding: '8px 0' }}>
            {t.noSavedSessions}
          </p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: 240, overflowY: 'auto' }}>
            {chatHistory.map((chat) => (
              <button
                key={chat.id}
                type="button"
                onClick={() => onSelectChat(chat.id)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                  padding: '9px 11px',
                  borderRadius: 11,
                  background: chat.id === currentChatId ? '#f3dfc9' : '#fff9f2',
                  border: '1px solid #ead4bd',
                  textAlign: 'left',
                  fontSize: 12
                }}
              >
                <MessageSquare size={14} color="#9c4114" />
                <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  [{chat.text_type || 'GITA'}] {chat.title || 'Conversation'}
                </span>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

