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

export default function VerifyScreen({ onBack, onBookmarkItem, onShowToast }) {
  const [mode, setMode] = useState('Link');
  const [claimInput, setClaimInput] = useState('');
  const [activeSampleReport, setActiveSampleReport] = useState(null);

  const placeholders = {
    Link: 'Paste Instagram, YouTube or any video link…',
    Upload: 'Choose a video or paste a file name (demo)…',
    'Write Claim': 'Write or paste the claim you want to verify…'
  };

  const handleModeSwitch = (newMode) => {
    setMode(newMode);
    if (newMode === 'Upload') {
      onShowToast('Upload interaction is a visual placeholder');
    }
  };

  const handleVerifySubmit = () => {
    const trimmed = claimInput.trim();
    if (!trimmed) {
      onShowToast('Add a link or claim to continue');
      return;
    }
    onShowToast('Prototype only — showing clearly labeled Demo Sample Report');
    const matchedSample =
      mode === 'Link' ? DEMO_VERIFICATION_SAMPLES[1] : DEMO_VERIFICATION_SAMPLES[0];
    setActiveSampleReport({
      ...matchedSample,
      userSubmittedInput: trimmed
    });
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
        <h2>Claim Verification</h2>
      </div>

      <p className="dd-subtitle">
        Paste a link, upload a video or enter a claim to
        <br />
        check it against our scriptures.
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
            <ArrowUpRight size={13} /> Link
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'Upload'}
            className={mode === 'Upload' ? 'active' : ''}
            onClick={() => handleModeSwitch('Upload')}
          >
            <Upload size={13} /> Upload
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'Write Claim'}
            className={mode === 'Write Claim' ? 'active' : ''}
            onClick={() => handleModeSwitch('Write Claim')}
          >
            <PenTool size={13} /> Write Claim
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
          <small>Supported Platforms</small>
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
          Verify Claim &nbsp; →
        </button>

        <div className="dd-report-checklist">
          <h3>You’ll Get a Detailed Report</h3>
          <ul>
            <li>
              <span className="dd-check-mark">✓</span>
              <span>Claim analysis (what’s being said)</span>
            </li>
            <li>
              <span className="dd-check-mark">✓</span>
              <span>Scriptural evidence with references</span>
            </li>
            <li>
              <span className="dd-check-mark">✓</span>
              <span>Context and interpretation</span>
            </li>
            <li>
              <span className="dd-check-mark">✓</span>
              <span>Final verdict (e.g., Supported, Misrepresented, Needs Context)</span>
            </li>
            <li>
              <span className="dd-check-mark">✓</span>
              <span>Shareable report</span>
            </li>
          </ul>
        </div>

        {/* Quick Demo Triggers Clearly Badged as Sample Demonstrations */}
        <div style={{ marginTop: 10, paddingTop: 10, borderTop: '1px dashed #e2c6a8' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
            <span className="dd-demo-badge">UI Demo Preview</span>
            <small style={{ fontSize: 10, color: 'var(--muted)' }}>
               Backend verification planned for Phase 1
            </small>
          </div>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {DEMO_VERIFICATION_SAMPLES.map((sample, i) => (
              <button
                key={sample.id}
                type="button"
                className="dd-action-chip"
                onClick={() => {
                  setMode(sample.mode);
                  setClaimInput(sample.claimInput);
                  setActiveSampleReport(sample);
                }}
              >
                Load Sample #{i + 1}: {sample.verdict}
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
              Sample Verdict: {activeSampleReport.verdict}
            </span>
          </div>

          <h4 style={{ fontFamily: 'var(--font-serif)', fontSize: 14.5, margin: '4px 0' }}>
            1. Claim Analysis
          </h4>
          <p style={{ fontSize: 12, color: '#4d3322', lineHeight: 1.45, marginBottom: 8 }}>
            {activeSampleReport.claimAnalysis}
          </p>

          <h4 style={{ fontFamily: 'var(--font-serif)', fontSize: 14.5, margin: '6px 0 4px' }}>
            2. Scriptural Evidence
          </h4>
          <div className="dd-verse-box" style={{ margin: '4px 0 8px' }}>
            <span className="dd-verse-ref">{activeSampleReport.scripturalEvidence.reference}</span>
            <div className="dd-verse-sanskrit">{activeSampleReport.scripturalEvidence.sanskrit}</div>
            <div className="dd-verse-translation">{activeSampleReport.scripturalEvidence.translation}</div>
          </div>

          <h4 style={{ fontFamily: 'var(--font-serif)', fontSize: 14.5, margin: '6px 0 4px' }}>
            3. Context & Interpretation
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
                demoLabel: 'Sample Verification Report',
                reference: `${activeSampleReport.verdict} — ${activeSampleReport.scripturalEvidence.reference}`,
                sanskrit: activeSampleReport.claimInput,
                translation: activeSampleReport.contextAndInterpretation,
                savedAt: 'Just now'
              });
              onShowToast('Saved sample report to Saved tab');
            }}
          >
            <Bookmark size={13} /> Save Sample Report
          </button>
        </div>
      )}
    </section>
  );
}

