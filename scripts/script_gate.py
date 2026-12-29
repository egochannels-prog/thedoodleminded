#!/usr/bin/env python3
"""Fact-check and editorial gate for a 25–30 minute psychology script.

Unresolved claims fail the gate. Voice and images must not start after a fail.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

WORD_RE = re.compile(r"[A-Za-z0-9']+")
NAMED_STUDY_RE = re.compile(
    r"\b([A-Z][a-z]{2,}(?:\s+et al\.)?)\s*\((\d{4})\)"
)
BAD_CITE_RE = re.compile(r"\b([A-Z]{1,2})\s*\((\d{4})\)")
YEAR_STUDY_RE = re.compile(
    r"\b([A-Z][a-z]+(?:\s+et al\.)?)\s+(?:and colleagues\s+)?(?:in\s+)?(\d{4})\b"
)
PERCENT_RE = re.compile(r"\b\d+(?:\.\d+)?\s?%")
GREETING_RE = re.compile(
    r"^\s*(hey|hi|hello|welcome|what's up|good morning|good evening)\b",
    re.I,
)
INTRO_RE = re.compile(
    r"\b(welcome back|in this video|today we(?:'re| are) going to|don't forget to subscribe)\b",
    re.I,
)
MOVING_ON_RE = re.compile(r"\bmoving on\b", re.I)
MEDICAL_RE = re.compile(
    r"\b(you have (?:depression|anxiety|adhd|ptsd|bipolar)|"
    r"stop (?:your |taking )?medication|this will cure|diagnos(?:e|is) yourself|"
    r"take this dose)\b",
    re.I,
)
MANIPULATION_RE = re.compile(
    r"\b(how to manipulate|here's the trick to control|use this trick on|"
    r"gaslight them|make them obsessed|dark psychology trick|"
    r"pickup line that)\b",
    re.I,
)
STUDIES_SHOW_RE = re.compile(r"\bstudies show\b", re.I)


class ScriptGateError(RuntimeError):
    def __init__(self, result: dict):
        self.result = result
        blockers = "; ".join(result.get("blockers") or ["script gate failed"])
        super().__init__(f"Script gate failed: {blockers}")


def spoken_words(text: str) -> list[str]:
    return WORD_RE.findall(text or "")


def word_count(text: str) -> int:
    return len(spoken_words(text))


def _source_index(sources: list[dict]) -> dict:
    by_year: dict[str, list[dict]] = {}
    by_author: dict[str, list[dict]] = {}
    for src in sources:
        year = str(src.get("year") or "")
        if year:
            by_year.setdefault(year, []).append(src)
        last = (src.get("surname") or "").strip()
        if not last:
            authors = src.get("authors") or ""
            first = re.split(r",| and ", authors)[0].strip()
            parts = first.split()
            if len(parts) >= 2 and re.fullmatch(r"[A-Z]\.?", parts[-1]):
                last = parts[0]
            elif parts:
                last = parts[-1]
        if last:
            by_author.setdefault(last.lower(), []).append(src)
        title = src.get("title") or ""
        if title:
            by_author.setdefault(title.lower()[:40], []).append(src)
    return {"by_year": by_year, "by_author": by_author, "all": sources}


def _match_source(name: str, year: str, index: dict) -> dict | None:
    last = name.replace("et al.", "").replace("and colleagues", "").strip().split()[-1].lower()
    candidates = index["by_author"].get(last, []) + index["by_year"].get(str(year), [])
    for src in candidates:
        authors = (src.get("authors") or "").lower()
        title = (src.get("title") or "").lower()
        year_ok = not year or str(src.get("year") or "") == str(year)
        name_ok = last in authors or last in title or last in (src.get("claim") or "").lower()
        if year_ok and name_ok:
            return src
    # Title mention fallback
    for src in index["all"]:
        blob = f"{src.get('authors','')} {src.get('title','')}".lower()
        if last in blob and (not year or str(src.get("year") or "") == str(year)):
            return src
    return None


def extract_named_studies(script: str) -> list[dict]:
    found = []
    seen = set()
    for match in NAMED_STUDY_RE.finditer(script):
        key = (match.group(1), match.group(2), match.start())
        if key in seen:
            continue
        seen.add(key)
        found.append(
            {
                "name": match.group(1),
                "year": match.group(2),
                "text": match.group(0),
                "start": match.start(),
            }
        )
    return found


def extract_claims(script_data: dict, sources: list[dict]) -> list[dict]:
    script = script_data.get("script") or ""
    index = _source_index(sources)
    claims = []
    n = 1

    def add(kind: str, text: str, status: str, source_id: str | None, note: str, blocker: bool):
        nonlocal n
        claims.append(
            {
                "id": f"FC-{n:03d}",
                "kind": kind,
                "text": text,
                "status": status,
                "source_id": source_id,
                "note": note,
                "blocker": blocker,
            }
        )
        n += 1

    for bad in BAD_CITE_RE.finditer(script):
        add(
            "named_study",
            bad.group(0),
            "unresolved",
            None,
            "Citation does not name a real author surname.",
            True,
        )

    if not any(src.get("inspected") and src.get("url") for src in sources):
        add(
            "source_note",
            "no inspected sources",
            "unresolved",
            None,
            "The run has no inspected source notes.",
            True,
        )

    for study in extract_named_studies(script):
        src = _match_source(study["name"], study["year"], index)
        if not src:
            add(
                "named_study",
                study["text"],
                "unresolved",
                None,
                "Named study has no source note.",
                True,
            )
        elif not src.get("url") or not src.get("inspected"):
            add(
                "named_study",
                study["text"],
                "unresolved",
                src.get("id"),
                "Source note is missing an opened URL or inspection.",
                True,
            )
        elif src.get("status") == "unresolved":
            add(
                "named_study",
                study["text"],
                "unresolved",
                src.get("id"),
                "Source note is unresolved.",
                True,
            )
        else:
            add(
                "named_study",
                study["text"],
                src.get("status") or "supported",
                src.get("id"),
                f"Matched {src.get('title')} ({src.get('url')})",
                False,
            )

    for match in PERCENT_RE.finditer(script):
        figure = match.group(0)
        supported = any(figure.replace(" ", "") in json.dumps(src) for src in sources)
        add(
            "statistic",
            figure,
            "supported" if supported else "unresolved",
            None,
            "Percentage must appear in an inspected source note.",
            not supported,
        )

    if STUDIES_SHOW_RE.search(script) and not extract_named_studies(script):
        add(
            "vague_evidence",
            "studies show",
            "unresolved",
            None,
            "Vague 'studies show' without a named, sourced study.",
            True,
        )

    for src in sources:
        if src.get("status") == "unresolved":
            add(
                "source_note",
                src.get("title") or src.get("id"),
                "unresolved",
                src.get("id"),
                "Research note is unresolved.",
                True,
            )
        elif not src.get("url"):
            add(
                "source_note",
                src.get("title") or src.get("id"),
                "unresolved",
                src.get("id"),
                "Source note has no URL.",
                True,
            )

    return claims


def _first_words(script: str, n: int) -> str:
    return " ".join(spoken_words(script)[:n])


def _first_words_raw(script: str, n: int) -> str:
    count = 0
    for match in WORD_RE.finditer(script or ""):
        count += 1
        if count >= n:
            return script[: match.end()]
    return script or ""


def editorial_blockers(script_data: dict, retention: dict, cfg: dict) -> list[str]:
    long_cfg = cfg["schedule"]["long_form"]
    min_words, max_words = long_cfg.get("spoken_words", [3900, 4400])
    min_ch, max_ch = long_cfg.get("chapters", [10, 12])
    wpm = long_cfg.get("words_per_minute", 150)
    min_min, max_min = long_cfg.get("duration_minutes", [25, 30])

    script = script_data.get("script") or ""
    chapters = script_data.get("chapters") or []
    scenes = script_data.get("scenes") or script_data.get("beats") or []
    words = word_count(script)
    minutes = words / float(wpm)
    blockers = []

    if not (min_words <= words <= max_words):
        blockers.append(f"word count {words} is outside {min_words}-{max_words}")
    if not (min_min <= minutes <= max_min + 0.4):
        # 4400/150 = 29.33; allow a small pause budget under 30.
        if minutes < min_min or minutes > max_min:
            blockers.append(f"runtime estimate {minutes:.1f} min is outside {min_min}-{max_min}")
    if not (min_ch <= len(chapters) <= max_ch):
        blockers.append(f"chapter count {len(chapters)} is outside {min_ch}-{max_ch}")

    opening = _first_words(script, 12)
    if GREETING_RE.search(script) or INTRO_RE.search(_first_words(script, 40)):
        blockers.append("greeting or channel intro in the open")
    if not re.search(r"\b(you|your)\b", opening, re.I):
        blockers.append("no lived second-person situation in the first seconds")

    first_80 = _first_words(script, 80)
    if "?" not in (script_data.get("hook") or "") and not re.search(r"\b(why|what|how)\b", first_80, re.I):
        blockers.append("question is not named near the open")

    first_payoff_words = int(3 * wpm)
    early = _first_words_raw(script, first_payoff_words)
    if not extract_named_studies(early) and "study" not in early.lower() and "found" not in early.lower():
        blockers.append("no first payoff before 3 minutes")

    if MOVING_ON_RE.search(script):
        blockers.append("empty re-hook language such as 'moving on'")

    loops = (retention or {}).get("open_loops") or script_data.get("open_loops") or []
    if len(loops) > 2:
        blockers.append("more than two open loops")
    for loop in loops:
        if not loop.get("closed"):
            blockers.append(f"open loop left open: {loop.get('id') or loop.get('question')}")

    if not (retention or {}).get("midpoint_correction") and not script_data.get("midpoint_correction"):
        blockers.append("missing midpoint correction")

    if MEDICAL_RE.search(script) or MEDICAL_RE.search(script_data.get("title") or ""):
        blockers.append("medical advice or diagnosis language")
    if MANIPULATION_RE.search(script) or MANIPULATION_RE.search(script_data.get("title") or ""):
        blockers.append("manipulation tactics presented as instructions")

    if scenes:
        for scene in scenes:
            visual = scene.get("visual") or ""
            if "Ahad" not in visual:
                blockers.append(f"visual drops Ahad in beat {scene.get('n')}")
                break
            if "pencil" not in visual.lower() and "sketch" not in visual.lower():
                blockers.append(f"visual drops the pencil-sketch lock in beat {scene.get('n')}")
                break

    title = script_data.get("title") or ""
    if title and title.lower() not in script.lower() and not any(
        tok in script.lower() for tok in re.findall(r"[a-z]{5,}", title.lower())[:3]
    ):
        blockers.append("title promise is missing from the script")

    return blockers


def evaluate_gate(script_data: dict, sources: list[dict], retention: dict, cfg: dict) -> dict:
    claims = extract_claims(script_data, sources)
    unresolved = [c for c in claims if c["status"] == "unresolved" or c.get("blocker")]
    blockers = editorial_blockers(script_data, retention, cfg)
    for claim in unresolved:
        blockers.append(f"{claim['id']} unresolved: {claim['text']} — {claim['note']}")

    # Deduplicate while preserving order
    seen = set()
    unique = []
    for item in blockers:
        if item not in seen:
            seen.add(item)
            unique.append(item)

    passed = not unique
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "passed": passed,
        "blockers": unique,
        "unresolved_claims": unresolved,
        "claims": claims,
        "word_count": word_count(script_data.get("script") or ""),
        "chapter_count": len(script_data.get("chapters") or []),
        "voice_and_images_allowed": passed,
    }


def write_fact_check(run_dir: Path, script_data: dict, sources: list[dict], gate: dict) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "script_title": script_data.get("title"),
        "gate": {k: gate[k] for k in ("checked_at", "passed", "blockers", "word_count", "chapter_count")},
        "claims": gate.get("claims") or [],
        "sources": [
            {"id": s.get("id"), "title": s.get("title"), "url": s.get("url"), "status": s.get("status")}
            for s in sources
        ],
    }
    (run_dir / "fact_check.json").write_text(json.dumps(payload, indent=2))
    lines = [
        "# Fact-check",
        "",
        f"Checked: {gate.get('checked_at')}",
        f"Gate: {'PASS' if gate.get('passed') else 'FAIL'}",
        "",
        "Unresolved claims fail this gate. Voice and images wait.",
        "",
        "## Blockers",
        "",
    ]
    if gate.get("blockers"):
        lines.extend(f"- {b}" for b in gate["blockers"])
    else:
        lines.append("- none")
    lines.extend(["", "## Claims", ""])
    for claim in gate.get("claims") or []:
        lines.append(
            f"- {claim['id']} [{claim['status']}] {claim['text']} — {claim['note']}"
        )
    lines.extend(["", "## Sources", ""])
    for src in sources:
        lines.append(f"- {src.get('id')}: {src.get('title')} — {src.get('url')} ({src.get('status')})")
    (run_dir / "fact_check.md").write_text("\n".join(lines) + "\n")


def demo_unresolved_gate(cfg: dict) -> dict:
    """Tiny draft used to show that a named study without a note fails the gate."""
    script_data = {
        "title": "Why silence feels awkward in conversations",
        "hook": "You ask a question and the pause lasts too long.",
        "script": (
            "You ask a question and the pause lasts too long. Why does that silence feel awkward? "
            "Koudenburg (2011) found that a brief silence threatens belonging. "
            + ("The pause is still there. " * 50)
        ),
        "chapters": [{"n": i, "title": f"Chapter {i}"} for i in range(1, 12)],
        "scenes": [{"n": 1, "visual": "Ahad pencil sketch waiting in a quiet room"}],
        "open_loops": [],
        "midpoint_correction": "popular version overstated",
    }
    retention = {"open_loops": [], "midpoint_correction": "popular version overstated"}
    return evaluate_gate(script_data, sources=[], retention=retention, cfg=cfg)
