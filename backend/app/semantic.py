"""Optional on-demand semantic comparison of recognized terms only."""

import math

import httpx

from app.discovery.normalizer import DEFAULT_SKILL_VOCAB, extract_skills
from app.related import NEGATIVE


def unit(row):
    if (
        not isinstance(row, list)
        or not 2 <= len(row) <= 8192
        or not all(type(x) in (int, float) and math.isfinite(x) for x in row)
    ):
        raise ValueError("Invalid embedding")
    length = math.hypot(*row)
    if not length or not math.isfinite(length):
        raise ValueError("Degenerate embedding")
    return [x / length for x in row]


def compare(content, missing, model):
    """Return suggestions only. Never change ATS, coverage or the shortlist."""
    if not model:
        return {"status": "unconfigured"}
    gaps = [s for s in DEFAULT_SKILL_VOCAB if s in missing]
    positive = "\n".join(line for line in content.splitlines() if not NEGATIVE.search(line))
    experience = [s for s in extract_skills(positive) if s not in gaps]
    if not gaps or not experience:
        return {"status": "insufficient"}
    terms = gaps + experience
    try:
        response = httpx.post(
            "http://host.docker.internal:11434/api/embed",
            json={"model": model, "input": terms, "truncate": False},
            timeout=20,
            trust_env=False,
            follow_redirects=False,
        )
        response.raise_for_status()
        rows = response.json()["embeddings"]
        if not isinstance(rows, list) or len(rows) != len(terms):
            raise ValueError
        vectors = {term: unit(row) for term, row in zip(terms, rows, strict=True)}
        if len({len(v) for v in vectors.values()}) != 1:
            raise ValueError
        links = []
        for gap in gaps:
            similarity, skill = max((math.sumprod(vectors[gap], vectors[s]), s) for s in experience)
            if similarity >= 0.75:
                links.append(
                    {"gap": gap, "experience": skill, "similarity": round(min(similarity, 1), 3)}
                )
        return {"status": "compared", "links": sorted(links, key=lambda x: -x["similarity"])[:3]}
    except (httpx.HTTPError, ValueError, TypeError, KeyError, OverflowError):
        return {"status": "unavailable"}
