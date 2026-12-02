"""
Rigorous Retrieval Benchmarking & Evidence Gate Calibration for Dharmadesham.
Compares:
1. Sparse-only (FTS5 BM25)
2. Dense-only (all-MiniLM-L6-v2 cosine)
3. Hybrid RRF (k=60)
Across 36 curated ground truth queries in eval_benchmark.json.
Outputs:
- benchmark_report.json (Recall@5, Recall@10, MRR, Hit@1 by method, category, split)
- Calibrated T_low and T_high thresholds per category.
"""

import argparse
import os
import sys
import json
import numpy as np
from pathlib import Path

# Add backend dir to sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BACKEND_DIR))

from retriever import HybridRetriever

EVAL_DIR = BACKEND_DIR / "eval"
BENCHMARK_PATH = EVAL_DIR / "eval_benchmark.json"
REPORT_PATH = EVAL_DIR / "benchmark_report.json"

def evaluate_method(retriever: HybridRetriever, queries: list[dict], method: str, top_k: int = 10) -> dict:
    hits_at_1 = 0
    hits_at_5 = 0
    hits_at_10 = 0
    rr_list = []
    
    per_query_results = []
    
    for q_item in queries:
        qid = q_item["query_id"]
        q_text = q_item["query"]
        scripture = q_item["target_scripture"]
        expected_ids = set(q_item["expected_verse_ids"])
        category = q_item["category"]
        split = q_item["split"]
        
        if method == "sparse_bm25":
            res = retriever.retrieve_sparse(q_text, scripture, top_k=top_k)
            retrieved_ids = [r[0] for r in res]
            scores = [r[1] for r in res]
        elif method == "dense_cosine":
            res = retriever.retrieve_dense(q_text, scripture, top_k=top_k)
            retrieved_ids = [r[0] for r in res]
            scores = [r[1] for r in res]
        elif method == "hybrid_rrf":
            res = retriever.retrieve(q_text, scripture, top_k=top_k)
            retrieved_ids = [r.id for r in res]
            scores = [r.rrf_score for r in res]
        else:
            raise ValueError(f"Unknown method {method}")
            
        # Check hits and rank
        found_rank = None
        for rank, rid in enumerate(retrieved_ids, start=1):
            if rid in expected_ids:
                found_rank = rank
                break
                
        hit_1 = 1 if (found_rank == 1) else 0
        hit_5 = 1 if (found_rank is not None and found_rank <= 5) else 0
        hit_10 = 1 if (found_rank is not None and found_rank <= 10) else 0
        rr = 1.0 / found_rank if found_rank else 0.0
        
        hits_at_1 += hit_1
        hits_at_5 += hit_5
        hits_at_10 += hit_10
        rr_list.append(rr)
        
        per_query_results.append({
            "query_id": qid,
            "category": category,
            "split": split,
            "target_scripture": scripture,
            "found_rank": found_rank,
            "reciprocal_rank": round(rr, 4),
            "hit_at_1": hit_1,
            "hit_at_5": hit_5,
            "hit_at_10": hit_10,
            "retrieved_top3": retrieved_ids[:3],
            "top_score": round(scores[0], 4) if scores else 0.0
        })
        
    n = len(queries)
    return {
        "hit_at_1": round(hits_at_1 / n, 4) if n else 0.0,
        "recall_at_5": round(hits_at_5 / n, 4) if n else 0.0,
        "recall_at_10": round(hits_at_10 / n, 4) if n else 0.0,
        "mrr": round(float(np.mean(rr_list)), 4) if n else 0.0,
        "num_queries": n,
        "per_query": per_query_results
    }

def calibrate_thresholds(retriever: HybridRetriever, calibration_queries: list[dict]) -> dict:
    """
    Calibrate T_low and T_high per query category using calibration split.
    T_high: High confidence threshold for 'supported' status.
    T_low: Minimum confidence threshold for 'limited_evidence'; below this -> 'insufficient'.
    """
    category_scores = {
        "english_conceptual": {"dense": [], "rrf": []},
        "sanskrit_iast_keyword": {"dense": [], "rrf": []},
        "narrative_lookup": {"dense": [], "rrf": []}
    }
    
    for q_item in calibration_queries:
        q_text = q_item["query"]
        scripture = q_item["target_scripture"]
        cat = q_item["category"]
        expected_ids = set(q_item["expected_verse_ids"])
        
        cands = retriever.retrieve(q_text, scripture, top_k=5)
        for c in cands:
            if c.id in expected_ids:
                category_scores[cat]["dense"].append(c.dense_cosine)
                category_scores[cat]["rrf"].append(c.rrf_score)
                
    calibrated = {}
    for cat, scores in category_scores.items():
        dense_vals = scores["dense"]
        rrf_vals = scores["rrf"]
        
        if dense_vals:
            # T_high set to median or lower quartile of correct matches
            # T_low set to lower bound of acceptable evidence
            dense_min = min(dense_vals)
            dense_median = float(np.median(dense_vals))
            
            rrf_min = min(rrf_vals)
            rrf_median = float(np.median(rrf_vals))
            
            calibrated[cat] = {
                "dense_t_high": round(max(0.40, dense_median * 0.85), 3),
                "dense_t_low": round(max(0.25, dense_min * 0.70), 3),
                "rrf_t_high": round(max(0.015, rrf_median * 0.80), 4),
                "rrf_t_low": round(max(0.008, rrf_min * 0.65), 4),
                "samples_calibrated": len(dense_vals)
            }
        else:
            # Fallback safe defaults
            calibrated[cat] = {
                "dense_t_high": 0.45,
                "dense_t_low": 0.30,
                "rrf_t_high": 0.015,
                "rrf_t_low": 0.008,
                "samples_calibrated": 0
            }
            
    return calibrated

