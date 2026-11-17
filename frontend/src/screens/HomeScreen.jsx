import React, { useState } from 'react';
import { MessageCircle, BookOpen, ChevronRight, X, Bookmark } from 'lucide-react';
import { LotusEmblem, TopicIcon } from '../components/common/Icons';
import { TODAYS_WISDOM, DAILY_VERSES_COLLECTION, EXPLORE_TOPICS } from '../data/mockData';

export default function HomeScreen({
  onOpenChat,
  onOpenKnowledge,
  onSelectTopic,
  onBookmarkItem,
  onShowToast
}) {
  const [showAllWisdom, setShowAllWisdom] = useState(false);

  return (
    <section aria-label="Home">
      {/* Brand Title & Lotus Mark */}
      <div className="dd-brand">
        <div className="dd-brand-mark">
          <LotusEmblem size={30} color="#d86d1c" />
        </div>
        <h1>Dharmadesham</h1>
        <p>Scriptures. Context. Clarity.</p>
      </div>

      {/* Photographic Golden Sunrise Temple Hero */}
      <div className="dd-hero">
        <img
          src="/assets/hero-temple.jpg"
          alt="Golden sunrise over ancient Indian temples"
          className="dd-hero-img"
        />
        <div className="dd-hero-caption">
          <strong>Where timeless wisdom meets everyday life</strong>
          <span>Ancient knowledge · A clearer path forward</span>
        </div>
      </div>

      {/* Welcome Copy */}
      <div className="dd-welcome">
        <h2>Namaste, Seeker</h2>
        <p>
          Explore Sanatana Dharma, ask your questions, verify claims and discover timeless wisdom for today&apos;s life.
        </p>
      </div>

      {/* Vertically Stacked Primary CTA Cards (Preserving Original Reference Layout) */}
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
            <b>Ask Dharmadeva</b>
            <small>
              Get answers from our scriptures with context and real-life guidance.
            </small>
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
            <b>Explore Knowledge</b>
            <small>
              Read scriptures, verify claims and go deeper into key concepts.
            </small>
          </span>
          <span className="dd-arrow-circle" aria-hidden="true">
            <ChevronRight size={16} strokeWidth={2.8} />
          </span>
        </button>
      </div>

      {/* Explore Topics Strip (Matching Screen 1 Mockup) */}
      <div className="dd-section-head">
        <h3>Explore Topics</h3>
        <button type="button" onClick={() => onOpenKnowledge('topics')}>
          See All <ChevronRight size={13} />
        </button>
      </div>

      <div className="dd-topics-row">
        {EXPLORE_TOPICS.map((topic) => (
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

      {/* Today's Wisdom Card (Matching HTML v2 Reference) */}
      <div className="dd-section-head">
        <h3>Today’s Wisdom</h3>
        <button type="button" onClick={() => setShowAllWisdom(true)}>
          View All →
        </button>
      </div>

      <div className="dd-wisdom-card">
        <div className="dd-wisdom-quote">“</div>
        <b>{TODAYS_WISDOM.sanskritTranslit}</b>
        <p>{TODAYS_WISDOM.translation}</p>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 4 }}>
          <small>— {TODAYS_WISDOM.reference}</small>
          <button
            type="button"
            onClick={() => {
              onBookmarkItem({
                id: TODAYS_WISDOM.id,
                type: 'verse',
                isDemo: true,
                demoLabel: 'Sample Verse',
                reference: TODAYS_WISDOM.reference,
                sanskrit: TODAYS_WISDOM.fullSanskrit,
                translation: TODAYS_WISDOM.translation,
                note: TODAYS_WISDOM.context,
                savedAt: 'Just now'
              });
              onShowToast('Saved Today’s Wisdom to Bookmarks');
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
            <Bookmark size={12} /> Save
          </button>
        </div>
      </div>

      {/* Daily Wisdom Collection Modal */}
      {showAllWisdom && (
        <div className="dd-modal-backdrop" onClick={() => setShowAllWisdom(false)}>
          <div className="dd-modal-sheet" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <h3 style={{ fontFamily: 'var(--font-serif)', fontSize: 18 }}>Daily Scriptural Wisdom</h3>
              <button type="button" className="dd-icon-btn" onClick={() => setShowAllWisdom(false)}>
                <X size={16} />
              </button>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {DAILY_VERSES_COLLECTION.map((item) => (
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

