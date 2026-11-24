"""Matching quality per system (#23): P@5, NDCG@10 and MRR over the profiles.

    python -m evaluation.matching_eval                 # needs Ollama for the embeddings

Labels come from evaluation/labels/final.csv (two human labellers, #32). If that file does
not exist yet, the provisional model labels in labels/llm_judge.csv are used and every output
says so. Writes evaluation/results/matching.json and prints a markdown table, plus the latency of
every ranker on 50 Adzuna postings (#13).
"""

from __future__ import annotations

import csv
import json
import statistics
import tempfile
import time
from collections import defaultdict
from pathlib import Path

from evaluation.metrics import (
    mean_std,
    ndcg_at_k,
    paired_bootstrap,
    precision_at_k,
    reciprocal_rank,
)
from evaluation.profiles import load_profiles, passport
from evaluation.systems import SYSTEMS, rank

LABELS = Path(__file__).parent / "labels"
RESULTS = Path(__file__).parent / "results" / "matching.json"
# Weight ablations of the full system: drop one part and renormalise the rest.
ABLATIONS = {
    "full without semantic": {"skills": 0.40, "semantic": 0.0, "experience": 0.10},
    "full without skills": {"skills": 0.0, "semantic": 0.25, "experience": 0.10},
}


def load_labels() -> tuple[dict[str, dict[str, int]], str]:
    for name, source in (("final.csv", "human (two labellers, resolved)"), ("llm_judge.csv", "PROVISIONAL: qwen3:8b judge")):
        path = LABELS / name
        if path.exists():
            labels: dict[str, dict[str, int]] = defaultdict(dict)
            with path.open(encoding="utf-8") as handle:
                for row in csv.DictReader(handle):
                    labels[row["profile_id"]][row["posting_id"]] = int(row["label"])
            return dict(labels), source
    raise SystemExit("No labels: run `python -m evaluation.judge` (provisional) or label by hand (#32).")


def ablated_order(profile_passport) -> dict[str, list[str]]:
    """Re-sort the full system's postings with one weight set to 0."""
    from app.matching.posting import load_postings
    from app.matching.service import match

    from evaluation.systems import _index

    result = match(profile_passport, postings=load_postings(), path=_index(), explain=False, top_k=20)
    orders = {}
    for name, weights in ABLATIONS.items():
        scored = sorted(
            result.matches,
            key=lambda item: (-sum(weight * getattr(item.breakdown, part) for part, weight in weights.items()), item.id),
        )
        orders[name] = [item.id for item in scored]
    return orders


def latency(n: int = 50) -> dict[str, dict[str, float]]:
    """Milliseconds per ranking call on the first n Adzuna postings, one call per profile.

    The reranker is loaded by one warm-up call first; that load time is reported on its own.
    """
    from app.data.loader import load_postings as load_jobs
    from app.matching.query import passport_query
    from app.matching.rankers import METHODS, rank_postings
    from app.rag.ingest import COLLECTION, ingest_postings
    from app.rag.vector_store import reset_collection

    postings = load_jobs()[:n]
    path = Path(tempfile.mkdtemp(prefix="internagent-latency-"))
    reset_collection(COLLECTION, path=path)
    ingest_postings(postings, path=path)
    queries = [passport_query(passport(profile)) for profile in load_profiles()]
    started = time.perf_counter()
    rank_postings(queries[0], postings, path=path, method="rerank")
    report: dict[str, dict[str, float]] = {"reranker_load_and_first_call": {"ms": round((time.perf_counter() - started) * 1000)}}
    for method in METHODS:
        times = []
        for query in queries:
            started = time.perf_counter()
            rank_postings(query, postings, path=path, method=method)
            times.append((time.perf_counter() - started) * 1000)
        report[method] = {"postings": len(postings), "median_ms": round(statistics.median(times), 1), "max_ms": round(max(times), 1)}
    return report


def main() -> None:
    labels, source = load_labels()
    scores: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for profile in load_profiles():
        truth = labels.get(profile["student_id"], {})
        orders = {system: rank(system, passport(profile)) for system in SYSTEMS}
        orders.update(ablated_order(passport(profile)))
        for system, ranked in orders.items():
            scores[system]["p@5"].append(precision_at_k(ranked, truth, 5))
            scores[system]["ndcg@10"].append(ndcg_at_k(ranked, truth, 10))
            scores[system]["mrr"].append(reciprocal_rank(ranked, truth))
    table = {
        system: {metric: dict(zip(("mean", "std"), (round(v, 3) for v in mean_std(values)), strict=True)) for metric, values in metrics.items()}
        for system, metrics in scores.items()
    }
    baselines = [system for system in ("bm25", "vector", "hybrid", "rerank")]
    best = max(baselines, key=lambda system: table[system]["ndcg@10"]["mean"])
    diff, low, high, p = paired_bootstrap(scores["full"]["ndcg@10"], scores[best]["ndcg@10"])
    report = {
        "labels": source,
        "profiles": len(load_profiles()),
        "systems": table,
        "full_vs_best_baseline": {
            "baseline": best,
            "metric": "ndcg@10",
            "mean_difference": round(diff, 3),
            "ci95": [round(low, 3), round(high, 3)],
            "share_of_resamples_not_better": round(p, 4),
        },
        "per_profile_ndcg@10": {system: [round(v, 3) for v in metrics["ndcg@10"]] for system, metrics in scores.items()},
        "latency_50_postings": latency(),
    }
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Labels: {source}\n")
    print("| System | P@5 | NDCG@10 | MRR |\n| --- | --- | --- | --- |")
    for system, metrics in table.items():
        cells = " | ".join(f"{metrics[m]['mean']:.2f} ± {metrics[m]['std']:.2f}" for m in ("p@5", "ndcg@10", "mrr"))
        print(f"| {system} | {cells} |")
    print("\n| Ranker (50 postings) | Median ms | Max ms |\n| --- | --- | --- |")
    for method, cell in report["latency_50_postings"].items():
        if "median_ms" in cell:
            print(f"| {method} | {cell['median_ms']} | {cell['max_ms']} |")
    print(f"Reranker load + first call: {report['latency_50_postings']['reranker_load_and_first_call']['ms']} ms")
    print(f"\nfull vs {best} (NDCG@10): {diff:+.3f}, 95% CI [{low:+.3f}, {high:+.3f}], not better in {p:.1%} of resamples")


if __name__ == "__main__":
    main()
