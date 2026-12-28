"""Explainable skill coverage. Optional provider calls only rank known skill names."""

import json
import os
import re
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, Field

from app.core.database import get_session_factory
from app.discovery.normalizer import extract_skills
from app.documents.tailoring import compute_ats_heuristics
from app.models import Resume
from app.related import evidence

ENDPOINTS = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "openai": "https://api.openai.com/v1/chat/completions",
    "ollama": "http://host.docker.internal:11434/v1/chat/completions",
}


class Priorities(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skills: list[str] = Field(min_length=1, max_length=3)


def requirements(description):
    """Extract only skills with explicit requirement evidence from a listing."""
    required = set()
    in_section = False
    for line in (description or "").splitlines():
        line = line.strip().strip("•*- ").strip()
        if not line:
            continue
        if re.search(
            r"(?i)\b(?:preferred|optional|bonus|nice[- ]to[- ]have|not required|a plus)\b", line
        ):
            in_section = False
            continue
        heading = re.match(
            r"(?i)^(?:requirements|required skills|must[- ]haves?|minimum qualifications|mandatory skills)\s*(?::|$)",
            line,
        )
        if heading:
            in_section = True
        elif line.endswith(":") or re.match(
            r"(?i)^(?:benefits|responsibilities|about us|what we offer)\b", line
        ):
            in_section = False
        if in_section or re.search(r"(?i)\b(?:must (?:know|have)|mandatory|required)\b", line):
            if not re.search(r"(?i)\b(?:or|either)\b", line):
                required.update(extract_skills(line))
    return sorted(required)


def rank_key(report):
    links = report.get("related", [])
    return (
        report["score"] or 0,
        -len(report["required_gaps"]),
        sum(link["project"] for link in links),
        len(links),
    )


def priorities(provider, model, matched, missing, required=()):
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
    context = {"matched": matched, "missing": missing}
    if required:
        context["required_missing"] = [skill for skill in missing if skill in required]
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
                        "content": 'Prioritize up to three missing skills for an internship based on matched skills. Prioritize required_missing when present. Return only JSON {"skills":["exact missing skill"]}.',
                    },
                    {
                        "role": "user",
                        "content": json.dumps(context),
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


def score(content, skills, provider=None, model="", required=()):
    if not skills:
        return {
            "score": None,
            "ats": None,
            "matched": [],
            "missing": [],
            "priority": [],
            "ai": "insufficient",
            "required_gaps": [],
            "related": [],
        }
    report = compute_ats_heuristics(resume_text=content, required_skills=skills)
    matched, missing = report.matched_keywords, report.missing_keywords
    state, priority = (
        priorities(provider, model, matched, missing, required) if provider else ("off", [])
    )
    return {
        "score": round(100 * len(matched) / len(skills)),
        "ats": report.score_estimate,
        "matched": matched,
        "missing": missing,
        "required_gaps": [s for s in missing if s in required],
        "related": evidence(content, missing),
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
    required = [s for s in skills if s in payload.get("required", [])]
    report = score(content, skills, payload["provider"], payload["model"], required)
    if model := payload.get("embedding_model"):
        from app.semantic import compare

        report["semantic"] = compare(content, report["missing"], model)
    return {"summary": report}
