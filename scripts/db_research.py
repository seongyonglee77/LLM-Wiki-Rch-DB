#!/usr/bin/env python3
"""Read-only search over an llm-wiki DB, registered project folders and scholarly APIs.

Standard library only: no server, index file or model download. The same file runs on
Windows, WSL/Linux and macOS and can be called by any coding agent.

    db_research.py doctor
    db_research.py db "teacher agency generative AI" "teacher autonomy chatbot"
    db_research.py projects "agency" [--id PHD] [--files]
    db_research.py all "teacher agency" [--web]
    db_research.py web "teacher agency generative AI" --limit 5
    db_research.py register-project --id P-ALPHA --path <folder>

Ranking is lexical (BM25-style). It does not rank by meaning. Pass several wordings
of one question as separate queries; their rankings are merged. The calling agent can
then re-rank the candidates by reading the one-sentence summaries returned with them.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

VERSION = "1.0"
SCRIPT_PATH = Path(__file__).resolve()
DEFAULT_CONFIG = Path.home() / ".rch" / "search.json"
CONTENT_DIRS = ("wiki", "cards")  # indexes/ lists every paper, so it is not ranked
DEFAULT_PROJECT_FILES = ("AGENTS.md", "STATUS.md", "PROJECT.md", "literature-evidence.json")
WEB_SOURCES = ("openalex", "crossref", "eric", "semantic_scholar")
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "how", "in", "is", "of", "on",
    "or", "the", "their", "to", "what", "with", "about", "paper", "papers", "study", "studies",
}
HANGUL = re.compile(r"[가-힣]")


class SearchError(RuntimeError):
    """User-facing failure."""


# ---------------------------------------------------------------- paths and config

def running_under_wsl() -> bool:
    if os.environ.get("WSL_DISTRO_NAME") or os.environ.get("WSL_INTEROP"):
        return True
    try:
        return "microsoft" in Path("/proc/version").read_text(encoding="utf-8").lower()
    except OSError:
        return False


def native_path(raw: str) -> Path:
    """Accept D:/... and /mnt/d/... on whichever system is running."""
    mnt = re.match(r"^/mnt/([A-Za-z])(?:/(.*))?$", raw)
    if os.name == "nt" and mnt:
        return Path(f"{mnt.group(1).upper()}:/" + (mnt.group(2) or ""))
    drive = re.match(r"^([A-Za-z]):[\\/](.*)$", raw)
    if os.name != "nt" and drive and running_under_wsl():
        return Path("/mnt") / drive.group(1).lower() / drive.group(2).replace("\\", "/")
    return Path(raw).expanduser()


def config_path(explicit: str | None) -> Path:
    return native_path(explicit or os.environ.get("RCH_CONFIG") or str(DEFAULT_CONFIG))


def load_config(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SearchError(f"Cannot read config {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise SearchError(f"Config must be a JSON object: {path}")
    return data


def looks_like_db(path: Path) -> bool:
    return (path / "km-config.json").is_file() and (path / "wiki").is_dir()


def resolve_db_root(explicit: str | None, config: dict[str, Any]) -> tuple[Path, str]:
    candidates = [
        (explicit, "--db-root"),
        (os.environ.get("RCH_DB_ROOT"), "RCH_DB_ROOT"),
        (config.get("db_root"), "config"),
    ]
    for raw, origin in candidates:
        if raw:
            root = native_path(str(raw)).resolve()
            if not looks_like_db(root):
                raise SearchError(f"Not an llm-wiki DB ({origin}): {root}")
            return root, origin
    root = SCRIPT_PATH.parents[1]
    if looks_like_db(root):
        return root, "script location"
    raise SearchError("No DB configured. Pass --db-root or run the installer to write ~/.rch/search.json.")


def inside(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except (ValueError, OSError):
        return False


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


# ---------------------------------------------------------------- ranking

def terms_of(query: str) -> list[str]:
    words = [w.casefold() for w in re.findall(r"[^\W_]+", query)]
    kept = [w for w in words if len(w) > 1 and w not in STOPWORDS]
    return list(dict.fromkeys(kept))


def term_pattern(term: str) -> re.Pattern[str]:
    """English words match on a word start; Korean and other scripts match as substrings."""
    if not term.isascii():
        return re.compile(re.escape(term))
    if len(term) <= 4:
        return re.compile(rf"\b{re.escape(term)}(?:s|es)?\b")
    stem = re.sub(r"(ies|es|s|y)$", "", term)
    if len(stem) < 4:
        stem = term
    return re.compile(rf"\b{re.escape(stem)}")


def load_glossary(root: Path | None) -> dict[str, list[str]]:
    """Optional <db>/search-synonyms.json: {"교사": ["teacher"], "agency": ["agentic"]}."""
    path = root / "search-synonyms.json" if root else None
    if not path or not path.is_file():
        return {}
    try:
        data = json.loads(read_text(path))
    except (OSError, json.JSONDecodeError):
        return {}
    return {
        str(k).casefold(): [str(v) for v in values]
        for k, values in data.items()
        if isinstance(values, list) and not str(k).startswith("_")
    }


def expand_queries(queries: list[str], glossary: dict[str, list[str]]) -> list[str]:
    """Add one extra query per original query that contains glossary terms."""
    expanded = list(queries)
    for query in queries:
        low = query.casefold()
        # longest keys first so that a compound term wins over its parts
        used: list[str] = []
        words: list[str] = []
        for key in sorted(glossary, key=len, reverse=True):
            found = key in low if not key.isascii() else re.search(rf"\b{re.escape(key)}\b", low)
            if found and not any(key in longer for longer in used):
                used.append(key)
                words.extend(glossary[key])
        if words:
            extra = " ".join(dict.fromkeys(words))
            if extra not in expanded:
                expanded.append(extra)
    return expanded


class Doc:
    def __init__(self, key: str, path: str, text: str, title: str) -> None:
        self.key, self.path, self.text, self.title = key, path, text, title
        self.folded = text.casefold()
        self.folded_title = title.casefold()
        keywords = re.search(r"^#+\s+Keywords\s*$\n+(.*?)(?=\n#|\Z)", text.replace("\r\n", "\n"), re.M | re.S)
        tags = re.search(r"\Atags:|^tags:(.*?)(?=^\w|\Z)", text, re.M | re.S)
        self.folded_keywords = " ".join(m.group(0) for m in (keywords, tags) if m).casefold()
        self.length = max(1, len(self.folded.split()))


def rank(docs: list[Doc], query: str) -> list[tuple[Doc, float, list[str]]]:
    terms = terms_of(query)
    if not terms or not docs:
        return []
    patterns = {t: term_pattern(t) for t in terms}
    counts = [{t: len(p.findall(d.folded)) for t, p in patterns.items()} for d in docs]
    average = sum(d.length for d in docs) / len(docs)
    scored = []
    for doc, tf in zip(docs, counts):
        matched = [t for t in terms if tf[t]]
        if not matched:
            continue
        score = 0.0
        for t in matched:
            df = sum(1 for other in counts if other[t])
            idf = math.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
            weight = tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * doc.length / average))
            if patterns[t].search(doc.folded_title):
                weight += 1.5
            if patterns[t].search(doc.folded_keywords):
                weight += 0.6
            score += idf * weight
        # documents covering more of the question come first
        score *= (len(matched) / len(terms)) ** 2
        phrase = " ".join(re.findall(r"[^\W_]+", query.casefold()))
        if len(terms) > 1 and phrase in doc.folded:
            score *= 1.25
        scored.append((doc, score, matched))
    scored.sort(key=lambda item: (-item[1], item[0].path))
    return scored


def snippet(text: str, terms: list[str], width: int = 260) -> str:
    body = re.sub(r"\A---\n.*?\n---\n", "", text.replace("\r\n", "\n"), flags=re.S)
    folded = body.casefold()
    best_line, best_hits = "", 0
    for line in body.splitlines():
        hits = sum(1 for t in terms if term_pattern(t).search(line.casefold()))
        if hits > best_hits:
            best_line, best_hits = line.strip(), hits
    if not best_line:
        position = min((folded.find(t) for t in terms if t in folded), default=0)
        best_line = body[max(0, position - 60): position + width]
    return re.sub(r"\s+", " ", best_line)[:width]


# ---------------------------------------------------------------- DB search

def front_value(text: str, key: str) -> str:
    match = re.search(r"\A---\r?\n(.*?)\r?\n---", text, re.S)
    if not match:
        return ""
    found = re.search(rf"^{re.escape(key)}:[ \t]*(.*)$", match.group(1), re.M)
    return found.group(1).strip().strip("'\"") if found else ""


def title_of(text: str, path: Path) -> str:
    title = front_value(text, "title")
    if title:
        return title
    heading = re.search(r"^#\s+(.+)$", text, re.M)
    return heading.group(1).strip() if heading else path.stem


def section_first_line(text: str, heading: str) -> str:
    found = re.search(rf"^#+\s+{re.escape(heading)}\s*$\n+(.*?)(?=\n#|\Z)", text.replace("\r\n", "\n"), re.M | re.S)
    if not found:
        return ""
    return re.sub(r"\s+", " ", found.group(1)).strip()[:320]


def load_registry(root: Path) -> dict[str, dict[str, Any]]:
    path = root / "registry" / "works.jsonl"
    records: dict[str, dict[str, Any]] = {}
    if path.is_file():
        for line in read_text(path).splitlines():
            if line.strip():
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                stem = row.get("stem") or Path(str(row.get("paths", {}).get("card", "")).replace("\\", "/")).stem
                if stem:
                    records[stem] = row
    return records


def db_docs(root: Path, folders: tuple[str, ...]) -> tuple[list[Doc], dict[str, int]]:
    docs: list[Doc] = []
    scanned: dict[str, int] = {}
    for folder in folders:
        base = root / folder
        scanned[folder] = 0
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.md")):
            if path.name.lower() in {"readme.md", "index.md"} or not inside(path, root):
                continue
            try:
                text = read_text(path)
            except OSError:
                continue
            scanned[folder] += 1
            relative = path.relative_to(root).as_posix()
            docs.append(Doc(path.stem, relative, text, title_of(text, path)))
    return docs, scanned


def linked_pages(root: Path, texts: list[str], exclude: set[str], limit: int = 6) -> list[str]:
    available = {p.stem.casefold(): p for p in (root / "wiki").rglob("*.md")}
    found: list[str] = []
    for text in texts:
        for link in re.findall(r"\[\[([^\]|#]+)", text):
            target = available.get(Path(link.strip()).stem.casefold())
            if target and inside(target, root):
                relative = target.relative_to(root).as_posix()
                if relative not in exclude and relative not in found:
                    found.append(relative)
    return found[:limit]


def search_db(root: Path, queries: list[str], deep: bool, sources: bool, limit: int | None) -> dict[str, Any]:
    folders = CONTENT_DIRS + (("sources",) if sources else ())
    asked = list(queries)
    queries = expand_queries(queries, load_glossary(root))
    docs, scanned = db_docs(root, folders)
    registry = load_registry(root)
    by_key: dict[str, list[Doc]] = {}
    for doc in docs:
        key = doc.key if doc.key in registry else doc.path
        by_key.setdefault(key, []).append(doc)

    fused: dict[str, float] = {}
    hits: dict[str, dict[str, Any]] = {}
    for query in queries:
        position = 0
        seen: set[str] = set()
        for doc, _score, matched in rank(docs, query):
            key = doc.key if doc.key in registry else doc.path
            if key in seen:
                continue
            seen.add(key)
            position += 1
            fused[key] = fused.get(key, 0.0) + 1.0 / (20 + position)
            entry = hits.setdefault(key, {"queries": [], "terms": set(), "best": doc})
            entry["queries"].append(query)
            entry["terms"].update(matched)

    top = limit or (15 if deep else 5)
    ordered = sorted(fused, key=lambda k: (-fused[k], k))[:top]
    results = []
    for number, key in enumerate(ordered, 1):
        entry = hits[key]
        group = sorted(by_key[key], key=lambda d: ["wiki", "cards", "sources"].index(d.path.split("/")[0]))
        card = next((d for d in group if d.path.startswith("cards/")), None)
        record = registry.get(key)
        item: dict[str, Any] = {
            "rank": number,
            "kind": "paper" if record else "synthesis",
            "title": (record or {}).get("title") or entry["best"].title,
            "paths": [d.path for d in group],
            "matched_terms": sorted(entry["terms"]),
            "matched_queries": len(entry["queries"]),
            "snippet": snippet(entry["best"].text, sorted(entry["terms"])),
        }
        if record:
            item.update(
                {
                    "record_id": record.get("record_id", ""),
                    "citation_key": record.get("citation_key", ""),
                    "year": record.get("year", ""),
                    "doi": record.get("doi", ""),
                    "metadata_status": record.get("metadata_status", ""),
                }
            )
        if card is not None:
            item["one_sentence"] = section_first_line(card.text, "One-sentence Summary")
        results.append(item)

    notes = ["Lexical ranking only; results are not ranked by meaning."]
    if queries == asked and all(HANGUL.search(q) for q in queries):
        notes.append("Every query is Korean. If the DB is written in English, add English queries.")
    if not sources:
        notes.append("sources/ (full text) was not searched; use --sources to check evidence.")
    if not results:
        notes.append("No match is not proof that the DB lacks the topic. Try synonyms.")
    output: dict[str, Any] = {
        "zone": "DB",
        "db_root": str(root),
        "engine": "built-in lexical (BM25-style) + rank fusion",
        "queries": queries,
        "files_scanned": scanned,
        "results": results,
        "notes": notes,
    }
    if deep:
        selected = {p for item in results for p in item["paths"]}
        texts = [d.text for key in ordered[:3] for d in by_key[key] if not d.path.startswith("sources/")]
        output["linked_pages"] = linked_pages(root, texts, selected)
    return output


# ---------------------------------------------------------------- project and workspace search

# Folder and file names that usually mean personal or research-participant data.
# Matching items are skipped before they are opened.
SENSITIVE_WORDS = (
    "data", "raw", "transcript", "interview", "participant", "consent", "survey", "response", "recording",
    "audio", "student", "grade", "marking", "personal", "private", "ethics", "irb",
    "전사", "면담", "면접", "참여자", "설문", "원자료", "데이터", "녹취", "녹음", "동의", "학생", "성적", "채점", "개인", "명단", "과제물",
)
TOOLING_DIRS = {"node_modules", "venv", "__pycache__", "site-packages"}
PROJECT_MARKERS = ("AGENTS.md", "STATUS.md", "PROJECT.md", "project-config.json")
SPEAKER_LINE = re.compile(
    r"^\s*(?:\*\*)?(?:(?:P|S|T|I|R)\s?\d{1,3}|participant\s*\w{0,3}|interviewer|interviewee|researcher|teacher\s+[A-Z]|"
    r"student\s+[A-Z]|참여자\s*\w{0,3}|연구자|면담자|면접자|교사\s*[A-Z0-9]|학생\s*[A-Z0-9])(?:\*\*)?\s*[:：]",
    re.I | re.M,
)
CLOUD_ONLY = 0x00400000  # Windows placeholder: reading it would download the file
MAX_BYTES = 1_000_000
MAX_FILES = 6000
NAME_ONLY_SUFFIXES = (".docx", ".pdf", ".pptx", ".xlsx")


def sensitive_name(name: str, extra: tuple[str, ...] = ()) -> bool:
    low = name.casefold()
    return any(word in low for word in SENSITIVE_WORDS + extra)


def looks_like_transcript(text: str) -> bool:
    return len(SPEAKER_LINE.findall(text)) >= 6


def registered_projects(config: dict[str, Any]) -> list[dict[str, str]]:
    items = config.get("projects", [])
    if not isinstance(items, list):
        raise SearchError("config 'projects' must be a list")
    return [p for p in items if isinstance(p, dict) and p.get("id") and p.get("path")]


def configured_workspaces(config: dict[str, Any]) -> list[dict[str, str]]:
    items = config.get("workspaces", [])
    if not isinstance(items, list):
        raise SearchError("config 'workspaces' must be a list")
    return [w for w in items if isinstance(w, dict) and w.get("id") and w.get("path")]


def walk_workspace(root: Path, exclude: tuple[str, ...], skip_roots: list[Path], skipped: dict[str, int]):
    """Yield files below a workspace after pruning tooling, sensitive and opted-out folders."""
    for current, folders, files in os.walk(root):
        here = Path(current)
        if ".rch-ignore" in files:
            skipped["folder with .rch-ignore"] += 1
            folders[:] = []
            continue
        keep = []
        for name in sorted(folders):
            child = here / name
            if name.startswith(".") or name in TOOLING_DIRS or child.is_symlink():
                skipped["tooling, hidden or linked folder"] += 1
            elif sensitive_name(name, exclude):
                skipped["folder with a sensitive or excluded name"] += 1
            elif any(child.resolve() == other for other in skip_roots):
                skipped["database folder"] += 1
            else:
                keep.append(name)
        folders[:] = keep if len(here.relative_to(root).parts) < 8 else []
        for name in sorted(files):
            yield here / name


def readable_markdown(path: Path, exclude: tuple[str, ...], skipped: dict[str, int]) -> str | None:
    if sensitive_name(path.name, exclude):
        skipped["file with a sensitive or excluded name"] += 1
        return None
    try:
        info = path.stat()
    except OSError:
        return None
    if getattr(info, "st_file_attributes", 0) & CLOUD_ONLY:
        skipped["cloud-only file (not downloaded)"] += 1
        return None
    if info.st_size > MAX_BYTES:
        skipped["file over 1 MB"] += 1
        return None
    try:
        text = read_text(path)
    except OSError:
        return None
    if looks_like_transcript(text):
        skipped["looks like a transcript"] += 1
        return None
    return text


def project_folder(root: Path, path: Path, markers: dict[Path, bool]) -> str:
    """Nearest folder with a project marker; otherwise the first two levels."""
    for parent in path.parents:
        if parent == root:
            break
        if parent not in markers:
            markers[parent] = any((parent / name).is_file() for name in PROJECT_MARKERS)
        if markers[parent]:
            return parent.relative_to(root).as_posix()
    parts = path.relative_to(root).parts[:-1]
    return "/".join(parts[:2]) or "."


def search_projects(
    config: dict[str, Any],
    queries: list[str],
    only: str | None,
    limit: int | None,
    file_names: bool = False,
    skip_roots: list[Path] | None = None,
    glossary: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    allowed = config.get("project_files") or list(DEFAULT_PROJECT_FILES)
    exclude = tuple(str(w).casefold() for w in config.get("exclude", []) if str(w).strip())
    projects = registered_projects(config)
    workspaces = configured_workspaces(config)
    if only:
        projects = [p for p in projects if p["id"] == only]
        workspaces = [w for w in workspaces if w["id"] == only]
        if not projects and not workspaces:
            raise SearchError(f"No registered project or workspace has this ID: {only}")
    queries = expand_queries(queries, glossary or {})

    docs: list[Doc] = []
    meta: dict[str, dict[str, Any]] = {}
    names: list[tuple[str, str, Path]] = []
    skipped: dict[str, int] = defaultdict(int)
    unavailable: list[str] = []
    seen: set[Path] = set()

    def add(zone_id: str, root: Path, path: Path, text: str, folder: str) -> None:
        key = f"{zone_id}/{path.relative_to(root).as_posix()}"
        seen.add(path.resolve())
        docs.append(Doc(key, key, text, title_of(text, path) + " " + path.stem))
        meta[key] = {"source": zone_id, "folder": folder, "file": str(path), "status_file": path.name in allowed}

    for project in projects:
        root = native_path(project["path"])
        if not root.is_dir():
            unavailable.append(f"{project['id']}: folder not found on this computer")
            continue
        for name in allowed:
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise SearchError(f"Unsafe project file name in config: {name}")
            path = root / name
            if path.is_file() and inside(path, root):
                add(project["id"], root, path, read_text(path), ".")

    for workspace in workspaces:
        root = native_path(workspace["path"])
        if not root.is_dir():
            unavailable.append(f"{workspace['id']}: folder not found on this computer")
            continue
        root = root.resolve()
        markers: dict[Path, bool] = {}
        count = 0
        for path in walk_workspace(root, exclude, skip_roots or [], skipped):
            suffix = path.suffix.lower()
            if file_names and suffix in NAME_ONLY_SUFFIXES and not sensitive_name(path.name, exclude):
                names.append((workspace["id"], path.relative_to(root).as_posix(), path))
            if suffix != ".md" or path.resolve() in seen or not inside(path, root):
                continue
            if count >= MAX_FILES:
                skipped["beyond the file limit"] += 1
                continue
            text = readable_markdown(path, exclude, skipped)
            if text is not None:
                count += 1
                add(workspace["id"], root, path, text, project_folder(root, path, markers))

    fused: dict[str, float] = {}
    terms: dict[str, set[str]] = {}
    for query in queries:
        for position, (doc, _score, matched) in enumerate(rank(docs, query), 1):
            weight = 1.15 if meta[doc.path]["status_file"] else 1.0
            fused[doc.path] = fused.get(doc.path, 0.0) + weight / (20 + position)
            terms.setdefault(doc.path, set()).update(matched)
    lookup = {d.path: d for d in docs}
    results = []
    per_folder: dict[tuple[str, str], int] = defaultdict(int)
    for key in sorted(fused, key=lambda k: (-fused[k], k)):
        info = meta[key]
        bucket = (info["source"], info["folder"])
        if info["folder"] != "." and per_folder[bucket] >= 3:  # keep one folder from filling the list
            continue
        per_folder[bucket] += 1
        results.append(
            {
                "rank": len(results) + 1,
                "source": info["source"],
                "folder": info["folder"],
                "file": info["file"],
                "matched_terms": sorted(terms[key]),
                "snippet": snippet(lookup[key].text, sorted(terms[key])),
            }
        )
        if len(results) >= (limit or 8):
            break

    notes = [
        "Registered projects: only these files are read: " + ", ".join(allowed) + ".",
        "Workspaces: Markdown files only. Folders and files with data, interview, participant or student names, "
        "transcript-like text, cloud-only files and .rch-ignore folders are skipped. The filters are heuristics.",
    ]
    if not projects and not workspaces:
        notes.append("No project or workspace is configured.")
    output: dict[str, Any] = {
        "zone": "PROJECT",
        "queries": queries,
        "projects_searched": [p["id"] for p in projects],
        "workspaces_searched": [w["id"] for w in workspaces],
        "markdown_files_searched": len(docs),
        "results": results,
        "skipped": dict(skipped),
        "unavailable": unavailable,
        "notes": notes,
    }
    if file_names:
        words = {t for q in queries for t in terms_of(q)}
        scored = []
        for source, relative, path in names:
            low = relative.casefold()
            hit = sorted(t for t in words if term_pattern(t).search(low))
            if hit:
                scored.append((len(hit), source, relative, str(path), hit))
        scored.sort(key=lambda item: (-item[0], item[2]))
        output["file_name_matches"] = [
            {"source": s_, "file": full, "matched_terms": hit} for _n, s_, _rel, full, hit in scored[: limit or 10]
        ]
        notes.append("file_name_matches compares file names only; those files were not opened.")
    return output


def register_project(path: Path, project_id: str, folder: str, db_root: Path | None) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", project_id):
        raise SearchError("Project ID must use A-Z, 0-9 and hyphens, for example P-ALPHA")
    target = native_path(folder).resolve()
    if not target.is_dir():
        raise SearchError(f"Folder not found: {target}")
    if db_root and (target == db_root or inside(target, db_root) or inside(db_root, target)):
        raise SearchError("A project must not be the DB, inside it, or contain it")
    if target == Path.home().resolve() or target.parent == target:
        raise SearchError("Register one project folder, not a home or drive root")
    config = load_config(path)
    projects = registered_projects(config)
    for item in projects:
        if item["id"] == project_id or native_path(item["path"]).resolve() == target:
            raise SearchError(f"Already registered: {item['id']} -> {item['path']}")
    projects.append({"id": project_id, "path": target.as_posix()})
    config["projects"] = projects
    config.setdefault("project_files", list(DEFAULT_PROJECT_FILES))
    write_config(path, config)
    return {"registered": project_id, "path": target.as_posix(), "config": str(path)}


def write_config(path: Path, config: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)


# ---------------------------------------------------------------- web search

def fetch_json(url: str, headers: dict[str, str] | None = None) -> Any:
    request = urllib.request.Request(url, headers={"User-Agent": f"db-research/{VERSION}", **(headers or {})})
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.loads(response.read().decode("utf-8"))


def clean(value: Any, limit: int = 600) -> str:
    text = re.sub(r"<[^>]+>", " ", html.unescape(str(value or "")))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def bare_doi(value: Any) -> str:
    return re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", str(value or "").strip(), flags=re.I).casefold()


def from_openalex(query: str, limit: int, since: int | None) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"search": query, "per-page": limit}
    if since:
        params["filter"] = f"from_publication_date:{since}-01-01"
    if os.environ.get("OPENALEX_API_KEY"):
        params["api_key"] = os.environ["OPENALEX_API_KEY"]
    data = fetch_json("https://api.openalex.org/works?" + urllib.parse.urlencode(params))
    rows = []
    for work in data.get("results", []):
        source = ((work.get("primary_location") or {}).get("source") or {}).get("display_name", "")
        index = work.get("abstract_inverted_index") or {}
        words = sorted((pos, word) for word, places in index.items() for pos in places)
        rows.append(
            {
                "title": clean(work.get("display_name"), 300),
                "year": work.get("publication_year"),
                "venue": clean(source, 160),
                "doi": bare_doi(work.get("doi")),
                "url": work.get("doi") or work.get("id", ""),
                "abstract": clean(" ".join(word for _, word in words)),
            }
        )
    return rows


def from_crossref(query: str, limit: int, since: int | None) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"query.bibliographic": query, "rows": limit}
    if since:
        params["filter"] = f"from-pub-date:{since}"
    data = fetch_json("https://api.crossref.org/works?" + urllib.parse.urlencode(params))
    rows = []
    for work in data.get("message", {}).get("items", []):
        parts = (work.get("issued") or {}).get("date-parts") or [[None]]
        rows.append(
            {
                "title": clean((work.get("title") or [""])[0], 300),
                "year": parts[0][0] if parts and parts[0] else None,
                "venue": clean((work.get("container-title") or [""])[0], 160),
                "doi": bare_doi(work.get("DOI")),
                "url": work.get("URL", ""),
                "abstract": clean(work.get("abstract")),
            }
        )
    return rows


def from_eric(query: str, limit: int, since: int | None) -> list[dict[str, Any]]:
    search = f"{query} AND publicationdateyear:[{since} TO 2100]" if since else query
    params = {"search": search, "format": "json", "rows": limit}
    data = fetch_json("https://api.ies.ed.gov/eric/?" + urllib.parse.urlencode(params))
    rows = []
    for work in data.get("response", {}).get("docs", []):
        identifier = work.get("id", "")
        rows.append(
            {
                "title": clean(work.get("title"), 300),
                "year": work.get("publicationdateyear"),
                "venue": clean(work.get("source"), 160),
                "doi": "",
                "url": f"https://eric.ed.gov/?id={identifier}" if identifier else "",
                "abstract": clean(work.get("description")),
            }
        )
    return rows


def from_semantic_scholar(query: str, limit: int, since: int | None) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"query": query, "limit": limit, "fields": "title,year,venue,externalIds,url,abstract"}
    if since:
        params["year"] = f"{since}-"
    key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY")
    data = fetch_json(
        "https://api.semanticscholar.org/graph/v1/paper/search?" + urllib.parse.urlencode(params),
        {"x-api-key": key} if key else None,
    )
    return [
        {
            "title": clean(work.get("title"), 300),
            "year": work.get("year"),
            "venue": clean(work.get("venue"), 160),
            "doi": bare_doi((work.get("externalIds") or {}).get("DOI")),
            "url": work.get("url", ""),
            "abstract": clean(work.get("abstract")),
        }
        for work in data.get("data", [])
    ]


def title_key(title: str) -> str:
    return re.sub(r"[^\w]+", "", title.casefold())


def search_web(
    queries: list[str], names: list[str], limit: int, since: int | None, registry: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    providers = {
        "openalex": from_openalex,
        "crossref": from_crossref,
        "eric": from_eric,
        "semantic_scholar": from_semantic_scholar,
    }
    unknown = [n for n in names if n not in providers]
    if unknown:
        raise SearchError(f"Unknown web source: {', '.join(unknown)}")
    known_dois = {bare_doi(r.get("doi")): s for s, r in registry.items() if r.get("doi")}
    known_titles = {title_key(r.get("title", "")): s for s, r in registry.items() if r.get("title")}
    merged: dict[str, dict[str, Any]] = {}
    by_title: dict[str, str] = {}
    status: dict[str, str] = {}
    for name in names:
        for query in queries:
            try:
                rows = providers[name](query, limit, since)
                status.setdefault(name, "ok")
            except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                status[name] = f"failed: {getattr(exc, 'code', '') or exc.__class__.__name__}"
                continue
            for position, row in enumerate(rows, 1):
                if not row["title"]:
                    continue
                short = title_key(row["title"])
                key = by_title.get(short) or row["doi"] or short
                entry = merged.setdefault(key, {**row, "found_by": [], "score": 0.0})
                by_title.setdefault(short, key)
                for field in ("doi", "abstract", "venue", "url", "year"):
                    entry[field] = entry.get(field) or row.get(field)
                if name not in entry["found_by"]:
                    entry["found_by"].append(name)
                entry["score"] += 1.0 / (20 + position)
    results = sorted(merged.values(), key=lambda e: (-e["score"], e["title"]))[: limit * 2]
    for number, entry in enumerate(results, 1):
        stem = known_dois.get(entry["doi"]) if entry["doi"] else None
        stem = stem or known_titles.get(title_key(entry["title"]))
        entry["rank"] = number
        entry["already_in_db"] = bool(stem)
        if stem:
            entry["db_stem"] = stem
        entry["evidence_level"] = "metadata+abstract (from API)" if entry.get("abstract") else "metadata only"
        entry.pop("score")
    return {
        "zone": "WEB",
        "queries": queries,
        "source_status": status,
        "results": results,
        "notes": [
            "API records are discovery candidates. Check the publisher page before citing.",
            "Nothing was added to the DB.",
        ],
    }


# ---------------------------------------------------------------- command line

def doctor(config_file: Path, config: dict[str, Any], explicit: str | None) -> dict[str, Any]:
    report: dict[str, Any] = {
        "version": VERSION,
        "python": sys.version.split()[0],
        "system": "WSL" if running_under_wsl() else sys.platform,
        "config": str(config_file),
        "config_found": config_file.is_file(),
    }
    try:
        root, origin = resolve_db_root(explicit, config)
        _docs, scanned = db_docs(root, CONTENT_DIRS)
        report.update(
            {"db_root": str(root), "db_root_from": origin, "searchable_files": scanned,
             "registry_records": len(load_registry(root)), "status": "ready"}
        )
    except SearchError as exc:
        report.update({"status": "no database", "reason": str(exc)})
    report["registered_projects"] = [
        {"id": p["id"], "found": native_path(p["path"]).is_dir()} for p in registered_projects(config)
    ]
    report["workspaces"] = [
        {"id": w["id"], "path": w["path"], "found": native_path(w["path"]).is_dir()} for w in configured_workspaces(config)
    ]
    report["engine"] = "built-in lexical search; no server needed; no semantic ranking"
    return report


def run_projects(args: argparse.Namespace, config: dict[str, Any], only: str | None) -> dict[str, Any]:
    try:
        root: Path | None = resolve_db_root(args.db_root, config)[0]
    except SearchError:
        root = None
    return search_projects(
        config, args.queries, only, args.limit, args.files, [root] if root else [], load_glossary(root)
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db-root", help="llm-wiki DB folder; overrides the config.")
    parser.add_argument("--config", help="Config file; default ~/.rch/search.json.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="Show which DB, projects and engine would be used.")
    db = commands.add_parser("db", help="Search the llm-wiki DB.")
    db.add_argument("queries", nargs="+", help="One or more wordings of the same question.")
    db.add_argument("--deep", action="store_true", help="15 candidates plus linked wiki pages.")
    db.add_argument("--sources", action="store_true", help="Also search parsed full text (evidence checks).")
    db.add_argument("--limit", type=int)
    projects = commands.add_parser("projects", help="Search registered projects and research workspaces.")
    projects.add_argument("queries", nargs="+")
    projects.add_argument("--id", help="One registered project or workspace ID.")
    projects.add_argument("--files", action="store_true", help="Also match names of .docx/.pdf/.pptx/.xlsx files.")
    projects.add_argument("--limit", type=int)
    both = commands.add_parser("all", help="DB and projects in one call; add --web for external search.")
    both.add_argument("queries", nargs="+")
    both.add_argument("--web", action="store_true")
    both.add_argument("--deep", action="store_true")
    both.add_argument("--files", action="store_true")
    both.add_argument("--since", type=int)
    both.add_argument("--limit", type=int)
    web = commands.add_parser("web", help="Search scholarly APIs. Use only when external search was requested.")
    web.add_argument("queries", nargs="+")
    web.add_argument("--providers", default="openalex,crossref,eric", help=",".join(WEB_SOURCES))
    web.add_argument("--limit", type=int, default=5)
    web.add_argument("--since", type=int, help="Earliest publication year.")
    register = commands.add_parser("register-project", help="Allow project search to read one project folder.")
    register.add_argument("--id", required=True)
    register.add_argument("--path", required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        config_file = config_path(args.config)
        config = load_config(config_file)
        if args.command == "doctor":
            output = doctor(config_file, config, args.db_root)
        elif args.command == "db":
            root, _origin = resolve_db_root(args.db_root, config)
            output = search_db(root, args.queries, args.deep, args.sources, args.limit)
        elif args.command == "projects":
            output = run_projects(args, config, args.id)
        elif args.command == "all":
            root, _origin = resolve_db_root(args.db_root, config)
            output = {"DB": search_db(root, args.queries, args.deep, False, args.limit)}
            output["PROJECT"] = run_projects(args, config, None)
            if args.web:
                output["WEB"] = search_web(args.queries, ["crossref", "eric", "openalex"], 5, args.since, load_registry(root))
        elif args.command == "web":
            try:
                root, _origin = resolve_db_root(args.db_root, config)
                registry = load_registry(root)
            except SearchError:
                registry = {}
            names = [n.strip() for n in args.providers.split(",") if n.strip()]
            output = search_web(args.queries, names, max(1, min(args.limit, 25)), args.since, registry)
            if not registry:
                output["notes"].append("No DB registry available, so 'already_in_db' is unchecked.")
        else:
            try:
                root = resolve_db_root(args.db_root, config)[0]
            except SearchError:
                root = None
            output = register_project(config_file, args.id, args.path, root)
        print(json.dumps(output, indent=2, ensure_ascii=False))
        return 0
    except SearchError as exc:
        print(f"db_research: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
