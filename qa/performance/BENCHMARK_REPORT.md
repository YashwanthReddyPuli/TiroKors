# Performance & Reliability Benchmark Report

**Target Branch:** `origin/feat/applications` (`d9f7cb0`, PR #25)  
**Repeatable Commands:**
```powershell
cd qa/performance
python benchmark.py
pytest -v test_performance_and_reliability.py
```

## 1. Measured Local Baseline (`benchmark.py`, `tracemalloc` + `perf_counter`)
| Workload | Median (ms) | P95 (ms) | Peak Memory (MiB) | Throughput |
|---|---:|---:|---:|---:|
| Normalize (100 opps) | 38.33 | 40.99 | 0.38 | 2,608.9 /s |
| Normalize (1,000 opps) | 326.18 | 362.92 | 3.77 | 3,065.8 /s |
| Normalize (10,000 opps) | 3,346.54 | 3,465.40 | 37.73 | 2,988.2 /s |
| Filter + Eligibility (10,000 opps) | 467.94 | 471.44 | 0.00 | — |
| Deduplicate (1,000 opps) | 41.51 | 47.87 | 0.17 | — |
| Deduplicate (10,000 opps) | 1,515.77 | 1,518.13 | 1.06 | — |
| Search & Paginate (10,000 opps) | 0.61 | 0.71 | 0.08 | — |
| Analytics Aggregation (1,000 apps) | 26.04 | 27.06 | 0.08 | — |
| Document Processing (5 DOCX) | 55.60 | 57.21 | 4.01 | — |
| Local Skill Matching (1,000 opps) | 248.78 | 248.92 | 0.00 | — |

## 2. Failure Recovery Verification (`test_performance_and_reliability.py`)
- Mocked connector read timeout (`ConnectorError("timeout")`) — **PASS**
- Mocked `429` rate limit with `Retry-After` recovery — **PASS**
- Mocked `503` temporary unavailability recovery — **PASS**
- Malformed JSON payload (`ConnectorError("invalid_payload")`) — **PASS**
- Repeat deduplication idempotency (50 items -> 0 new duplicates) — **PASS**

## 3. Identified Bottlenecks & Prioritized Recommendations
1. **[P1] Pre-compile `extract_skills` regex patterns (`normalizer.py`):** Currently compiles 35 regexes per posting (`~350k` compilations for 10k items, `3.35s`). Caching compiled patterns at module import will reduce CPU cost substantially.
2. **[P2] Avoid `model_copy(deep=True)` on every item in `deduplicate_opportunities` (`deduplication.py`):** At 10k items, deduplication jumps to `1,515ms`. Shallow copy or index-only merge avoids this overhead.
3. **[Unverified in Live Docker]:** PostgreSQL-backed queue retry, service restart persistence, empty DB startup, and browser dashboard loading timings were not benchmarked locally because Docker Desktop is not running.
