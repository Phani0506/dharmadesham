"""
Chunked, resumable local Surya OCR extraction for the 1901 Mysore edition of
Alladi Mahadeva Sastri's Bhagavad-Gita with Adi Shankaracharya's Bhashyam.

Source PDF: backend/staging/sastri_1901_pilot/bhagavadgitawith00maharich.pdf
Mode: OCR-only (Surya DetectionPredictor + RecognitionPredictor) + deterministic
bounding-box geometry handled offline by backend/scripts/parse_sastri_1901.py.

IMPORTANT:
- `surya` is lazy-imported ONLY inside the OCR execution path so mapping,
  SHA-256 verification, and checkpoint/resume helpers can be imported and tested
  cleanly inside the production `backend/venv` without installing `surya`.
- Run OCR extraction using the isolated staging interpreter:
  backend/staging/sastri_1901_pilot/.ocr_venv/Scripts/python.exe
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PDF_PATH = (
    REPO_ROOT
    / "backend"
    / "staging"
    / "sastri_1901_pilot"
    / "bhagavadgitawith00maharich.pdf"
)
DEFAULT_OUTPUT_DIR = REPO_ROOT / "backend" / "staging" / "sastri_1901_ocr"
EXPECTED_PDF_SHA256 = (
    "ee3eed1af9f27257c9f0f7c85eb48130192cdf64ac1a4790792d66edf09cd3ee"
)

# Verified bibliographic constants for bhagavadgitawith00maharich.pdf (514 pages)
TOTAL_PDF_PAGES = 514
MIN_PRINTED_BODY_PAGE = 1
MAX_PRINTED_BODY_PAGE = 479
# printed_page (1..479) -> pdf_index_0based = printed_page + 27 (28..506)
#                         -> pdf_page_1based  = printed_page + 28 (29..507)
PRINTED_TO_PDF_0BASED_OFFSET = 27

# Visually and programmatically verified anchor pages
VERIFIED_ANCHOR_PAGES: Dict[int, str] = {
    1: "Unnumbered Introduction opener ('THE BHAGAVAD-GITA WITH SRI SANKARACHARYA'S COMMENTARY. INTRODUCTION.')",
    17: "Discourse II p. 17 ('SANKHYA YOGA. 17', single-column (A) footnote)",
    27: "Discourse II p. 27 ('15-16] SANKHYA-YOGA. 27', verse 16 + dense two-column (A)/section footnotes)",
    277: "Discourse XIII opener ('THIRTEENTH DISCOURSE. MATTER AND SPIRIT.')",
    278: "Discourse XIII p. 278 (verse 13.1 -> GITA_13_002, verse 13.2 -> GITA_13_003)",
    479: "Discourse XVIII final body page ('75-78] CONCLUSION. 479')",
}

REQUIRED_CHECKPOINT_KEYS = {
    "printed_page",
    "pdf_index_0based",
    "pdf_page_1based",
    "pdf_page_label",
    "source_pdf_sha256",
    "dpi",
    "page_width_px",
    "page_height_px",
    "ocr_engine",
    "ocr_version",
    "ocr_mode",
    "processing_sec",
    "status",
    "raw_text",
    "text_lines",
    "warnings",
    "errors",
}


def compute_file_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute SHA-256 hex digest of a file using streaming reads."""
    digest = hashlib.sha256()
    with open(file_path, "rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def verify_pdf_sha256(pdf_path: Path, expected_sha256: str = EXPECTED_PDF_SHA256) -> str:
    """Verify the source PDF exists and matches the expected SHA-256."""
    if not pdf_path.exists():
        raise FileNotFoundError(f"Source PDF not found: {pdf_path}")
    actual = compute_file_sha256(pdf_path)
    if actual.lower() != expected_sha256.lower():
        raise ValueError(
            f"Source PDF SHA-256 mismatch for {pdf_path}: "
            f"expected={expected_sha256}, actual={actual}"
        )
    return actual


def printed_page_to_pdf_indices(printed_page: int) -> Tuple[int, int]:
    """
    Map a printed body page number (1..479) to explicit (pdf_index_0based, pdf_page_1based).
    Never assumes printed_page == pdf_index.
    """
    if not (MIN_PRINTED_BODY_PAGE <= printed_page <= MAX_PRINTED_BODY_PAGE):
        raise ValueError(
            f"Printed page {printed_page} out of valid body range "
            f"[{MIN_PRINTED_BODY_PAGE}, {MAX_PRINTED_BODY_PAGE}]."
        )
    idx0 = printed_page + PRINTED_TO_PDF_0BASED_OFFSET
    idx1 = idx0 + 1
    return idx0, idx1


def atomic_write_json(target_path: Path, payload: Any) -> None:
    """Atomically write JSON via temp file + flush + fsync + os.replace."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_name(
        f"{target_path.name}.tmp.{os.getpid()}.{time.time_ns()}"
    )
    serialized = json.dumps(payload, indent=2, ensure_ascii=False)
    try:
        with open(tmp_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(serialized)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target_path)
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


def build_page_mapping_manifest(
    pdf_path: Optional[Path] = None,
    pdf_sha256: str = EXPECTED_PDF_SHA256,
    label_lookup: Optional[Callable[[int], str]] = None,
    total_pdf_pages: int = TOTAL_PDF_PAGES,
) -> Dict[str, Any]:
    """
    Build an explicit mapping manifest between printed body pages (1..479)
    and PDF page indices (both 0-based and 1-based), including PDF page labels
    and verification status.
    """
    pdf_doc = None
    if label_lookup is None and pdf_path is not None and pdf_path.exists():
        import pypdfium2 as pdfium

        pdf_doc = pdfium.PdfDocument(str(pdf_path))
        total_pdf_pages = len(pdf_doc)

        def _pdfium_label(idx0: int) -> str:
            if hasattr(pdf_doc, "get_page_label"):
                lbl = pdf_doc.get_page_label(idx0)
                return str(lbl) if lbl is not None else ""
            return ""

        label_lookup = _pdfium_label

    pages: List[Dict[str, Any]] = []
    verified_count = 0
    unverified_count = 0

    for printed_page in range(MIN_PRINTED_BODY_PAGE, MAX_PRINTED_BODY_PAGE + 1):
        idx0, idx1 = printed_page_to_pdf_indices(printed_page)
        if idx0 >= total_pdf_pages:
            raise ValueError(
                f"Mapped pdf_index_0based={idx0} for printed_page={printed_page} "
                f"exceeds total_pdf_pages={total_pdf_pages}."
            )
        pdf_label = label_lookup(idx0) if label_lookup is not None else ""

        if printed_page in VERIFIED_ANCHOR_PAGES:
            # Cross-check PDF label if present on anchor pages (page 1 is unnumbered -> "")
            if pdf_label and pdf_label != str(printed_page):
                verification_status = "mismatch_needs_review"
                unverified_count += 1
            else:
                verification_status = "verified_anchor"
                verified_count += 1
            note = VERIFIED_ANCHOR_PAGES[printed_page]
        elif pdf_label == str(printed_page):
            verification_status = "verified_pdf_label"
            verified_count += 1
            note = "PDF page label matches printed body page number."
        elif pdf_label == "":
            verification_status = "unnumbered_or_unlabeled_offset_mapped"
            unverified_count += 1
            note = "PDF page label empty; mapped via verified linear offset (+27)."
        else:
            verification_status = "label_mismatch_needs_review"
            unverified_count += 1
            note = f"PDF page label {pdf_label!r} differs from printed_page={printed_page}."

        pages.append(
            {
                "printed_page": printed_page,
                "pdf_index_0based": idx0,
                "pdf_page_1based": idx1,
                "pdf_page_label": pdf_label,
                "verification_status": verification_status,
                "note": note,
            }
        )

    if pdf_doc is not None and hasattr(pdf_doc, "close"):
        pdf_doc.close()

    return {
        "schema_version": "sastri_1901_page_mapping_v1",
        "source_pdf": str(pdf_path) if pdf_path else str(DEFAULT_PDF_PATH),
        "source_pdf_sha256": pdf_sha256,
        "total_pdf_pages": total_pdf_pages,
        "printed_body_page_range": [MIN_PRINTED_BODY_PAGE, MAX_PRINTED_BODY_PAGE],
        "indexing_convention": {
            "pdf_index_0based": "Zero-based index into PDF (0..513); body pages map to 28..506.",
            "pdf_page_1based": "One-based human PDF page number (1..514); body pages map to 29..507.",
            "offset_formula": "pdf_index_0based = printed_page + 27; pdf_page_1based = printed_page + 28",
        },
        "summary": {
            "total_body_pages": len(pages),
            "verified_pages": verified_count,
            "unverified_or_unlabeled_pages": unverified_count,
        },
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "pages": pages,
    }


def checkpoint_path_for_page(output_dir: Path, printed_page: int) -> Path:
    return output_dir / "pages" / f"page_{printed_page:04d}.json"


def validate_checkpoint(
    checkpoint_path: Path,
    expected_printed_page: int,
    expected_pdf_index_0based: int,
    expected_pdf_sha256: str,
) -> Tuple[bool, str]:
    """
    Validate an existing page checkpoint JSON.
    Returns (is_valid, reason).
    """
    if not checkpoint_path.exists():
        return False, "missing"
    if checkpoint_path.stat().st_size == 0:
        return False, "empty_file"

    try:
        data = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return False, f"corrupted_json: {exc}"

    if not isinstance(data, dict):
        return False, "not_a_json_object"

    missing_keys = REQUIRED_CHECKPOINT_KEYS - set(data.keys())
    if missing_keys:
        return False, f"missing_keys: {sorted(missing_keys)}"

    if data.get("status") != "completed":
        return False, f"incomplete_status: {data.get('status')!r}"

    if data.get("printed_page") != expected_printed_page:
        return (
            False,
            f"printed_page_mismatch: got {data.get('printed_page')!r}, expected {expected_printed_page}",
        )

    if data.get("pdf_index_0based") != expected_pdf_index_0based:
        return (
            False,
            f"pdf_index_0based_mismatch: got {data.get('pdf_index_0based')!r}, expected {expected_pdf_index_0based}",
        )

    if str(data.get("source_pdf_sha256", "")).lower() != expected_pdf_sha256.lower():
        return False, "source_pdf_sha256_mismatch"

    if not (
        isinstance(data.get("page_width_px"), int)
        and data["page_width_px"] > 0
        and isinstance(data.get("page_height_px"), int)
        and data["page_height_px"] > 0
    ):
        return False, "invalid_page_dimensions"

    if not isinstance(data.get("raw_text"), str):
        return False, "raw_text_not_string"

    text_lines = data.get("text_lines")
    if not isinstance(text_lines, list):
        return False, "text_lines_not_list"

    for i, ln in enumerate(text_lines):
        if not isinstance(ln, dict):
            return False, f"text_line_{i}_not_dict"
        if not isinstance(ln.get("text"), str):
            return False, f"text_line_{i}_missing_text"
        bbox = ln.get("bbox")
        if not (
            isinstance(bbox, list)
            and len(bbox) == 4
            and all(isinstance(v, (int, float)) for v in bbox)
        ):
            return False, f"text_line_{i}_invalid_bbox"
        conf = ln.get("confidence")
        if conf is not None and not isinstance(conf, (int, float)):
            return False, f"text_line_{i}_invalid_confidence"

    return True, "valid"


def _load_surya_ocr_only() -> Tuple[Any, Any, str]:
    """
    Lazy-import Surya OCR (Detection + Recognition only; no LayoutPredictor).
    Must be executed inside the isolated `.ocr_venv` (`surya-ocr==0.17.1`, `transformers<5.0`).
    """
    from surya.detection import DetectionPredictor
    from surya.foundation import FoundationPredictor
    from surya.recognition import RecognitionPredictor

    try:
        surya_version = importlib.metadata.version("surya-ocr")
    except importlib.metadata.PackageNotFoundError:
        surya_version = "unknown"

    foundation_rec = FoundationPredictor()
    det_predictor = DetectionPredictor()
    rec_predictor = RecognitionPredictor(foundation_rec)
    return det_predictor, rec_predictor, surya_version


def _render_pdf_page_rgb(pdf_doc: Any, pdf_index_0based: int, dpi: int) -> Any:
    """Render a single PDF page to a PIL RGB image at the specified DPI."""
    scale = float(dpi) / 72.0
    page = pdf_doc[pdf_index_0based]
    bitmap = page.render(scale=scale)
    pil_img = bitmap.to_pil().convert("RGB")
    if hasattr(bitmap, "close"):
        bitmap.close()
    if hasattr(page, "close"):
        page.close()
    return pil_img


def run_chunk_extraction(
    start_page: int,
    end_page: int,
    dpi: int = 300,
    force: bool = False,
    pdf_path: Path = DEFAULT_PDF_PATH,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    expected_sha256: str = EXPECTED_PDF_SHA256,
    ocr_page_fn: Optional[Callable[[int, int, int], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Execute chunked, resumable OCR extraction for printed body pages [start_page..end_page].

    `ocr_page_fn` is an optional dependency-injection hook for isolated unit tests
    so checkpoint/resume/force/error handling can be tested without Surya.
    """
    if start_page < MIN_PRINTED_BODY_PAGE or end_page > MAX_PRINTED_BODY_PAGE:
        raise ValueError(
            f"Requested range [{start_page}, {end_page}] outside valid body pages "
            f"[{MIN_PRINTED_BODY_PAGE}, {MAX_PRINTED_BODY_PAGE}]."
        )
    if start_page > end_page:
        raise ValueError(f"--start-page ({start_page}) cannot exceed --end-page ({end_page}).")

    actual_sha256 = verify_pdf_sha256(pdf_path, expected_sha256)

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "pages").mkdir(parents=True, exist_ok=True)
    (output_dir / "sessions").mkdir(parents=True, exist_ok=True)

    # Build and persist the explicit PDF-to-printed-page mapping manifest
    mapping_manifest = build_page_mapping_manifest(
        pdf_path=pdf_path if ocr_page_fn is None else None,
        pdf_sha256=actual_sha256,
    )
    mapping_by_printed = {
        entry["printed_page"]: entry for entry in mapping_manifest["pages"]
    }
    atomic_write_json(output_dir / "page_mapping_manifest.json", mapping_manifest)

    requested_pages = list(range(start_page, end_page + 1))
    completed_pages: List[int] = []
    skipped_pages: List[int] = []
    failed_pages: List[Dict[str, Any]] = []
    recovered_invalid_pages: List[Dict[str, Any]] = []

    # Pre-scan checkpoints so we know how many pages actually need OCR
    to_process: List[int] = []
    for p in requested_pages:
        entry = mapping_by_printed[p]
        ckpt_path = checkpoint_path_for_page(output_dir, p)
        is_valid, reason = validate_checkpoint(
            ckpt_path,
            expected_printed_page=p,
            expected_pdf_index_0based=entry["pdf_index_0based"],
            expected_pdf_sha256=actual_sha256,
        )
        if is_valid and not force:
            skipped_pages.append(p)
        else:
            if not is_valid and reason != "missing":
                recovered_invalid_pages.append({"printed_page": p, "reason": reason})
                print(
                    f"[RESUME] Page {p:04d} checkpoint invalid ({reason}); queued for re-extraction."
                )
            elif is_valid and force:
                print(f"[FORCE] Page {p:04d} valid checkpoint will be reprocessed (--force).")
            to_process.append(p)

    print(
        f"Chunk p.{start_page:04d}-p.{end_page:04d} ({len(requested_pages)} pages): "
        f"skipped={len(skipped_pages)}, to_process={len(to_process)}, dpi={dpi}, force={force}"
    )

    det_predictor = rec_predictor = pdf_doc = None
    surya_version = "injected"
    model_load_sec = 0.0

    if to_process and ocr_page_fn is None:
        t_load = time.perf_counter()
        print("Loading local Surya OCR-only models (Detection + Recognition)...")
        det_predictor, rec_predictor, surya_version = _load_surya_ocr_only()
        import pypdfium2 as pdfium

        pdf_doc = pdfium.PdfDocument(str(pdf_path))
        model_load_sec = round(time.perf_counter() - t_load, 2)
        print(f"Loaded surya-ocr=={surya_version} in {model_load_sec:.2f}s")

    session_start = time.perf_counter()
    processed_durations: List[float] = []

    try:
        for idx_in_queue, p in enumerate(to_process, start=1):
            entry = mapping_by_printed[p]
            idx0 = entry["pdf_index_0based"]
            idx1 = entry["pdf_page_1based"]
            pdf_label = entry["pdf_page_label"]
            ckpt_path = checkpoint_path_for_page(output_dir, p)

            # Backup corrupted/invalid checkpoint before overwriting so nothing is lost silently
            if ckpt_path.exists() and not force:
                is_valid_now, reason_now = validate_checkpoint(
                    ckpt_path, p, idx0, actual_sha256
                )
                if not is_valid_now:
                    quarantine_path = ckpt_path.with_name(
                        f"{ckpt_path.name}.invalid.{int(time.time())}"
                    )
                    os.replace(ckpt_path, quarantine_path)

            t_page = time.perf_counter()
            warnings_list: List[str] = []
            errors_list: List[str] = []

            try:
                if ocr_page_fn is not None:
                    res = ocr_page_fn(p, idx0, dpi)
                    width_px = int(res["page_width_px"])
                    height_px = int(res["page_height_px"])
                    lines = list(res["text_lines"])
                    raw_text = str(res["raw_text"])
                    engine_name = str(res.get("ocr_engine", "surya-ocr"))
                    engine_ver = str(res.get("ocr_version", surya_version))
                    warnings_list.extend(res.get("warnings", []))
                else:
                    pil_img = _render_pdf_page_rgb(pdf_doc, idx0, dpi=dpi)
                    width_px, height_px = pil_img.size
                    ocr_res = rec_predictor([pil_img], det_predictor=det_predictor)[0]
                    lines = []
                    for ln in ocr_res.text_lines:
                        conf = (
                            round(float(ln.confidence), 4)
                            if getattr(ln, "confidence", None) is not None
                            else None
                        )
                        lines.append(
                            {
                                "text": str(ln.text),
                                "bbox": [round(float(x), 1) for x in ln.bbox],
                                "confidence": conf,
                            }
                        )
                    raw_text = "\n".join(ln["text"] for ln in lines)
                    engine_name = "surya-ocr"
                    engine_ver = surya_version

                if not lines:
                    warnings_list.append("no_text_lines_detected")

                proc_sec = round(time.perf_counter() - t_page, 2)
                processed_durations.append(proc_sec)

                checkpoint_payload = {
                    "schema_version": "sastri_1901_ocr_page_v1",
                    "printed_page": p,
                    "pdf_index_0based": idx0,
                    "pdf_page_1based": idx1,
                    "pdf_page_label": pdf_label,
                    "source_pdf_sha256": actual_sha256,
                    "dpi": dpi,
                    "page_width_px": width_px,
                    "page_height_px": height_px,
                    "ocr_engine": engine_name,
                    "ocr_version": engine_ver,
                    "ocr_mode": "ocr_only_det_rec",
                    "processing_sec": proc_sec,
                    "status": "completed",
                    "raw_text": raw_text,
                    "text_lines": lines,
                    "warnings": warnings_list,
                    "errors": errors_list,
                    "created_at_utc": datetime.now(timezone.utc).isoformat(),
                }

                atomic_write_json(ckpt_path, checkpoint_payload)
                completed_pages.append(p)

                avg_sec = sum(processed_durations) / len(processed_durations)
                remaining = len(to_process) - idx_in_queue
                eta_min = (avg_sec * remaining) / 60.0
                elapsed_min = (time.perf_counter() - session_start) / 60.0
                print(
                    f"  [{idx_in_queue}/{len(to_process)}] p.{p:04d} (pdf_idx0={idx0}) "
                    f"OK | lines={len(lines)} | {proc_sec:.2f}s | "
                    f"elapsed={elapsed_min:.1f}m | eta={eta_min:.1f}m"
                )
            except Exception as exc:
                proc_sec = round(time.perf_counter() - t_page, 2)
                err_msg = f"{type(exc).__name__}: {exc}"
                failed_pages.append(
                    {
                        "printed_page": p,
                        "pdf_index_0based": idx0,
                        "error": err_msg,
                        "processing_sec": proc_sec,
                    }
                )
                print(
                    f"  [{idx_in_queue}/{len(to_process)}] p.{p:04d} (pdf_idx0={idx0}) "
                    f"FAILED ({proc_sec:.2f}s): {err_msg}",
                    file=sys.stderr,
                )
    finally:
        if pdf_doc is not None and hasattr(pdf_doc, "close"):
            pdf_doc.close()

    total_session_sec = round(time.perf_counter() - session_start, 2)
    completed_set = set(completed_pages) | set(skipped_pages)
    pending_pages = [p for p in requested_pages if p not in completed_set]

    session_report = {
        "schema_version": "sastri_1901_ocr_session_v1",
        "range": {"start_page": start_page, "end_page": end_page},
        "dpi": dpi,
        "force": force,
        "source_pdf": str(pdf_path),
        "source_pdf_sha256": actual_sha256,
        "ocr_version": surya_version,
        "model_load_sec": model_load_sec,
        "session_elapsed_sec": total_session_sec,
        "counts": {
            "requested": len(requested_pages),
            "completed_this_run": len(completed_pages),
            "skipped_valid": len(skipped_pages),
            "failed": len(failed_pages),
            "pending": len(pending_pages),
            "recovered_invalid": len(recovered_invalid_pages),
        },
        "completed_pages": completed_pages,
        "skipped_pages": skipped_pages,
        "failed_pages": failed_pages,
        "pending_pages": pending_pages,
        "recovered_invalid_pages": recovered_invalid_pages,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
    }

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    session_path = (
        output_dir / "sessions" / f"session_{ts}_p{start_page:04d}_p{end_page:04d}.json"
    )
    atomic_write_json(session_path, session_report)
    print(
        f"\nSession complete (p.{start_page:04d}-p.{end_page:04d}): "
        f"completed={len(completed_pages)}, skipped={len(skipped_pages)}, "
        f"failed={len(failed_pages)}, pending={len(pending_pages)} | "
        f"report={session_path}"
    )
    return session_report


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Chunked, resumable local Surya OCR extraction for the 1901 Mysore "
            "Sastri Bhagavad-Gita + Shankara Bhashyam PDF (printed body pages 1-479)."
        )
    )
    parser.add_argument(
        "--start-page",
        type=int,
        required=True,
        help="First printed body page to extract (1..479).",
    )
    parser.add_argument(
        "--end-page",
        type=int,
        required=True,
        help="Last printed body page to extract (1..479, inclusive).",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=300,
        help="Render DPI for PDF pages (default: 300).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Explicitly reprocess valid completed checkpoints in the requested range.",
    )
    parser.add_argument(
        "--pdf-path",
        type=Path,
        default=DEFAULT_PDF_PATH,
        help="Path to bhagavadgitawith00maharich.pdf.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Staging output directory for checkpoints and session reports.",
    )
    parser.add_argument(
        "--expected-sha256",
        type=str,
        default=EXPECTED_PDF_SHA256,
        help="Expected SHA-256 hex digest of source PDF.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    report = run_chunk_extraction(
        start_page=args.start_page,
        end_page=args.end_page,
        dpi=args.dpi,
        force=args.force,
        pdf_path=args.pdf_path,
        output_dir=args.output_dir,
        expected_sha256=args.expected_sha256,
    )
    return 0 if report["counts"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

