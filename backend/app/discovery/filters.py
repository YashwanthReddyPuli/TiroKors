"""Internship-only gate and configurable AI/ML/Data role classification."""

from __future__ import annotations

import re

from app.discovery.schemas import NormalizedOpportunity

DEFAULT_ROLE_CATEGORIES: dict[str, tuple[str, ...]] = {
    "Agentic AI": ("agentic", "ai agent", "agents", "langgraph", "autogen", "crewai", "multi-agent"),
    "Retrieval Augmented Generation": ("rag", "retrieval augmented", "retrieval-augmented", "vector search"),
    "Large Language Models": ("llm", "large language model", "fine-tuning", "rlhf", "lora"),
    "Generative AI": ("generative ai", "genai", "gen ai", "diffusion", "multimodal"),
    "Computer Vision": ("computer vision", "opencv", "image segmentation", "object detection", "yolo"),
    "Natural Language Processing": ("nlp", "natural language processing", "text classification", "ner"),
    "Deep Learning": ("deep learning", "neural network", "pytorch", "tensorflow", "transformer"),
    "MLOps": ("mlops", "ml platform", "model serving", "ml infrastructure", "kubeflow"),
    "AI Research": ("ai research", "research intern", "research scientist", "ml research"),
    "Applied AI": ("applied ai", "applied scientist", "applied ml"),
    "AI Engineering": ("ai engineer", "ai engineering", "ai developer"),
    "AI Automation": ("ai automation", "workflow automation", "prompt engineer"),
    "Machine Learning": ("machine learning", "ml intern", "ml engineer", "scikit-learn"),
    "Data Science": ("data scien", "predictive modeling", "statistical modeling"),
    "Data Engineering": ("data engineer", "etl", "data pipeline", "spark", "airflow", "dbt"),
    "Data Analytics": ("data analy", "business intelligence", "analytics intern", "power bi", "tableau"),
    "Artificial Intelligence": ("artificial intelligence", "ai intern"),
}

_INTERN_TITLE_RE = re.compile(
    r"(?i)\b(intern|internship|summer\s+analyst|co-op|coop|apprentice|trainee)\b"
)
_NON_INTERN_SENIORITY_RE = re.compile(
    r"(?i)\b(senior|sr\.?|staff|principal|lead|director|vp|head\s+of|manager|architect)\b"
)


def is_internship_posting(
    title: str,
    employment_type: str | None = None,
    description: str | None = None,
) -> bool:
    """Return True only when the posting is genuinely an internship/trainee role."""
    if employment_type and "intern" in employment_type.lower():
        if not _NON_INTERN_SENIORITY_RE.search(title):
            return True

    if _INTERN_TITLE_RE.search(title):
        return True

    if description and re.search(r"(?i)\b(internship\s+duration|summer\s+internship|stipend)\b", description):
        if not _NON_INTERN_SENIORITY_RE.search(title):
            return True

    return False


def classify_role_category(
    opportunity: NormalizedOpportunity,
    custom_categories: dict[str, list[str]] | None = None,
    excluded_keywords: list[str] | None = None,
) -> str | None:
    """Classify opportunity into a target AI/Data category, or None if excluded/unrelated."""
    haystack = f"{opportunity.title}\n{opportunity.description or ''}".lower()

    if excluded_keywords:
        for kw in excluded_keywords:
            if kw.strip() and kw.strip().lower() in haystack:
                return None

    categories = (
        {k: tuple(v) for k, v in custom_categories.items()}
        if custom_categories
        else DEFAULT_ROLE_CATEGORIES
    )

    # Prefer title matches before description matches for precision.
    title_lower = opportunity.title.lower()
    for category, keywords in categories.items():
        if any(kw.lower() in title_lower for kw in keywords):
            return category

    for category, keywords in categories.items():
        if any(kw.lower() in haystack for kw in keywords):
            return category

    return None
