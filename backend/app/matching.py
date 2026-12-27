"""Explainable skill coverage. Optional provider calls only rank known skill names."""

import json
import os
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, Field

from app.core.database import get_session_factory
from app.discovery.normalizer import extract_skills
from app.documents.tailoring import compute_ats_heuristics
from app.models import Resume

ENDPOINTS = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "openai": "https://api.openai.com/v1/chat/completions",
    "ollama": "http://host.docker.internal:11434/v1/chat/completions",
}


class Priorities(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skills: list[str] = Field(min_length=1, max_length=3)


def priorities(provider, model, matched, missing):
    if not missing:
        return "unnecessary", []
    if not isinstance(provider, str) or provider not in ENDPOINTS:
        return "unconfigured", []
    if not isinstance(model, str) or not model.strip():
        return "unconfigured", []
    model = model.strip()
    key = os.getenv(provider.upper() + "_API_KEY", "").strip() if provider != "ollama" else None
    if not key and provider != "ollama":
        return "unconfigured", []
    try:
        result = httpx.post(
            ENDPOINTS[provider],
            timeout=15,
            follow_redirects=False,
            trust_env=False,
            headers={"Authorization": f"Bearer {key}"} if key else {},
            json={
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": 'Prioritize up to three missing skills for an internship based on matched skills. Return only JSON {"skills":["exact missing skill"]}.',
                    },
                    {
                        "role": "user",
                        "content": json.dumps({"matched": matched, "missing": missing}),
                    },
                ],
            },
        )
        result.raise_for_status()
        raw = result.json()["choices"][0]["message"]["content"]
        chosen = Priorities.model_validate_json(raw).skills
        if not set(chosen).issubset(missing) or len(set(chosen)) != len(chosen):
            raise ValueError
        return "ranked", chosen
    except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError):
        return "fallback", []


def score(content, skills, provider=None, model=""):
    if not skills:
        return {
            "score": None,
            "ats": None,
            "matched": [],
            "missing": [],
            "priority": [],
            "ai": "insufficient",
        }
    report = compute_ats_heuristics(resume_text=content, required_skills=skills)
    matched, missing = report.matched_keywords, report.missing_keywords
    state, priority = priorities(provider, model, matched, missing) if provider else ("off", [])
    return {
        "score": round(100 * len(matched) / len(skills)),
        "ats": report.score_estimate,
        "matched": matched,
        "missing": missing,
        "flags": report.readability_flags,
        "priority": priority,
        "ai": state,
    }


def match_resume(payload, heartbeat):
    with get_session_factory()() as db:
        resume = db.get(Resume, UUID(payload["resume_id"]))
        if not resume:
            raise ValueError("Resume unavailable")
        content = resume.content
    # Rebuild the vocabulary at the outbound boundary. Never forward arbitrary strings.
    skills = extract_skills("\n".join(payload["skills"]))
    return {"summary": score(content, skills, payload["provider"], payload["model"])}
