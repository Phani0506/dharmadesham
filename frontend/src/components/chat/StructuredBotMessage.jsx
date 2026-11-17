import React from 'react';
import { BookOpen, CheckSquare, Bookmark } from 'lucide-react';
import { LotusEmblem } from '../common/Icons';

export default function StructuredBotMessage({
  message,
  isSaved,
  onOpenContextModal,
  onToggleBookmark
}) {
  const { structured, content, isDemo, demoLabel, groundingStatus } = message;

  return (
    <div className="dd-msg-bot">
      <div className="dd-bot-lotus-badge" aria-hidden="true">
        <LotusEmblem size={17} color="#fff8ef" />
      </div>

      <div className="dd-bot-body">
        {/* Explicit Demo / Grounding Badge — Never fabricates backend validation */}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: isDemo || groundingStatus ? 6 : 0 }}>
          {isDemo && (
            <span className="dd-demo-badge">
              {demoLabel || 'DEMO SAMPLE'}
            </span>
          )}
          {!isDemo && groundingStatus && (
            <span
              className="dd-demo-badge"
              style={{ background: '#dcfce7', color: '#166534', borderColor: '#86efac' }}
            >
              Backend Grounding: {groundingStatus}
            </span>
          )}
        </div>

        {/* Summary or Plain Backend Answer */}
        <p style={{ margin: 0, whiteSpace: 'pre-wrap' }}>
          {structured?.summary || content}
        </p>

        {/* Canonical Verse Citation Block (Screen 2 Mockup) */}
        {structured?.citation && (
          <div className="dd-verse-box">
            <div className="dd-wisdom-quote" style={{ fontSize: 22 }}>“</div>
            {structured.citation.sanskrit && (
              <div className="dd-verse-sanskrit">
                {structured.citation.sanskrit}
              </div>
            )}
            {structured.citation.reference && (
              <span className="dd-verse-ref">
                {structured.citation.reference}
              </span>
            )}
            {structured.citation.translation && (
              <div className="dd-verse-translation">
                {structured.citation.translation}
              </div>
            )}
          </div>
        )}

        {/* Practical Guidance Section ("How to apply this today:") */}
        {structured?.applicationSteps && structured.applicationSteps.length > 0 && (
          <div className="dd-apply-section">
            <h4>{structured.applicationTitle || 'How to apply this today:'}</h4>
            <ul className="dd-apply-list">
              {structured.applicationSteps.map((step, i) => (
                <li key={i}>
                  <span className="dd-apply-dot" />
                  <span>{step}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Action Chips Row (Read full context, Related verses, Bookmark) */}
        <div className="dd-msg-actions">
          {structured?.citation && (
            <>
              <button
                type="button"
                className="dd-action-chip"
                onClick={() => onOpenContextModal(structured.citation, 'context', isDemo)}
              >
                <BookOpen size={13} color="#b84c0c" />
                <span>Read full context</span>
              </button>

              <button
                type="button"
                className="dd-action-chip"
                onClick={() => onOpenContextModal(structured.citation, 'related', isDemo)}
              >
                <CheckSquare size={13} color="#b84c0c" />
                <span>Related verses</span>
              </button>
            </>
          )}

          <button
            type="button"
            className={`dd-bookmark-chip ${isSaved ? 'saved' : ''}`}
            aria-label={isSaved ? 'Bookmarked' : 'Bookmark this answer'}
            onClick={() => onToggleBookmark(message)}
          >
            <Bookmark size={14} fill={isSaved ? 'currentColor' : 'none'} />
          </button>
        </div>
      </div>
    </div>
  );
}

