#!/usr/bin/env python3
"""Collect inspected psychology sources for a long-form episode.

Every source note records a URL that was opened or an abstract that was read.
Guessed links are not written as verified sources.
"""

from __future__ import annotations

import html
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
import httpx

USER_AGENT = "TheDoodleMinded-research/1.0 (psychology episode notes)"
TIMEOUT = 30.0

TOPIC_QUERIES = {
    "Why silence feels awkward in conversations": [
        "Koudenburg disrupting conversational flow silence belonging",
        "Conversational flow promotes solidarity Koudenburg",
        "Disrupting the flow brief silences social needs Koudenburg",
        "Templeton long gaps conversation friends strangers awkward",
        "awkward silence conversation psychology belonging",
    ],
    "Why your brain craves drama": [
        "need for drama personality psychology",
        "conflict attention social media psychology",
    ],
    "What ghosting does to your mind": [
        "ghosting rejection ostracism psychology",
        "ambiguous loss romantic rejection psychology",
    ],
    "Why you replay embarrassing moments at night": [
        "Zeigarnik unfinished tasks rumination",
        "embarrassing memory rumination sleep psychology",
    ],
    "The psychology of people who never apologize": [
        "apology psychology responsibility relationship",
        "refusal to apologize self image psychology",
    ],
    "Why compliments make you suspicious": [
        "suspicion ulterior motives praise psychology",
        "trust and flattery social psychology",
    ],
    "What your scroll habit says about your brain": [
        "smartphone scrolling attention psychology",
        "habitual social media use self control",
    ],
    "Why rejection hurts physically": [
        "social rejection physical pain overlap Eisenberger",
        "social exclusion pain affect neuroscience",
    ],
    "The psychology of overthinking texts": [
        "rumination text messaging uncertainty psychology",
        "fear of negative evaluation messaging anxiety",
    ],
    "Why does a late reply feel like a judgment": [
        "response latency impression formation texting",
        "expectancy violation delayed response psychology",
    ],
    "Why do groups go quiet after one person disagrees": [
        "group silence dissent psychology",
        "conversational flow disagreement belonging",
    ],
    "Why is it hard to stop replaying a conversation": [
        "post event rumination social interaction",
        "Zeigarnik effect unfinished social goals",
    ],
    "Why does being left out sting in a short chat": [
        "ostracism Williams need threat psychology",
        "brief social exclusion belonging",
    ],
    "Why do people fill silence with jokes": [
        "humor awkward silence social tension",
        "conversational repair silence psychology",
    ],
    "Why does waiting feel worse than bad news": [
        "uncertainty intolerance waiting psychology",
        "information gap curiosity Loewenstein",
    ],
    "Why do we trust a fluent explanation too quickly": [
        "processing fluency truth bias psychology",
        "illusory truth effect fluency",
    ],
    "Why does a small slight linger longer than praise": [
        "negativity bias social feedback psychology",
        "bad is stronger than good Baumeister",
    ],
}


def _client() -> httpx.Client:
    return httpx.Client(
        timeout=TIMEOUT,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    )


