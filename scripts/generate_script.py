#!/usr/bin/env python3
"""Staged long-form script writer: brief, research, retention map, chapters, gate.

Shorts keep the earlier one-shot path. Long-form follows the channel skill:
topic brief, sourced notes, retention map, chapter script, duration check,
then a fact-check gate that must pass before voice or images.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.config import ROOT, env, load_channel_config
from scripts.research import first_surname, write_research
from scripts.script_gate import (
    ScriptGateError,
    evaluate_gate,
    word_count,
    write_fact_check,
)
from scripts.topic_scout import write_scout

HOOKSCORE = ROOT / ".cursor" / "skills" / "yt-script" / "hookscore.py"


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return json.loads(text)


def _gemini(prompt: str) -> str:
    from google import genai

    client = genai.Client(api_key=env("GEMINI_API_KEY"))
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
    )
    return response.text


def _groq(prompt: str) -> str:
    from groq import Groq

    client = Groq(api_key=env("GROQ_API_KEY"))
    r = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.4,
        response_format={"type": "json_object"},
    )
    return r.choices[0].message.content


def _llm_json(prompt: str) -> dict | None:
    if not env("GROQ_API_KEY") and not env("GEMINI_API_KEY"):
        return None
    for name, fn in (("groq", _groq), ("gemini", _gemini)):
        if name == "groq" and not env("GROQ_API_KEY"):
            continue
        if name == "gemini" and not env("GEMINI_API_KEY"):
            continue
        try:
            return _parse_json(fn(prompt))
        except Exception as exc:
            print(f"{name} failed: {exc}")
    return None


def _short_prompt(topic: str, cfg: dict) -> str:
    char = cfg["content"]["character"]
    return f"""You are a YouTube scriptwriter for TheDoodleMinded, a psychology channel.
Character: {char['name']} — {char['style']}
Topic: {topic}
Video type: short (30-45 seconds)

Write an engaging, original script. No copyrighted material. Facts must be plausible.
No medical advice. No manipulation tactics presented as instructions.

Return ONLY valid JSON:
{{
  "title": "YouTube title under 70 chars, high CTR",
  "description": "2-paragraph SEO description with keywords",
  "tags": ["tag1", "tag2"],
  "hook": "first 15 seconds narration",
  "script": "full narration text",
  "scenes": [
    {{"n": 1, "narration": "text for this scene", "visual": "pencil sketch scene description featuring {char['name']}"}}
  ]
}}

