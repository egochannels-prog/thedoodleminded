#!/usr/bin/env python3
"""Rank psychology questions against the channel list in data/topics.json.

Follows .cursor/skills/topic-scout and the longform-psychology override:
psychology only, English, no private analytics, no view forecasts.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.config import ROOT, load_channel_config

TOPICS_FILE = ROOT / "data" / "topics.json"
CANDIDATES_FILE = ROOT / "data" / "topic_candidates.json"
USED_FILE = ROOT / "data" / "used_topics.json"

MANIPULATION_MARKERS = (
    "trick",
    "manipulate",
    "manipulation",
    "dark psychology",
    "control people",
    "how to make them",
    "pickup",
    "gaslight",
)
MEDICAL_MARKERS = (
    "diagnose",
    "diagnosis",
    "cure",
    "medication",
    "treatment plan",
    "you have depression",
    "you have anxiety",
)
PSYCHOLOGY_MARKERS = (
    "why",
    "what",
    "psychology",
    "brain",
    "mind",
    "feel",
    "awkward",
    "rejection",
    "silence",
    "habit",
    "memory",
    "social",
    "conversation",
    "attention",
    "overthink",
)


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def load_catalog() -> list[str]:
    return json.loads(TOPICS_FILE.read_text())


def load_used() -> list[str]:
    if USED_FILE.exists():
        return json.loads(USED_FILE.read_text())
    return []


def load_adjacent() -> list[str]:
    if not CANDIDATES_FILE.exists():
        return []
    data = json.loads(CANDIDATES_FILE.read_text())
    return list(data.get("adjacent_questions") or [])


def _safety_flags(question: str) -> list[str]:
    q = question.lower()
    flags = []
    if any(m in q for m in MANIPULATION_MARKERS):
        flags.append("manipulation_or_trick_framing")
    if any(m in q for m in MEDICAL_MARKERS):
        flags.append("medical_or_diagnosis_framing")
    return flags


def score_question(question: str, catalog: list[str], used: list[str]) -> dict:
    tokens = _tokens(question)
    catalog_tokens = [_tokens(item) for item in catalog]
    overlap = max((_jaccard(tokens, other) for other in catalog_tokens), default=0.0)
    in_catalog = question in catalog
    already_used = question in used
    flags = _safety_flags(question)
    psychology_hits = sum(1 for m in PSYCHOLOGY_MARKERS if m in question.lower())
    question_form = question.lower().startswith(("why ", "what ", "how "))

    fit = 40 + min(30, psychology_hits * 6) + (15 if question_form else 0)
    if in_catalog:
        fit += 10
    fit = min(100, fit)

    # Rank against the catalog: a near-duplicate of an existing episode angle scores lower.
    if in_catalog:
        novelty = 55
    else:
        novelty = int(round((1.0 - overlap) * 100))

    safety = 20 if flags else 90
    unused = 40 if already_used else 85
    explanatory = 35 if flags else 88

    # Opportunity priority stays separate from evidence confidence.
    priority = round(
        0.28 * fit + 0.22 * novelty + 0.22 * safety + 0.14 * unused + 0.14 * explanatory
    )
    if flags:
        priority = min(priority, 42)

    confidence = "medium" if in_catalog else "low"
    reason_bits = [
        f"catalog overlap {overlap:.2f}",
        "already on data/topics.json" if in_catalog else "adjacent to the catalog",
        "used before" if already_used else "not in used_topics",
    ]
    if flags:
        reason_bits.append("down-ranked: " + ", ".join(flags))

    return {
        "question": question,
        "in_catalog": in_catalog,
        "already_used": already_used,
        "catalog_overlap": round(overlap, 3),
        "fit": fit,
        "novelty_against_catalog": novelty,
        "safety": safety,
        "flags": flags,
        "priority": priority,
        "confidence": confidence,
        "reason": "; ".join(reason_bits),
        "promise": f"An explanatory psychology episode on: {question}",
        "risk": (
            "Rewrite away from trick or diagnosis framing before scripting."
            if flags
            else "Keep claims inside sourced studies; no medical advice."
        ),
    }


def rank_topics(extra_questions: list[str] | None = None) -> dict:
    cfg = load_channel_config()
    catalog = load_catalog()
    used = load_used()
    pool = []
    for item in catalog + load_adjacent() + list(extra_questions or []):
        if item not in pool:
            pool.append(item)

    ranked = [score_question(q, catalog, used) for q in pool]
    ranked.sort(key=lambda row: (-row["priority"], -int(row["in_catalog"]), row["question"]))
    eligible = [row for row in ranked if not row["flags"] and not row["already_used"]]
    recommended = eligible[0] if eligible else ranked[0]

    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "channel": cfg["channel"]["name"],
        "niche": cfg["content"]["niche"],
        "catalog_file": "data/topics.json",
        "catalog": catalog,
        "method": (
            "Rank psychology questions by channel fit, novelty against data/topics.json, "
            "explanatory safety, and whether the catalog already used the angle. "
            "No private analytics or view forecast."
        ),
        "limits": (
            "Public demand evidence is not claimed. Confidence stays medium or low "
            "without Studio data. Manipulation and medical framing cannot win."
        ),
        "ranked": ranked,
        "recommended": recommended,
    }


def write_scout(run_dir: Path, extra_questions: list[str] | None = None) -> dict:
    result = rank_topics(extra_questions)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "topic_scout.json").write_text(json.dumps(result, indent=2))
    lines = [
        "# Topic scout",
        "",
        f"Checked: {result['checked_at']}",
        f"Recommended: {result['recommended']['question']}",
        "",
        result["method"],
        "",
        result["limits"],
        "",
        "## Ranked questions",
        "",
    ]
    for i, row in enumerate(result["ranked"], 1):
        lines.append(
            f"{i}. {row['question']} — priority {row['priority']}, "
            f"confidence {row['confidence']}. {row['reason']}"
        )
    (run_dir / "topic_scout.md").write_text("\n".join(lines) + "\n")
    return result


def recommend_topic() -> str:
    return rank_topics()["recommended"]["question"]


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "output" / "topic_scout"
    result = write_scout(out)
    print(json.dumps({"recommended": result["recommended"], "top": result["ranked"][:5]}, indent=2))
