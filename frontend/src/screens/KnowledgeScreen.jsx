import React, { useState } from 'react';
import {
  BookOpen,
  Search,
  ChevronRight,
  ArrowLeft,
  Layers,
  Compass,
  Type,
  MessageCircle,
  Bookmark,
  X
} from 'lucide-react';
import { LotusEmblem } from '../components/common/Icons';
import { SCRIPTURES_CATALOG, KNOWLEDGE_TILES } from '../data/mockData';
import { useLanguage } from '../i18n/LanguageContext';
import { TE_CONTENT } from '../i18n/translations';

export default function KnowledgeScreen({
  initialSection = 'hub',
  onOpenVerify,
  onStartScriptureChat,
  onBookmarkItem,
  onShowToast
}) {
  const [viewMode, setViewMode] = useState(initialSection === 'hub' ? 'hub' : 'library');
  const [activeTab, setActiveTab] = useState(
    initialSection && initialSection !== 'hub' ? initialSection : 'scriptures'
  );
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedScriptureId, setSelectedScriptureId] = useState(null);
  const { lang, t } = useLanguage();
  const isTe = lang === 'te';

  const localizedScriptures = isTe
    ? SCRIPTURES_CATALOG.map((sc) => {
        const teSc = TE_CONTENT.scriptures[sc.id];
        if (!teSc) return sc;
        return {
          ...sc,
          ...teSc,
          sampleVerses: sc.sampleVerses.map((v, idx) => ({
            ...v,
            ...(teSc.sampleVerses?.[idx] || {})
          }))
        };
      })
    : SCRIPTURES_CATALOG;

  const localizedTiles = isTe
    ? KNOWLEDGE_TILES.map((tile) => ({
        ...tile,
        ...(TE_CONTENT.knowledgeTiles[tile.id] || {})
      }))
    : KNOWLEDGE_TILES;

  const selectedScripture = selectedScriptureId
    ? localizedScriptures.find((s) => s.id === selectedScriptureId) || null
    : null;

  const renderTileIcon = (iconName) => {
    switch (iconName) {
      case 'lotus':
        return <LotusEmblem size={20} color="#d86d1c" />;
      case 'layers':
        return <Layers size={19} color="#d86d1c" />;
      case 'compass':
        return <Compass size={19} color="#d86d1c" />;
      case 'type':
        return <Type size={19} color="#d86d1c" />;
      default:
        return <BookOpen size={19} color="#d86d1c" />;
    }
  };

  const filteredScriptures = localizedScriptures.filter(
    (s) =>
      s.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      s.subtitle.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const activeTileGroup = localizedTiles.find((tItem) => tItem.id === activeTab);

  return (
    <section aria-label="Explore Knowledge">
      {viewMode === 'hub' ? (
        <>
          {/* Knowledge Hub Header (Preserving Reference Layout) */}
          <div className="dd-screen-title">
            <span className="glyph">
              <BookOpen size={24} strokeWidth={2} />
            </span>
            <h2>{t.knowledgeTitle}</h2>
          </div>
          <p className="dd-subtitle">{t.knowledgeSubtitle}</p>

          {/* Large Image-Led Card 1: Scripture Library */}
          <button
            type="button"
            className="dd-knowledge-hero"
            onClick={() => {
              setActiveTab('scriptures');
              setViewMode('library');
            }}
          >
            <div className="dd-knowledge-art">
              <img
                src="/assets/knowledge-scriptures.jpg"
                alt="Ancient illuminated Sanskrit scriptures"
              />
            </div>
            <div className="dd-knowledge-copy">
              <h3>{t.scriptureLibraryTitle}</h3>
              <p>{t.scriptureLibraryDesc}</p>
            </div>
            <span className="dd-arrow-circle" aria-hidden="true">
              <ChevronRight size={16} strokeWidth={2.8} />
            </span>
          </button>

          {/* Large Image-Led Card 2: Claim Verification */}
          <button
            type="button"
            className="dd-knowledge-hero verify-hero"
            onClick={onOpenVerify}
          >
            <div className="dd-knowledge-art">
              <img
                src="/assets/knowledge-verify.jpg"
                alt="Verify scriptural claims with golden lens of truth"
              />
            </div>
            <div className="dd-knowledge-copy">
              <h3>{t.claimVerificationTitle}</h3>
              <p>{t.claimVerificationDesc}</p>
            </div>
            <span className="dd-arrow-circle" aria-hidden="true">
              <ChevronRight size={16} strokeWidth={2.8} />
            </span>
          </button>

          {/* "Also Explore" Divider + 4 Smaller Explore Tiles */}
          <div className="dd-explore-title">{t.alsoExplore}</div>

          <div className="dd-tile-grid">
            {localizedTiles.map((tile) => (
              <button
                key={tile.id}
                type="button"
                className="dd-tile"
                onClick={() => {
                  setActiveTab(tile.id);
                  setViewMode('library');
                }}
              >
                <span className="dd-tile-icon">{renderTileIcon(tile.icon)}</span>
                <div>
                  <b>{tile.title}</b>
                  <small>{tile.subtitle}</small>
                </div>
              </button>
            ))}
          </div>
        </>
      ) : (
        <>
          {/* Screen 3 Mockup View: Explore Knowledge Searchable Catalog */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, margin: '6px 0 4px' }}>
            <button
              type="button"
              className="dd-icon-btn"
              aria-label="Back to Knowledge Hub"
              onClick={() => setViewMode('hub')}
            >
              <ArrowLeft size={16} />
            </button>
            <span style={{ color: '#71300f', display: 'inline-flex' }}>
              <BookOpen size={26} strokeWidth={1.8} />
            </span>
            <div>
              <h2 style={{ fontFamily: 'var(--font-serif)', fontSize: 22, margin: 0 }}>
                {t.exploreKnowledgeTitle}
              </h2>
              <p style={{ fontSize: 11.5, color: 'var(--muted)', margin: '2px 0 0' }}>
                {t.exploreKnowledgeSub}
              </p>
            </div>
          </div>

          {/* Search Bar */}
          <div className="dd-search-box">
            <Search size={16} color="#806958" />
            <input
              type="text"
              placeholder={t.searchPlaceholder}
              aria-label={t.searchPlaceholder}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>

          {/* Category Filter Pills */}
          <div className="dd-filter-pills" role="tablist">
            {[
              { id: 'scriptures', label: t.tabScriptures },
              { id: 'topics', label: t.tabTopics },
              { id: 'concepts', label: t.tabConcepts },
              { id: 'guides', label: t.tabGuides },
              { id: 'glossary', label: t.tabGlossary }
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={activeTab === tab.id}
                className={`dd-pill-tab ${activeTab === tab.id ? 'active' : ''}`}
                onClick={() => setActiveTab(tab.id)}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* Content List */}
          {activeTab === 'scriptures' ? (
            <div className="dd-scripture-list">
              {filteredScriptures.map((sc) => (
                <button
                  key={sc.id}
                  type="button"
                  className="dd-scripture-card"
                  onClick={() => setSelectedScriptureId(sc.id)}
                >
                  <img
                    src={sc.image}
                    alt={sc.title}
                    className="dd-scripture-thumb"
                  />
                  <div className="dd-scripture-info">
                    <h4>{sc.title}</h4>
                    <p>{sc.subtitle}</p>
                  </div>
                  <ChevronRight size={17} color="#806958" />
                </button>
              ))}
            </div>
          ) : (
            <div className="dd-scripture-list">
              {(activeTileGroup?.items || [])
                .filter(
                  (item) =>
                    item.term.toLowerCase().includes(searchQuery.toLowerCase()) ||
                    item.summary.toLowerCase().includes(searchQuery.toLowerCase())
                )
                .map((item, idx) => (
                  <div key={idx} className="dd-wisdom-card" style={{ padding: '12px 14px' }}>
                    <span className="dd-demo-badge" style={{ marginBottom: 5 }}>
                      DEMO SAMPLE · {item.source}
                    </span>
                    <b style={{ fontSize: 15, marginBottom: 4 }}>{item.term}</b>
                    <p style={{ fontFamily: 'var(--font-sans)', fontSize: 12, lineHeight: 1.45, margin: 0 }}>
                      {item.summary}
                    </p>
                  </div>
                ))}
            </div>
          )}
        </>
      )}

      {/* Scripture Reader & Overview Modal */}
      {selectedScripture && (
        <div className="dd-modal-backdrop" onClick={() => setSelectedScriptureId(null)}>
          <div className="dd-modal-sheet" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10 }}>
              <div>
                <span className="dd-demo-badge" style={{ marginBottom: 4 }}>
                  {selectedScripture.category} · {selectedScripture.chapters}
                </span>
                <h3 style={{ fontFamily: 'var(--font-serif)', fontSize: 20 }}>
                  {selectedScripture.title}
                </h3>
              </div>
              <button
                type="button"
                className="dd-icon-btn"
                onClick={() => setSelectedScriptureId(null)}
                aria-label="Close scripture reader"
              >
                <X size={16} />
              </button>
            </div>

            <p style={{ fontSize: 12.5, lineHeight: 1.5, color: '#4d3322', margin: '10px 0 12px' }}>
              {selectedScripture.overview}
            </p>

            <h4 style={{ fontFamily: 'var(--font-serif)', fontSize: 14.5, marginBottom: 8 }}>
              {t.keyVersesPreview}
            </h4>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 14 }}>
              {selectedScripture.sampleVerses.map((v, i) => (
                <div key={i} className="dd-verse-box" style={{ margin: 0 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span className="dd-verse-ref">{v.reference}</span>
                    <button
                      type="button"
                      onClick={() => {
                        onBookmarkItem({
                          id: `verse_${selectedScripture.id}_${i}`,
                          type: 'verse',
                          isDemo: true,
                          demoLabel: t.demoSampleBadge,
                          reference: v.reference,
                          sanskrit: v.sanskrit,
                          translation: v.translation,
                          savedAt: 'Just now'
                        });
                        onShowToast(t.savedRefToast(v.reference));
                      }}
                      style={{ fontSize: 11, color: '#9c4114', fontWeight: 600, display: 'inline-flex', alignItems: 'center', gap: 3 }}
                    >
                      <Bookmark size={12} /> {t.save}
                    </button>
                  </div>
                  <div className="dd-verse-sanskrit">{v.sanskrit}</div>
                  <div className="dd-verse-translation">{v.translation}</div>
                </div>
              ))}
            </div>

            {selectedScripture.chatEnabled ? (
              <button
                type="button"
                className="dd-primary-btn"
                onClick={() => {
                  const id = selectedScripture.id;
                  setSelectedScriptureId(null);
                  onStartScriptureChat(id);
                }}
              >
                <MessageCircle size={15} /> {t.dharmaVicharaWith(selectedScripture.title)}
              </button>
            ) : (
              <button
                type="button"
                className="dd-primary-btn"
                style={{ opacity: 0.85 }}
                onClick={() =>
                  onShowToast(t.plannedCanonicalToast(selectedScripture.title))
                }
              >
                {t.plannedCanonicalDb}
              </button>
            )}
          </div>
        </div>
      )}
    </section>
  );
}