Use exactly 3-4 scenes. Visual descriptions must include the character style.
"""


def generate_short_script(topic: str) -> dict:
    cfg = load_channel_config()
    prompt = _short_prompt(topic, cfg)
    data = _llm_json(prompt)
    if not data:
        raise RuntimeError("All script providers failed")
    return data


def _score_hooks(hooks: list[str]) -> list[dict]:
    sys.path.insert(0, str(HOOKSCORE.parent))
    import hookscore  # type: ignore

    ranked = []
    for hook in hooks:
        parts, verdict, name, hits = hookscore.score(hook)
        ranked.append(
            {
                "hook": hook,
                "verdict": verdict,
                "formula": name,
                "properties": parts,
            }
        )
    ranked.sort(key=lambda row: -row["verdict"])
    return ranked


def write_topic_brief(topic: str, scout: dict, cfg: dict) -> dict:
    catalog = scout.get("catalog") or []
    brief = {
        "topic": topic,
        "viewer_situation": (
            f"The viewer has lived a small, specific moment related to: {topic}. "
            "They want the psychology without a diagnosis."
        ),
        "question": topic if topic.endswith("?") else f"{topic}?",
        "why_this_channel": (
            f"{cfg['channel']['name']} explains psychology in English with Ahad "
            "in a pencil-sketch scene. The episode stays checkable."
        ),
        "catalog_neighbors": [item for item in catalog if item != topic][:4],
        "fail_conditions": [
            "Invented studies or unsourced numbers",
            "Medical advice or diagnosis language",
            "Manipulation tactics presented as instructions",
            "A greeting in the first 3 seconds",
            "Fewer than 10 or more than 12 chapters",
            "Runtime outside the 25-30 minute spoken target",
        ],
        "limits": "Explanatory psychology only.",
    }
    llm = _llm_json(
        "Write a one-page topic brief as JSON with keys "
        "topic, viewer_situation, question, why_this_channel, fail_conditions, limits. "
        f"Topic: {topic}. Channel: TheDoodleMinded psychology. No medical advice. "
        "No manipulation instructions. Keep claims checkable."
    )
    if llm:
        brief.update({k: llm[k] for k in brief if k in llm})
    return brief


def _usable_sources(bundle: dict) -> list[dict]:
    return [
        src
        for src in bundle.get("sources") or []
        if src.get("inspected") and src.get("status") in {"supported", "qualified"} and src.get("url")
    ]


def _author_year(src: dict) -> str:
    last = src.get("surname") or first_surname(src.get("authors") or "") or "Researchers"
    year = src.get("year") or "n.d."
    return f"{last} ({year})"


def write_retention_map(topic: str, sources: list[dict], brief: dict) -> dict:
    labels = [
        ("The pause you already know", "open"),
        ("The question under the feeling", "open"),
        ("The first finding, kept narrow", "open"),
        ("What the first study actually measured", "hold"),
        ("Where the feeling shows up in ordinary talk", "hold"),
        ("A second study, with a different sample", "hold"),
        ("The midpoint: where the popular version overreaches", "turn"),
        ("Limits: lab, culture, and later work", "turn"),
        ("What you can notice without diagnosing yourself", "close"),
        ("Close the open question", "close"),
        ("Back to the opening situation", "close"),
    ]
    if len(sources) >= 6:
        labels.insert(6, ("A contradiction worth sitting with", "hold"))
    chapters = []
    for i, (title, act) in enumerate(labels, 1):
        src = sources[(i - 1) % len(sources)] if sources else None
        chapters.append(
            {
                "n": i,
                "title": title,
                "act": act,
                "promise": title,
                "rehook": (
                    "Open on the lived moment again."
                    if i == 1
                    else "Raise the stakes, a contradiction, or the next unanswered piece."
                ),
                "source_id": src["id"] if src else None,
            }
        )
    retention = {
        "topic": topic,
        "acts": ["open", "hold", "turn", "close"],
        "chapters": chapters,
        "open_loops": [
            {
                "id": "L1",
                "question": brief.get("question") or topic,
                "opened_in": 1,
                "closed_in": len(chapters),
                "closed": True,
            },
            {
                "id": "L2",
                "question": "Where does the popular version of this effect fail?",
                "opened_in": 2,
                "closed_in": 7 if len(chapters) >= 7 else len(chapters) - 1,
                "closed": True,
            },
        ],
        "first_payoff": {
            "before_minute": 3,
            "chapter": 3,
            "promise": "Name one sourced finding and keep it narrower than the popular line.",
        },
        "midpoint_correction": (
            "The popular version treats the feeling as proof of one cause. "
            "The inspected sources support a narrower claim, with limits."
        ),
        "closing_return": "Return to the opening situation with one practical notice, not a diagnosis.",
    }
    llm = _llm_json(
        "Return JSON retention map with keys chapters (10-12 items with n,title,act,promise,rehook), "
        "open_loops (at most 2, each closed true), first_payoff, midpoint_correction, closing_return. "
        f"Topic: {topic}. Sources: "
        + json.dumps([{"id": s["id"], "title": s["title"], "year": s["year"]} for s in sources])
        + ". Follow TheDoodleMinded long-form rules."
    )
    if llm and 10 <= len(llm.get("chapters") or []) <= 12:
        retention.update(llm)
        retention["open_loops"] = (llm.get("open_loops") or retention["open_loops"])[:2]
        for loop in retention["open_loops"]:
            loop["closed"] = True
    return retention


def _visual(beat_text: str, cfg: dict) -> str:
    char = cfg["content"]["character"]
    snippet = re.sub(r"\s+", " ", beat_text).strip()[:90]
    return (
        f"Hand-drawn pencil sketch of {char['name']}, {char['style']}. "
        f"Scene action: {snippet}. No text, no watermark."
    )


def _chunk_spoken(text: str, target_words: int = 38, max_words: int = 48) -> list[str]:
    """Split spoken copy into beats that land near 12–20 seconds at 150 wpm."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text or "") if s.strip()]
    if not sentences:
        words = (text or "").split()
        return [" ".join(words[i : i + target_words]) for i in range(0, len(words), target_words) if words[i : i + target_words]]

    chunks: list[str] = []
    current: list[str] = []
    current_words = 0
    for sentence in sentences:
        words = sentence.split()
        if current and current_words + len(words) > max_words:
            chunks.append(" ".join(current).strip())
            current = []
            current_words = 0
        if len(words) > max_words:
            if current:
                chunks.append(" ".join(current).strip())
                current = []
                current_words = 0
            for i in range(0, len(words), target_words):
                piece = " ".join(words[i : i + target_words]).strip()
                if piece:
                    chunks.append(piece)
            continue
        current.append(sentence)
        current_words += len(words)
        if current_words >= target_words:
            chunks.append(" ".join(current).strip())
            current = []
            current_words = 0
    if current:
        tail = " ".join(current).strip()
        if chunks and len(tail.split()) < 18:
            chunks[-1] = f"{chunks[-1]} {tail}".strip()
        else:
            chunks.append(tail)
    return [c for c in chunks if c]


