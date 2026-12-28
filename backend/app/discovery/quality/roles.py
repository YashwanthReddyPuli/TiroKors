"""Explainable role classification with AI/ML slash variants and configurable SWE."""

from __future__ import annotations

import re

CORE_ROLE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Agentic AI": ("agentic", "ai agent", "ai agents", "agentic ai", "langgraph", "autogen", "crewai", "multi-agent"),
    "Generative AI": ("generative ai", "genai", "gen ai", "llm", "large language model", "rag", "diffusion"),
    "Computer Vision": ("computer vision", "opencv", "object detection", "image segmentation", "yolo"),
    "NLP": ("nlp", "natural language processing", "text classification", "ner"),
    "Deep Learning": ("deep learning", "neural network", "pytorch", "tensorflow", "transformer"),
    "MLOps": ("mlops", "ml platform", "model serving", "ml infrastructure", "kubeflow"),
    "Machine Learning": (
        "machine learning",
        "ml intern", "ml",
        "ml engineer",
        "ai/ml",
        "ml/ai",
        "scikit-learn",
    ),
    "Data Science": ("data scien", "predictive modeling", "statistical modeling"),
    "Data Analytics": ("data analy", "product data intern", "business intelligence", "analytics intern", "power bi", "tableau"),
    "Artificial Intelligence": ("artificial intelligence", "ai intern", "ai", "ai engineer", "applied ai"),
}

SOFTWARE_ENGINEERING_KEYWORDS: tuple[str, ...] = (
    "software engineer",
    "software engineering",
    "swe intern",
    "backend intern",
    "frontend intern",
    "full stack intern",
    "fullstack intern",
)


def classify_role_with_reason(
    title: str,
    description: str | None = None,
    *,
    include_software_engineering: bool = False,
    excluded_keywords: list[str] | None = None,
) -> tuple[str | None, str]:
    """Classify role category and return (category_or_none, reason)."""
    haystack = f"{title}\n{description or ''}".lower()
    if excluded_keywords:
        for kw in excluded_keywords:
            clean = kw.strip().lower()
            if clean and clean in haystack:
                return None, f"Excluded by user keyword '{kw}'."

    catalog = dict(CORE_ROLE_KEYWORDS)
    if include_software_engineering:
        catalog["Software Engineering"] = SOFTWARE_ENGINEERING_KEYWORDS

    title_lower = title.lower()
    for category, keywords in catalog.items():
        for kw in keywords:
            if re.search(rf"(?<!\w){re.escape(kw)}", title_lower):
                return category, f"Matched title keyword '{kw}' for {category}."

    for category, keywords in catalog.items():
        for kw in keywords:
            if re.search(rf"(?<!\w){re.escape(kw)}", haystack):
                return category, f"Matched description keyword '{kw}' for {category}."

    return None, "No target AI/Data role keywords matched."
