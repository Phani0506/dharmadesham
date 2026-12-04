"""
Offline deterministic geometry, attribution, and QA validation parser for saved
Surya OCR page checkpoints of the 1901 Mysore edition of Alladi Mahadeva Sastri's
Bhagavad-Gita with Adi Shankaracharya's Bhashyam.

Reads:  backend/staging/sastri_1901_ocr/pages/page_XXXX.json
Writes: backend/staging/sastri_1901_ocr/
          - verses_1901.json
          - commentaries_1901.json
          - gita_1901_alignment_map.json
          - page_mapping_manifest.json
          - qa_metrics.json
          - spotcheck_report.txt

IMPORTANT:
- Never invokes Surya or reruns OCR.
- Never modifies raw OCR checkpoint files.
- Supports --partial for completed chunks and full-book mode requiring all 479
  printed body pages.
- Canonical & staging content types:
    * gita_translation
    * sastri_verse_range
    * shankara_bhashyam_translation
    * sub_commentary_translation          (staging only: Anandagiri)
    * editorial_note                      (staging only: Alladi Mahadeva Sastri)
    * translator_editor_introduction      (staging only: non-Shankara intro matter)
    * publication_paratext                (staging only: book/discourse titles & openers)
    * unresolved_attribution              (staging only: uncertain authorship)
    * ambiguous_header_or_paratext        (staging only: retained ambiguous top-margin OCR)
- Every staged passage keeps OCR confidence, machine classification,
  attribution evidence, and human_verification_status ('pending_human_review')
  strictly separated. Machine classification NEVER implies human verification.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from backend.scripts.ocr_sastri_1901 import (
        DEFAULT_OUTPUT_DIR,
        MAX_PRINTED_BODY_PAGE,
        MIN_PRINTED_BODY_PAGE,
        atomic_write_json,
        build_page_mapping_manifest,
    )
except ImportError:  # pragma: no cover - direct script execution fallback
    from ocr_sastri_1901 import (  # type: ignore
        DEFAULT_OUTPUT_DIR,
        MAX_PRINTED_BODY_PAGE,
        MIN_PRINTED_BODY_PAGE,
        atomic_write_json,
        build_page_mapping_manifest,
    )


# Canonical & staging content_type identifiers
CONTENT_TYPE_GITA = "gita_translation"
CONTENT_TYPE_VERSE_RANGE = "sastri_verse_range"
CONTENT_TYPE_SHANKARA_BHASHYAM = "shankara_bhashyam_translation"
CONTENT_TYPE_ANANDAGIRI = "sub_commentary_translation"
CONTENT_TYPE_EDITORIAL = "editorial_note"
CONTENT_TYPE_TRANSLATOR_INTRO = "translator_editor_introduction"
CONTENT_TYPE_PARATEXT = "publication_paratext"
CONTENT_TYPE_UNRESOLVED = "unresolved_attribution"
CONTENT_TYPE_AMBIGUOUS_HEADER = "ambiguous_header_or_paratext"

HUMAN_VERIFICATION_PENDING = "pending_human_review"

DISCOURSE_ORDINALS: Dict[str, int] = {
    "FIRST": 1,
    "SECOND": 2,
    "THIRD": 3,
    "FOURTH": 4,
    "FIFTH": 5,
    "SIXTH": 6,
    "SEVENTH": 7,
    "EIGHTH": 8,
    "NINTH": 9,
    "TENTH": 10,
    "ELEVENTH": 11,
    "TWELFTH": 12,
    "THIRTEENTH": 13,
    "FOURTEENTH": 14,
    "FIFTEENTH": 15,
    "SIXTEENTH": 16,
    "SEVENTEENTH": 17,
    "EIGHTEENTH": 18,
}

ROMAN_TO_INT: Dict[str, int] = {
    "I": 1,
    "II": 2,
    "III": 3,
    "IV": 4,
    "V": 5,
    "VI": 6,
    "VII": 7,
    "VIII": 8,
    "IX": 9,
    "X": 10,
    "XI": 11,
    "XII": 12,
    "XIII": 13,
    "XIV": 14,
    "XV": 15,
    "XVI": 16,
    "XVII": 17,
    "XVIII": 18,
}

CANONICAL_GITA_CHAPTER_COUNTS: Dict[int, int] = {
    1: 47,
    2: 72,
    3: 43,
    4: 42,
    5: 29,
    6: 47,
    7: 30,
    8: 28,
    9: 34,
    10: 42,
    11: 55,
    12: 20,
    13: 35,
    14: 27,
    15: 20,
    16: 24,
    17: 28,
    18: 78,
}

SHANKARA_EXCLUDED_VERSE_IDS = ["GITA_13_001"]

# Targeted Surya HTML tags to remove ONLY in derived fields (never raw_ocr_text)
SURYA_MARKUP_RE = re.compile(r"</?(?:i|b|math)>")
SAFE_SUP_FOOTNOTE_RE = re.compile(r"<sup>\s*([*∗★†‡§¶])\s*</sup>")

# Safe, unambiguous LaTeX diacritic macros emitted by Surya <math> blocks
SAFE_LATEX_DIACRITICS: Dict[Tuple[str, str], str] = {
    ("hat", "a"): "â",
    ("hat", "A"): "Â",
    ("hat", "i"): "î",
    ("hat", "I"): "Î",
    ("hat", "u"): "û",
    ("hat", "U"): "Û",
    ("hat", "e"): "ê",
    ("hat", "E"): "Ê",
    ("hat", "o"): "ô",
    ("hat", "O"): "Ô",
    ("bar", "a"): "ā",
    ("bar", "A"): "Ā",
    ("bar", "i"): "ī",
    ("bar", "I"): "Ī",
    ("bar", "u"): "ū",
    ("bar", "U"): "Ū",
    ("acute", "a"): "á",
    ("acute", "A"): "Á",
    ("acute", "i"): "í",
    ("acute", "u"): "ú",
    ("grave", "a"): "à",
    ("grave", "A"): "À",
    ("grave", "i"): "ì",
    ("grave", "u"): "ù",
    ("tilde", "n"): "ñ",
    ("tilde", "N"): "Ñ",
    ("dot", "m"): "ṁ",
    ("dot", "n"): "ṅ",
}
SAFE_LATEX_MACRO_RE = re.compile(
    r"\\(hat|bar|acute|grave|tilde|dot)\{\s*([A-Za-z])\s*\}"
)
SAFE_INLINE_MATH_WRAP_RE = re.compile(r"\\\(([^\\]*?)\\\)")
UNRESOLVED_LATEX_OR_TAG_RE = re.compile(
    r"(?:\\[A-Za-z]+(?:_|\b)|\\\(|\\\)|\\\[|\\\]|\\\s+-|</?[A-Za-z][^>]*>)"
)

FOOTNOTE_MARKER_RE = re.compile(r"^\s*([*∗★†‡§¶]|\|\|)\s+(.*)$")
ANANDAGIRI_MARKER_RE = re.compile(
    r"(?:—|--|-|\s)\s*\(\s*(?:A\.?|Anandagiri)\s*\)\s*\.?\s*\]?\s*$"
)
LEADING_STRAY_DOT_RE = re.compile(r"^[·•∙.\s]+(?=\d{1,2}(?:\s*[-–—]\s*\d{1,2})?[.\s])")
VERSE_RANGE_START_RE = re.compile(r"^\s*(\d{1,2})\s*[-–—]\s*(\d{1,2})\.\s+(.+)$")
VERSE_START_RE = re.compile(r"^\s*(\d{1,2})\.\s+(.+)$")
VERSE_NO_DOT_START_RE = re.compile(r'^\s*(\d{1,2})\s+(["\'“‘A-Z].+)$')
# Narrow OCR digit-confusion prefix (e.g. 'ĮI,' -> 11, 'I4.' -> 14, 'IO ' -> 10, 'g.' -> 9)
VERSE_OCR_VARIANT_RE = re.compile(r"^\s*([0-9IlĮÌ\|Ogq]{1,2})[.,]?\s+(.*)$")
WORD_GLOSS_COLON_RE = re.compile(
    r"^[A-ZÂÎÛĀĪŪ][A-Za-zâîûāīūàáèéìíòóùú'-]{0,18}"
    r"(?:\s+[A-Za-zâîûāīūàáèéìíòóùú'-]{1,18}){0,2}:\s+\S"
)
WORD_GLOSS_SEMICOLON_RE = re.compile(
    r"^[A-ZÂÎÛĀĪŪ][A-Za-zâîûāīūàáèéìíòóùú'-]{1,18}"
    r"(?:\s+[A-Za-zâîûāīūàáèéìíòóùú'-]{1,18})?;\s+\S"
)

SPEAKER_LINE_RE = re.compile(
    r"^\s*(?:The\s+(?:Blessed\s+)?Lord|Arjuna|Sa[mn]jaya|Dhritar[aâàá]shtra)\s+said\s*:?\s*$",
    re.IGNORECASE,
)
DISCOURSE_OPENER_RE = re.compile(
    r"\b(FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|NINTH|TENTH|"
    r"ELEVENTH|TWELFTH|THIRTEENTH|FOURTEENTH|FIFTEENTH|SIXTEENTH|SEVENTEENTH|EIGHTEENTH)\s+DISCOURSE\b",
    re.IGNORECASE,
)
BOOK_TITLE_PARATEXT_RE = re.compile(
    r"^(?:THE\s+BHAGAVAD-G[IÎÌÏ]T[AÂÀÁ]\.?|WITH|S'?R[IÎ]\s+S'?ANKAR[AÂ]CH[AÂ]RYA'?S\s+COMMENTARY\.?|INTRODUCTION\.?)$",
    re.IGNORECASE,
)
THIRD_PERSON_COMMENTATOR_RE = re.compile(
    r"\b(?:by\s+the\s+commentator|the\s+commentator\s+(?:here|says|means|quotes)|"
    r"Sankaracharya\s+comments|Wilson'?s\s+Vishnu)",
    re.IGNORECASE,
)

# Quotation-context and ornamental-separator patterns for centered-line classification
QUOTATION_INTRO_PHRASE_RE = re.compile(
    r"(?:"
    r"as\s+follows|"
    r"(?:is\s+)?also\s+said|"
    r"also\s+says|"
    r"(?:is\s+)?thus\s+(?:exhorted|declared|taught|said|stated|addressed|described)|"
    r"(?:the\s+)?(?:Lord|S'?ruti|Smriti|Veda|Upanishad|G[iî]t[aâ]|scripture|text|passage)\s+"
    r"(?:says|declares|teaches|states|speaks|exhorts)|"
    r"it\s+is\s+(?:said|declared|stated|taught)|"
    r"(?:runs|reads)\s+thus"
    r")\s*[:;,.—–-]*\s*$",
    re.IGNORECASE,
)
SCRIPTURAL_CITATION_RE = re.compile(
    r"\(\s*(?:Ibid\.?|Asv\.?\s*Parva|Mah[aâ]bh\.?|Bri\.?\s*Up\.?|Chh?\.?\s*Up\.?|"
    r"Taitt\.?|Kath\.?|Mund\.?|Svet\.?|G[iî]t[aâ]\.?|vv?\.|[ivxlcdm]{1,6}\.\s*\d+)",
    re.IGNORECASE,
)
ORNAMENTAL_SEPARATOR_RE = re.compile(r"^[-—–_=*·.\s]{3,}$")

HEADER_DISCOURSE_ROMAN_RE = re.compile(
    r"^\[?\s*Dis\.?\s*(XVIII|XVII|XVI|XV|XIV|XIII|XII|XI|X|IX|VIII|VII|VI|V|IV|III|II|I)\.?\s*\]?$",
    re.IGNORECASE,
)
HEADER_VERSE_RANGE_RE = re.compile(
    r"^\s*(?:\[?\s*\d{1,2}\s*[-–—]\s*\d{1,2}\s*\.?\s*\]?|\d{1,2}\s*\])\s*$"
)
HEADER_PAGE_NUM_RE = re.compile(r"^\s*\d{1,3}\s*$")
FOOTER_SIGNATURE_RE = re.compile(r"^\s*(?:\d{1,2}[*]?|[A-Z]{1,2})\s*$")

# Known unambiguous running-header titles in 1901 edition (diacritic-folded)
KNOWN_HEADER_TITLES = (
    "the bhagavad-gita",
    "the bagavad-gita",
    "bhagavad-gita",
    "introduction",
    "the despondency of arjuna",
    "sankhya-yoga",
    "sankhya yoga",
    "sankhya-yo ga",
    "sankiiya-yoga",
    "karma-yoga",
    "karma yoga",
    "jnana-yoga",
    "jnana yoga",
    "sannyasa-yoga",
    "dhyana-yoga",
    "vijnana-yoga",
    "akshara-brahma-yoga",
    "raja-vidya",
    "vibhuti-yoga",
    "visvarupa",
    "bhakti-yoga",
    "matter and spirit",
    "kshetra",
    "guna-traya",
    "purushottama",
    "daivasura",
    "sraddha-traya",
    "conclusion",
)

# Punctuation completion: ., ?, !, :, :—, :- optionally followed by closing quotes/brackets
# and/or footnote markers (*, ∗, ★, †, ‡, §, ¶) or (A).
_CLOSING_TAIL = r"""["')\]”’*∗★†‡§¶\s]*"""
TERMINAL_PUNCT_RE = re.compile(
    rf"(?:[.?!]{_CLOSING_TAIL}|:(?:—|--|-)?{_CLOSING_TAIL}|\(\s*A\s*\.?\s*\)\.?{_CLOSING_TAIL})$"
)
SENTENCE_END_NO_COLON_RE = re.compile(rf"[.?!]{_CLOSING_TAIL}$")
COLON_END_RE = re.compile(rf":(?:—|--|-)?{_CLOSING_TAIL}$")


@dataclass
class GeometryConfig:
    """Configurable, validated geometry thresholds (relative to page dimensions)."""

    header_max_y_ratio: float = 0.11
    footer_min_y_ratio: float = 0.89
    footer_max_width_ratio: float = 0.08
    footnote_min_y_ratio: float = 0.42
    footnote_max_height_ratio_vs_body: float = 0.85
    footnote_max_width_ratio_vs_body: float = 0.52
    footnote_min_gap_ratio_vs_body_step: float = 0.52
    two_col_max_line_width_ratio: float = 0.56
    standard_body_width_px: float = 1420.0
    full_bhashyam_min_width_px: float = 1385.0
    verse_only_max_body_width_px: float = 1385.0
    verse_min_left_indent_px: float = 35.0
    verse_open_continuation_min_left_indent_px: float = 24.0
    verse_first_line_min_left_indent_px: float = 40.0
    verse_min_right_indent_px: float = 25.0
    centered_min_margin_px: float = 85.0
    centered_max_asymmetry_px: float = 95.0
    centered_max_width_ratio: float = 0.76
    outer_speck_max_width_px: float = 85.0
    outer_speck_left_gap_px: float = 25.0
    outer_speck_right_gap_px: float = 22.0
    row_merge_min_y_overlap: float = 0.50
    row_merge_max_x_gap_px: float = 95.0
    low_confidence_threshold: float = 0.85


def normalize_surya_math_markup(text: str) -> Tuple[str, List[str]]:
    """
    Safely clean Surya HTML tags (<i>, <b>, <math>, footnote <sup>*</sup>) and
    normalize ONLY unambiguous LaTeX diacritic macros (e.g. \\hat{a} -> â, \\bar{a} -> ā)
    in derived fields.

    Preserves unsupported LaTeX/markup expressions (e.g. \\(\\xi\\), \\sum_and, \\ -)
    verbatim and returns them in `unresolved_expressions` so callers flag human review.
    Never called on `raw_ocr_text`.
    """
    cleaned = SURYA_MARKUP_RE.sub("", text)
    cleaned = SAFE_SUP_FOOTNOTE_RE.sub(
        lambda m: "*" if m.group(1) == "∗" else m.group(1), cleaned
    )

    def _replace_diacritic(match: re.Match[str]) -> str:
        cmd, ch = match.group(1), match.group(2)
        return SAFE_LATEX_DIACRITICS.get((cmd, ch), match.group(0))

    cleaned = SAFE_LATEX_MACRO_RE.sub(_replace_diacritic, cleaned)
    # Unwrap \( ... \) ONLY when no backslashes remain inside (e.g. pandit\(\hat{a}h\) -> panditâh)
    cleaned = SAFE_INLINE_MATH_WRAP_RE.sub(r"\1", cleaned)

    unresolved = [m.group(0).strip() for m in UNRESOLVED_LATEX_OR_TAG_RE.finditer(cleaned)]
    return cleaned, unresolved


def clean_surya_markup(text: str) -> str:
    """
    Backward-compatible helper returning safely normalized derived text while
    preserving any unsupported markup/angle-bracket expressions verbatim.
    """
    cleaned, _ = normalize_surya_math_markup(text)
    return cleaned


def detect_ocr_corruption_signals(text: str, confidences: List[Optional[float]]) -> List[str]:
    """
    Deterministically detect visible OCR corruption or broken line reconstruction
    (e.g., p. 19 '" ada widya', 'v. 113', '· ', ':=', '==', p. 1 numeric garble,
    unexpected Arabic script bleed, decorative rule lines) without using LLM repair.
    """
    signals: List[str] = []
    if re.search(r":=|==", text):
        signals.append("ocr_garbled_operator_punctuation")
    if re.search(r"(?:^|\s)·\s+[A-Za-z]", text):
        signals.append("ocr_stray_middle_dot_prefix")
    if re.search(r'\bconsisting\s+in\s+"\s*[a-z]{2,4}\b|\bconsisting\s+of\s+and\b', text):
        signals.append("ocr_dropped_or_garbled_italic_sanskrit_term")
    if re.search(r"\bv\.\s*[1-9]\d{2,}\b", text):
        signals.append("ocr_impossible_gita_verse_citation")
    if re.search(r"(?:\d+\s+[)\]]\s+\d+|\b\d+\s+\d+\s+\d+\b)", text):
        signals.append("ocr_numeric_symbol_garble")
    if re.search(r"[\u0600-\u06FF]", text):
        signals.append("ocr_unexpected_script_bleed")
    if re.search(r"^\s*[-_]{3,}\s*$", text):
        signals.append("ocr_rule_line_artifact")
    # Neural OCR repetition-loop hallucination (e.g. p. 266 'of the second of the second...')
    if re.search(r"\b(\w+(?:\s+\w+){1,4})(?:\s+\1){3,}\b", text, re.IGNORECASE) or re.search(
        r"\b(\w{4,})(?:\s+\1){4,}\b", text, re.IGNORECASE
    ):
        signals.append("ocr_repetition_loop_hallucination")
    # Multiple mid-low confidence lines (< 0.90) alongside garbled words (e.g. p. 19)
    valid_c = [float(c) for c in confidences if isinstance(c, (int, float))]
    if sum(1 for c in valid_c if c < 0.90) >= 3:
        signals.append("multiple_sub_090_confidence_lines")
    return signals


def classify_punctuation(text: str) -> Tuple[str, bool]:
    """
    Evaluate punctuation completion separately from structural completeness.
    Returns (punctuation_status, is_colon_ending).
    """
    stripped = text.strip()
    if not stripped:
        return "missing_terminal_punctuation", False
    if COLON_END_RE.search(stripped):
        return "punctuation_complete", True
    if TERMINAL_PUNCT_RE.search(stripped):
        return "punctuation_complete", False
    return "missing_terminal_punctuation", False


def has_terminal_punctuation(text: str) -> bool:
    status, _ = classify_punctuation(text)
    return status == "punctuation_complete"


def rejoin_hyphenated_lines(lines: List[str]) -> str:
    """
    Deterministically rejoin line-end hyphenation (e.g., 'renuncia-' + 'tion' -> 'renunciation')
    while preserving 1901 Sanskrit diacritics, em-dashes, and punctuation.
    """
    if not lines:
        return ""
    out_parts: List[str] = []
    for raw in lines:
        seg = raw.strip()
        if not seg:
            continue
        if not out_parts:
            out_parts.append(seg)
            continue
        prev = out_parts[-1]
        if (
            len(prev) >= 2
            and prev.endswith("-")
            and not prev.endswith("--")
            and prev[-2].isalpha()
            and seg[0].islower()
        ):
            out_parts[-1] = prev[:-1] + seg
        else:
            out_parts.append(seg)
    return " ".join(out_parts)


def normalize_for_search(text: str) -> str:
    """
    Non-destructive derived normalization: safely normalize supported Surya math
    diacritics, strip combining diacritics, fold case, and collapse whitespace.
    Unsupported LaTeX tokens remain visible so callers retain correspondence.
    Never applied to raw OCR fields.
    """
    cleaned, _ = normalize_surya_math_markup(text)
    decomposed = unicodedata.normalize("NFKD", cleaned)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", stripped).strip().lower()


def _summarize_confidence(confs: List[Optional[float]]) -> Dict[str, Optional[float]]:
    valid = [float(c) for c in confs if isinstance(c, (int, float))]
    if not valid:
        return {"min": None, "mean": None}
    return {
        "min": round(min(valid), 4),
        "mean": round(sum(valid) / len(valid), 4),
    }


def map_sastri_verse_to_canonical(
    discourse: int, sastri_verse: int
) -> Tuple[Optional[str], bool, str]:
    """
    Map (discourse, sastri_verse_number) from the 1901 Shankara recension to
    local scriptures.db canonical verse_id.
    In Discourse 13, Shankara omits GITA_13_001, so Sastri 13.k -> GITA_13_{k+1:03d}.
    """
    if discourse not in CANONICAL_GITA_CHAPTER_COUNTS:
        return None, True, f"unknown_discourse_{discourse}"

    max_canonical = CANONICAL_GITA_CHAPTER_COUNTS[discourse]
    if discourse == 13:
        canonical_num = sastri_verse + 1
        if 2 <= canonical_num <= max_canonical:
            return (
                f"GITA_13_{canonical_num:03d}",
                False,
                "shankara_recension_ch13_plus_1_offset",
            )
        return None, True, f"out_of_range_ch13_sastri_{sastri_verse}"

    if 1 <= sastri_verse <= max_canonical:
        return f"GITA_{discourse:02d}_{sastri_verse:03d}", False, "direct_1_to_1"
    return None, True, f"out_of_range_ch{discourse}_sastri_{sastri_verse}"


def _line_height(ln: Dict[str, Any]) -> float:
    b = ln["bbox"]
    return max(1.0, float(b[3]) - float(b[1]))


def _line_width(ln: Dict[str, Any]) -> float:
    b = ln["bbox"]
    return max(1.0, float(b[2]) - float(b[0]))


def _vertical_overlap_ratio(b1: List[float], b2: List[float]) -> float:
    inter = max(0.0, min(float(b1[3]), float(b2[3])) - max(float(b1[1]), float(b2[1])))
    min_h = max(1.0, min(float(b1[3]) - float(b1[1]), float(b2[3]) - float(b2[1])))
    return inter / min_h


def _filter_outer_margin_specks(
    lines: List[Dict[str, Any]],
    page_width: int,
    printed_page: int,
    cfg: GeometryConfig,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Isolate tiny gutter-bleed / scan-edge specks sitting completely outside the
    page's main text column (e.g. p. 63 left-gutter bleed x=[0..53], p. 64 right-edge
    'Ca.' x=[1701..1728], p. 44 '.' x=[1665..1683], p. 24 '9' x=[63..95]).

    Every isolated speck is recorded in an auditable list with bbox, text, confidence,
    and reason — never silently dropped.
    """
    wide_lines = [ln for ln in lines if _line_width(ln) >= page_width * 0.45]
    if not wide_lines:
        return [], list(lines)

    x0s = sorted(float(ln["bbox"][0]) for ln in wide_lines)
    x1s = sorted(float(ln["bbox"][2]) for ln in wide_lines)
    main_x0 = x0s[max(0, int(len(x0s) * 0.10))]
    main_x1 = x1s[min(len(x1s) - 1, int(len(x1s) * 0.90))]

    excluded_specks: List[Dict[str, Any]] = []
    kept: List[Dict[str, Any]] = []

    for ln in lines:
        x0, _, x1, _ = [float(v) for v in ln["bbox"]]
        w = x1 - x0
        if w <= cfg.outer_speck_max_width_px and x1 <= (main_x0 - cfg.outer_speck_left_gap_px):
            excluded_specks.append(
                {
                    "printed_page": printed_page,
                    "original_text": ln["text"],
                    "bbox": list(ln["bbox"]),
                    "confidence": ln.get("confidence"),
                    "exclusion_reason": "left_gutter_bleed_speck",
                }
            )
        elif w <= cfg.outer_speck_max_width_px and (
            x0 >= (main_x1 + cfg.outer_speck_right_gap_px)
            or (w <= 25.0 and x0 >= (main_x1 - 5.0) and ln["text"].strip() in (".", ",", "'", ":"))
        ):
            excluded_specks.append(
                {
                    "printed_page": printed_page,
                    "original_text": ln["text"],
                    "bbox": list(ln["bbox"]),
                    "confidence": ln.get("confidence"),
                    "exclusion_reason": "right_gutter_bleed_speck",
                }
            )
        else:
            kept.append(ln)

    return excluded_specks, kept


def merge_same_row_lines(
    lines: List[Dict[str, Any]],
    body_width: float,
    cfg: GeometryConfig,
) -> List[Dict[str, Any]]:
    """
    Merge split bounding boxes on the same horizontal row (>50% vertical overlap)
    such as a split verse number ('13.', '17.', 'ĮI,', 'I4.') and its adjacent
    verse-start line, preserving left-to-right x0 order AND every original bbox
    and confidence in `source_lines`.
    """
    if not lines:
        return []

    sorted_lines = sorted(lines, key=lambda ln: (float(ln["bbox"][1]), float(ln["bbox"][0])))
    used = [False] * len(sorted_lines)
    merged_out: List[Dict[str, Any]] = []

    for i, ln in enumerate(sorted_lines):
        if used[i]:
            continue
        group = [ln]
        used[i] = True

        changed = True
        while changed:
            changed = False
            g_x0 = min(float(x["bbox"][0]) for x in group)
            g_y0 = min(float(x["bbox"][1]) for x in group)
            g_x1 = max(float(x["bbox"][2]) for x in group)
            g_y1 = max(float(x["bbox"][3]) for x in group)
            g_bbox = [g_x0, g_y0, g_x1, g_y1]

            for j, cand in enumerate(sorted_lines):
                if used[j]:
                    continue
                cb = cand["bbox"]
                if _vertical_overlap_ratio(g_bbox, cb) <= cfg.row_merge_min_y_overlap:
                    continue

                if float(cb[0]) >= g_x0:
                    left_b, right_b = g_bbox, cb
                    left_txt, right_txt = group[0]["text"], cand["text"]
                else:
                    left_b, right_b = cb, g_bbox
                    left_txt, right_txt = cand["text"], group[0]["text"]

                x_gap = float(right_b[0]) - float(left_b[2])
                if not (-20.0 <= x_gap <= cfg.row_merge_max_x_gap_px):
                    continue

                left_w = float(left_b[2]) - float(left_b[0])
                right_w = float(right_b[2]) - float(right_b[0])

                if left_w >= body_width * 0.28 and right_w >= body_width * 0.28:
                    continue
                if FOOTNOTE_MARKER_RE.match(left_txt.strip()) or FOOTNOTE_MARKER_RE.match(right_txt.strip()):
                    continue
                if min(left_w, right_w) > body_width * 0.22:
                    continue

                group.append(cand)
                used[j] = True
                changed = True

        group.sort(key=lambda x: float(x["bbox"][0]))
        if len(group) == 1:
            orig = group[0]
            merged_out.append(
                {
                    "text": orig["text"],
                    "bbox": list(orig["bbox"]),
                    "confidence": orig.get("confidence"),
                    "was_merged_row": False,
                    "source_lines": [
                        {
                            "text": orig["text"],
                            "bbox": list(orig["bbox"]),
                            "confidence": orig.get("confidence"),
                        }
                    ],
                }
            )
        else:
            union_bbox = [
                round(min(float(x["bbox"][0]) for x in group), 1),
                round(min(float(x["bbox"][1]) for x in group), 1),
                round(max(float(x["bbox"][2]) for x in group), 1),
                round(max(float(x["bbox"][3]) for x in group), 1),
            ]
            confs = [x.get("confidence") for x in group if isinstance(x.get("confidence"), (int, float))]
            merged_out.append(
                {
                    "text": " ".join(x["text"].strip() for x in group if x["text"].strip()),
                    "bbox": union_bbox,
                    "confidence": round(min(confs), 4) if confs else None,
                    "was_merged_row": True,
                    "source_lines": [
                        {
                            "text": x["text"],
                            "bbox": list(x["bbox"]),
                            "confidence": x.get("confidence"),
                        }
                        for x in group
                    ],
                }
            )

    merged_out.sort(key=lambda ln: (float(ln["bbox"][1]), float(ln["bbox"][0])))
    return merged_out


def _expand_source_bboxes_and_confs(
    logical_lines: List[Dict[str, Any]],
) -> Tuple[List[List[float]], List[Optional[float]]]:
    bboxes: List[List[float]] = []
    confs: List[Optional[float]] = []
    for ln in logical_lines:
        srcs = ln.get("source_lines")
        if srcs:
            for s in srcs:
                bboxes.append(list(s["bbox"]))
                confs.append(s.get("confidence"))
        else:
            bboxes.append(list(ln["bbox"]))
            confs.append(ln.get("confidence"))
    return bboxes, confs


def _is_opener_page(lines: List[Dict[str, Any]], printed_page: int) -> bool:
    if printed_page == 1:
        return True
    top_text = " ".join(ln["text"] for ln in lines[:5])
    if DISCOURSE_OPENER_RE.search(top_text):
        return True
    return False


def _match_running_header_reason(
    txt: str,
    width: float,
    page_width: int,
    printed_page: int,
) -> Tuple[Optional[str], Optional[int], bool]:
    """
    Strict content-aware running-header classifier.
    Returns (exclusion_reason, inferred_discourse, is_ambiguous_retain).

    IMPORTANT SAFEGUARD (Item 6):
    - Strips ONLY unambiguous running headers (exact/near-exact known header title,
      explicit Dis. + Roman numeral, clean integer page number, clean digit verse range).
    - NEVER strips a line merely because it is uppercase or looks like an OCR-garbled
      number/range (such as 'ÌΙ' on p. 11 or 'SINTH' : 10G4.' on p. 19). Instead,
      signals `is_ambiguous_retain = True` so the caller retains and flags it for review.
    """
    cleaned, _ = normalize_surya_math_markup(txt)
    cleaned = cleaned.strip()
    norm = normalize_for_search(cleaned)
    if not cleaned:
        return None, None, False

    # Full-width lowercase body prose near top margin -> normal body line (keep in body)
    lower_words = re.findall(r"\b[a-z]{3,}\b", norm)
    if width >= page_width * 0.58 and len(lower_words) >= 3:
        return None, None, False

    # 1. Explicit [Dis. XIII. / Dis. II.
    m_dis = HEADER_DISCOURSE_ROMAN_RE.match(cleaned)
    if m_dis and width < page_width * 0.30:
        return "running_header_discourse_roman", ROMAN_TO_INT.get(m_dis.group(1).upper()), False

    # 2. Clean standalone integer page number (e.g. '4', '58', '278')
    if HEADER_PAGE_NUM_RE.match(cleaned) and width < page_width * 0.12:
        return "running_header_page_number", None, False

    # 3. Clean integer verse range (e.g. '52-55]', '66-69', '18-21.]', '21]')
    if HEADER_VERSE_RANGE_RE.match(cleaned) and width < page_width * 0.28:
        return "running_header_verse_range", None, False

    # 4. Explicitly recognized running-header titles ONLY
    norm_nopunct = re.sub(r"[^a-z0-9\s-]", "", norm).strip()
    for title in KNOWN_HEADER_TITLES:
        if norm_nopunct == title or (
            title in norm_nopunct and len(norm_nopunct) <= len(title) + 6 and width < page_width * 0.60
        ):
            return f"running_header_title:{title}", None, False

    # 5. Short narrow top-margin fragment above y < 0.085 that did NOT match any
    # unambiguous pattern (e.g. 'ÌΙ' on p. 11, '[OI-1' on p. 17, 'SINTH' : 10G4.' on p. 19,
    # 'r8', '<b>4I</b>', '5İ', 'So'): DO NOT DISCARD — retain explicitly & flag for review!
    if width < page_width * 0.52 and len(cleaned) <= 35:
        return None, None, True

    return None, None, False


def _detect_header_lines_with_ambiguous(
    lines: List[Dict[str, Any]],
    page_width: int,
    page_height: int,
    printed_page: int,
    cfg: GeometryConfig,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Optional[int], List[Dict[str, Any]]]:
    """
    Content-aware running-header stripping in the top margin (y0 < header_max_y_ratio * H).
    Returns (excluded_records, remaining_body_and_fn_lines, inferred_discourse, retained_ambiguous_headers).
    """
    if _is_opener_page(lines, printed_page):
        return [], list(lines), None, []

    header_y_limit = page_height * cfg.header_max_y_ratio
    ambiguous_y_limit = page_height * 0.082
    excluded_records: List[Dict[str, Any]] = []
    retained_ambiguous: List[Dict[str, Any]] = []
    remaining: List[Dict[str, Any]] = []
    inferred_discourse: Optional[int] = None

    for ln in lines:
        y0 = float(ln["bbox"][1])
        w = _line_width(ln)
        if y0 < header_y_limit:
            reason, disc, is_ambig = _match_running_header_reason(
                ln["text"], w, page_width, printed_page
            )
            if reason is not None:
                excluded_records.append(
                    {
                        "printed_page": printed_page,
                        "original_text": ln["text"],
                        "bbox": list(ln["bbox"]),
                        "confidence": ln.get("confidence"),
                        "exclusion_reason": reason,
                    }
                )
                if disc is not None:
                    inferred_discourse = disc
                continue
            if is_ambig and y0 < ambiguous_y_limit:
                cleaned_txt, unres_math = normalize_surya_math_markup(ln["text"])
                ocr_conf = _summarize_confidence([ln.get("confidence")])
                reasons = ["ambiguous_top_margin_ocr_retained"]
                if unres_math:
                    reasons.append("unresolved_math_markup")
                if ocr_conf["min"] is not None and ocr_conf["min"] < cfg.low_confidence_threshold:
                    reasons.append(f"low_ocr_confidence_{ocr_conf['min']:.3f}")
                retained_ambiguous.append(
                    {
                        "content_type": CONTENT_TYPE_AMBIGUOUS_HEADER,
                        "granularity": "work_intro" if printed_page < 7 else "verse",
                        "printed_page": printed_page,
                        "page_start": printed_page,
                        "page_end": printed_page,
                        "page_segments": [
                            {
                                "printed_page": printed_page,
                                "raw_ocr_text": ln["text"],
                                "line_count": 1,
                                "bboxes": [list(ln["bbox"])],
                                "confidences": [ln.get("confidence")],
                            }
                        ],
                        "is_complete": False,
                        "punctuation_status": "missing_terminal_punctuation",
                        "continuation_status": "ambiguous_header_line",
                        "completeness_status": "ambiguous_header_retained_for_review",
                        "ocr_confidence": ocr_conf,
                        "machine_classification": {
                            "content_type": CONTENT_TYPE_AMBIGUOUS_HEADER,
                            "granularity": "paratext",
                            "is_complete": False,
                            "punctuation_status": "missing_terminal_punctuation",
                            "continuation_status": "ambiguous_header_line",
                            "completeness_status": "ambiguous_header_retained_for_review",
                            "auto_flags": list(reasons),
                        },
                        "attribution_evidence": {
                            "commentator": None,
                            "translator": None,
                            "basis": "ambiguous_top_margin_ocr_not_discarded",
                            "markers_detected": [],
                        },
                        "human_verification_status": HUMAN_VERIFICATION_PENDING,
                        "verified_by": None,
                        "verified_at": None,
                        "raw_ocr_text": ln["text"],
                        "derived_text": cleaned_txt.strip(),
                        "normalized_search_text": normalize_for_search(cleaned_txt),
                        "unresolved_math_expressions": unres_math,
                        "min_confidence": ocr_conf["min"],
                        "needs_human_review": True,
                        "review_reasons": reasons,
                        "bboxes": [list(ln["bbox"])],
                    }
                )
                continue
        remaining.append(ln)

    return excluded_records, remaining, inferred_discourse, retained_ambiguous


def _detect_header_lines(
    lines: List[Dict[str, Any]],
    page_width: int,
    page_height: int,
    printed_page: int,
    cfg: GeometryConfig,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Optional[int]]:
    """Backward-compatible 3-tuple wrapper returning (excluded, remaining, inferred_discourse)."""
    excluded, remaining, disc, _ = _detect_header_lines_with_ambiguous(
        lines, page_width, page_height, printed_page, cfg
    )
    return excluded, remaining, disc


def _detect_footer_lines(
    lines: List[Dict[str, Any]],
    page_width: int,
    page_height: int,
    cfg: GeometryConfig,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    footer_y_min = page_height * cfg.footer_min_y_ratio
    max_w = page_width * cfg.footer_max_width_ratio
    footers: List[Dict[str, Any]] = []
    remaining: List[Dict[str, Any]] = []

    for idx, ln in enumerate(lines):
        y0 = float(ln["bbox"][1])
        w = _line_width(ln)
        txt = clean_surya_markup(ln["text"]).strip()
        has_gap = True
        if idx > 0:
            prev_y1 = float(lines[idx - 1]["bbox"][3])
            has_gap = (y0 - prev_y1) >= 22.0
        if y0 >= footer_y_min and w <= max_w and has_gap and FOOTER_SIGNATURE_RE.match(txt):
            footers.append(ln)
        else:
            remaining.append(ln)
    return footers, remaining


def _estimate_body_margins(
    lines: List[Dict[str, Any]],
    page_width: int,
    cfg: Optional[GeometryConfig] = None,
) -> Tuple[float, float, float]:
    """
    Estimate (body_x0, body_x1, body_median_height).
    Prefers genuine full-width Bhashyam lines (w >= full_bhashyam_min_width_px)
    even when only 1-2 such lines appear on a verse-heavy page (e.g. pp. 240, 251, 254),
    so verse-dominated pages never shift body_x0 rightward onto the verse margin.
    """
    min_bhashyam_w = cfg.full_bhashyam_min_width_px if cfg is not None else 1385.0
    bhashyam_wide = [ln for ln in lines if _line_width(ln) >= min_bhashyam_w]
    if len(bhashyam_wide) >= 1:
        ref_lines = bhashyam_wide
    else:
        wide_lines = [ln for ln in lines if _line_width(ln) >= page_width * 0.55]
        ref_lines = wide_lines if wide_lines else lines

    if not ref_lines:
        return 0.0, float(page_width), 50.0

    x0s = sorted(float(ln["bbox"][0]) for ln in ref_lines)
    x1s = sorted(float(ln["bbox"][2]) for ln in ref_lines)
    heights = [_line_height(ln) for ln in ref_lines]

    body_x0 = x0s[max(0, int(len(x0s) * 0.10))]
    body_x1 = x1s[min(len(x1s) - 1, int(len(x1s) * 0.90))]
    median_h = statistics.median(heights)

    # On verse-heavy pages with 0 lines >= min_bhashyam_w (e.g. pre-merge p. 240),
    # if any medium-wide prose line sits >= 40 px left of body_x0, anchor body_x0 to it.
    if not bhashyam_wide:
        flush_left_prose = [
            float(ln["bbox"][0])
            for ln in lines
            if _line_width(ln) >= page_width * 0.68
            and (body_x0 - float(ln["bbox"][0])) >= 40.0
        ]
        if flush_left_prose:
            body_x0 = min(flush_left_prose)

    return body_x0, body_x1, median_h


def _filter_ornamental_and_bottom_artifacts(
    lines: List[Dict[str, Any]],
    page_w: int,
    page_h: int,
    printed_page: int,
    is_opener: bool,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Deterministically isolate and audit ornamental end-of-discourse tailpieces,
    opener-page headpiece graphics (e.g. p. 233 '->>>)(<---', p. 248 ')<br>77-60',
    p. 276 '--1>-K00>K<1--'), and tiny low-confidence bottom-margin digit smudges
    (e.g. p. 259 '40446') so they do not corrupt verse/Bhashyam boundaries.
    """
    excluded: List[Dict[str, Any]] = []
    remaining: List[Dict[str, Any]] = []
    sorted_lines = sorted(lines, key=lambda ln: (float(ln["bbox"][1]), float(ln["bbox"][0])))

    for idx, ln in enumerate(sorted_lines):
        x0, y0, x1, y1 = [float(v) for v in ln["bbox"]]
        w = max(0.0, x1 - x0)
        h = max(0.0, y1 - y0)
        conf = ln.get("confidence")
        conf_val = float(conf) if isinstance(conf, (int, float)) else 1.0
        raw_txt = str(ln.get("text", "")).strip()
        txt = clean_surya_markup(raw_txt).strip()
        if not txt:
            continue

        non_space = [ch for ch in txt if not ch.isspace()]
        letter_cnt = sum(1 for ch in non_space if ch.isalpha())
        non_letter_ratio = 1.0 - (letter_cnt / max(1, len(non_space)))
        gap_above = (y0 - float(sorted_lines[idx - 1]["bbox"][3])) if idx > 0 else 999.0

        reason: Optional[str] = None
        # 1. Ornamental end-of-discourse tailpiece (large gap, low conf, symbol-heavy)
        if (
            idx > 0
            and gap_above >= 120.0
            and conf_val < 0.70
            and w <= page_w * 0.40
            and non_letter_ratio >= 0.55
        ):
            reason = "ornamental_tailpiece_ocr_artifact"
        # 2. Opener-page ornamental headpiece graphic at top of page (e.g. p. 248 ')<br>77-60')
        elif (
            is_opener
            and y0 < page_h * 0.11
            and conf_val < 0.70
            and (non_letter_ratio >= 0.70 or "<br>" in raw_txt.lower())
        ):
            reason = "ornamental_headpiece_ocr_artifact"
        # 3. Tiny low-confidence bottom-margin digit/symbol smudge (e.g. p. 259 '40446', h=13px)
        elif (
            y0 >= page_h * 0.88
            and h <= 22.0
            and w <= page_w * 0.08
            and conf_val < 0.70
            and re.fullmatch(r"[\d\W_]+", txt) is not None
        ):
            reason = "bottom_margin_ocr_smudge_artifact"

        if reason is not None:
            excluded.append(
                {
                    "printed_page": printed_page,
                    "original_text": ln["text"],
                    "bbox": list(ln["bbox"]),
                    "confidence": ln.get("confidence"),
                    "exclusion_reason": reason,
                }
            )
        else:
            remaining.append(ln)

    return excluded, remaining


def _separate_footnote_lines(
    lines: List[Dict[str, Any]],
    page_height: int,
    body_x0: float,
    body_x1: float,
    body_median_h: float,
    cfg: GeometryConfig,
    expect_leading_orphan_fn: bool = False,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    if not lines:
        return [], []

    sorted_lines = sorted(lines, key=lambda ln: (float(ln["bbox"][1]), float(ln["bbox"][0])))
    body_width = max(1.0, body_x1 - body_x0)
    mid_x = (body_x0 + body_x1) / 2.0
    min_fn_y = page_height * cfg.footnote_min_y_ratio

    def _has_two_col_partner(idx: int) -> bool:
        ln = sorted_lines[idx]
        y0 = float(ln["bbox"][1])
        cx = (float(ln["bbox"][0]) + float(ln["bbox"][2])) / 2.0
        for j, other in enumerate(sorted_lines):
            if j == idx:
                continue
            oy0 = float(other["bbox"][1])
            if abs(oy0 - y0) <= 35.0 or _vertical_overlap_ratio(ln["bbox"], other["bbox"]) > 0.35:
                ow = _line_width(other)
                ocx = (float(other["bbox"][0]) + float(other["bbox"][2])) / 2.0
                if ow <= body_width * cfg.footnote_max_width_ratio_vs_body and (
                    (cx < mid_x and ocx >= mid_x) or (cx >= mid_x and ocx < mid_x)
                ):
                    return True
        return False

    fn_start_y: Optional[float] = None
    for idx, ln in enumerate(sorted_lines):
        y0 = float(ln["bbox"][1])
        if y0 < min_fn_y:
            continue
        h = _line_height(ln)
        w = _line_width(ln)
        txt = clean_surya_markup(ln["text"]).strip()

        is_marker = bool(FOOTNOTE_MARKER_RE.match(txt))
        is_smaller = h <= body_median_h * cfg.footnote_max_height_ratio_vs_body
        is_narrow = w <= body_width * cfg.footnote_max_width_ratio_vs_body
        has_partner = is_narrow and _has_two_col_partner(idx)

        has_gap_above = False
        if idx > 0:
            prev_y1 = float(sorted_lines[idx - 1]["bbox"][3])
            has_gap_above = (y0 - prev_y1) >= (body_median_h * cfg.footnote_min_gap_ratio_vs_body_step)

        if is_marker and is_smaller and (is_narrow or has_gap_above):
            fn_start_y = y0 - 8.0
            break
        if is_smaller and is_narrow and has_partner:
            nearby_marker = is_marker or any(
                FOOTNOTE_MARKER_RE.match(clean_surya_markup(o["text"]).strip())
                for o in sorted_lines[idx : min(len(sorted_lines), idx + 4)]
            )
            if nearby_marker or has_gap_above:
                fn_start_y = y0 - 8.0
                break
        if expect_leading_orphan_fn and is_smaller and has_gap_above:
            fn_start_y = y0 - 8.0
            break

    if fn_start_y is None:
        return sorted_lines, []

    body_lines = [ln for ln in sorted_lines if float(ln["bbox"][1]) < fn_start_y]
    fn_lines = [ln for ln in sorted_lines if float(ln["bbox"][1]) >= fn_start_y]
    return body_lines, fn_lines


def _classify_footnote_record(
    marker: Optional[str],
    raw_lines: List[str],
    confidences: List[Optional[float]],
    page_segments: List[Dict[str, Any]],
    layout_mode: str,
    columns_spanned: List[str],
    footnote_index_on_page: int,
    ambiguous_orphan_start: bool,
    cfg: GeometryConfig,
    is_cross_page_reconstructed: bool = False,
) -> Dict[str, Any]:
    raw_joined = "\n".join(raw_lines)
    rejoined_raw = rejoin_hyphenated_lines(raw_lines)
    rejoined_clean, unres_math = normalize_surya_math_markup(rejoined_raw)
    body_no_marker = FOOTNOTE_MARKER_RE.sub(r"\2", rejoined_clean, count=1).strip()

    has_anandagiri_end = bool(ANANDAGIRI_MARKER_RE.search(body_no_marker))
    has_any_A_paren = bool(re.search(r"\(\s*A\s*\.?\s*\)", body_no_marker))
    ocr_conf = _summarize_confidence(confidences)
    min_conf = ocr_conf["min"]

    review_reasons: List[str] = []
    markers_detected: List[str] = []
    if marker:
        markers_detected.append(f"footnote_symbol:{marker}")
    if has_anandagiri_end:
        markers_detected.append("end_marker:(A)")
    elif has_any_A_paren:
        markers_detected.append("mid_note_marker:(A)")

    if ambiguous_orphan_start:
        review_reasons.append("footnote_without_leading_marker")
    if unres_math:
        review_reasons.append("unresolved_math_markup")
    corruption_sigs = detect_ocr_corruption_signals(body_no_marker, confidences)
    for sig in corruption_sigs:
        review_reasons.append(sig)
    if min_conf is not None and min_conf < cfg.low_confidence_threshold:
        review_reasons.append(f"low_ocr_confidence_{min_conf:.3f}")

    if has_anandagiri_end:
        content_type = CONTENT_TYPE_ANANDAGIRI
        commentator = "Anandagiri (Tika extract via Alladi Mahadeva Sastri)"
        attribution_basis = "explicit_anandagiri_marker_at_note_end"
    elif has_any_A_paren:
        content_type = CONTENT_TYPE_EDITORIAL
        commentator = "Ambiguous (review required)"
        attribution_basis = "ambiguous_mid_note_A_marker"
        review_reasons.append("ambiguous_anandagiri_marker_position")
    elif marker is None:
        content_type = CONTENT_TYPE_EDITORIAL
        commentator = "Ambiguous (review required)"
        attribution_basis = "missing_footnote_marker"
    else:
        content_type = CONTENT_TYPE_EDITORIAL
        commentator = "Alladi Mahadeva Sastri"
        attribution_basis = "no_anandagiri_marker_sastri_editorial_note"

    punct_status, is_colon = classify_punctuation(body_no_marker)
    complete_punct = punct_status == "punctuation_complete"
    if not complete_punct:
        review_reasons.append("possibly_truncated_or_continues_next_page")
        continuation_status = "incomplete_pending_next_page"
        completeness_status = "incomplete_pending_next_page"
    elif is_colon:
        continuation_status = "reconstructed_cross_page" if is_cross_page_reconstructed else "complete_single_page"
        completeness_status = "introductory_colon_block"
    elif is_cross_page_reconstructed:
        continuation_status = "reconstructed_cross_page"
        completeness_status = "complete"
    else:
        continuation_status = "complete_single_page"
        completeness_status = "complete"

    page_start = page_segments[0]["printed_page"]
    page_end = page_segments[-1]["printed_page"]

    return {
        "footnote_index_on_page": footnote_index_on_page,
        "printed_page": page_start,
        "page_start": page_start,
        "page_end": page_end,
        "page_segments": page_segments,
        "layout_mode": layout_mode,
        "columns_spanned": columns_spanned,
        "marker": marker,
        "content_type": content_type,
        "granularity": "footnote",
        "commentator": commentator,
        "is_complete": complete_punct and not is_colon,
        "punctuation_status": punct_status,
        "continuation_status": continuation_status,
        "completeness_status": completeness_status,
        "ocr_confidence": ocr_conf,
        "machine_classification": {
            "content_type": content_type,
            "granularity": "footnote",
            "is_complete": complete_punct and not is_colon,
            "punctuation_status": punct_status,
            "continuation_status": continuation_status,
            "completeness_status": completeness_status,
            "auto_flags": list(review_reasons),
        },
        "attribution_evidence": {
            "commentator": commentator,
            "translator": "Alladi Mahadeva Sastri",
            "basis": attribution_basis,
            "markers_detected": markers_detected,
        },
        "human_verification_status": HUMAN_VERIFICATION_PENDING,
        "verified_by": None,
        "verified_at": None,
        "unresolved_math_expressions": unres_math,
        "ocr_corruption_signals": corruption_sigs,
        "needs_human_review": bool(review_reasons),
        "review_reasons": review_reasons,
        "raw_ocr_text": raw_joined,
        "derived_text": body_no_marker,
        "normalized_search_text": normalize_for_search(body_no_marker),
        "min_confidence": min_conf,
        "bboxes": [b for seg in page_segments for b in seg["bboxes"]],
    }


def reconstruct_footnotes(
    fn_lines: List[Dict[str, Any]],
    body_x0: float,
    body_x1: float,
    printed_page: int,
    cfg: GeometryConfig,
) -> List[Dict[str, Any]]:
    if not fn_lines:
        return []

    body_width = max(1.0, body_x1 - body_x0)
    mid_x = (body_x0 + body_x1) / 2.0

    narrow_count = sum(
        1 for ln in fn_lines if _line_width(ln) <= body_width * cfg.two_col_max_line_width_ratio
    )
    has_right_col = any(
        ((float(ln["bbox"][0]) + float(ln["bbox"][2])) / 2.0) >= mid_x
        and float(ln["bbox"][0]) >= (mid_x - body_width * 0.08)
        for ln in fn_lines
    )
    is_two_column = (narrow_count >= 2) and has_right_col

    if is_two_column:
        left_col = [
            ln
            for ln in fn_lines
            if ((float(ln["bbox"][0]) + float(ln["bbox"][2])) / 2.0) < mid_x
        ]
        right_col = [
            ln
            for ln in fn_lines
            if ((float(ln["bbox"][0]) + float(ln["bbox"][2])) / 2.0) >= mid_x
        ]
        left_col.sort(key=lambda ln: (float(ln["bbox"][1]), float(ln["bbox"][0])))
        right_col.sort(key=lambda ln: (float(ln["bbox"][1]), float(ln["bbox"][0])))
        ordered_lines = [(ln, "left") for ln in left_col] + [
            (ln, "right") for ln in right_col
        ]
    else:
        single_sorted = sorted(fn_lines, key=lambda ln: (float(ln["bbox"][1]), float(ln["bbox"][0])))
        ordered_lines = [(ln, "single") for ln in single_sorted]

    raw_notes: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None

    for ln, col_name in ordered_lines:
        txt = clean_surya_markup(ln["text"]).strip()
        m = FOOTNOTE_MARKER_RE.match(txt)
        if m:
            if current is not None:
                raw_notes.append(current)
            current = {
                "marker": "*" if m.group(1) == "∗" else m.group(1),
                "columns_spanned": [col_name],
                "raw_lines": [ln["text"]],
                "bboxes": [ln["bbox"]],
                "confidences": [ln.get("confidence")],
                "ambiguous_orphan_start": False,
            }
        else:
            if current is None:
                current = {
                    "marker": None,
                    "columns_spanned": [col_name],
                    "raw_lines": [ln["text"]],
                    "bboxes": [ln["bbox"]],
                    "confidences": [ln.get("confidence")],
                    "ambiguous_orphan_start": True,
                }
            else:
                if col_name not in current["columns_spanned"]:
                    current["columns_spanned"].append(col_name)
                current["raw_lines"].append(ln["text"])
                current["bboxes"].append(ln["bbox"])
                current["confidences"].append(ln.get("confidence"))

    if current is not None:
        raw_notes.append(current)

    layout_mode = "two_column" if is_two_column else "single_column"
    classified: List[Dict[str, Any]] = []
    for idx, note in enumerate(raw_notes, start=1):
        seg = {
            "printed_page": printed_page,
            "raw_ocr_text": "\n".join(note["raw_lines"]),
            "line_count": len(note["raw_lines"]),
            "bboxes": note["bboxes"],
            "confidences": note["confidences"],
        }
        classified.append(
            _classify_footnote_record(
                marker=note["marker"],
                raw_lines=note["raw_lines"],
                confidences=note["confidences"],
                page_segments=[seg],
                layout_mode=layout_mode,
                columns_spanned=note["columns_spanned"],
                footnote_index_on_page=idx,
                ambiguous_orphan_start=note["ambiguous_orphan_start"],
                cfg=cfg,
            )
        )
    return classified


def _decode_ocr_verse_variant(token: str) -> Optional[int]:
    """Decode narrow OCR digit confusions (e.g. 'ĮI' -> 11, 'I4' -> 14, 'IO' -> 10, 'g' -> 9)."""
    trans = str.maketrans(
        {"I": "1", "l": "1", "Į": "1", "Ì": "1", "|": "1", "O": "0", "g": "9", "q": "9"}
    )
    mapped = token.translate(trans)
    if mapped.isdigit():
        val = int(mapped)
        if 1 <= val <= 78:
            return val
    return None


def _detect_verse_only_page(
    body_lines: List[Dict[str, Any]],
    body_width: float,
    cfg: GeometryConfig,
) -> bool:
    """
    True when a page contains Gita verse translations without any full-width
    Bhashyam prose (0 lines reaching >= full_bhashyam_min_width_px after
    header/footer/footnote separation).
    """
    full_bhashyam_count = sum(
        1 for ln in body_lines if _line_width(ln) >= cfg.full_bhashyam_min_width_px
    )
    if full_bhashyam_count >= 1:
        return False
    numbered_starts = 0
    for ln in body_lines:
        txt = LEADING_STRAY_DOT_RE.sub("", clean_surya_markup(ln["text"]).strip())
        if VERSE_RANGE_START_RE.match(txt) or VERSE_START_RE.match(txt):
            numbered_starts += 1
    return numbered_starts >= 1


def _is_truly_centered_heading(
    ln: Dict[str, Any],
    body_x0: float,
    body_x1: float,
    body_width: float,
    is_verse_only_page: bool,
    cfg: GeometryConfig,
) -> bool:
    """
    Distinguish a genuinely centered section sub-heading (symmetric left & right
    margins, narrow width, no trailing comma/hyphen) from a left-aligned short
    final verse line (which has a moderate left indent and a huge right margin).
    """
    w = _line_width(ln)
    if w > body_width * cfg.centered_max_width_ratio:
        return False
    x0, _, x1, _ = [float(v) for v in ln["bbox"]]
    left_indent = x0 - body_x0
    right_indent = body_x1 - x1
    min_margin = 55.0 if is_verse_only_page else cfg.centered_min_margin_px
    if left_indent < min_margin or right_indent < min_margin:
        return False
    return abs(left_indent - right_indent) <= cfg.centered_max_asymmetry_px


def _has_unclosed_quotation(prose_lines: List[Dict[str, Any]]) -> bool:
    """True when accumulated prose lines contain an unclosed double quotation."""
    if not prose_lines:
        return False
    combined = "\n".join(clean_surya_markup(ln["text"]) for ln in prose_lines)
    ascii_quotes = combined.count('"')
    open_curly = combined.count("“")
    close_curly = combined.count("”")
    return (ascii_quotes % 2 == 1) or (open_curly > close_curly)


def _classify_centered_prose_line(
    txt: str,
    current_prose_lines: List[Dict[str, Any]],
    preceded_by_speaker_or_intro: bool,
) -> Tuple[str, str]:
    """
    Classify a centered or symmetrically indented line in prose context as one of:
      - ('heading', reason): genuine section sub-heading or ornamental rule
      - ('quotation_or_prose', reason): indented scriptural quotation or prose continuation
      - ('ambiguous', reason): cannot be safely classified as a heading; retain in Bhashyam
        and flag for human review rather than silently discarding.
    """
    if not txt:
        return "quotation_or_prose", "empty_line"

    if ORNAMENTAL_SEPARATOR_RE.match(txt):
        return "heading", "ornamental_separator"

    # Explicit non-heading / quotation / footnote / citation markers on the line itself
    if txt.startswith(("(", "[")):
        return "quotation_or_prose", "parenthetical_or_bracketed_line"
    if txt.startswith(('"', "'", "“", "‘", "„", "«", "...")):
        return "quotation_or_prose", "starts_with_quotation_mark"
    if txt.startswith(("*", "∗", "★", "†", "‡", "§", "¶")):
        return "quotation_or_prose", "starts_with_footnote_marker"
    if ANANDAGIRI_MARKER_RE.search(txt):
        return "quotation_or_prose", "contains_anandagiri_marker"
    if SCRIPTURAL_CITATION_RE.search(txt):
        return "quotation_or_prose", "contains_scriptural_citation"
    if '"' in txt or "”" in txt or "“" in txt:
        return "quotation_or_prose", "contains_quotation_mark"
    if txt[0].islower():
        return "quotation_or_prose", "lowercase_prose_continuation"
    if txt[-1] in (",", ";", "-", "—", "–", ":"):
        return "quotation_or_prose", "ends_with_continuation_punctuation"

    # Quotation / continuation context from preceding Bhashyam prose
    if current_prose_lines:
        prev_txt = clean_surya_markup(current_prose_lines[-1]["text"]).strip()
        if prev_txt.endswith((":", ":—", ":-")):
            return "quotation_or_prose", "preceded_by_colon_intro"
        if QUOTATION_INTRO_PHRASE_RE.search(prev_txt):
            return "quotation_or_prose", "preceded_by_quotation_intro_phrase"
        if _has_unclosed_quotation(current_prose_lines):
            return "quotation_or_prose", "inside_unclosed_quotation"
        if prev_txt and not SENTENCE_END_NO_COLON_RE.search(prev_txt):
            return "quotation_or_prose", "preceding_prose_incomplete"

    # Genuine section sub-heading: uppercase start, ends with '.' or '?', or ALL-CAPS title
    alpha_chars = [ch for ch in txt if ch.isalpha()]
    is_all_caps = bool(alpha_chars) and all(ch.isupper() for ch in alpha_chars)
    if txt[0].isupper() and (txt.endswith((".", "?")) or is_all_caps):
        return "heading", "genuine_section_heading"

    # Ambiguous centered line: never silently discard from Bhashyam; retain & flag for review
    return "ambiguous", "ambiguous_centered_line_retained_in_bhashyam"


def _match_verse_start(
    ln: Dict[str, Any],
    left_indent: float,
    right_indent: float,
    body_width: float,
    is_verse_only_page: bool,
    last_sastri_verse_num: Optional[int],
    preceded_by_speaker_or_intro: bool,
    cfg: GeometryConfig,
) -> Optional[Tuple[int, int, str, bool]]:
    """
    Match a numbered Gita verse or verse-range start line.
    Returns (start_num, end_num, basis, is_ocr_variant) or None.
    """
    raw_cleaned = clean_surya_markup(ln["text"]).strip()
    txt = LEADING_STRAY_DOT_RE.sub("", raw_cleaned)
    had_stray_dot = txt != raw_cleaned
    was_merged = bool(ln.get("was_merged_row"))

    has_verse_geometry = (
        is_verse_only_page
        or (
            (left_indent >= cfg.verse_first_line_min_left_indent_px or (was_merged and left_indent >= 25.0))
            and (
                right_indent >= cfg.verse_min_right_indent_px
                or _line_width(ln) < body_width * 0.88
                or (left_indent >= 85.0 and _line_width(ln) < body_width * 0.93)
                or (was_merged and right_indent >= 12.0)
            )
        )
    )
    if not has_verse_geometry:
        return None

    # 1. Verse range: e.g. '20-22. Then seeing...'
    mr = VERSE_RANGE_START_RE.match(txt)
    if mr:
        s_num, e_num = int(mr.group(1)), int(mr.group(2))
        if 1 <= s_num < e_num <= 78 and (e_num - s_num) <= 6:
            return s_num, e_num, "explicit_verse_range_pattern", False

    # 2. Standard numbered verse: '16. Of the unreal...' (or '· 3. In this world...' on p. 80)
    m = VERSE_START_RE.match(txt)
    if m:
        num = int(m.group(1))
        if 1 <= num <= 78:
            basis = "numbered_verse_after_stray_dot" if had_stray_dot else "explicit_numbered_verse_pattern"
            return num, num, basis, False

    # 3. No-dot verse number ('7 My...', '35 The...', '22 I have...') ONLY when corroborated
    mnd = VERSE_NO_DOT_START_RE.match(txt)
    if mnd:
        num = int(mnd.group(1))
        if (last_sastri_verse_num is not None and num == last_sastri_verse_num + 1) or (
            is_verse_only_page and last_sastri_verse_num is None and num == 1
        ):
            return num, num, "corroborated_no_dot_verse_sequence", False

    # 4. Narrow OCR variant ('ĮI,' -> 11, 'I4.' -> 14, 'IO' -> 10, 'g.' -> 9 on p. 86)
    mv = VERSE_OCR_VARIANT_RE.match(txt)
    if mv and not mv.group(1).isdigit() and mv.group(2) and mv.group(2)[0] in '"\'“‘ABCDEFGHIJKLMNOPQRSTUVWXYZ':
        decoded = _decode_ocr_verse_variant(mv.group(1))
        if decoded is not None:
            # Single-letter 'g'/'q' -> 9 requires exact +1 sequence corroboration
            if mv.group(1) in ("g", "q"):
                seq_match = last_sastri_verse_num is not None and decoded == last_sastri_verse_num + 1
            else:
                seq_match = (
                    last_sastri_verse_num is not None
                    and last_sastri_verse_num < decoded <= last_sastri_verse_num + 2
                )
            # Corroborated Discourse-opening 'I.' -> 1 (e.g. p. 166 6.1, p. 265 12.1)
            is_corroborated_opening_one = (
                decoded == 1
                and last_sastri_verse_num is None
                and re.match(r"^\s*[IlĮÌ|]\.\s+", txt) is not None
                and (preceded_by_speaker_or_intro or left_indent >= 85.0)
            )
            if (
                seq_match
                or is_corroborated_opening_one
                or (was_merged and preceded_by_speaker_or_intro and mv.group(1) not in ("g", "q"))
            ):
                return decoded, decoded, f"corroborated_ocr_variant:{mv.group(1)}", True

    return None


def _classify_non_verse_prose_attribution(
    granularity: str,
    discourse: Optional[int],
    printed_page: int,
    derived_text: str,
    line_count: int,
    is_opener_page: bool,
    is_verse_only_page: bool,
    is_bracketed_interpolation: bool,
    seen_upodghata_start: bool,
) -> Tuple[str, Optional[str], Optional[str], str, List[str]]:
    """
    Strict evidence-based authorship & content-type attribution for non-verse blocks (Item 4).
    Returns (content_type, commentator, translator, attribution_basis, extra_review_reasons).
    """
    stripped = derived_text.strip()
    extra_reasons: List[str] = []

    if re.match(r"^\s*[-_]{3,}\s*$", stripped):
        return (
            CONTENT_TYPE_PARATEXT,
            None,
            None,
            "decorative_divider_rule",
            ["decorative_rule_line"],
        )

    if BOOK_TITLE_PARATEXT_RE.match(stripped):
        return (
            CONTENT_TYPE_PARATEXT,
            None,
            "Alladi Mahadeva Sastri",
            "book_title_frontmatter_paratext",
            [],
        )

    # Short 1-2 line discourse opener subtitle / editorial summary on an actual opener page (e.g. p. 7 & p. 14)
    if granularity == "discourse_intro" and is_opener_page and line_count <= 2:
        return (
            CONTENT_TYPE_PARATEXT,
            None,
            "Alladi Mahadeva Sastri",
            "discourse_opener_title_or_editorial_summary",
            [],
        )

    # Any stray non-verse fragment on a verse-only page cannot be assumed Shankara Bhashyam
    if is_verse_only_page:
        return (
            CONTENT_TYPE_UNRESOLVED,
            None,
            "Alladi Mahadeva Sastri",
            "non_verse_fragment_on_verse_only_page",
            ["unresolved_fragment_on_verse_only_page"],
        )

    # Bracketed [...] interpolations in body text (e.g. pp. 1-2, p. 4)
    if is_bracketed_interpolation or stripped.startswith("["):
        has_third_person = bool(THIRD_PERSON_COMMENTATOR_RE.search(stripped))
        has_anandagiri_end = bool(ANANDAGIRI_MARKER_RE.search(stripped))
        if has_anandagiri_end and not has_third_person:
            return (
                CONTENT_TYPE_ANANDAGIRI,
                "Anandagiri (Tika extract via Alladi Mahadeva Sastri)",
                "Alladi Mahadeva Sastri",
                "bracketed_body_interpolation_ending_with_A_marker",
                [],
            )
        if has_third_person or "(Anandagiri)" in stripped:
            return (
                CONTENT_TYPE_TRANSLATOR_INTRO,
                "Alladi Mahadeva Sastri (incorporating Anandagiri note)",
                "Alladi Mahadeva Sastri",
                "bracketed_translator_editor_commentary_note",
                ["bracketed_non_shankara_intro_note"],
            )
        return (
            CONTENT_TYPE_UNRESOLVED,
            None,
            "Alladi Mahadeva Sastri",
            "unattributed_bracketed_interpolation",
            ["unresolved_bracketed_interpolation"],
        )

    # Any prose referring to 'the commentator' in third person cannot be assumed Shankara
    if THIRD_PERSON_COMMENTATOR_RE.search(stripped):
        return (
            CONTENT_TYPE_TRANSLATOR_INTRO,
            "Alladi Mahadeva Sastri",
            "Alladi Mahadeva Sastri",
            "third_person_reference_to_commentator",
            ["third_person_commentator_reference"],
        )

    # Work Introduction on p. 1 before Shankara's Upodghata ('The Lord created the universe...' on p. 2)
    if granularity == "work_intro" and not seen_upodghata_start:
        return (
            CONTENT_TYPE_UNRESOLVED,
            None,
            "Alladi Mahadeva Sastri",
            "pre_upodghata_epigraph_or_invocation_unresolved",
            ["work_intro_pre_upodghata_requires_attribution_review"],
        )

    return (
        CONTENT_TYPE_SHANKARA_BHASHYAM,
        "Adi Shankaracharya",
        "Alladi Mahadeva Sastri",
        "main_body_prose_shankara_bhashyam",
        [],
    )


def segment_page(
    page_ckpt: Dict[str, Any],
    active_discourse: Optional[int],
    active_verse_id: Optional[str],
    cfg: GeometryConfig,
    expect_verse_continuation: bool = False,
    expect_orphan_footnote: bool = False,
    last_sastri_verse_num: Optional[int] = None,
    in_bracketed_interpolation: bool = False,
    seen_upodghata_start: bool = False,
) -> Dict[str, Any]:
    printed_page = int(page_ckpt["printed_page"])
    page_w = int(page_ckpt["page_width_px"])
    page_h = int(page_ckpt["page_height_px"])
    all_lines: List[Dict[str, Any]] = list(page_ckpt.get("text_lines", []))

    is_opener = _is_opener_page(all_lines, printed_page)
    headers_excluded, rem1, header_discourse, ambiguous_headers = _detect_header_lines_with_ambiguous(
        all_lines, page_w, page_h, printed_page, cfg
    )
    footers, rem2 = _detect_footer_lines(rem1, page_w, page_h, cfg)
    specks_excluded, rem3_pre = _filter_outer_margin_specks(rem2, page_w, printed_page, cfg)
    artifacts_excluded, rem3 = _filter_ornamental_and_bottom_artifacts(
        rem3_pre, page_w, page_h, printed_page, is_opener
    )
    specks_excluded.extend(artifacts_excluded)

    body_x0, body_x1, body_median_h = _estimate_body_margins(rem3, page_w, cfg)
    body_width = max(1.0, body_x1 - body_x0)

    raw_body_lines, fn_lines = _separate_footnote_lines(
        rem3,
        page_h,
        body_x0,
        body_x1,
        body_median_h,
        cfg,
        expect_leading_orphan_fn=expect_orphan_footnote,
    )

    body_lines = merge_same_row_lines(raw_body_lines, body_width, cfg)
    if body_lines:
        body_x0, body_x1, body_median_h = _estimate_body_margins(body_lines, page_w, cfg)
        body_width = max(1.0, body_x1 - body_x0)

    is_verse_only_page = _detect_verse_only_page(body_lines, body_width, cfg)

    current_discourse = active_discourse
    if current_discourse is None and header_discourse is not None:
        current_discourse = header_discourse

    current_verse_id = active_verse_id
    current_last_sastri_num = last_sastri_verse_num
    in_work_intro = printed_page < 7 and current_discourse is None
    seen_verse_in_discourse = current_verse_id is not None
    active_bracket_interp = in_bracketed_interpolation
    upodghata_started = seen_upodghata_start

    # Capture leading indented verse continuation if previous contiguous page ended mid-verse
    leading_verse_cont_lines: List[Dict[str, Any]] = []
    start_idx = 0
    if expect_verse_continuation and body_lines:
        for i, ln in enumerate(body_lines):
            txt = LEADING_STRAY_DOT_RE.sub("", clean_surya_markup(ln["text"]).strip())
            x0, _, x1, _ = [float(v) for v in ln["bbox"]]
            left_indent = x0 - body_x0
            right_indent = body_x1 - x1
            is_centered = _is_truly_centered_heading(
                ln, body_x0, body_x1, body_width, is_verse_only_page, cfg
            )
            mnd_cont = VERSE_NO_DOT_START_RE.match(txt)
            is_next_nodot_verse = bool(
                mnd_cont
                and current_last_sastri_num is not None
                and int(mnd_cont.group(1)) == current_last_sastri_num + 1
            )
            if (
                VERSE_START_RE.match(txt)
                or VERSE_RANGE_START_RE.match(txt)
                or is_next_nodot_verse
                or SPEAKER_LINE_RE.match(txt)
                or DISCOURSE_OPENER_RE.search(txt)
            ):
                break
            is_verse_cont = (
                (is_verse_only_page and not is_centered)
                or (
                    i == 0
                    and bool(txt)
                    and txt[0].islower()
                    and not is_centered
                    and right_indent >= cfg.verse_min_right_indent_px
                )
                or (
                    left_indent >= cfg.verse_open_continuation_min_left_indent_px
                    and not is_centered
                    and (right_indent >= cfg.verse_min_right_indent_px or _line_width(ln) < body_width * 0.65)
                )
            )
            if is_verse_cont:
                leading_verse_cont_lines.append(ln)
                start_idx = i + 1
                if SENTENCE_END_NO_COLON_RE.search(txt) and _line_width(ln) <= body_width * 0.62:
                    break
            else:
                break

    verses_found: List[Dict[str, Any]] = []
    prose_blocks: List[Dict[str, Any]] = []
    sub_headings: List[str] = []

    current_verse_lines: List[Dict[str, Any]] = []
    current_verse_start: Optional[int] = None
    current_verse_end: Optional[int] = None
    current_verse_basis: str = ""
    current_verse_is_ocr_variant: bool = False

    current_prose_lines: List[Dict[str, Any]] = []
    current_prose_granularity: Optional[str] = None
    current_prose_verse_id: Optional[str] = None
    current_prose_bracketed: bool = False
    current_prose_extra_review_reasons: List[str] = []
    current_speaker: Optional[str] = None
    preceded_by_speaker_or_intro = False
    last_body_element_kind: Optional[str] = None
    first_body_element_kind: Optional[str] = (
        "verse_continuation" if leading_verse_cont_lines else None
    )

    def _strip_verse_prefix(rejoined_clean: str, is_range: bool, is_ocr_var: bool) -> str:
        s = LEADING_STRAY_DOT_RE.sub("", rejoined_clean.strip())
        if is_range:
            return VERSE_RANGE_START_RE.sub(r"\3", s, count=1).strip()
        if is_ocr_var:
            return VERSE_OCR_VARIANT_RE.sub(r"\2", s, count=1).strip()
        out = VERSE_START_RE.sub(r"\2", s, count=1).strip()
        if out == s:
            out = VERSE_NO_DOT_START_RE.sub(r"\2", s, count=1).strip()
        return out

    def _flush_verse(at_page_end: bool = False) -> None:
        nonlocal current_verse_lines, current_verse_start, current_verse_end
        nonlocal current_verse_basis, current_verse_is_ocr_variant
        nonlocal current_verse_id, current_last_sastri_num
        nonlocal seen_verse_in_discourse, last_body_element_kind, first_body_element_kind
        if not current_verse_lines or current_verse_start is None or current_verse_end is None:
            current_verse_lines = []
            current_verse_start = None
            current_verse_end = None
            return

        is_range = current_verse_end > current_verse_start
        content_type = CONTENT_TYPE_VERSE_RANGE if is_range else CONTENT_TYPE_GITA
        raw_lines = [ln["text"] for ln in current_verse_lines]
        rejoined_raw = rejoin_hyphenated_lines(raw_lines)
        rejoined_clean, unres_math = normalize_surya_math_markup(rejoined_raw)
        clean_translation = _strip_verse_prefix(
            rejoined_clean, is_range, current_verse_is_ocr_variant
        )

        orig_bboxes, orig_confs = _expand_source_bboxes_and_confs(current_verse_lines)
        ocr_conf = _summarize_confidence(orig_confs)
        min_conf = ocr_conf["min"]

        review_reasons: List[str] = []
        covered_ids: List[str] = []

        if current_discourse is None:
            canonical_id = None
            mapping_rule = "discourse_unknown_in_partial_mode"
            review_reasons.append("discourse_unknown_for_verse")
        elif is_range:
            mapping_ok = True
            for vn in range(current_verse_start, current_verse_end + 1):
                cid, needs_rev, mrule = map_sastri_verse_to_canonical(current_discourse, vn)
                if cid is not None and not needs_rev:
                    covered_ids.append(cid)
                else:
                    mapping_ok = False
                    review_reasons.append(f"ambiguous_range_member_{vn}:{mrule}")
            canonical_id = covered_ids[0] if covered_ids else None
            mapping_rule = "verse_range_mapped" if mapping_ok else "verse_range_partial_or_ambiguous"
        else:
            canonical_id, needs_rev, mapping_rule = map_sastri_verse_to_canonical(
                current_discourse, current_verse_start
            )
            if canonical_id is not None:
                covered_ids = [canonical_id]
            if needs_rev:
                review_reasons.append(mapping_rule)

        if current_verse_is_ocr_variant:
            review_reasons.append("ocr_verse_number_variant_inferred")
        if unres_math:
            review_reasons.append("unresolved_math_markup")
        corruption_sigs = detect_ocr_corruption_signals(clean_translation, orig_confs)
        for sig in corruption_sigs:
            review_reasons.append(sig)
        if min_conf is not None and min_conf < cfg.low_confidence_threshold:
            review_reasons.append(f"low_ocr_confidence_{min_conf:.3f}")

        punct_status, is_colon = classify_punctuation(clean_translation)
        complete_punct = punct_status == "punctuation_complete"
        if not complete_punct:
            continuation_status = (
                "incomplete_pending_next_page"
                if at_page_end
                else "incomplete_missing_terminal_punctuation"
            )
            completeness_status = continuation_status
            review_reasons.append(continuation_status)
        elif is_colon:
            continuation_status = "complete_single_page"
            completeness_status = "introductory_colon_block"
        else:
            continuation_status = "complete_single_page"
            completeness_status = "complete"

        seg = {
            "printed_page": printed_page,
            "raw_ocr_text": "\n".join(raw_lines),
            "line_count": len(raw_lines),
            "bboxes": orig_bboxes,
            "confidences": orig_confs,
        }

        marker_label = (
            f"verse_range:{current_verse_start}-{current_verse_end}"
            if is_range
            else f"verse_number:{current_verse_start}"
        )

        verses_found.append(
            {
                "content_type": content_type,
                "printed_page": printed_page,
                "page_start": printed_page,
                "page_end": printed_page,
                "page_segments": [seg],
                "discourse": current_discourse,
                "sastri_verse_number": current_verse_start,
                "sastri_verse_range_end": current_verse_end if is_range else None,
                "source_verse_range": (
                    f"{current_discourse}.{current_verse_start}-{current_verse_end}"
                    if is_range and current_discourse is not None
                    else (f"{current_verse_start}-{current_verse_end}" if is_range else None)
                ),
                "canonical_verse_id": canonical_id,
                "covered_verse_ids": covered_ids,
                "has_overlapping_canonical_coverage": False,
                "overlapping_canonical_verse_ids": [],
                "conflicting_source_ranges": [],
                "mapping_rule": mapping_rule,
                "speaker_prefix": current_speaker,
                "is_complete": complete_punct and not is_colon,
                "punctuation_status": punct_status,
                "continuation_status": continuation_status,
                "completeness_status": completeness_status,
                "ends_at_page_bottom": at_page_end,
                "ocr_confidence": ocr_conf,
                "machine_classification": {
                    "content_type": content_type,
                    "granularity": "verse_span" if is_range else "verse",
                    "is_complete": complete_punct and not is_colon,
                    "punctuation_status": punct_status,
                    "continuation_status": continuation_status,
                    "completeness_status": completeness_status,
                    "auto_flags": list(review_reasons),
                },
                "attribution_evidence": {
                    "commentator": None,
                    "translator": "Alladi Mahadeva Sastri",
                    "basis": current_verse_basis,
                    "markers_detected": [marker_label],
                },
                "human_verification_status": HUMAN_VERIFICATION_PENDING,
                "verified_by": None,
                "verified_at": None,
                "unresolved_math_expressions": unres_math,
                "ocr_corruption_signals": corruption_sigs,
                "raw_ocr_text": "\n".join(raw_lines),
                "derived_text": clean_translation,
                "normalized_search_text": normalize_for_search(clean_translation),
                "min_confidence": min_conf,
                "needs_human_review": bool(review_reasons),
                "review_reasons": review_reasons,
                "bboxes": orig_bboxes,
            }
        )
        if covered_ids:
            current_verse_id = covered_ids[-1]
        current_last_sastri_num = current_verse_end
        seen_verse_in_discourse = True
        if first_body_element_kind is None:
            first_body_element_kind = "verse"
        last_body_element_kind = "verse"
        current_verse_lines = []
        current_verse_start = None
        current_verse_end = None
        current_verse_basis = ""
        current_verse_is_ocr_variant = False

    def _flush_prose(at_page_end: bool = False) -> None:
        nonlocal current_prose_lines, current_prose_granularity, current_prose_verse_id
        nonlocal current_prose_bracketed, current_prose_extra_review_reasons
        nonlocal last_body_element_kind, first_body_element_kind
        if not current_prose_lines:
            return
        raw_lines = [ln["text"] for ln in current_prose_lines]
        rejoined_raw = rejoin_hyphenated_lines(raw_lines)
        rejoined_clean, unres_math = normalize_surya_math_markup(rejoined_raw)
        orig_bboxes, orig_confs = _expand_source_bboxes_and_confs(current_prose_lines)
        ocr_conf = _summarize_confidence(orig_confs)
        min_conf = ocr_conf["min"]

        gran = current_prose_granularity or (
            "work_intro"
            if in_work_intro
            else ("discourse_intro" if not seen_verse_in_discourse else "verse")
        )

        ctype, commentator, translator, attr_basis, attr_reasons = (
            _classify_non_verse_prose_attribution(
                granularity=gran,
                discourse=current_discourse,
                printed_page=printed_page,
                derived_text=rejoined_clean,
                line_count=len(current_prose_lines),
                is_opener_page=is_opener,
                is_verse_only_page=is_verse_only_page,
                is_bracketed_interpolation=current_prose_bracketed,
                seen_upodghata_start=upodghata_started,
            )
        )

        review_reasons: List[str] = list(attr_reasons)
        for extra_reason in current_prose_extra_review_reasons:
            if extra_reason not in review_reasons:
                review_reasons.append(extra_reason)
        if ctype == CONTENT_TYPE_SHANKARA_BHASHYAM and gran == "verse" and current_prose_verse_id is None:
            review_reasons.append("active_verse_unknown_for_commentary_span")
        if unres_math:
            review_reasons.append("unresolved_math_markup")
        corruption_sigs = detect_ocr_corruption_signals(rejoined_clean, orig_confs)
        for sig in corruption_sigs:
            if sig not in review_reasons:
                review_reasons.append(sig)
        if min_conf is not None and min_conf < cfg.low_confidence_threshold:
            review_reasons.append(f"low_ocr_confidence_{min_conf:.3f}")

        punct_status, is_colon = classify_punctuation(rejoined_clean)
        complete_punct = punct_status == "punctuation_complete"

        if ctype == CONTENT_TYPE_PARATEXT:
            continuation_status = "complete_single_page"
            completeness_status = "paratext_heading"
        elif not complete_punct and at_page_end:
            continuation_status = "incomplete_pending_next_page"
            completeness_status = "incomplete_pending_next_page"
            review_reasons.append("bhashyam_continues_onto_next_page")
        elif not complete_punct:
            continuation_status = "incomplete_missing_terminal_punctuation"
            completeness_status = "incomplete_missing_terminal_punctuation"
        elif is_colon:
            continuation_status = "complete_single_page"
            completeness_status = "introductory_colon_block"
        else:
            continuation_status = "complete_single_page"
            completeness_status = "complete"

        seg = {
            "printed_page": printed_page,
            "raw_ocr_text": "\n".join(raw_lines),
            "line_count": len(raw_lines),
            "bboxes": orig_bboxes,
            "confidences": orig_confs,
        }

        prose_blocks.append(
            {
                "content_type": ctype,
                "commentator": commentator,
                "translator": translator,
                "granularity": gran,
                "printed_page": printed_page,
                "page_start": printed_page,
                "page_end": printed_page,
                "page_segments": [seg],
                "discourse": current_discourse,
                "verse_id": current_prose_verse_id if gran == "verse" else None,
                "is_complete": complete_punct and not is_colon and ctype != CONTENT_TYPE_UNRESOLVED,
                "punctuation_status": punct_status,
                "continuation_status": continuation_status,
                "completeness_status": completeness_status,
                "is_bracketed_interpolation": current_prose_bracketed,
                "starts_at_page_top": first_body_element_kind is None,
                "ends_at_page_bottom": at_page_end,
                "ocr_confidence": ocr_conf,
                "machine_classification": {
                    "content_type": ctype,
                    "granularity": gran,
                    "is_complete": complete_punct and not is_colon and ctype != CONTENT_TYPE_UNRESOLVED,
                    "punctuation_status": punct_status,
                    "continuation_status": continuation_status,
                    "completeness_status": completeness_status,
                    "auto_flags": list(review_reasons),
                },
                "attribution_evidence": {
                    "commentator": commentator,
                    "translator": translator,
                    "basis": attr_basis,
                    "markers_detected": [f"granularity:{gran}"],
                },
                "human_verification_status": HUMAN_VERIFICATION_PENDING,
                "verified_by": None,
                "verified_at": None,
                "unresolved_math_expressions": unres_math,
                "ocr_corruption_signals": corruption_sigs,
                "raw_ocr_text": "\n".join(raw_lines),
                "derived_text": rejoined_clean,
                "normalized_search_text": normalize_for_search(rejoined_clean),
                "min_confidence": min_conf,
                "needs_human_review": bool(review_reasons) or ctype == CONTENT_TYPE_UNRESOLVED,
                "review_reasons": review_reasons,
                "line_count": len(current_prose_lines),
            }
        )
        if first_body_element_kind is None:
            first_body_element_kind = "bhashyam"
        last_body_element_kind = "bhashyam"
        current_prose_lines = []
        current_prose_granularity = None
        current_prose_verse_id = None
        current_prose_bracketed = False
        current_prose_extra_review_reasons = []

    for ln in body_lines[start_idx:]:
        txt = clean_surya_markup(ln["text"]).strip()
        x0, y0, x1, _ = [float(v) for v in ln["bbox"]]
        left_indent = x0 - body_x0
        right_indent = body_x1 - x1
        is_centered = _is_truly_centered_heading(
            ln, body_x0, body_x1, body_width, is_verse_only_page, cfg
        )

        # 1. Discourse opener heading ('FIRST DISCOURSE.', 'SECOND DISCOURSE.', etc.)
        disc_match = DISCOURSE_OPENER_RE.search(txt)
        if disc_match and (is_centered or y0 < page_h * 0.25):
            _flush_verse(at_page_end=False)
            _flush_prose(at_page_end=False)
            current_discourse = DISCOURSE_ORDINALS[disc_match.group(1).upper()]
            current_verse_id = None
            current_last_sastri_num = None
            in_work_intro = False
            seen_verse_in_discourse = False
            active_bracket_interp = False
            preceded_by_speaker_or_intro = True
            if first_body_element_kind is None:
                first_body_element_kind = "heading"
            sub_headings.append(txt)
            # Record opener heading explicitly as paratext
            current_prose_granularity = "discourse_intro"
            current_prose_lines = [ln]
            _flush_prose(at_page_end=False)
            continue

        # 2. Book title / frontmatter paratext lines on page 1
        if printed_page == 1 and (
            BOOK_TITLE_PARATEXT_RE.match(txt)
            or (re.search(r"\bINTRODUCTION\.?\b", txt, re.IGNORECASE) and (is_centered or y0 < page_h * 0.40))
        ):
            _flush_verse(at_page_end=False)
            _flush_prose(at_page_end=False)
            in_work_intro = True
            if first_body_element_kind is None:
                first_body_element_kind = "heading"
            sub_headings.append(txt)
            current_prose_granularity = "work_intro"
            current_prose_lines = [ln]
            _flush_prose(at_page_end=False)
            continue

        # 3. Speaker line ('The Blessed Lord said:', 'Arjuna said:', 'Samjaya said:')
        if SPEAKER_LINE_RE.match(txt) and (is_centered or _line_width(ln) < body_width * 0.50):
            _flush_verse(at_page_end=False)
            _flush_prose(at_page_end=False)
            current_speaker = txt
            preceded_by_speaker_or_intro = True
            if first_body_element_kind is None:
                first_body_element_kind = "speaker"
            continue

        # 4. Verse start (single verse, range, verse-only page, or corroborated OCR variant)
        effective_last_sastri = (
            current_verse_end if current_verse_end is not None else current_last_sastri_num
        )
        v_match = _match_verse_start(
            ln=ln,
            left_indent=left_indent,
            right_indent=right_indent,
            body_width=body_width,
            is_verse_only_page=is_verse_only_page,
            last_sastri_verse_num=effective_last_sastri,
            preceded_by_speaker_or_intro=preceded_by_speaker_or_intro,
            cfg=cfg,
        )
        if v_match is not None:
            _flush_verse(at_page_end=False)
            _flush_prose(at_page_end=False)
            active_bracket_interp = False
            current_verse_start, current_verse_end, current_verse_basis, current_verse_is_ocr_variant = v_match
            current_verse_lines = [ln]
            preceded_by_speaker_or_intro = False
            continue

        # 5. Active verse continuation vs flush
        if current_verse_lines:
            so_far_clean = clean_surya_markup(
                rejoin_hyphenated_lines([x["text"] for x in current_verse_lines])
            )
            verse_punct_complete = has_terminal_punctuation(so_far_clean)

            # Centered editorial sub-heading (including slightly wider symmetric titles up to 0.86
            # ONLY after a verse has already reached terminal punctuation, e.g. p. 14 & p. 15)
            is_post_verse_subheading = (
                verse_punct_complete
                and abs(left_indent - right_indent) <= cfg.centered_max_asymmetry_px
                and left_indent >= (55.0 if is_verse_only_page else cfg.centered_min_margin_px)
                and right_indent >= (55.0 if is_verse_only_page else cfg.centered_min_margin_px)
                and _line_width(ln) <= body_width * 0.86
            )
            if (
                (is_centered and verse_punct_complete or is_post_verse_subheading)
                and len(txt) <= 85
                and not txt.startswith(("(", "[", '"', "'", "“", "‘", "*", "∗", "★", "†", "‡", "§", "¶"))
                and not (txt and txt[0].islower())
            ):
                _flush_verse(at_page_end=False)
                current_speaker = None
                preceded_by_speaker_or_intro = True
                sub_headings.append(txt)
                continue

            prev_ln_w = _line_width(current_verse_lines[-1])
            verse_max_x1 = max(float(vln["bbox"][2]) for vln in current_verse_lines)
            verse_has_full_line = any(
                _line_width(vln) >= body_width * 0.72 for vln in current_verse_lines
            )
            verse_sentence_closed = SENTENCE_END_NO_COLON_RE.search(so_far_clean.strip()) is not None
            prev_is_short_end = prev_ln_w <= body_width * 0.68
            verse_closed_short_line = verse_sentence_closed and prev_is_short_end
            starts_new_paragraph_case = bool(txt) and not txt[0].islower()
            extends_past_verse_right_margin = (
                not is_verse_only_page
                and verse_has_full_line
                and starts_new_paragraph_case
                and (verse_sentence_closed or prev_is_short_end)
                and (x1 - verse_max_x1) >= 35.0
            )
            is_post_verse_colon_intro = (
                not is_verse_only_page
                and verse_sentence_closed
                and COLON_END_RE.search(txt) is not None
            )

            is_post_semicolon_short_bhashyam = False
            if (
                not is_verse_only_page
                and so_far_clean.strip().endswith(";")
                and starts_new_paragraph_case
                and SENTENCE_END_NO_COLON_RE.search(txt) is not None
                and _line_width(ln) <= body_width * 0.55
            ):
                gap_above = float(ln["bbox"][1]) - float(current_verse_lines[-1]["bbox"][3])
                if len(current_verse_lines) >= 2:
                    internal_gaps = [
                        float(current_verse_lines[k]["bbox"][1]) - float(current_verse_lines[k - 1]["bbox"][3])
                        for k in range(1, len(current_verse_lines))
                    ]
                    med_gap = statistics.median(internal_gaps) if internal_gaps else 22.0
                else:
                    med_gap = 22.0
                if gap_above >= max(32.0, med_gap * 1.45):
                    is_post_semicolon_short_bhashyam = True

            if (
                extends_past_verse_right_margin
                or is_post_verse_colon_intro
                or is_post_semicolon_short_bhashyam
                or (
                    verse_sentence_closed
                    and not is_verse_only_page
                    and WORD_GLOSS_SEMICOLON_RE.match(txt) is not None
                )
                or (
                    verse_closed_short_line
                    and (
                        WORD_GLOSS_COLON_RE.match(txt)
                        or (
                            not is_verse_only_page
                            and (
                                right_indent < cfg.verse_min_right_indent_px
                                or _line_width(ln) >= body_width * 0.935
                            )
                        )
                    )
                )
            ):
                _flush_verse(at_page_end=False)
                current_speaker = None
            else:
                verse_still_open = not verse_punct_complete
                prev_raw_clean = clean_surya_markup(current_verse_lines[-1]["text"]).strip()
                is_hyphenated_verse_cont = (
                    verse_still_open
                    and prev_raw_clean.endswith("-")
                    and bool(txt)
                    and txt[0].islower()
                )
                is_short_closing_clause = (
                    verse_still_open
                    and _line_width(ln) <= body_width * 0.48
                    and SENTENCE_END_NO_COLON_RE.search(txt) is not None
                )
                is_verse_cont = (
                    is_verse_only_page
                    or is_hyphenated_verse_cont
                    or is_short_closing_clause
                    or (
                        left_indent >= (
                            cfg.verse_open_continuation_min_left_indent_px
                            if verse_still_open
                            else cfg.verse_min_left_indent_px
                        )
                        and (verse_still_open or not is_centered)
                        and (
                            right_indent >= cfg.verse_min_right_indent_px
                            or _line_width(ln) < body_width * 0.65
                            or (verse_still_open and left_indent >= 45.0 and right_indent >= 10.0)
                            or (verse_still_open and left_indent >= 45.0 and bool(txt) and txt[0].islower())
                        )
                    )
                )
                if is_verse_cont:
                    current_verse_lines.append(ln)
                    continue
                else:
                    _flush_verse(at_page_end=False)
                    current_speaker = None

        # 6. Centered editorial sub-heading vs. indented scriptural quotation in Bhashyam
        pending_centered_review_reason: Optional[str] = None
        if is_centered and len(txt) <= 85:
            centered_kind, centered_reason = _classify_centered_prose_line(
                txt=txt,
                current_prose_lines=current_prose_lines,
                preceded_by_speaker_or_intro=preceded_by_speaker_or_intro,
            )
            if centered_kind == "heading":
                _flush_prose(at_page_end=False)
                active_bracket_interp = False
                if in_work_intro and "twofold vedic religion" in normalize_for_search(txt):
                    upodghata_started = True
                if first_body_element_kind is None:
                    first_body_element_kind = "heading"
                sub_headings.append(txt)
                continue
            if centered_kind == "ambiguous":
                pending_centered_review_reason = centered_reason

        # 7. Detect start of Shankara's Upodghata on page 2 ('The Lord created the universe...')
        if in_work_intro and not upodghata_started and txt.startswith("The Lord created the universe"):
            _flush_prose(at_page_end=False)
            active_bracket_interp = False
            upodghata_started = True

        # 8. Detect start of bracketed editorial/Anandagiri interpolation ('[This is a paurânic...', '[The special stress...')
        if txt.startswith("["):
            _flush_prose(at_page_end=False)
            active_bracket_interp = True

        gran = (
            "work_intro"
            if in_work_intro
            else ("discourse_intro" if not seen_verse_in_discourse else "verse")
        )
        if (
            current_prose_lines
            and (
                current_prose_granularity != gran
                or current_prose_verse_id != current_verse_id
                or current_prose_bracketed != active_bracket_interp
            )
        ):
            _flush_prose(at_page_end=False)

        if not current_prose_lines:
            current_prose_granularity = gran
            current_prose_verse_id = current_verse_id
            current_prose_bracketed = active_bracket_interp
        if (
            pending_centered_review_reason is not None
            and pending_centered_review_reason not in current_prose_extra_review_reasons
        ):
            current_prose_extra_review_reasons.append(pending_centered_review_reason)
        current_prose_lines.append(ln)

        # Close bracketed interpolation when explicit ']' or '—(A.)' terminates the paragraph
        if active_bracket_interp and (
            "]" in txt or ANANDAGIRI_MARKER_RE.search(txt)
        ):
            _flush_prose(at_page_end=False)
            active_bracket_interp = False

        preceded_by_speaker_or_intro = txt.endswith(":") or txt.endswith(":—") or txt.endswith(":-")

    _flush_verse(at_page_end=True)
    _flush_prose(at_page_end=True)

    footnotes = reconstruct_footnotes(fn_lines, body_x0, body_x1, printed_page, cfg)

    bhashyam_only = [
        b for b in prose_blocks if b["content_type"] == CONTENT_TYPE_SHANKARA_BHASHYAM
    ]
    non_shankara_body_blocks = [
        b for b in prose_blocks if b["content_type"] != CONTENT_TYPE_SHANKARA_BHASHYAM
    ]

    return {
        "printed_page": printed_page,
        "is_verse_only_page": is_verse_only_page,
        "body_margins_px": {
            "body_x0": round(body_x0, 1),
            "body_x1": round(body_x1, 1),
            "body_median_h": round(body_median_h, 1),
        },
        "headers_stripped": [h["original_text"] for h in headers_excluded],
        "headers_excluded": headers_excluded,
        "ambiguous_headers_retained": ambiguous_headers,
        "margin_specks_excluded": specks_excluded,
        "footers_stripped": [ln["text"] for ln in footers],
        "sub_headings": sub_headings,
        "leading_verse_continuation_lines": leading_verse_cont_lines,
        "verses": verses_found,
        "bhashyam_blocks": bhashyam_only,
        "non_shankara_body_blocks": non_shankara_body_blocks,
        "all_prose_blocks_ordered": prose_blocks,
        "footnotes": footnotes,
        "first_body_element_kind": first_body_element_kind,
        "last_body_element_kind": last_body_element_kind,
        "end_state": {
            "active_discourse": current_discourse,
            "active_verse_id": current_verse_id,
            "last_sastri_verse_num": current_last_sastri_num,
            "in_bracketed_interpolation": active_bracket_interp,
            "seen_upodghata_start": upodghata_started,
        },
    }


def _merge_verse_continuation(
    prev_verse: Dict[str, Any],
    cont_lines: List[Dict[str, Any]],
    next_printed_page: int,
    cfg: GeometryConfig,
) -> None:
    raw_cont_lines = [ln["text"] for ln in cont_lines]
    orig_bboxes, orig_confs = _expand_source_bboxes_and_confs(cont_lines)
    prev_verse["page_segments"].append(
        {
            "printed_page": next_printed_page,
            "raw_ocr_text": "\n".join(raw_cont_lines),
            "line_count": len(raw_cont_lines),
            "bboxes": orig_bboxes,
            "confidences": orig_confs,
        }
    )
    prev_verse["page_end"] = next_printed_page
    prev_verse["ends_at_page_bottom"] = False

    all_raw_lines = [
        line
        for seg in prev_verse["page_segments"]
        for line in seg["raw_ocr_text"].splitlines()
    ]
    all_confs = [c for seg in prev_verse["page_segments"] for c in seg["confidences"]]
    rejoined_clean, unres_math = normalize_surya_math_markup(rejoin_hyphenated_lines(all_raw_lines))
    s = LEADING_STRAY_DOT_RE.sub("", rejoined_clean.strip())
    if prev_verse["content_type"] == CONTENT_TYPE_VERSE_RANGE:
        clean_translation = VERSE_RANGE_START_RE.sub(r"\3", s, count=1).strip()
    else:
        clean_translation = VERSE_START_RE.sub(r"\2", s, count=1).strip()
        if clean_translation == s:
            clean_translation = VERSE_OCR_VARIANT_RE.sub(r"\2", s, count=1).strip()

    prev_verse["raw_ocr_text"] = "\n".join(all_raw_lines)
    prev_verse["derived_text"] = clean_translation
    prev_verse["normalized_search_text"] = normalize_for_search(clean_translation)
    prev_verse["bboxes"] = [b for seg in prev_verse["page_segments"] for b in seg["bboxes"]]
    prev_verse["ocr_confidence"] = _summarize_confidence(all_confs)
    prev_verse["min_confidence"] = prev_verse["ocr_confidence"]["min"]
    prev_verse["unresolved_math_expressions"] = unres_math

    punct_status, is_colon = classify_punctuation(clean_translation)
    complete_punct = punct_status == "punctuation_complete"
    reasons = [
        r
        for r in prev_verse["review_reasons"]
        if r not in ("incomplete_pending_next_page", "incomplete_missing_terminal_punctuation")
    ]
    if unres_math and "unresolved_math_markup" not in reasons:
        reasons.append("unresolved_math_markup")
    if not complete_punct:
        continuation_status = "incomplete_pending_continuation"
        completeness_status = "incomplete_pending_continuation"
        reasons.append(continuation_status)
    elif is_colon:
        continuation_status = "reconstructed_cross_page"
        completeness_status = "introductory_colon_block"
    else:
        continuation_status = "reconstructed_cross_page"
        completeness_status = "complete"

    prev_verse["is_complete"] = complete_punct and not is_colon
    prev_verse["punctuation_status"] = punct_status
    prev_verse["continuation_status"] = continuation_status
    prev_verse["completeness_status"] = completeness_status
    prev_verse["review_reasons"] = reasons
    prev_verse["needs_human_review"] = bool(reasons)
    prev_verse["machine_classification"]["is_complete"] = complete_punct and not is_colon
    prev_verse["machine_classification"]["punctuation_status"] = punct_status
    prev_verse["machine_classification"]["continuation_status"] = continuation_status
    prev_verse["machine_classification"]["completeness_status"] = completeness_status
    prev_verse["machine_classification"]["auto_flags"] = list(reasons)
    prev_verse["human_verification_status"] = HUMAN_VERIFICATION_PENDING


def _merge_prose_continuation(
    prev_block: Dict[str, Any], next_block: Dict[str, Any]
) -> None:
    prev_block["page_segments"].extend(next_block["page_segments"])
    prev_block["page_end"] = next_block["page_end"]
    prev_block["ends_at_page_bottom"] = next_block["ends_at_page_bottom"]

    all_raw_lines = [
        line
        for seg in prev_block["page_segments"]
        for line in seg["raw_ocr_text"].splitlines()
    ]
    all_confs = [c for seg in prev_block["page_segments"] for c in seg["confidences"]]
    rejoined_clean, unres_math = normalize_surya_math_markup(rejoin_hyphenated_lines(all_raw_lines))
    corruption_sigs = detect_ocr_corruption_signals(rejoined_clean, all_confs)

    prev_block["raw_ocr_text"] = "\n".join(all_raw_lines)
    prev_block["derived_text"] = rejoined_clean
    prev_block["normalized_search_text"] = normalize_for_search(rejoined_clean)
    prev_block["line_count"] = len(all_raw_lines)
    prev_block["ocr_confidence"] = _summarize_confidence(all_confs)
    prev_block["min_confidence"] = prev_block["ocr_confidence"]["min"]
    prev_block["unresolved_math_expressions"] = unres_math
    prev_block["ocr_corruption_signals"] = corruption_sigs

    # Re-evaluate attribution on merged bracketed interpolations (e.g. p. 1 -> p. 2)
    if prev_block.get("is_bracketed_interpolation"):
        ctype, commentator, translator, attr_basis, attr_reasons = (
            _classify_non_verse_prose_attribution(
                granularity=prev_block["granularity"],
                discourse=prev_block["discourse"],
                printed_page=prev_block["page_start"],
                derived_text=rejoined_clean,
                line_count=len(all_raw_lines),
                is_opener_page=False,
                is_verse_only_page=False,
                is_bracketed_interpolation=True,
                seen_upodghata_start=False,
            )
        )
        prev_block["content_type"] = ctype
        prev_block["commentator"] = commentator
        prev_block["translator"] = translator
        prev_block["machine_classification"]["content_type"] = ctype
        prev_block["attribution_evidence"]["commentator"] = commentator
        prev_block["attribution_evidence"]["basis"] = attr_basis
        for ar in attr_reasons:
            if ar not in prev_block["review_reasons"]:
                prev_block["review_reasons"].append(ar)

    punct_status, is_colon = classify_punctuation(rejoined_clean)
    complete_punct = punct_status == "punctuation_complete"
    reasons = [
        r
        for r in prev_block["review_reasons"]
        if r != "bhashyam_continues_onto_next_page"
    ]
    for r in next_block["review_reasons"]:
        if r != "bhashyam_continues_onto_next_page" and r not in reasons:
            reasons.append(r)
    if unres_math and "unresolved_math_markup" not in reasons:
        reasons.append("unresolved_math_markup")
    for sig in corruption_sigs:
        if sig not in reasons:
            reasons.append(sig)

    if not complete_punct and next_block["ends_at_page_bottom"]:
        continuation_status = "incomplete_pending_next_page"
        completeness_status = "incomplete_pending_next_page"
        if "bhashyam_continues_onto_next_page" not in reasons:
            reasons.append("bhashyam_continues_onto_next_page")
    elif not complete_punct:
        continuation_status = "incomplete_missing_terminal_punctuation"
        completeness_status = "incomplete_missing_terminal_punctuation"
    elif is_colon:
        continuation_status = "reconstructed_cross_page"
        completeness_status = "introductory_colon_block"
    else:
        continuation_status = "reconstructed_cross_page"
        completeness_status = "complete"

    is_comp = (
        complete_punct
        and not is_colon
        and prev_block["content_type"] != CONTENT_TYPE_UNRESOLVED
    )
    prev_block["is_complete"] = is_comp
    prev_block["punctuation_status"] = punct_status
    prev_block["continuation_status"] = continuation_status
    prev_block["completeness_status"] = completeness_status
    prev_block["review_reasons"] = reasons
    prev_block["needs_human_review"] = bool(reasons) or prev_block["content_type"] == CONTENT_TYPE_UNRESOLVED
    prev_block["machine_classification"]["is_complete"] = is_comp
    prev_block["machine_classification"]["punctuation_status"] = punct_status
    prev_block["machine_classification"]["continuation_status"] = continuation_status
    prev_block["machine_classification"]["completeness_status"] = completeness_status
    prev_block["machine_classification"]["auto_flags"] = list(reasons)
    prev_block["human_verification_status"] = HUMAN_VERIFICATION_PENDING


def _merge_footnote_continuation(
    prev_fn: Dict[str, Any], next_orphan_fn: Dict[str, Any], cfg: GeometryConfig
) -> Dict[str, Any]:
    merged_segments = list(prev_fn["page_segments"]) + list(next_orphan_fn["page_segments"])
    all_raw_lines = [
        line
        for seg in merged_segments
        for line in seg["raw_ocr_text"].splitlines()
    ]
    all_confs = [c for seg in merged_segments for c in seg["confidences"]]
    cols = list(prev_fn["columns_spanned"])
    for c in next_orphan_fn["columns_spanned"]:
        if c not in cols:
            cols.append(c)

    return _classify_footnote_record(
        marker=prev_fn["marker"],
        raw_lines=all_raw_lines,
        confidences=all_confs,
        page_segments=merged_segments,
        layout_mode=prev_fn["layout_mode"],
        columns_spanned=cols,
        footnote_index_on_page=prev_fn["footnote_index_on_page"],
        ambiguous_orphan_start=(prev_fn["marker"] is None),
        cfg=cfg,
        is_cross_page_reconstructed=True,
    )


def validate_verse_range_overlaps(all_verses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Item 1: Detect duplicate canonical verse coverage across extracted single verses
    and `sastri_verse_range` spans (such as Sastri's half-shloka split ranges on
    p. 10: 1.24-25, 1.25-27, 1.27-28, 1.28-29).

    Records all conflicting source ranges, flags every participating record for
    human review, and NEVER silently deletes or rewrites any source range.
    """
    by_canonical: Dict[str, List[int]] = defaultdict(list)
    for idx, v in enumerate(all_verses):
        for cid in v.get("covered_verse_ids", []):
            if cid:
                by_canonical[cid].append(idx)

    conflicts: List[Dict[str, Any]] = []
    for cid in sorted(by_canonical.keys()):
        idxs = by_canonical[cid]
        if len(idxs) <= 1:
            continue

        source_descriptors = []
        for i in idxs:
            rec = all_verses[i]
            label = rec.get("source_verse_range") or f"{rec.get('discourse')}.{rec.get('sastri_verse_number')}"
            source_descriptors.append(
                {
                    "verse_record_index": i,
                    "content_type": rec["content_type"],
                    "source_label": label,
                    "page_start": rec["page_start"],
                    "page_end": rec["page_end"],
                }
            )

        conflicts.append(
            {
                "canonical_verse_id": cid,
                "occurrence_count": len(idxs),
                "conflicting_records": source_descriptors,
            }
        )

        all_labels = [d["source_label"] for d in source_descriptors]
        for i in idxs:
            rec = all_verses[i]
            rec["has_overlapping_canonical_coverage"] = True
            if cid not in rec["overlapping_canonical_verse_ids"]:
                rec["overlapping_canonical_verse_ids"].append(cid)
            for lbl in all_labels:
                if lbl not in rec["conflicting_source_ranges"]:
                    rec["conflicting_source_ranges"].append(lbl)
            if "overlapping_canonical_verse_coverage" not in rec["review_reasons"]:
                rec["review_reasons"].append("overlapping_canonical_verse_coverage")
                rec["machine_classification"]["auto_flags"].append(
                    "overlapping_canonical_verse_coverage"
                )
            rec["needs_human_review"] = True

    return conflicts


def _group_contiguous_page_runs(pages: List[int]) -> Tuple[List[List[int]], List[int]]:
    if not pages:
        return [], []
    runs: List[List[int]] = []
    start = prev = pages[0]
    for p in pages[1:]:
        if p == prev + 1:
            prev = p
        else:
            runs.append([start, prev])
            start = prev = p
    runs.append([start, prev])
    contiguous_ranges = [r for r in runs if r[1] > r[0]]
    isolated_pages = [r[0] for r in runs if r[0] == r[1]]
    return contiguous_ranges, isolated_pages


def parse_saved_ocr_pages(
    input_dir: Path = DEFAULT_OUTPUT_DIR,
    partial: bool = False,
    cfg: Optional[GeometryConfig] = None,
) -> Dict[str, Any]:
    cfg = cfg or GeometryConfig()
    pages_dir = input_dir / "pages"
    if not pages_dir.exists():
        raise FileNotFoundError(f"OCR pages directory not found: {pages_dir}")

    page_files = sorted(pages_dir.glob("page_*.json"))
    checkpoints: Dict[int, Dict[str, Any]] = {}
    invalid_files: List[Dict[str, str]] = []

    for pf in page_files:
        try:
            data = json.loads(pf.read_text(encoding="utf-8"))
            if data.get("status") == "completed" and isinstance(data.get("printed_page"), int):
                checkpoints[data["printed_page"]] = data
            else:
                invalid_files.append({"file": pf.name, "reason": "incomplete_or_missing_printed_page"})
        except Exception as exc:
            invalid_files.append({"file": pf.name, "reason": str(exc)})

    present_pages = sorted(checkpoints.keys())
    expected_all = list(range(MIN_PRINTED_BODY_PAGE, MAX_PRINTED_BODY_PAGE + 1))
    missing_pages = [p for p in expected_all if p not in checkpoints]
    is_complete_479 = len(missing_pages) == 0
    contiguous_ranges, isolated_pages = _group_contiguous_page_runs(present_pages)

    if not partial and not is_complete_479:
        raise RuntimeError(
            f"Full-book parse requires all 479 printed pages, but only "
            f"{len(present_pages)}/479 are present ({len(missing_pages)} missing). "
            f"Pass --partial to parse completed chunks."
        )

    coverage_header = {
        "mode": "full_479" if is_complete_479 else "partial",
        "is_complete_479_pages": is_complete_479,
        "pages_present_count": len(present_pages),
        "pages_missing_count": len(missing_pages),
        "contiguous_page_ranges": contiguous_ranges,
        "isolated_pages": isolated_pages,
        "pages_present": present_pages,
        "warning": (
            None
            if is_complete_479
            else "PARTIAL STAGING OUTPUT — NOT A COMPLETE 479-PAGE EXTRACTION. DO NOT PROMOTE TO PRODUCTION."
        ),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }

    active_discourse: Optional[int] = None
    active_verse_id: Optional[str] = None
    last_sastri_num: Optional[int] = None
    in_bracketed_interp = False
    seen_upodghata = False
    prev_page_num: Optional[int] = None

    all_verses: List[Dict[str, Any]] = []
    all_prose_blocks: List[Dict[str, Any]] = []
    all_footnotes_ordered: List[Dict[str, Any]] = []
    all_header_exclusions: List[Dict[str, Any]] = []
    all_ambiguous_headers: List[Dict[str, Any]] = []
    all_margin_specks: List[Dict[str, Any]] = []
    page_summaries: List[Dict[str, Any]] = []

    for p in present_pages:
        is_contiguous = prev_page_num is not None and p == prev_page_num + 1
        if not is_contiguous:
            active_discourse = None
            active_verse_id = None
            last_sastri_num = None
            in_bracketed_interp = False
            seen_upodghata = False

        expect_verse_cont = (
            is_contiguous
            and bool(all_verses)
            and all_verses[-1]["page_end"] == prev_page_num
            and all_verses[-1]["ends_at_page_bottom"]
            and not all_verses[-1]["is_complete"]
        )
        expect_orphan_fn = (
            is_contiguous
            and bool(all_footnotes_ordered)
            and all_footnotes_ordered[-1]["page_end"] == prev_page_num
            and not all_footnotes_ordered[-1]["is_complete"]
        )

        seg = segment_page(
            checkpoints[p],
            active_discourse,
            active_verse_id,
            cfg,
            expect_verse_continuation=expect_verse_cont,
            expect_orphan_footnote=expect_orphan_fn,
            last_sastri_verse_num=last_sastri_num,
            in_bracketed_interpolation=in_bracketed_interp,
            seen_upodghata_start=seen_upodghata,
        )

        if expect_verse_cont and seg["leading_verse_continuation_lines"]:
            _merge_verse_continuation(
                all_verses[-1], seg["leading_verse_continuation_lines"], p, cfg
            )

        page_prose = list(seg["all_prose_blocks_ordered"])
        if (
            is_contiguous
            and all_prose_blocks
            and page_prose
            and all_prose_blocks[-1]["page_end"] == prev_page_num
            and all_prose_blocks[-1]["ends_at_page_bottom"]
            and page_prose[0]["starts_at_page_top"]
            and all_prose_blocks[-1]["granularity"] == page_prose[0]["granularity"]
            and all_prose_blocks[-1]["verse_id"] == page_prose[0]["verse_id"]
            and all_prose_blocks[-1].get("is_bracketed_interpolation")
            == page_prose[0].get("is_bracketed_interpolation")
            and all_prose_blocks[-1]["content_type"] != CONTENT_TYPE_PARATEXT
            and page_prose[0]["content_type"] != CONTENT_TYPE_PARATEXT
        ):
            _merge_prose_continuation(all_prose_blocks[-1], page_prose[0])
            page_prose = page_prose[1:]

        page_footnotes = list(seg["footnotes"])
        if (
            expect_orphan_fn
            and page_footnotes
            and page_footnotes[0]["marker"] is None
        ):
            all_footnotes_ordered[-1] = _merge_footnote_continuation(
                all_footnotes_ordered[-1], page_footnotes[0], cfg
            )
            page_footnotes = page_footnotes[1:]

        all_verses.extend(seg["verses"])
        all_prose_blocks.extend(page_prose)
        all_footnotes_ordered.extend(page_footnotes)
        all_header_exclusions.extend(seg["headers_excluded"])
        all_ambiguous_headers.extend(seg["ambiguous_headers_retained"])
        all_margin_specks.extend(seg["margin_specks_excluded"])

        active_discourse = seg["end_state"]["active_discourse"]
        active_verse_id = seg["end_state"]["active_verse_id"]
        last_sastri_num = seg["end_state"]["last_sastri_verse_num"]
        in_bracketed_interp = seg["end_state"]["in_bracketed_interpolation"]
        seen_upodghata = seg["end_state"]["seen_upodghata_start"]
        prev_page_num = p

        page_summaries.append(
            {
                "printed_page": p,
                "is_verse_only_page": seg["is_verse_only_page"],
                "headers_stripped": seg["headers_stripped"],
                "ambiguous_headers_retained_count": len(seg["ambiguous_headers_retained"]),
                "margin_specks_excluded_count": len(seg["margin_specks_excluded"]),
                "footers_stripped": seg["footers_stripped"],
                "verses_count": len(seg["verses"]),
                "bhashyam_blocks_count": len(seg["bhashyam_blocks"]),
                "footnotes_count": len(seg["footnotes"]),
            }
        )

    # Item 1: Validate overlapping verse ranges & duplicate canonical verse coverage
    overlap_conflicts = validate_verse_range_overlaps(all_verses)

    # Partition prose blocks strictly by attribution
    all_bhashyam = [
        b for b in all_prose_blocks if b["content_type"] == CONTENT_TYPE_SHANKARA_BHASHYAM
    ]
    body_anandagiri = [
        b for b in all_prose_blocks if b["content_type"] == CONTENT_TYPE_ANANDAGIRI
    ]
    translator_intro_blocks = [
        b for b in all_prose_blocks if b["content_type"] == CONTENT_TYPE_TRANSLATOR_INTRO
    ]
    paratext_blocks = [
        b for b in all_prose_blocks if b["content_type"] == CONTENT_TYPE_PARATEXT
    ]
    unresolved_blocks = [
        b for b in all_prose_blocks if b["content_type"] == CONTENT_TYPE_UNRESOLVED
    ]

    all_anandagiri = body_anandagiri + [
        fn for fn in all_footnotes_ordered if fn["content_type"] == CONTENT_TYPE_ANANDAGIRI
    ]
    all_editorial = [
        fn for fn in all_footnotes_ordered if fn["content_type"] != CONTENT_TYPE_ANANDAGIRI
    ]

    alignment_entries = [
        {
            "content_type": v["content_type"],
            "canonical_verse_id": v["canonical_verse_id"],
            "covered_verse_ids": v["covered_verse_ids"],
            "has_overlapping_canonical_coverage": v["has_overlapping_canonical_coverage"],
            "overlapping_canonical_verse_ids": v["overlapping_canonical_verse_ids"],
            "conflicting_source_ranges": v["conflicting_source_ranges"],
            "discourse": v["discourse"],
            "sastri_verse_number": v["sastri_verse_number"],
            "sastri_verse_range_end": v["sastri_verse_range_end"],
            "page_start": v["page_start"],
            "page_end": v["page_end"],
            "mapping_rule": v["mapping_rule"],
            "is_complete": v["is_complete"],
            "punctuation_status": v["punctuation_status"],
            "continuation_status": v["continuation_status"],
            "completeness_status": v["completeness_status"],
            "human_verification_status": v["human_verification_status"],
            "needs_human_review": v["needs_human_review"],
        }
        for v in all_verses
    ]

    verses_payload = {
        "schema_version": "sastri_1901_verses_staging_v4",
        "coverage": coverage_header,
        "content_type": CONTENT_TYPE_GITA,
        "verse_range_content_type": CONTENT_TYPE_VERSE_RANGE,
        "translator": "Alladi Mahadeva Sastri (1901 Mysore 2nd Edition)",
        "excluded_not_in_recension": SHANKARA_EXCLUDED_VERSE_IDS,
        "duplicate_verse_coverage_conflicts": overlap_conflicts,
        "count": len(all_verses),
        "verses": all_verses,
    }

    commentaries_payload = {
        "schema_version": "sastri_1901_commentaries_staging_v4",
        "coverage": coverage_header,
        "production_promotion_scope": [CONTENT_TYPE_SHANKARA_BHASHYAM],
        "staging_only_separated_types": [
            CONTENT_TYPE_ANANDAGIRI,
            CONTENT_TYPE_EDITORIAL,
            CONTENT_TYPE_TRANSLATOR_INTRO,
            CONTENT_TYPE_PARATEXT,
            CONTENT_TYPE_UNRESOLVED,
            CONTENT_TYPE_AMBIGUOUS_HEADER,
        ],
        "counts": {
            CONTENT_TYPE_SHANKARA_BHASHYAM: len(all_bhashyam),
            CONTENT_TYPE_ANANDAGIRI: len(all_anandagiri),
            CONTENT_TYPE_EDITORIAL: len(all_editorial),
            CONTENT_TYPE_TRANSLATOR_INTRO: len(translator_intro_blocks),
            CONTENT_TYPE_PARATEXT: len(paratext_blocks),
            CONTENT_TYPE_UNRESOLVED: len(unresolved_blocks),
            CONTENT_TYPE_AMBIGUOUS_HEADER: len(all_ambiguous_headers),
        },
        "bhashyam_passages": all_bhashyam,
        "anandagiri_notes_staging_only": all_anandagiri,
        "sastri_editorial_notes_staging_only": all_editorial,
        "translator_intro_staging_only": translator_intro_blocks,
        "paratext_and_openers_staging_only": paratext_blocks,
        "unresolved_attribution_staging_only": unresolved_blocks,
        "ambiguous_headers_retained_staging_only": all_ambiguous_headers,
    }

    alignment_payload = {
        "schema_version": "sastri_1901_alignment_map_v4",
        "coverage": coverage_header,
        "excluded_not_in_recension": SHANKARA_EXCLUDED_VERSE_IDS,
        "duplicate_verse_coverage_conflicts": overlap_conflicts,
        "mapped_verses_count": len(alignment_entries),
        "entries": alignment_entries,
    }

    all_staged_records = (
        all_verses
        + all_bhashyam
        + all_anandagiri
        + all_editorial
        + translator_intro_blocks
        + paratext_blocks
        + unresolved_blocks
        + all_ambiguous_headers
    )

    unresolved_math_audit = [
        {
            "content_type": r["content_type"],
            "page_start": r["page_start"],
            "page_end": r["page_end"],
            "expressions": r["unresolved_math_expressions"],
            "excerpt": r["derived_text"][:140],
        }
        for r in all_staged_records
        if r.get("unresolved_math_expressions")
    ]

    low_confidence_audit = [
        {
            "content_type": r["content_type"],
            "page_start": r["page_start"],
            "page_end": r["page_end"],
            "min_confidence": r["min_confidence"],
            "excerpt": r["derived_text"][:120],
        }
        for r in all_staged_records
        if isinstance(r.get("min_confidence"), (int, float))
        and r["min_confidence"] < cfg.low_confidence_threshold
    ]

    review_by_content_type: Dict[str, Dict[str, int]] = {}
    for ctype in (
        CONTENT_TYPE_GITA,
        CONTENT_TYPE_VERSE_RANGE,
        CONTENT_TYPE_SHANKARA_BHASHYAM,
        CONTENT_TYPE_ANANDAGIRI,
        CONTENT_TYPE_EDITORIAL,
        CONTENT_TYPE_TRANSLATOR_INTRO,
        CONTENT_TYPE_PARATEXT,
        CONTENT_TYPE_UNRESOLVED,
        CONTENT_TYPE_AMBIGUOUS_HEADER,
    ):
        subset = [r for r in all_staged_records if r["content_type"] == ctype]
        review_by_content_type[ctype] = {
            "total": len(subset),
            "needs_human_review_flagged": sum(1 for r in subset if r["needs_human_review"]),
            "pending_human_verification": sum(
                1 for r in subset if r["human_verification_status"] == HUMAN_VERIFICATION_PENDING
            ),
        }

    punct_complete_total = sum(
        1 for x in all_staged_records if x["punctuation_status"] == "punctuation_complete"
    )
    structurally_incomplete_total = sum(1 for x in all_staged_records if not x["is_complete"])
    reconstructed_cross_page_total = sum(
        1 for x in all_staged_records if x["continuation_status"] == "reconstructed_cross_page"
    )
    awaiting_next_page_total = sum(
        1 for x in all_staged_records if x["continuation_status"] == "incomplete_pending_next_page"
    )

    single_verses_count = sum(1 for v in all_verses if v["content_type"] == CONTENT_TYPE_GITA)
    verse_ranges_count = sum(1 for v in all_verses if v["content_type"] == CONTENT_TYPE_VERSE_RANGE)
    needs_review_verses = sum(1 for v in all_verses if v["needs_human_review"])
    incomplete_verses = sum(1 for v in all_verses if not v["is_complete"])
    needs_review_bhashyam = sum(1 for b in all_bhashyam if b["needs_human_review"])
    incomplete_bhashyam = sum(1 for b in all_bhashyam if not b["is_complete"])
    needs_review_footnotes = sum(
        1 for f in (all_anandagiri + all_editorial) if f["needs_human_review"]
    )
    incomplete_footnotes = sum(
        1 for f in (all_anandagiri + all_editorial) if not f["is_complete"]
    )

    qa_metrics = {
        "schema_version": "sastri_1901_qa_metrics_v4",
        "coverage": coverage_header,
        "canonical_content_types": {
            "gita": CONTENT_TYPE_GITA,
            "verse_range": CONTENT_TYPE_VERSE_RANGE,
            "shankara_bhashyam": CONTENT_TYPE_SHANKARA_BHASHYAM,
            "anandagiri": CONTENT_TYPE_ANANDAGIRI,
            "editorial": CONTENT_TYPE_EDITORIAL,
            "translator_intro": CONTENT_TYPE_TRANSLATOR_INTRO,
            "paratext": CONTENT_TYPE_PARATEXT,
            "unresolved_attribution": CONTENT_TYPE_UNRESOLVED,
            "ambiguous_header": CONTENT_TYPE_AMBIGUOUS_HEADER,
        },
        "geometry_config": asdict(cfg),
        "invalid_checkpoint_files": invalid_files,
        "counts": {
            "pages_parsed": len(present_pages),
            "contiguous_page_ranges": contiguous_ranges,
            "isolated_pages": isolated_pages,
            "verses_extracted": len(all_verses),
            "single_verses_extracted": single_verses_count,
            "verse_ranges_extracted": verse_ranges_count,
            "duplicate_canonical_verse_conflicts": len(overlap_conflicts),
            "incomplete_verses": incomplete_verses,
            "shankara_bhashyam_passages_extracted": len(all_bhashyam),
            "incomplete_bhashyam_passages": incomplete_bhashyam,
            "anandagiri_notes_separated": len(all_anandagiri),
            "editorial_notes_separated": len(all_editorial),
            "translator_intro_blocks_separated": len(translator_intro_blocks),
            "paratext_blocks_separated": len(paratext_blocks),
            "unresolved_attribution_blocks": len(unresolved_blocks),
            "ambiguous_headers_retained_count": len(all_ambiguous_headers),
            "margin_specks_excluded_count": len(all_margin_specks),
            "unresolved_math_passages_count": len(unresolved_math_audit),
            "low_confidence_passages_count": len(low_confidence_audit),
            "incomplete_footnotes": incomplete_footnotes,
            "punctuation_complete_passages": punct_complete_total,
            "structurally_incomplete_passages": structurally_incomplete_total,
            "reconstructed_cross_page_passages": reconstructed_cross_page_total,
            "awaiting_next_page_passages": awaiting_next_page_total,
            "headers_stripped_total": len(all_header_exclusions),
            "needs_human_review_verses": needs_review_verses,
            "needs_human_review_bhashyam": needs_review_bhashyam,
            "needs_human_review_footnotes": needs_review_footnotes,
            "pending_human_verification_total": len(all_staged_records),
        },
        "human_review_by_content_type": review_by_content_type,
        "duplicate_verse_coverage_conflicts": overlap_conflicts,
        "unresolved_math_markup_audit": unresolved_math_audit,
        "low_confidence_passages_audit": low_confidence_audit,
        "ambiguous_headers_retained_audit": [
            {
                "printed_page": h["printed_page"],
                "raw_ocr_text": h["raw_ocr_text"],
                "bbox": h["bboxes"][0],
                "min_confidence": h["min_confidence"],
                "review_reasons": h["review_reasons"],
            }
            for h in all_ambiguous_headers
        ],
        "margin_specks_excluded_audit": all_margin_specks,
        "header_exclusions_audit": all_header_exclusions,
        "per_page_summary": page_summaries,
    }

    mapping_path = input_dir / "page_mapping_manifest.json"
    if not mapping_path.exists():
        atomic_write_json(mapping_path, build_page_mapping_manifest(pdf_path=None))

    atomic_write_json(input_dir / "verses_1901.json", verses_payload)
    atomic_write_json(input_dir / "commentaries_1901.json", commentaries_payload)
    atomic_write_json(input_dir / "gita_1901_alignment_map.json", alignment_payload)
    atomic_write_json(input_dir / "qa_metrics.json", qa_metrics)

    report_lines = [
        "SASTRI 1901 BHAGAVAD-GITA + SHANKARA BHASHYAM — STAGING PARSER SPOTCHECK REPORT",
        "=" * 80,
        f"Coverage mode:                {coverage_header['mode']}",
        f"Complete 479 pages?:          {coverage_header['is_complete_479_pages']}",
        f"Contiguous page ranges:       {contiguous_ranges}",
        f"Isolated pilot pages:         {isolated_pages}",
        f"Pages missing:                {len(missing_pages)}",
        f"Verses extracted:             {len(all_verses)} (single={single_verses_count}, ranges={verse_ranges_count}, overlap_conflicts={len(overlap_conflicts)}, incomplete={incomplete_verses})",
        f"Shankara Bhashyam passages:   {len(all_bhashyam)} (content_type={CONTENT_TYPE_SHANKARA_BHASHYAM}, incomplete={incomplete_bhashyam}, flagged={needs_review_bhashyam})",
        f"Anandagiri (A) notes:         {len(all_anandagiri)} (STAGING ONLY)",
        f"Sastri editorial notes:       {len(all_editorial)} (STAGING ONLY)",
        f"Translator/Editor intro:      {len(translator_intro_blocks)} (STAGING ONLY)",
        f"Publication/Opener paratext:  {len(paratext_blocks)} (STAGING ONLY)",
        f"Unresolved attribution:       {len(unresolved_blocks)} (STAGING ONLY)",
        f"Ambiguous headers retained:   {len(all_ambiguous_headers)} (STAGING ONLY — NOT discarded)",
        f"Margin specks isolated:       {len(all_margin_specks)} (AUDITED)",
        f"Unresolved math passages:     {len(unresolved_math_audit)}",
        f"Headers stripped (audited):   {len(all_header_exclusions)}",
        f"Human verification status:    ALL {len(all_staged_records)} staged records = '{HUMAN_VERIFICATION_PENDING}'",
        "",
    ]
    if coverage_header["warning"]:
        report_lines.append(f"WARNING: {coverage_header['warning']}")
        report_lines.append("")

    spotcheck_path = input_dir / "spotcheck_report.txt"
    spotcheck_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    return qa_metrics


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Offline deterministic geometry and attribution parser for saved "
            "Surya OCR checkpoints of the 1901 Mysore Sastri edition."
        )
    )
    parser.add_argument(
        "--partial",
        action="store_true",
        help="Allow parsing a partial subset of completed pages (marks outputs clearly as partial).",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Staging directory containing pages/page_XXXX.json (default: backend/staging/sastri_1901_ocr).",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    qa = parse_saved_ocr_pages(input_dir=args.input_dir, partial=args.partial)
    print(
        f"Parse complete ({qa['coverage']['mode']}): "
        f"pages={qa['counts']['pages_parsed']} (contiguous={qa['counts']['contiguous_page_ranges']}, isolated={qa['counts']['isolated_pages']}), "
        f"verses={qa['counts']['verses_extracted']} (ranges={qa['counts']['verse_ranges_extracted']}, conflicts={qa['counts']['duplicate_canonical_verse_conflicts']}, incomplete={qa['counts']['incomplete_verses']}), "
        f"shankara_bhashyam={qa['counts']['shankara_bhashyam_passages_extracted']}, "
        f"anandagiri={qa['counts']['anandagiri_notes_separated']}, "
        f"editorial={qa['counts']['editorial_notes_separated']}, "
        f"unresolved={qa['counts']['unresolved_attribution_blocks']}, "
        f"ambig_headers={qa['counts']['ambiguous_headers_retained_count']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
