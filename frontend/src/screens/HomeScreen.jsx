import React, { useState } from 'react';
import { MessageCircle, BookOpen, ChevronRight, X, Bookmark } from 'lucide-react';
import { LotusEmblem, TopicIcon } from '../components/common/Icons';
import { TODAYS_WISDOM, DAILY_VERSES_COLLECTION, EXPLORE_TOPICS } from '../data/mockData';
import { useLanguage } from '../i18n/LanguageContext';
import { TE_CONTENT } from '../i18n/translations';

export default function HomeScreen({
  onOpenChat,
  onOpenKnowledge,
  onSelectTopic,
  onBookmarkItem,
  onShowToast
}) {
  const [showAllWisdom, setShowAllWisdom] = useState(false);
  const { lang, t } = useLanguage();
  const isTe = lang === 'te';

  const wisdom = isTe ? { ...TODAYS_WISDOM, ...TE_CONTENT.todaysWisdom } : TODAYS_WISDOM;
  const dailyCollection = isTe
    ? DAILY_VERSES_COLLECTION.map((v, idx) => ({ ...v, ...(TE_CONTENT.dailyVerses[idx] || {}) }))
    : DAILY_VERSES_COLLECTION;
  const topics = isTe
    ? EXPLORE_TOPICS.map((tp) => ({ ...tp, ...(TE_CONTENT.exploreTopics[tp.id] || {}) }))
    : EXPLORE_TOPICS;

  return (
    <section aria-label="Home">
      {/* Brand Title & Lotus Mark */}
      <div className="dd-brand">
        <div className="dd-brand-mark">
          <LotusEmblem size={30} color="#d86d1c" />
        </div>
        <h1>{t.brandName}</h1>
        <p>{t.brandTagline}</p>
      </div>

      {/* Photographic Golden Sunrise Temple Hero */}
      <div className="dd-hero">
        <img
          src="/assets/hero-temple.jpg"
          alt="Golden sunrise over ancient Indian temples"
          className="dd-hero-img"
        />
        <div className="dd-hero-caption">
          <strong>{t.heroTitle}</strong>
          <span>{t.heroSubtitle}</span>
        </div>
      </div>

      {/* Welcome Copy */}
      <div className="dd-welcome">
        <h2>{t.welcomeTitle}</h2>
        <p>{t.welcomeBody}</p>
      </div>

      {/* Vertically Stacked Primary CTA Cards */}
      <div className="dd-cta-stack">
        <button
          type="button"
          className="dd-action-card"
          onClick={() => onOpenChat()}
        >
          <span className="dd-action-icon">
            <MessageCircle size={22} strokeWidth={2} />
          </span>
          <span className="dd-action-copy">
            <b>{t.ctaChatTitle}</b>
            <small>{t.ctaChatDesc}</small>
          </span>
          <span className="dd-arrow-circle" aria-hidden="true">
            <ChevronRight size={16} strokeWidth={2.8} />
          </span>
        </button>

        <button
          type="button"
          className="dd-action-card light"
          onClick={() => onOpenKnowledge('hub')}
        >
          <span className="dd-action-icon">
            <BookOpen size={22} strokeWidth={2} />
          </span>
          <span className="dd-action-copy">
            <b>{t.ctaKnowledgeTitle}</b>
            <small>{t.ctaKnowledgeDesc}</small>
          </span>
          <span className="dd-arrow-circle" aria-hidden="true">
            <ChevronRight size={16} strokeWidth={2.8} />
          </span>
        </button>
      </div>

      {/* Explore Topics Strip */}
      <div className="dd-section-head">
        <h3>{t.exploreTopics}</h3>
        <button type="button" onClick={() => onOpenKnowledge('topics')}>
          {t.seeAll} <ChevronRight size={13} />
        </button>
      </div>

      <div className="dd-topics-row">
        {topics.map((topic) => (
          <button
            key={topic.id}
            type="button"
            className="dd-topic-pill"
            onClick={() => onSelectTopic(topic)}
          >
            <TopicIcon type={topic.iconType} size={23} color="#d86d1c" />
            <span>{topic.name}</span>
          </button>
        ))}
      </div>

      {/* Today's Wisdom Card */}
      <div className="dd-section-head">
        <h3>{t.todaysWisdom}</h3>
        <button type="button" onClick={() => setShowAllWisdom(true)}>
          {t.viewAll}
        </button>
      </div>

      <div className="dd-wisdom-card">
        <div className="dd-wisdom-quote">“</div>
        <b>{wisdom.sanskritTranslit}</b>
        <p>{wisdom.translation}</p>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 4 }}>
          <small>— {wisdom.reference}</small>
          <button
            type="button"
            onClick={() => {
              onBookmarkItem({
                id: wisdom.id,
                type: 'verse',
                isDemo: true,
                demoLabel: t.demoSampleBadge,
                reference: wisdom.reference,
                sanskrit: wisdom.fullSanskrit,
                translation: wisdom.translation,
                note: wisdom.context,
                savedAt: 'Just now'
              });
              onShowToast(t.savedTodaysWisdomToast);
            }}
            style={{
              fontSize: 10.5,
              color: '#9c4114',
              fontWeight: 600,
              display: 'inline-flex',
              alignItems: 'center',
              gap: 3,
              zIndex: 2
            }}
          >
            <Bookmark size={12} /> {t.save}
          </button>
        </div>
      </div>

      {/* Daily Wisdom Collection Modal */}
      {showAllWisdom && (
        <div className="dd-modal-backdrop" onClick={() => setShowAllWisdom(false)}>
          <div className="dd-modal-sheet" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <h3 style={{ fontFamily: 'var(--font-serif)', fontSize: 18 }}>{t.dailyWisdomTitle}</h3>
              <button type="button" className="dd-icon-btn" onClick={() => setShowAllWisdom(false)}>
                <X size={16} />
              </button>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {dailyCollection.map((item) => (
                <div key={item.id} className="dd-wisdom-card">
                  <b style={{ marginBottom: 2 }}>{item.sanskritTranslit}</b>
                  <div style={{ fontFamily: 'var(--font-devanagari)', fontSize: 12.5, color: '#7a310d', margin: '3px 0' }}>
                    {item.sanskritDevanagari}
                  </div>
                  <p>{item.translation}</p>
                  <small style={{ display: 'block', marginBottom: 6 }}>— {item.reference}</small>
                  <p style={{ fontSize: 11, color: '#6b5340', fontFamily: 'var(--font-sans)' }}>{item.context}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}

