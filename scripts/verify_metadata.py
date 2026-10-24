"""Crossref comparison and a mandatory independent publisher-page check.

Never overwrites bibliographic fields or grants a locked state. Network failures
are evidence of an incomplete check, not successful verification.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import unicodedata
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

from llm_wiki_common import utc_now

CITATION_FIELDS = ("source_type", "source_title", "volume", "issue", "pages", "article_number", "publisher")
STAGES = {"online_first", "version_of_record", "in_press", "book", "chapter", "conference", "unknown"}
ENDPOINT_DEFAULTS = {"CROSSREF_BASE_URL": "https://api.crossref.org", "OPENALEX_BASE_URL": "https://api.openalex.org", "CROSSREF_MAILTO": ""}


def endpoint_config(root: Path | None = None) -> dict[str, str]:
    """Process environment > root .env > public defaults; no shell evaluation."""
    values = dict(ENDPOINT_DEFAULTS)
    env_path = (root or Path.cwd()) / ".env"
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.strip().removeprefix("export ").partition("=")
            key, value = key.strip(), value.strip()
            if not sep or key not in values:
                continue
            if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
                value = value[1:-1]
            else:
                value = value.partition(" #")[0].strip()
            values[key] = value
    for key in values:
        if key in os.environ:
            values[key] = os.environ[key]
    for key in ("CROSSREF_BASE_URL", "OPENALEX_BASE_URL"):
        parsed = urlparse(values[key])
        if parsed.scheme != "https" or not parsed.hostname or parsed.query or parsed.fragment or parsed.username or parsed.password:
            raise ValueError(f"{key} must be an HTTPS API base URL without credentials/query/fragment")
        values[key] = values[key].rstrip("/")
    return values


def normalized(value: object) -> str:
    text = re.sub(r"<[^>]+>", "", unescape(str(value or "")))
    return "".join(c for c in unicodedata.normalize("NFKD", text).casefold() if c.isalnum())


def normalize_doi(value: object) -> str:
    text = str(value or "").strip()
    text = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", text, flags=re.I)
    return text.casefold().rstrip(".,;")


def metadata_values(data: dict) -> dict:
    info = data.get("citation_info") or {}
    values = {key: data.get(key, "") for key in ("title", "authors", "year", "doi")}
    values["doi"] = normalize_doi(values["doi"])
    values.update({key: data.get(key, info.get(key, "")) for key in CITATION_FIELDS})
    return values


def metadata_digest(data: dict) -> str:
    encoded = json.dumps(metadata_values(data), ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def author_parts(value: str) -> tuple[str, tuple[str, ...]]:
    if "," in value:
        family, given = value.split(",", 1)
    else:
        parts = value.split()
        family, given = (parts[-1], " ".join(parts[:-1])) if parts else ("", "")
    names = tuple(normalized(word) for word in re.findall(r"[^\W\d_]+", given, re.UNICODE))
    return normalized(family), names


def same_authors(left: object, right: object) -> bool:
    if not isinstance(left, list) or not isinstance(right, list) or not left or len(left) != len(right):
        return False
    for a, b in zip(left, right):
        family_a, given_a = author_parts(str(a))
        family_b, given_b = author_parts(str(b))
        if family_a != family_b or len(given_a) != len(given_b):
            return False
        for name_a, name_b in zip(given_a, given_b):
            if name_a != name_b and not (min(len(name_a), len(name_b)) == 1 and name_a[0] == name_b[0]):
                return False
    return True


def crossref_values(work: dict) -> dict:
    def first(key: str) -> str:
        value = work.get(key, [])
        return str(value[0]) if isinstance(value, list) and value else str(value or "") if not isinstance(value, list) else ""

    dates = {key: work[key].get("date-parts", []) for key in ("published-online", "published-print", "published", "issued") if isinstance(work.get(key), dict)}
    published = dates.get("published") or dates.get("issued") or dates.get("published-online") or dates.get("published-print") or []
    return {
        "title": first("title"),
        "authors": [f"{a.get('family', '')}, {a.get('given', '')}".strip(", ") if a.get("family") else a.get("name", "") for a in work.get("author", [])],
        "year": str(published[0][0]) if published and published[0] else "",
        "doi": normalize_doi(work.get("DOI", "")),
        "source_type": {"journal-article": "journal", "book-chapter": "book_chapter", "proceedings-article": "conference", "monograph": "book", "book": "book"}.get(work.get("type"), work.get("type", "")),
        "source_title": first("container-title"),
        "volume": str(work.get("volume", "")), "issue": str(work.get("issue", "")),
        "pages": str(work.get("page", "")), "article_number": str(work.get("article-number", "")),
        "publisher": str(work.get("publisher", "")), "publication_dates": dates,
        "url": work.get("URL", ""), "resource": work.get("resource", {}),
    }


def compare_metadata(local: dict, remote: dict) -> list[dict]:
    differences = []
    for field in ("title", "authors", "year", "doi", *CITATION_FIELDS):
        a, b = local.get(field), remote.get(field)
        if not a and not b:
            continue
        if field == "authors":
            equal = same_authors(a, b)
        elif field == "doi":
            equal = normalize_doi(a) == normalize_doi(b)
        elif field == "article_number":
            equal = str(a or "").strip().casefold() == str(b or "").strip().casefold()
        else:
            equal = normalized(a) == normalized(b)
        if not equal:
            differences.append({"field": field, "local": a, "external": b, "kind": "conflict" if a and b else "missing"})
    return differences


def fetch_crossref(path: str, params: dict | None = None, *, root: Path | None = None) -> tuple[dict, str]:
    params = dict(params or {})
    config = endpoint_config(root)
    contact = config["CROSSREF_MAILTO"]
    if contact:
        params["mailto"] = contact
    url = config["CROSSREF_BASE_URL"] + "/" + path
    if params:
        url += "?" + urlencode(params)
    request = Request(url, headers={"User-Agent": "llm-wiki-metadata/1.0" + (f" (mailto:{contact})" if contact else ""), "Accept": "application/json"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=20) as response:
                payload = json.load(response)
            if not isinstance(payload, dict) or not isinstance(payload.get("message"), dict):
                raise ValueError("Crossref returned an invalid message")
            return payload["message"], url
        except HTTPError as exc:
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("Crossref request failed")


def check_crossref(data: dict, root: Path | None = None) -> dict:
    local = metadata_values(data)
    result = {"checked_at": utc_now(), "provider": "crossref", "status": "unavailable", "query": local}
    try:
        doi = local["doi"]
        if doi:
            work, url = fetch_crossref("works/" + quote(doi, safe=""), root=root)
        else:
            query = " ".join(str(local.get(key) or "") for key in ("title", "year"))
            if local.get("authors"):
                query += " " + str(local["authors"][0])
            response, url = fetch_crossref("works", {"query.bibliographic": query, "rows": 3}, root=root)
            candidates = response.get("items", [])
            matches = [item for item in candidates if normalized(crossref_values(item)["title"]) == normalized(local["title"]) and same_authors(local.get("authors"), crossref_values(item)["authors"])]
            result["candidates"] = [crossref_values(item) for item in candidates]
            if len(matches) != 1:
                result.update({"url": url, "reason": "No unique title-and-author match; publisher identification is required."})
                return result
            work = matches[0]
        remote = crossref_values(work)
        differences = compare_metadata(local, remote)
        for field in ("title", "authors", "year", "doi", "source_title"):
            if not local.get(field) and not remote.get(field):
                differences.append({"field": field, "local": local.get(field), "external": remote.get(field), "kind": "missing"})
        result.update({"url": url, "metadata": remote, "differences": differences,
                       "status": "conflict" if any(d["kind"] == "conflict" for d in differences) else "incomplete" if differences else "match"})
    except (OSError, URLError, ValueError, TypeError, KeyError) as exc:
        result["reason"] = f"{type(exc).__name__}: {exc}"
    return result


def validate_publisher_check(check: object, data: dict) -> dict:
    """Validate browser evidence, without claiming this authenticates a browser run."""
    if not isinstance(check, dict) or check.get("method") not in {"aside", "browser"}:
        raise ValueError("publisher_verification from a browser or the optional aside-browser skill is required")
    if check.get("status") not in {"verified", "conflict", "unavailable"}:
        raise ValueError("publisher_verification.status must be verified, conflict, or unavailable")
    for field in ("url", "checked_at", "notes"):
        if not isinstance(check.get(field), str) or not check[field].strip():
            raise ValueError(f"publisher_verification.{field} is required")
    parsed_url = urlparse(check["url"])
    if parsed_url.scheme != "https" or not parsed_url.hostname:
        raise ValueError("publisher_verification.url must be an HTTPS page URL")
    checked_at = datetime.fromisoformat(check["checked_at"].replace("Z", "+00:00"))
    if checked_at.tzinfo is None or not 0 <= (datetime.now(timezone.utc) - checked_at).total_seconds() <= 7 * 86400:
        raise ValueError("publisher_verification must have a timezone-aware date within the last 7 days")
    result = dict(check)
    if check["status"] != "unavailable":
        if parsed_url.hostname.removeprefix("www.") in {"crossref.org", "api.crossref.org", "search.crossref.org", "openalex.org", "api.openalex.org", "doi.org"}:
            raise ValueError("publisher_verification.url must be the actual publisher page, not an API or DOI resolver")
        if check["method"] == "aside" and not check.get("session_id"):
            raise ValueError("publisher_verification.session_id from the Aside run is required")
        observed = check.get("metadata")
        if not isinstance(observed, dict) or "doi" not in observed or any(not observed.get(key) for key in ("title", "authors", "year", "source_title")):
            raise ValueError("Publisher evidence needs observed title, all authors, year, DOI, and source_title")
        if not isinstance(check.get("evidence"), str) or not check["evidence"].strip():
            raise ValueError("publisher_verification.evidence must quote the publisher page")
        if check.get("publication_stage") not in STAGES or not check.get("publication_note"):
            raise ValueError("Publisher evidence needs publication_stage and a publication_note explaining its basis")
        differences = compare_metadata(metadata_values(data), metadata_values(observed))
        result["differences"] = differences
        if differences:
            result["status"] = "conflict"
    return result


def verification_result(data: dict, publisher: dict | None = None, *, root: Path | None = None) -> dict:
    crossref = check_crossref(data, root=root)
    verified = crossref["status"] == "match" and publisher is not None and publisher["status"] == "verified"
    return {"policy_version": 1, "checked_at": utc_now(), "metadata_digest": metadata_digest(data),
            "status": "verified" if verified else "needs_review" if publisher else "pending_publisher",
            "crossref": crossref, "publisher": publisher or {"method": "browser", "status": "pending"}}


def save_report(root: Path, record_id: str, result: dict) -> str:
    # Record IDs are data, never filesystem paths.
    token = hashlib.sha256(record_id.encode()).hexdigest()[:20]
    directory = root / "qc" / "metadata" / token
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ".json")
    path.write_text(json.dumps({"record_id": record_id, **result}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return str(path.relative_to(root))