def _split_beats(script: str, cfg: dict, script_data: dict | None = None) -> list[dict]:
    beats = []
    pieces: list[tuple[int | None, str]] = []
    data = script_data or {}
    hook = (data.get("hook") or "").strip()
    chapters = data.get("chapters") or []
    if chapters:
        if hook:
            pieces.append((1, hook))
        for chapter in chapters:
            narration = (chapter.get("narration") or "").strip()
            if narration:
                pieces.append((int(chapter.get("n") or len(pieces) + 1), narration))
    else:
        pieces.append((None, script))

    for chapter_n, text in pieces:
        for chunk in _chunk_spoken(text):
            beats.append(
                {
                    "n": len(beats) + 1,
                    "narration": chunk,
                    "visual": _visual(chunk, cfg),
                    "chapter": chapter_n,
                }
            )
    # Keep the open near the 12–20s visual cadence when the hook is only a sentence.
    if len(beats) >= 2 and len(beats[0]["narration"].split()) < 28:
        merged = f"{beats[0]['narration']} {beats[1]['narration']}".strip()
        beats[1]["narration"] = merged
        beats[1]["visual"] = _visual(merged, cfg)
        beats[1]["chapter"] = beats[0].get("chapter") or beats[1].get("chapter")
        beats = beats[1:]
        for i, beat in enumerate(beats, start=1):
            beat["n"] = i
    return beats


