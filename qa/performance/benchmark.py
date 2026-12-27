"""Reproducible bounded benchmark runner measuring median, P95, memory, and throughput."""

from __future__ import annotations

import json
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

QA_DIR = Path(__file__).resolve().parent
BACKEND_ROOT = QA_DIR.parents[1] / "backend"
for p in (str(QA_DIR), str(BACKEND_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.analytics.service import compute_application_analytics
from app.discovery.deduplication import deduplicate_opportunities
from app.discovery.eligibility import evaluate_india_eligibility
from app.discovery.filters import classify_role_category, is_internship_posting
from app.discovery.normalizer import extract_skills, normalize_posting
from app.discovery.service import DiscoveryService
from app.documents.extractor import extract_document_text, parse_structured_resume

from datasets import (
    generate_synthetic_application_history,
    generate_synthetic_docx_bytes,
    generate_synthetic_postings,
)


def _measure(fn, iterations: int = 5) -> dict[str, float]:
    timings_ms: list[float] = []
    peak_bytes = 0
    for _ in range(iterations):
        tracemalloc.start()
        t0 = time.perf_counter()
        fn()
        dt_ms = (time.perf_counter() - t0) * 1000.0
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        timings_ms.append(dt_ms)
        peak_bytes = max(peak_bytes, peak)

    timings_ms.sort()
    p95_idx = min(len(timings_ms) - 1, max(0, round(0.95 * (len(timings_ms) - 1))))
    return {
        "median_ms": round(statistics.median(timings_ms), 2),
        "p95_ms": round(timings_ms[p95_idx], 2),
        "peak_mib": round(peak_bytes / (1024 * 1024), 2),
    }


def run_benchmarks() -> dict[str, object]:
    results: dict[str, object] = {}

    for size in (100, 1000, 10000):
        raw = generate_synthetic_postings(size)
        iters = 5 if size <= 1000 else 3

        norm_stats = _measure(
            lambda r_list=raw: [normalize_posting(r) for r in r_list], iterations=iters
        )
        normalized = [normalize_posting(r) for r in raw]

        def _filter_all(r_list=raw, n_list=normalized):
            for r, n in zip(r_list, n_list):
                if is_internship_posting(r.title, r.employment_type, r.description):
                    classify_role_category(n)
                    evaluate_india_eligibility(n)

        filter_stats = _measure(_filter_all, iterations=iters)
        dedupe_stats = _measure(
            lambda n_list=normalized: deduplicate_opportunities([], n_list), iterations=iters
        )

        svc = DiscoveryService(use_db=False)
        svc._opportunities = normalized
        search_stats = _measure(
            lambda s=svc: s.list_opportunities(q="Agentic", work_mode="remote", sort="newest")[:25],
            iterations=iters,
        )

        med_s = max(norm_stats["median_ms"] / 1000.0, 1e-6)
        results[f"opportunities_{size}"] = {
            "dataset_size": size,
            "normalize": {**norm_stats, "throughput_items_per_sec": round(size / med_s, 1)},
            "filter_and_eligibility": filter_stats,
            "deduplicate": dedupe_stats,
            "search_and_paginate": search_stats,
        }

    # Analytics aggregation (1,000 application history records)
    app_history = generate_synthetic_application_history(1000)
    results["analytics_1000_records"] = _measure(
        lambda: compute_application_analytics(app_history), iterations=5
    )

    # Document processing (5 synthetic DOCX resume versions)
    docx_blobs = [generate_synthetic_docx_bytes(i) for i in range(5)]

    def _process_docs():
        for idx, blob in enumerate(docx_blobs):
            ext = extract_document_text(f"resume_v{idx}.docx", blob)
            parse_structured_resume(ext)

    results["document_processing_5_docx"] = _measure(_process_docs, iterations=5)

    # Local deterministic skill matching (5 resumes x 1000 opportunities)
    opp_texts = [f"{r.title}\n{r.description}" for r in generate_synthetic_postings(1000)]
    resume_skills = {"Python", "PyTorch", "FastAPI", "SQL", "Docker"}

    def _match_all():
        for txt in opp_texts:
            len(set(extract_skills(txt)) & resume_skills)

    results["local_matching_1000_opps"] = _measure(_match_all, iterations=3)
    return results


if __name__ == "__main__":
    print(json.dumps(run_benchmarks(), indent=2))