def _strip_html(text: str) -> str:
    text = re.sub(r"(?is)<script.*?>.*?</script>", " ", text)
    text = re.sub(r"(?is)<style.*?>.*?</style>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _inverted_abstract(index: dict | None) -> str:
    if not index:
        return ""
    positions: list[tuple[int, str]] = []
    for word, locs in index.items():
        for loc in locs:
            positions.append((int(loc), word))
    positions.sort()
    return " ".join(word for _, word in positions)


def _year(value) -> int | None:
    try:
        return int(str(value)[:4])
    except (TypeError, ValueError):
        return None


def _author_line(authors: list) -> str:
    names = []
    for author in authors[:6]:
        if isinstance(author, str):
            names.append(author)
        elif isinstance(author, dict):
            names.append(author.get("name") or author.get("display_name") or "")
    names = [n for n in names if n]
    if not names:
        return "Unknown authors"
    if len(authors) > 6:
        return ", ".join(names) + ", et al."
    return ", ".join(names)


def queries_for(topic: str) -> list[str]:
    if topic in TOPIC_QUERIES:
        return TOPIC_QUERIES[topic]
    cleaned = re.sub(r"[^A-Za-z0-9 ]+", " ", topic).strip()
    return [cleaned, f"{cleaned} psychology study"]


def search_europe_pmc(client: httpx.Client, query: str, page_size: int = 5) -> list[dict]:
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
    response = client.get(
        url,
        params={
            "query": query,
            "format": "json",
            "pageSize": page_size,
            "resultType": "core",
        },
    )
    response.raise_for_status()
    rows = []
    for item in response.json().get("resultList", {}).get("result", []):
        pmcid = normalize_pmcid(item.get("pmcid"))
        doi = item.get("doi")
        pmid = item.get("pmid")
        page = None
        if pmcid:
            page = f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/"
        elif doi:
            page = f"https://doi.org/{doi}"
        elif pmid:
            page = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
        abstract = _strip_html(item.get("abstractText") or "")
        rows.append(
            {
                "title": _strip_html(item.get("title") or ""),
                "authors": item.get("authorString") or "Unknown authors",
                "year": _year(item.get("pubYear")),
                "venue": item.get("journalTitle") or item.get("source") or "",
                "doi": doi,
                "pmid": pmid,
                "pmcid": pmcid,
                "url": page,
                "abstract": abstract,
                "discovered_via": f"Europe PMC search: {query}",
            }
        )
    return rows


def search_openalex(client: httpx.Client, query: str, page_size: int = 5) -> list[dict]:
    response = client.get(
        "https://api.openalex.org/works",
        params={"search": query, "per-page": page_size},
    )
    response.raise_for_status()
    rows = []
    for item in response.json().get("results", []):
        doi = (item.get("doi") or "").replace("https://doi.org/", "") or None
        landing = None
        loc = item.get("primary_location") or {}
        landing = loc.get("landing_page_url") or item.get("doi") or item.get("id")
        authors = [
            (auth.get("author") or {}).get("display_name")
            for auth in item.get("authorships") or []
        ]
        ids = item.get("ids") or {}
        pmcid = normalize_pmcid(ids.get("pmcid"))
        pmid = (ids.get("pmid") or "").replace("https://pubmed.ncbi.nlm.nih.gov/", "").strip("/")
        rows.append(
            {
                "title": item.get("display_name") or "",
                "authors": _author_line(authors),
                "year": _year(item.get("publication_year")),
                "venue": ((loc.get("source") or {}).get("display_name") or ""),
                "doi": doi,
                "pmid": pmid or None,
                "pmcid": pmcid or None,
                "url": landing,
                "abstract": _inverted_abstract(item.get("abstract_inverted_index")),
                "discovered_via": f"OpenAlex search: {query}",
            }
        )
    return rows


def search_crossref(client: httpx.Client, query: str, rows: int = 4) -> list[dict]:
    response = client.get(
        "https://api.crossref.org/works",
        params={"query.bibliographic": query, "rows": rows},
    )
    response.raise_for_status()
    out = []
    for item in response.json().get("message", {}).get("items", []):
        title = " ".join(item.get("title") or [])
        doi = item.get("DOI")
        authors = []
        for author in item.get("author") or []:
            name = " ".join(p for p in [author.get("given"), author.get("family")] if p)
            if name:
                authors.append(name)
        issued = ((item.get("issued") or {}).get("date-parts") or [[None]])[0][0]
        out.append(
            {
                "title": title,
                "authors": _author_line(authors),
                "year": _year(issued),
                "venue": " ".join(item.get("container-title") or []),
                "doi": doi,
                "pmid": None,
                "pmcid": None,
                "url": f"https://doi.org/{doi}" if doi else item.get("URL"),
                "abstract": _strip_html(item.get("abstract") or ""),
                "discovered_via": f"Crossref search: {query}",
            }
        )
    return out


def page_matches_paper(paper: dict, inspection: dict) -> bool:
    if not inspection.get("opened"):
        return False
    excerpt = (inspection.get("text") or inspection.get("excerpt") or "").lower()
    title_tokens = [t for t in re.findall(r"[a-z]{5,}", (paper.get("title") or "").lower())[:5]]
    if title_tokens and sum(1 for t in title_tokens if t in excerpt) < 1:
        return False
    final = (inspection.get("final_url") or "").rstrip("/")
    if final.endswith("/index") or final.endswith("/parole"):
        return False
    return True


def inspect_url(client: httpx.Client, url: str | None) -> dict:
    if not url:
        return {"opened": False, "final_url": None, "excerpt": "", "error": "missing url"}
    try:
        response = client.get(url)
        text = _strip_html(response.text)
        opened = response.status_code == 200 and len(text) > 400
        excerpt = text[:900]
        return {
            "opened": opened,
            "status_code": response.status_code,
            "final_url": str(response.url),
            "excerpt": excerpt,
            "text": text[:8000],
            "error": None if opened else f"HTTP {response.status_code} or thin page",
        }
    except Exception as exc:
        return {"opened": False, "final_url": url, "excerpt": "", "error": str(exc)}


REJECT_MARKERS = (
    "novel",
    "poetry",
    "literary",
    "chapter produces readings",
    "american son",
    "short story",
)
EMPIRICAL_MARKERS = (
    "psycholog",
    "participant",
    "experiment",
    "study",
    "studies",
    "sample",
    "conversation",
    "belong",
    "rejection",
    "ostrac",
    "memory",
    "attention",
    "emotion",
    "awkward",
    "silence",
    "ruminat",
    "social",
)


def _topic_tokens(topic: str) -> list[str]:
    stop = {"that", "what", "your", "does", "with", "from", "have", "this", "people", "psychology"}
    return [t for t in re.findall(r"[a-z]{4,}", topic.lower()) if t not in stop]


def relevance_score(topic: str, paper: dict) -> int:
    blob = f"{paper.get('title', '')} {paper.get('abstract', '')} {paper.get('venue', '')}".lower()
    if not blob.strip():
        return 0
    if any(marker in blob for marker in REJECT_MARKERS):
        return 0
    if not first_surname(paper.get("authors") or ""):
        return 0
    abstract = paper.get("abstract") or ""
    if len(abstract) < 120:
        return 0
    topic_hits = sum(1 for t in _topic_tokens(topic) if t in blob)
    empirical = sum(1 for marker in EMPIRICAL_MARKERS if marker in blob)
    title = (paper.get("title") or "").lower()
    title_hits = sum(1 for t in _topic_tokens(topic) if t in title)
    if topic_hits < 1 and title_hits < 1:
        return 0
    if empirical < 1:
        return 0
    score = topic_hits * 4 + title_hits * 6 + empirical
    for boost in ("awkward", "belonging", "experiment", "participant", "ostrac", "rejection", "solidarity"):
        if boost in blob:
            score += 2
    title = (paper.get("title") or "").lower()
    for boost in ("awkward", "flow", "gap", "silence", "belong"):
        if boost in title:
            score += 3
    if paper.get("pmcid") or paper.get("pmid"):
        score += 3
    if paper.get("doi"):
        score += 1
    return score


def _relevant(topic: str, paper: dict) -> bool:
    return relevance_score(topic, paper) > 0


def _status_for(paper: dict, inspection: dict) -> str:
    if not inspection.get("opened") and not paper.get("abstract"):
        return "unresolved"
    abstract = (paper.get("abstract") or "").lower()
    if any(word in abstract for word in ("fail to replicate", "did not replicate", "mixed", "limit")):
        return "qualified"
    if inspection.get("opened") or paper.get("abstract"):
        return "qualified" if "however" in abstract or "although" in abstract else "supported"
    return "unresolved"


def first_surname(authors: str) -> str:
    raw = (authors or "").strip().rstrip(".")
    if not raw or raw.lower().startswith("unknown"):
        return ""
    first = re.split(r",| and |;", raw)[0].strip()
    parts = [p for p in first.split() if p]
    if not parts:
        return ""
    # Europe PMC often stores "Koudenburg N"; Crossref stores "Namkje Koudenburg".
    if len(parts) >= 2 and re.fullmatch(r"[A-Z]\.?", parts[-1]):
        surname = parts[0]
    else:
        surname = parts[-1]
    surname = re.sub(r"[^A-Za-z\-]", "", surname)
    if len(surname) < 3 or surname.lower() in {"the", "and", "for", "inc"}:
        return ""
    return surname


def _claim_from(paper: dict) -> str:
    abstract = paper.get("abstract") or paper.get("title") or ""
    abstract = re.sub(
        r"^(background|abstract|introduction|aims?|methods?)\b[:\s]*",
        "",
        abstract.strip(),
        flags=re.I,
    )
    sentence = re.split(r"(?<=[.!?])\s+", abstract.strip())
    first = sentence[0] if sentence and sentence[0] else paper.get("title")
    return first[:280]


def normalize_pmcid(value: str | None) -> str | None:
    if not value:
        return None
    raw = str(value).strip().rstrip("/")
    raw = raw.split("/")[-1]
    if raw.isdigit():
        return f"PMC{raw}"
    if raw.upper().startswith("PMC"):
        digits = re.sub(r"\D", "", raw)
        return f"PMC{digits}" if digits else None
    return None


def candidate_urls(paper: dict) -> list[str]:
    urls = []
    pmcid = normalize_pmcid(paper.get("pmcid"))
    if pmcid:
        urls.append(f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/")
        urls.append(f"https://europepmc.org/articles/{pmcid}")
    if paper.get("pmid"):
        urls.append(f"https://pubmed.ncbi.nlm.nih.gov/{paper['pmid']}/")
        urls.append(f"https://europepmc.org/article/MED/{paper['pmid']}")
    if paper.get("doi"):
        urls.append(f"https://doi.org/{paper['doi']}")
    if paper.get("url"):
        urls.append(paper["url"])
    seen = set()
    out = []
    for url in urls:
        if url and url not in seen:
            seen.add(url)
            out.append(url)
    return out


def collect_sources(topic: str, limit: int = 8) -> dict:
    checked_at = datetime.now(timezone.utc).isoformat()
    candidates: list[dict] = []
    errors: list[str] = []
    seen = set()

    with _client() as client:
        for query in queries_for(topic):
            for searcher in (search_europe_pmc, search_openalex, search_crossref):
                try:
                    found = searcher(client, query)
                except Exception as exc:
                    errors.append(f"{searcher.__name__}({query}): {exc}")
                    continue
                for paper in found:
                    key = (paper.get("doi") or paper.get("url") or paper.get("title") or "").lower()
                    if not key or key in seen:
                        continue
                    if not _relevant(topic, paper):
                        continue
                    seen.add(key)
                    paper["relevance"] = relevance_score(topic, paper)
                    candidates.append(paper)
                time.sleep(0.2)

        for paper in candidates:
            paper["pmcid"] = normalize_pmcid(paper.get("pmcid"))
            if paper.get("pmcid") or not paper.get("doi"):
                continue
            try:
                hits = search_europe_pmc(client, f'DOI:{paper["doi"]}', page_size=1)
            except Exception:
                hits = []
            if hits:
                paper["pmcid"] = normalize_pmcid(hits[0].get("pmcid")) or paper.get("pmcid")
                paper["pmid"] = paper.get("pmid") or hits[0].get("pmid")
                if hits[0].get("abstract") and len(hits[0]["abstract"]) > len(paper.get("abstract") or ""):
                    paper["abstract"] = hits[0]["abstract"]
        candidates.sort(key=lambda item: item.get("relevance", 0), reverse=True)
        inspected_rows = []
        for paper in candidates:
            if len(inspected_rows) >= limit * 2:
                break
            inspection = {"opened": False, "final_url": None, "excerpt": "", "error": "not opened"}
            for url in candidate_urls(paper):
                inspection = inspect_url(client, url)
                if page_matches_paper(paper, inspection):
                    inspection["opened"] = True
                    break
                inspection["opened"] = False
                inspection["error"] = "opened page did not match the paper title"
            opened = bool(inspection.get("opened"))
            abstract_read = bool(paper.get("abstract"))
            surname = first_surname(paper.get("authors") or "")
            if not surname or (not opened and not abstract_read):
                continue
            # Prefer an opened page. An API abstract can qualify a note only when a URL exists.
            if not opened and not paper.get("url") and not paper.get("doi"):
                continue
            status = _status_for(paper, inspection)
            if not opened:
                status = "qualified" if abstract_read else "unresolved"
            url = inspection.get("final_url") if opened else (paper.get("url") or (f"https://doi.org/{paper['doi']}" if paper.get("doi") else None))
            inspected_rows.append(
                {
                    "id": "",
                    "claim": _claim_from(paper),
                    "title": paper.get("title"),
                    "authors": paper.get("authors"),
                    "surname": surname,
                    "year": paper.get("year"),
                    "venue": paper.get("venue"),
                    "url": url,
                    "doi": paper.get("doi"),
                    "pmid": paper.get("pmid"),
                    "pmcid": paper.get("pmcid"),
                    "discovered_via": paper.get("discovered_via"),
                    "abstract": paper.get("abstract") or "",
                    "page_opened": opened,
                    "page_excerpt": inspection.get("excerpt") or "",
                    "inspected": opened or abstract_read,
                    "inspection_error": None if opened else inspection.get("error"),
                    "supports": _claim_from(paper),
                    "limits": (
                        "Stay inside the sample, method, and abstract. "
                        "Do not treat a lab or survey finding as a diagnosis or a universal law. "
                        "Popular summaries may overstate the effect."
                    ),
                    "status": status if (opened or abstract_read) else "unresolved",
                    "relevance": paper.get("relevance"),
                    "checked_at": checked_at,
                }
            )

        inspected_rows.sort(key=lambda row: (not row.get("page_opened"), -(row.get("relevance") or 0)))
        notes = []
        for row in inspected_rows:
            if len(notes) >= limit:
                break
            row["id"] = f"S{len(notes)+1:02d}"
            notes.append(row)

    usable = [n for n in notes if n["inspected"] and n["status"] != "unresolved"]
    return {
        "topic": topic,
        "checked_at": checked_at,
        "queries": queries_for(topic),
        "errors": errors,
        "sources": notes,
        "usable_count": len(usable),
    }


def write_research(run_dir: Path, topic: str) -> dict:
    bundle = collect_sources(topic)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "sources.json").write_text(json.dumps(bundle, indent=2))
    lines = [
        "# Research notes",
        "",
        f"Topic: {topic}",
        f"Checked: {bundle['checked_at']}",
        "",
        "Every study the script may name is listed here with a URL and what the source actually supports.",
        "",
    ]
    if bundle["errors"]:
        lines.append("## Search limits")
        lines.append("")
        for err in bundle["errors"]:
            lines.append(f"- {err}")
        lines.append("")
    for src in bundle["sources"]:
        lines.extend(
            [
                f"## {src['id']}: {src['title']}",
                "",
                f"- Claim: {src['claim']}",
                f"- Authors: {src['authors']} ({src['year']})",
                f"- Venue: {src['venue']}",
                f"- URL: {src['url']}",
                f"- Page opened: {src['page_opened']}",
                f"- Status: {src['status']}",
                f"- Supports: {src['supports']}",
                f"- Limits: {src['limits']}",
                f"- Abstract excerpt: {(src['abstract'] or src['page_excerpt'])[:500]}",
                "",
            ]
        )
    (run_dir / "research_notes.md").write_text("\n".join(lines))
    urls = [src["url"] for src in bundle["sources"] if src.get("url")]
    (run_dir / "source_urls.txt").write_text("\n".join(urls) + ("\n" if urls else ""))
    return bundle


if __name__ == "__main__":
    import sys

    topic = sys.argv[1] if len(sys.argv) > 1 else "Why silence feels awkward in conversations"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("output") / "research_dry_run"
    print(json.dumps(write_research(out, topic), indent=2)[:2000])
