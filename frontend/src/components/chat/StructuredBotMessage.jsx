import React from 'react';
import { BookOpen, CheckSquare, Bookmark } from 'lucide-react';
import { LotusEmblem } from '../common/Icons';
import { useLanguage } from '../../i18n/LanguageContext';

const GROUNDING_BADGE_STYLES = {
  supported: {
    label: 'Supported',
    style: { background: '#dcfce7', color: '#166534', borderColor: '#86efac' }
  },
  limited_evidence: {
    label: 'Limited Evidence',
    style: { background: '#fef3c7', color: '#92400e', borderColor: '#fcd34d' }
  },
  insufficient_evidence: {
    label: 'Insufficient Evidence',
    style: { background: '#fee2e2', color: '#991b1b', borderColor: '#fca5a5' }
  }
};

export default function StructuredBotMessage({
  message,
  isSaved,
  onOpenContextModal,
  onToggleBookmark
}) {
  const { t } = useLanguage();
  const { structured, content, isDemo, demoLabel, groundingStatus } = message;
  const localizedGroundingLabel =
    groundingStatus === 'supported'
      ? t.groundingSupported
      : groundingStatus === 'limited_evidence'
      ? t.groundingLimited
      : groundingStatus === 'insufficient_evidence'
      ? t.groundingInsufficient
      : groundingStatus;
  const badgeConfig = groundingStatus
    ? {
        ...(GROUNDING_BADGE_STYLES[groundingStatus] || {
          style: { background: '#f3f4f6', color: '#374151', borderColor: '#d1d5db' }
        }),
        label: localizedGroundingLabel
      }
    : null;

  return (
    <div className="dd-msg-bot">
      <div className="dd-bot-lotus-badge" aria-hidden="true">
        <LotusEmblem size={17} color="#fff8ef" />
      </div>

      <div className="dd-bot-body">
        {/* Explicit Demo / Grounding Badge — Never fabricates backend validation */}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: isDemo || badgeConfig ? 6 : 0 }}>
          {isDemo && (
            <span className="dd-demo-badge">
              {demoLabel || t.demoSampleBadge}
            </span>
          )}
          {!isDemo && badgeConfig && (
            <span
              className="dd-demo-badge"
              data-grounding-status={groundingStatus}
              style={badgeConfig.style}
            >
              {t.groundingPrefix}: {badgeConfig.label}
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
            {(structured.citation.translationProvenanceLabel || structured.citation.sanskritProvenanceLabel) && (
              <div
                style={{
                  marginTop: 8,
                  paddingTop: 6,
                  borderTop: '1px dashed #e6cdb2',
                  fontSize: 10.5,
                  color: '#7a5a43',
                  lineHeight: 1.4
                }}
              >
                {[
                  structured.citation.translationProvenanceLabel,
                  structured.citation.sanskritProvenanceLabel
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </div>
            )}
          </div>
        )}

        {/* Practical Guidance Section ("How to apply this today:") */}
        {structured?.applicationSteps && structured.applicationSteps.length > 0 && (
          <div className="dd-apply-section">
            <h4>{t.howToApplyToday}</h4>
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
                <span>{t.readFullContext}</span>
              </button>

              <button
                type="button"
                className="dd-action-chip"
                onClick={() => onOpenContextModal(structured.citation, 'related', isDemo)}
              >
                <CheckSquare size={13} color="#b84c0c" />
                <span>{t.relatedVerses}</span>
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