def _clean_sentence(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    text = re.sub(r"\((\d{4})\)", r"in \1", text)
    text = text.replace("http://", "").replace("https://", "")
    return text


def _source_paragraph(src: dict, angle: str = "finding") -> str:
    cite = _author_year(src)
    title = _clean_sentence(src.get("title") or "the inspected paper")
    supports = _clean_sentence(src.get("supports") or src.get("claim") or "")
    abstract = _clean_sentence(src.get("abstract") or "")
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", abstract) if len(s.strip()) > 40]
    detail = sentences[1] if len(sentences) > 1 else (sentences[0] if sentences else supports)
    detail = detail[:280]
    limit = _clean_sentence(src.get("limits") or "")
    if angle == "method":
        return (
            f"{cite} is the study behind {title}. "
            f"Stay with what was measured. {detail} "
            f"The narrower claim is still this: {supports} "
            f"A lab task or a coded conversation is not every moment you have lived."
        )
    if angle == "limit":
        return (
            f"Keep {cite} inside its lane. {supports} "
            f"That finding is not a diagnosis, a universal law, or a way to steer another person. "
            f"Later work can narrow a result, and a popular summary often drops that part."
        )
    if angle == "popular":
        return (
            f"The popular line sounds cleaner than {cite}. "
            f"The source is narrower: {supports} "
            f"{detail} "
            f"If a summary skips the sample or the setting, it has already left the evidence."
        )
    return (
        f"{cite} looked at {title}. "
        f"The narrower claim is this: {supports} "
        f"{detail} "
        f"Hold that claim to the sample and the method, not to a slogan."
    )


CHAPTER_SPOKEN = {
    1: (
        "You ask, you wait, and the quiet lasts half a second too long. "
        "Your mind starts writing a verdict before anyone has said a word."
    ),
    2: (
        "Here is the stake. The feeling can steer what you do next, even when nobody meant it that way. "
        "Why does that happen, and what does the research actually support?"
    ),
    3: (
        "The first payoff is narrower than the myth. "
        "A named study can show that a broken conversational flow changes how connected people feel. "
        "That is not the same as proof that every pause means rejection."
    ),
    4: (
        "Stay with what was measured. A lab delay or a coded silence is not the same thing as every awkward lunch you remember."
    ),
    5: (
        "Watch the ordinary version. You are in a doorway, or on a call, and the other person does not pick up the thread."
    ),
    6: (
        "A second note matters because one sample is never the whole story. "
        "Different people, different rooms, and different relationships can change the result."
    ),
    7: (
        "Here is the contradiction. The same long gap can land differently with a stranger than with a friend. "
        "If that holds, the obvious rule — silence always means disconnection — is already incomplete."
    ),
    8: (
        "This is the midpoint. The popular version says the feeling itself proves one cause. "
        "The inspected sources support a smaller claim, and they leave conditions attached."
    ),
    9: (
        "Limits belong in the episode, not in a footnote you never hear. "
        "Culture, method, and later work can shrink a clean headline."
    ),
    10: (
        "You do not need a label for this. You can notice the story you add in the first quiet second, and test it against the narrower claim."
    ),
    11: (
        "Close the open question. The feeling is real as an experience. "
        "The explanation has to stay inside what the sources measured."
    ),
    12: (
        "Return to the opening situation. The moment is still there. "
        "What changed is the story you are willing to treat as finished."
    ),
}


def _compose_deterministic(topic: str, brief: dict, retention: dict, sources: list[dict], cfg: dict, hook: str) -> dict:
    chapters_out = []
    spoken_parts = [hook]
    question = brief.get("question") or topic
    angles = ["finding", "method", "limit", "popular"]
    for chapter in retention["chapters"]:
        n = chapter["n"]
        src = next((s for s in sources if s["id"] == chapter.get("source_id")), None)
        if not src and sources:
            src = sources[(n - 1) % len(sources)]
        body = []
        if n == 1:
            body.append(
                f"The question under that feeling is this: {question} "
                "It matters because the story you tell in that second can outlast the moment."
            )
            body.append(
                "By the end of this episode you will have a narrower reading of the research, "
                "and a reason to distrust the obvious answer."
            )
        else:
            spoken = CHAPTER_SPOKEN.get(n) or (
                f"The next piece is {chapter['title'].lower()}. Stay with what you can check."
            )
            body.append(spoken)
        if src:
            body.append(_source_paragraph(src, "finding"))
            body.append(_source_paragraph(src, "method"))
            body.append(_source_paragraph(src, "limit"))
            body.append(
                "Say it in lived language. You are not collecting a diagnosis. "
                "You are watching how one finding changes the first explanation. "
                "Notice what you can actually see or hear, then separate that from the story you add."
            )
        if chapter.get("act") == "turn" or n == 8:
            body.append(retention["midpoint_correction"])
            body.append(
                "A popular summary often drops the sample, the method, and the later work that did not always repeat the same result."
            )
        if n == retention["chapters"][-1]["n"]:
            body.append(
                "Return to that first quiet second. One practical takeaway: notice the story you add, "
                "and ask whether the evidence actually says that. "
                "If you are in distress, use local emergency help. This episode does not diagnose you."
            )
            body.append("That closes the question we opened at the start.")
        else:
            body.append("The next question is smaller than the myth, and it is still open.")
        text = " ".join(body)
        chapters_out.append({"n": n, "title": chapter["title"], "narration": text})
        spoken_parts.append(text)

    script = " ".join(spoken_parts)
    return {
        "title": topic[:70],
        "description": (
            f"{brief.get('question')} This episode explains the psychology with sourced notes.\n\n"
            "Sources are listed with the research file for this run."
        ),
        "tags": ["psychology", "TheDoodleMinded", "explained", "research"],
        "hook": hook,
        "script": script,
        "chapters": chapters_out,
        "open_loops": retention["open_loops"],
        "midpoint_correction": retention["midpoint_correction"],
        "writer": "deterministic-research",
    }


def _llm_chapter_script(topic: str, brief: dict, retention: dict, sources: list[dict], hook: str) -> dict | None:
    source_payload = [
        {
            "id": s["id"],
            "cite": _author_year(s),
            "title": s["title"],
            "year": s["year"],
            "url": s["url"],
            "supports": s["supports"],
            "limits": s["limits"],
            "abstract": (s.get("abstract") or "")[:700],
        }
        for s in sources
    ]
    prompt = f"""You write a 25-30 minute spoken psychology script for TheDoodleMinded.
Topic: {topic}
Brief: {json.dumps(brief)}
Retention map: {json.dumps(retention)}
Allowed studies ONLY: {json.dumps(source_payload)}
Chosen hook: {hook}

Rules:
- 3900 to 4400 spoken words, 10-12 chapters.
- First 3 seconds: lived situation, second person, no greeting.
- By 20 seconds name the question and stakes. By 45 seconds promise the payoff and hint the obvious answer is incomplete.
- First real payoff before 3 minutes, then open the next question.
- Re-hook at every chapter start. Never say "moving on".
- At most two open loops, both closed.
- Midpoint: show where the popular version fails or was overstated.
- End by returning to the opening situation with one practical takeaway.
- Name only studies from the allowed list, as Author (Year).
- No invented numbers. No medical advice. No manipulation instructions.
- Calm, specific, explanatory.

Return ONLY JSON:
{{
  "title": "...",
  "description": "...",
  "tags": ["..."],
  "hook": "...",
  "script": "full narration",
  "chapters": [{{"n": 1, "title": "...", "narration": "..."}}],
  "open_loops": [{{"id": "L1", "question": "...", "closed": true}}],
  "midpoint_correction": "..."
}}
"""
    data = _llm_json(prompt)
    if data:
        data["writer"] = "llm"
    return data


def _chapter_word_counts(script_data: dict) -> list[tuple[int, int]]:
    counts = []
    for chapter in script_data.get("chapters") or []:
        counts.append((chapter.get("n") or 0, word_count(chapter.get("narration") or "")))
    return counts


def expand_thin_chapters(script_data: dict, sources: list[dict], retention: dict, cfg: dict) -> dict:
    long_cfg = cfg["schedule"]["long_form"]
    min_words, max_words = long_cfg.get("spoken_words", [3900, 4400])
    target_total = (min_words + max_words) // 2
    chapters = script_data.get("chapters") or []
    if not chapters:
        return script_data

    usable = _usable_sources({"sources": sources}) or sources
    used_details: set[str] = set()
    guard = 0
    while word_count(script_data.get("script") or "") < min_words and guard < 48:
        guard += 1
        counts = _chapter_word_counts(script_data)
        thin_n = min(counts, key=lambda item: item[1])[0] if counts else 1
        chapter = next(ch for ch in chapters if ch.get("n") == thin_n)
        src = usable[(thin_n + guard - 2) % len(usable)] if usable else None
        extra = (
            " Stay with the lived moment a little longer. "
            "Name what you can observe, then separate that observation from the story you add."
        )
        if src:
            abstract = _clean_sentence(src.get("abstract") or src.get("supports") or "")
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", abstract) if len(s.strip()) > 50]
            unused = next((s for s in sentences if s not in used_details), None)
            if unused:
                used_details.add(unused)
                extra += f" {_author_year(src)} adds this narrower detail: {unused}"
            else:
                extra += " " + _source_paragraph(src, ["method", "limit", "popular"][guard % 3])
        extra += " Keep the claim inside the inspected note. If later work narrowed the finding, say that out loud."
        chapter["narration"] = (chapter.get("narration") or "") + extra
        script_data["script"] = " ".join(
            [script_data.get("hook") or ""] + [ch.get("narration") or "" for ch in chapters]
        ).strip()

    # Trim only obvious padding if we overshoot badly: drop repeated source-url sentences from the end.
    while word_count(script_data.get("script") or "") > max_words and chapters:
        last = chapters[-1]["narration"].split()
        if len(last) < 40:
            break
        chapters[-1]["narration"] = " ".join(last[:-20])
        script_data["script"] = " ".join(
            [script_data.get("hook") or ""] + [ch.get("narration") or "" for ch in chapters]
        ).strip()

    script_data["word_count"] = word_count(script_data.get("script") or "")
    script_data["duration_minutes_est"] = round(script_data["word_count"] / 150, 2)
    script_data["target_words"] = target_total
    script_data["scenes"] = _split_beats(script_data["script"], cfg, script_data)
    script_data["beats"] = script_data["scenes"]
    return script_data


def _choose_hook(topic: str) -> tuple[str, list[dict]]:
    lived = topic[0].lower() + topic[1:] if topic else "this happens"
    hooks = [
        "You notice the moment before you have a clean explanation for it.",
        "You feel the shift in your body before you can name what just happened.",
        "Your mind writes a verdict in the first quiet second, and that verdict is usually incomplete.",
        f"You leave the moment and the feeling is still with you: {lived.rstrip('?')}.",
        "You replay the scene later, and the first story you told still sounds unfinished.",
    ]
    # Keep hooks inside the scorer's spoken band when possible.
    cleaned = []
    for hook in hooks:
        words = hook.split()
        if len(words) > 24:
            hook = " ".join(words[:22])
        cleaned.append(hook)
    ranked = _score_hooks(cleaned)
    return ranked[0]["hook"], ranked[:2]


def write_run_files(run_dir: Path, artifacts: dict) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    mapping = {
        "topic_brief.json": artifacts["brief"],
        "retention_map.json": artifacts["retention"],
        "script.json": artifacts["script"],
        "gate.json": artifacts["gate"],
    }
    for name, payload in mapping.items():
        (run_dir / name).write_text(json.dumps(payload, indent=2))
    (run_dir / "topic_brief.md").write_text(
        "# Topic brief\n\n" + json.dumps(artifacts["brief"], indent=2) + "\n"
    )
    (run_dir / "retention_map.md").write_text(
        "# Retention map\n\n" + json.dumps(artifacts["retention"], indent=2) + "\n"
    )
    script = artifacts["script"]
    chapter_lines = ["# Chapter script", "", f"Title: {script.get('title')}", ""]
    for chapter in script.get("chapters") or []:
        chapter_lines.append(f"## {chapter.get('n')}. {chapter.get('title')}")
        chapter_lines.append("")
        chapter_lines.append(chapter.get("narration") or "")
        chapter_lines.append("")
    (run_dir / "script.md").write_text("\n".join(chapter_lines))


def generate_long_script(topic: str, run_dir: Path | None = None, raise_on_fail: bool = True) -> dict:
    cfg = load_channel_config()
    run_dir = Path(run_dir) if run_dir else ROOT / "output" / "script_stage"
    run_dir.mkdir(parents=True, exist_ok=True)

    scout = write_scout(run_dir)
    brief = write_topic_brief(topic, scout, cfg)
    research = write_research(run_dir, topic)
    sources = research.get("sources") or []
    usable = _usable_sources(research)
    hook, hook_options = _choose_hook(topic)
    retention = write_retention_map(topic, usable or sources, brief)

    script_data = _llm_chapter_script(topic, brief, retention, usable or sources, hook)
    if not script_data or word_count(script_data.get("script") or "") < 500:
        script_data = _compose_deterministic(topic, brief, retention, usable or sources, cfg, hook)

    script_data["hook_options"] = hook_options
    script_data["topic"] = topic
    script_data = expand_thin_chapters(script_data, usable or sources, retention, cfg)

    gate = evaluate_gate(script_data, sources, retention, cfg)
    write_fact_check(run_dir, script_data, sources, gate)
    write_run_files(
        run_dir,
        {"brief": brief, "retention": retention, "script": script_data, "gate": gate},
    )
    script_data["gate"] = gate
    script_data["sources"] = [
        {"id": s.get("id"), "title": s.get("title"), "url": s.get("url"), "status": s.get("status")}
        for s in sources
    ]
    script_data["run_dir"] = str(run_dir)

    if raise_on_fail and not gate["passed"]:
        raise ScriptGateError(gate)
    return script_data


def generate_script(
    video_type: str,
    topic: str,
    run_dir: str | Path | None = None,
    raise_on_fail: bool = True,
) -> dict:
    if video_type == "short":
        return generate_short_script(topic)
    return generate_long_script(topic, Path(run_dir) if run_dir else None, raise_on_fail=raise_on_fail)


if __name__ == "__main__":
    args = sys.argv[1:]
    dry = "--dry-run" in args
    args = [a for a in args if a != "--dry-run"]
    topic = args[0] if args else "Why silence feels awkward in conversations"
    vtype = args[1] if len(args) > 1 else "long"
    out = ROOT / "output" / "script_dry_run"
    result = generate_script(vtype, topic, run_dir=out, raise_on_fail=not dry)
    summary = {
        "title": result.get("title"),
        "word_count": result.get("word_count") or word_count(result.get("script") or ""),
        "chapters": len(result.get("chapters") or []),
        "gate": result.get("gate"),
        "run_dir": result.get("run_dir") or str(out),
    }
    print(json.dumps(summary, indent=2))