def main():
    parser = argparse.ArgumentParser(description="Dharmadesham Retrieval Benchmark & Calibration")
    parser.add_argument(
        "--output",
        type=Path,
        default=REPORT_PATH,
        help="Path to write benchmark report JSON (defaults to benchmark_report.json)",
    )
    parser.add_argument(
        "--no-recalibrate",
        action="store_true",
        help="Observation mode: skip threshold recalibration and preserve existing thresholds",
    )
    args = parser.parse_args()

    print("=" * 60)
    print("DHARMADESHAM RETRIEVAL BENCHMARK & CALIBRATION")
    print("=" * 60)
    
    with open(BENCHMARK_PATH, "r", encoding="utf-8") as f:
        benchmark_data = json.load(f)
        
    print(f"Loaded {len(benchmark_data)} queries from {BENCHMARK_PATH.name}")
    
    retriever = HybridRetriever(db_path=BACKEND_DIR / "scriptures.db")
    
    # Preload or check indexes
    for scrip in ["GITA", "RAMAYANA", "MAHABHARATA"]:
        print(f"Ensuring index loaded for {scrip}...")
        retriever.load_dense_index(scrip)
        
    calibration_queries = [q for q in benchmark_data if q["split"] == "calibration"]
    eval_queries = [q for q in benchmark_data if q["split"] == "eval"]
    print(f"Calibration split: {len(calibration_queries)} | Eval split: {len(eval_queries)}")
    
    methods = ["sparse_bm25", "dense_cosine", "hybrid_rrf"]
    report = {
        "overall_comparison": {},
        "category_breakdown": {},
        "split_breakdown": {},
        "calibrated_thresholds": {}
    }
    
    for m in methods:
        print(f"\n--- Evaluating method: {m} (All {len(benchmark_data)} queries) ---")
        overall = evaluate_method(retriever, benchmark_data, m, top_k=10)
        report["overall_comparison"][m] = {
            "hit_at_1": overall["hit_at_1"],
            "recall_at_5": overall["recall_at_5"],
            "recall_at_10": overall["recall_at_10"],
            "mrr": overall["mrr"]
        }
        print(f"  Hit@1: {overall['hit_at_1']:.4f} | Recall@5: {overall['recall_at_5']:.4f} | Recall@10: {overall['recall_at_10']:.4f} | MRR: {overall['mrr']:.4f}")
        
        # Category breakdown
        report["category_breakdown"][m] = {}
        for cat in ["english_conceptual", "sanskrit_iast_keyword", "narrative_lookup"]:
            cat_qs = [q for q in benchmark_data if q["category"] == cat]
            cat_res = evaluate_method(retriever, cat_qs, m, top_k=10)
            report["category_breakdown"][m][cat] = {
                "hit_at_1": cat_res["hit_at_1"],
                "recall_at_5": cat_res["recall_at_5"],
                "recall_at_10": cat_res["recall_at_10"],
                "mrr": cat_res["mrr"],
                "count": len(cat_qs)
            }
            
        # Split breakdown
        report["split_breakdown"][m] = {
            "calibration": evaluate_method(retriever, calibration_queries, m, top_k=10),
            "eval": evaluate_method(retriever, eval_queries, m, top_k=10)
        }
        
    if args.no_recalibrate:
        print("\n--- Observation Mode (--no-recalibrate): Preserving existing calibrated thresholds ---")
        if REPORT_PATH.exists():
            with open(REPORT_PATH, "r", encoding="utf-8") as f:
                report["calibrated_thresholds"] = json.load(f).get("calibrated_thresholds", {})
    else:
        print("\n--- Calibrating Evidence Gate Thresholds ---")
        calibrated = calibrate_thresholds(retriever, calibration_queries)
        report["calibrated_thresholds"] = calibrated
        for cat, thresh in calibrated.items():
            print(f"  {cat}:")
            print(f"    Dense Cosine: T_high={thresh['dense_t_high']}, T_low={thresh['dense_t_low']}")
            print(f"    Hybrid RRF:   T_high={thresh['rrf_t_high']}, T_low={thresh['rrf_t_low']}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"\nBenchmark report successfully written to {args.output}")

if __name__ == "__main__":
    main()

