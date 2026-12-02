import React from 'react';
import { X } from 'lucide-react';

export default function VerseContextModal({ modalData, onClose }) {
  if (!modalData) return null;

  const { citation, mode, isDemo } = modalData;

  return (
    <div className="dd-modal-backdrop" onClick={onClose}>
      <div className="dd-modal-sheet" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
          <div>
            {isDemo && <span className="dd-demo-badge" style={{ marginBottom: 4 }}>DEMO SAMPLE</span>}
            <h3 style={{ fontFamily: 'var(--font-serif)', fontSize: 18 }}>
              {mode === 'related' ? 'Related Scriptural Verses' : citation.reference || 'Scriptural Context'}
            </h3>
          </div>
          <button type="button" className="dd-icon-btn" onClick={onClose} aria-label="Close modal">
            <X size={16} />
          </button>
        </div>

        {mode === 'context' ? (
          <div>
            <div className="dd-verse-box" style={{ marginTop: 4 }}>
              <div className="dd-verse-sanskrit">{citation.sanskrit}</div>
              <span className="dd-verse-ref">{citation.reference}</span>
              <div className="dd-verse-translation">{citation.translation}</div>
              {(citation.translationProvenanceLabel || citation.sanskritProvenanceLabel) && (
                <div style={{ marginTop: 8, paddingTop: 6, borderTop: '1px dashed #e6cdb2', fontSize: 10.5, color: '#7a5a43' }}>
                  {[citation.translationProvenanceLabel, citation.sanskritProvenanceLabel]
                    .filter(Boolean)
                    .join(' · ')}
                </div>
              )}
            </div>
            <h4 style={{ fontFamily: 'var(--font-serif)', fontSize: 14.5, margin: '12px 0 5px' }}>
              Historical & Philosophical Context
            </h4>
            <p style={{ fontSize: 12.5, lineHeight: 1.5, color: '#4d3322' }}>
              {citation.fullContext || 'Context details will be populated from the canonical scripture database.'}
            </p>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {Array.isArray(citation.relatedVerses) && citation.relatedVerses.length > 0 ? (
              citation.relatedVerses.map((rel, idx) => (
                <div key={rel.id || idx} className="dd-verse-box" style={{ margin: 0 }}>
                  <span className="dd-verse-ref">{rel.reference}</span>
                  {rel.sanskrit && <div className="dd-verse-sanskrit">{rel.sanskrit}</div>}
                  <div className="dd-verse-translation">{rel.translation || rel.summary}</div>
                </div>
              ))
            ) : (
              <p style={{ fontSize: 12.5, color: '#6b4c35', margin: '4px 0' }}>
                No additional secondary verses were cited for this response.
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

