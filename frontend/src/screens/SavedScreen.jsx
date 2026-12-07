import React, { useState } from 'react';
import { Bookmark, Trash2 } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';

export default function SavedScreen({ savedItems, onRemoveSaved }) {
  const { t } = useLanguage();
  const [filter, setFilter] = useState('all');

  const filtered = savedItems.filter((item) =>
    filter === 'all' ? true : item.type === filter
  );

  return (
    <section aria-label="Saved Items">
      <div className="dd-screen-title">
        <span className="glyph">
          <Bookmark size={23} />
        </span>
        <h2>{t.savedTitle}</h2>
      </div>
      <p className="dd-subtitle">{t.savedSubtitle}</p>

      <div className="dd-filter-pills" role="tablist">
        {[
          { id: 'all', label: `${t.filterAll} (${savedItems.length})` },
          { id: 'verse', label: t.filterVerses },
          { id: 'answer', label: t.filterAnswers },
          { id: 'report', label: t.filterReports }
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={filter === tab.id}
            className={`dd-pill-tab ${filter === tab.id ? 'active' : ''}`}
            onClick={() => setFilter(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <div className="dd-wisdom-card">
          <b>{t.nothingSavedTitle}</b>
          <p>{t.nothingSavedDesc}</p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {filtered.map((item) => (
            <div key={item.id} className="dd-wisdom-card" style={{ padding: '12px 14px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                {item.isDemo ? (
                  <span className="dd-demo-badge">{item.demoLabel || t.demoSampleBadge}</span>
                ) : (
                  <span className="dd-demo-badge" style={{ background: '#e0f2fe', color: '#0369a1', borderColor: '#7dd3fc' }}>
                    {t.savedSessionAnswerBadge}
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => onRemoveSaved(item.id)}
                  aria-label="Remove bookmark"
                  style={{ color: '#9c4114', display: 'inline-flex', alignItems: 'center', gap: 3, fontSize: 11 }}
                >
                  <Trash2 size={13} /> {t.removeBtn}
                </button>
              </div>

              {item.reference && (
                <b style={{ fontSize: 14.5, color: '#7a310d', marginBottom: 4 }}>
                  {item.reference}
                </b>
              )}
              {item.sanskrit && (
                <div className="dd-verse-sanskrit" style={{ fontSize: 12.5, margin: '4px 0' }}>
                  {item.sanskrit}
                </div>
              )}
              <p style={{ fontFamily: 'var(--font-sans)', fontSize: 12, lineHeight: 1.45, color: 'var(--ink)' }}>
                {item.translation || item.content}
              </p>
              {item.note && (
                <small style={{ display: 'block', marginTop: 5, color: 'var(--muted)' }}>
                  {item.note}
                </small>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

