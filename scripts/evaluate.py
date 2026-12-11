import argparse
import csv
import importlib.util
import json
import math
import os
import sys
from typing import Dict, List, Tuple

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.app.services.masking import mask_personal_data
from backend.app.services.scoring import score_candidate


def _rank_with_ties(values: List[float]) -> List[float]:
    indexed = sorted(enumerate(values), key=lambda x: x[1])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


def spearman_correlation(xs: List[float], ys: List[float]) -> float:
    """Compute Spearman rank correlation with average tie-handling."""
    if len(xs) != len(ys) or len(xs) < 2:
        return 0.0
    rx = _rank_with_ties(xs)
    ry = _rank_with_ties(ys)
    mx = sum(rx) / len(rx)
    my = sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den_x = math.sqrt(sum((a - mx) ** 2 for a in rx))
    den_y = math.sqrt(sum((b - my) ** 2 for b in ry))
    if den_x == 0 or den_y == 0:
        return 0.0
    return round(num / (den_x * den_y), 4)


def precision_at_n(records: List[Dict], n: int) -> float:
    """Precision at top N ranked by model overall_score."""
    if not records or n <= 0:
        return 0.0
    ranked = sorted(records, key=lambda r: r["model_score"], reverse=True)[:n]
    hits = sum(1 for r in ranked if r["relevant"] == 1)
    return round(hits / len(ranked), 4)


def suggest_thresholds(records: List[Dict]) -> Tuple[float, float]:
    """Suggest strong & partial thresholds (0..1) from scored distributions."""
    positives = sorted(r["model_score"] / 100.0 for r in records if r["human_score"] >= 0.7)
    partials = sorted(r["model_score"] / 100.0 for r in records if 0.4 <= r["human_score"] < 0.7)
    negatives = sorted(r["model_score"] / 100.0 for r in records if r["human_score"] < 0.4)

    if positives and (partials or negatives):
        mid_pool = partials or negatives
        strong = round((positives[0] + mid_pool[-1]) / 2.0, 2)
    else:
        strong = 0.72

    if partials and negatives:
        partial = round((partials[0] + negatives[-1]) / 2.0, 2)
    elif positives and negatives:
        partial = round((positives[0] + negatives[-1]) / 2.0 * 0.75, 2)
    else:
        partial = 0.45

    partial = min(partial, round(strong - 0.05, 2))
    return max(0.1, min(0.95, strong)), max(0.05, min(0.9, partial))


def detect_runnable_tiers() -> List[Tuple[str, str]]:
    """Return list of (backend, tier) pairs runnable on this machine."""
    runnable: List[Tuple[str, str]] = [("fake", "light")]
    if importlib.util.find_spec("sentence_transformers") is not None:
        runnable.append(("sbert", "light"))

    has_torch = importlib.util.find_spec("torch") is not None
    has_tf = importlib.util.find_spec("transformers") is not None
    if has_torch and has_tf:
        import torch

        runnable.append(("qwen", "light"))
        if torch.cuda.is_available():
            vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
            if vram_gb >= 14:
                runnable.append(("qwen", "balanced"))
            if vram_gb >= 28:
                runnable.append(("qwen", "max"))
    return runnable


def evaluate_csv(
    csv_path: str,
    backend: str = "fake",
    tier: str = "light",
    top_n: int = 3,
) -> Dict:
    records: List[Dict] = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            _, masked = mask_personal_data(row["resume_text"])
            skills = json.loads(row.get("skills_json") or "[]")
            res = score_candidate(
                masked_resume=masked,
                jd_text=row["jd_text"],
                job_skills=skills,
                runtime_cfg={"scorer_backend": backend, "model_tier": tier},
            )
            records.append(
                {
                    "id": row["id"],
                    "human_score": float(row["human_score"]),
                    "relevant": int(row["relevant"]),
                    "model_score": float(res["overall_score"]),
                    "semantic_score": float(res["semantic_score"]),
                    "skill_coverage": float(res["skill_coverage"]),
                }
            )

    human = [r["human_score"] for r in records]
    model = [r["model_score"] for r in records]
    corr = spearman_correlation(human, model)
    p_at_n = precision_at_n(records, top_n)
    strong_th, partial_th = suggest_thresholds(records)

    return {
        "count": len(records),
        "backend": backend,
        "tier": tier,
        "top_n": top_n,
        "precision_at_n": p_at_n,
        "spearman_correlation": corr,
        "suggested_strong_threshold": strong_th,
        "suggested_partial_threshold": partial_th,
        "records": records,
    }


def main() -> None:
    default_csv = os.path.join(os.path.dirname(__file__), "sample_labeled.csv")
    parser = argparse.ArgumentParser(description="Evaluate and calibrate TalentLens scoring across runnable tiers.")
    parser.add_argument("--csv", default=default_csv, help="Path to labeled CSV file")
    parser.add_argument("--backend", default="auto", choices=["auto", "fake", "qwen"], help="Scorer backend or auto")
    parser.add_argument("--tier", default="light", choices=["light", "balanced", "max"])
    parser.add_argument("--top-n", type=int, default=3, help="N for Precision@N")
    args = parser.parse_args()

    targets = detect_runnable_tiers() if args.backend == "auto" else [(args.backend, args.tier)]
    for backend, tier in targets:
        report = evaluate_csv(args.csv, backend=backend, tier=tier, top_n=args.top_n)
        print(f"--- Backend={report['backend']} Tier={report['tier']} ({report['count']} resumes) ---")
        print(f"Precision@{report['top_n']}: {report['precision_at_n']:.4f}")
        print(f"Spearman correlation: {report['spearman_correlation']:.4f}")
        print(f"Suggested STRONG_THRESHOLD: {report['suggested_strong_threshold']}")
        print(f"Suggested PARTIAL_THRESHOLD: {report['suggested_partial_threshold']}")


if __name__ == "__main__":
    main()
