import React, { useState } from 'react';
import {
  ShieldCheck,
  ArrowUpRight,
  Upload,
  PenTool,
  Play,
  Instagram,
  Film,
  ArrowLeft,
  Bookmark
} from 'lucide-react';
import { DEMO_VERIFICATION_SAMPLES } from '../data/mockData';
import { useLanguage } from '../i18n/LanguageContext';
import { TE_CONTENT } from '../i18n/translations';

export default function VerifyScreen({ onBack, onBookmarkItem, onShowToast }) {
  const { lang, t } = useLanguage();
  const isTe = lang === 'te';
  const [mode, setMode] = useState('Link');
  const [claimInput, setClaimInput] = useState('');
  const [activeSampleId, setActiveSampleId] = useState(null);

  const localizedSamples = isTe
    ? DEMO_VERIFICATION_SAMPLES.map((s, idx) => {
        const teS = TE_CONTENT.verificationSamples[idx];
        if (!teS) return s;
        return {
          ...s,
          ...teS,
          scripturalEvidence: {
            ...s.scripturalEvidence,
            ...(teS.scripturalEvidence || {})
          }
        };
      })
    : DEMO_VERIFICATION_SAMPLES;

  const activeSampleReport = activeSampleId
    ? localizedSamples.find((s) => s.id === activeSampleId) || null
    : null;

  const placeholders = {
    Link: t.placeholderLink,
    Upload: t.placeholderUpload,
    'Write Claim': t.placeholderWriteClaim
  };

  const handleModeSwitch = (newMode) => {
    setMode(newMode);
    if (newMode === 'Upload') {
      onShowToast(t.uploadPlaceholderToast);
    }
  };

  const handleVerifySubmit = () => {
    const trimmed = claimInput.trim();
    if (!trimmed) {
      onShowToast(t.addLinkOrClaimToast);
      return;
    }
    onShowToast(t.verifyPrototypeToast);
    const matchedSample = mode === 'Link' ? localizedSamples[1] : localizedSamples[0];
    setActiveSampleId(matchedSample.id);
  };

  return (
    <section aria-label="Claim Verification">
      <div className="dd-screen-title">
        <button
          type="button"
          className="dd-icon-btn"
          aria-label="Back to Knowledge"
          onClick={onBack}
          style={{ marginRight: 2 }}
        >
          <ArrowLeft size={16} />
        </button>
        <span className="glyph">
          <ShieldCheck size={23} />
        </span>
        <h2>{t.claimVerificationTitle}</h2>
      </div>

      <p className="dd-subtitle">
        {t.verifySubtitleLine1}
        <br />
        {t.verifySubtitleLine2}
      </p>

      {/* Original Compact Verification Panel */}
      <div className="dd-verify-panel">
        <div className="dd-segmented" role="tablist" aria-label="Verification input mode">
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'Link'}
            className={mode === 'Link' ? 'active' : ''}
            onClick={() => handleModeSwitch('Link')}
          >
            <ArrowUpRight size={13} /> {t.modeLink}
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'Upload'}
            className={mode === 'Upload' ? 'active' : ''}
            onClick={() => handleModeSwitch('Upload')}
          >
            <Upload size={13} /> {t.modeUpload}
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'Write Claim'}
            className={mode === 'Write Claim' ? 'active' : ''}
            onClick={() => handleModeSwitch('Write Claim')}
          >
            <PenTool size={13} /> {t.modeWriteClaim}
          </button>
        </div>

        <input
          type="text"
          className="dd-field"
          placeholder={placeholders[mode]}
          aria-label={placeholders[mode]}
          value={claimInput}
          onChange={(e) => setClaimInput(e.target.value)}
        />

        <div className="dd-platforms">
          <small>{t.supportedPlatforms}</small>
          <div className="dd-platform-row">
            <span className="dd-platform-item">
              <Play size={11} fill="currentColor" /> YouTube
            </span>
            <span className="dd-platform-item">
              <Instagram size={11} /> Instagram
            </span>
            <span className="dd-platform-item">
              <Film size={11} /> Shorts / Reels
            </span>
          </div>
        </div>

        <button
          type="button"
          className="dd-primary-btn"
          onClick={handleVerifySubmit}
        >
          {t.verifyBtn} &nbsp; →
        </button>

        <div className="dd-report-checklist">
          <h3>{t.detailedReportTitle}</h3>
          <ul>
            <li>
              <span className="dd-check-mark">✓</span>
              <span>{t.checklist1}</span>
            </li>
            <li>
              <span className="dd-check-mark">✓</span>
              <span>{t.checklist2}</span>
            </li>
            <li>
              <span className="dd-check-mark">✓</span>
              <span>{t.checklist3}</span>
            </li>
            <li>
              <span className="dd-check-mark">✓</span>
              <span>{t.checklist4}</span>
            </li>
            <li>
              <span className="dd-check-mark">✓</span>
              <span>{t.checklist5}</span>
            </li>
          </ul>
        </div>

        {/* Quick Demo Triggers Clearly Badged as Sample Demonstrations */}
        <div style={{ marginTop: 10, paddingTop: 10, borderTop: '1px dashed #e2c6a8' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
            <span className="dd-demo-badge">{t.uiDemoPreview}</span>
            <small style={{ fontSize: 10, color: 'var(--muted)' }}>
              {t.backendVerifyPlanned}
            </small>
          </div>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {localizedSamples.map((sample, i) => (
              <button
                key={sample.id}
                type="button"
                className="dd-action-chip"
                onClick={() => {
                  setMode(sample.mode);
                  setClaimInput(sample.claimInput);
                  setActiveSampleId(sample.id);
                }}
              >
                {t.loadSamplePrefix} #{i + 1}: {sample.verdict}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Explicitly Labeled Demo Report Card */}
      {activeSampleReport && (
        <div className="dd-verify-panel" style={{ marginTop: 12, borderColor: '#f59e0b' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>
            <span className="dd-demo-badge">
              {activeSampleReport.demoLabel}
            </span>
            <span
              style={{
                fontSize: 11,
                fontWeight: 700,
                padding: '3px 9px',
                borderRadius: 999,
                background:
                  activeSampleReport.verdictTone === 'supported' ? '#dcfce7' : '#fef3c7',
                color:
                  activeSampleReport.verdictTone === 'supported' ? '#166534' : '#92400e'
              }}
            >
              {t.sampleVerdictLabel}: {activeSampleReport.verdict}
            </span>
          </div>

          <h4 style={{ fontFamily: 'var(--font-serif)', fontSize: 14.5, margin: '4px 0' }}>
            {t.reportSection1}
          </h4>
          <p style={{ fontSize: 12, color: '#4d3322', lineHeight: 1.45, marginBottom: 8 }}>
            {activeSampleReport.claimAnalysis}
          </p>

          <h4 style={{ fontFamily: 'var(--font-serif)', fontSize: 14.5, margin: '6px 0 4px' }}>
            {t.reportSection2}
          </h4>
          <div className="dd-verse-box" style={{ margin: '4px 0 8px' }}>
            <span className="dd-verse-ref">{activeSampleReport.scripturalEvidence.reference}</span>
            <div className="dd-verse-sanskrit">{activeSampleReport.scripturalEvidence.sanskrit}</div>
            <div className="dd-verse-translation">{activeSampleReport.scripturalEvidence.translation}</div>
          </div>

          <h4 style={{ fontFamily: 'var(--font-serif)', fontSize: 14.5, margin: '6px 0 4px' }}>
            {t.reportSection3}
          </h4>
          <p style={{ fontSize: 12, color: '#4d3322', lineHeight: 1.45, marginBottom: 10 }}>
            {activeSampleReport.contextAndInterpretation}
          </p>

          <button
            type="button"
            className="dd-action-chip"
            onClick={() => {
              onBookmarkItem({
                id: activeSampleReport.id,
                type: 'report',
                isDemo: true,
                demoLabel: t.demoSampleBadge,
                reference: `${activeSampleReport.verdict} — ${activeSampleReport.scripturalEvidence.reference}`,
                sanskrit: activeSampleReport.claimInput,
                translation: activeSampleReport.contextAndInterpretation,
                savedAt: 'Just now'
              });
              onShowToast(t.savedSampleReportToast);
            }}
          >
            <Bookmark size={13} /> {t.saveSampleReport}
          </button>
        </div>
      )}
    </section>
  );
}

