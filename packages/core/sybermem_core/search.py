from __future__ import annotations

import os
from pathlib import Path
from typing import TypeAlias

from .digest_coverage import digest_coverage_verdict
from .project import resolve_project_root
from .records import RECORD_ID_RE, iter_record_files, parse_project_yaml, parse_record_file, record_ids
from .relation_expansion import expand_typed_relations
from .retrieval import (
    apply_successor_guidance,
    classify_source_kind,
    compact_abstention_row,
    derive_continuity_metadata,
)
from .search_query import CJK_RE, QueryTerms, query_terms, score_row
from .semantic_recall import semantic_scores
from .workspace_search import WorkspaceIndexIncompatibleError, search_workspace, workspace_index_staleness


# E2: opt-in semantic supplement. Off by default so the hot path keeps its current
# token/compute economy; enable per-project via SYBERMEM_SEMANTIC_RECALL=1.
SEMANTIC_RECALL_ENV: str = "SYBERMEM_SEMANTIC_RECALL"
# Cosine floor for a semantic-only supplement. Deliberately high: char n-gram cosine
# is noisy, so only strong lexical/morphological overlap earns a supplemental hit.
SEMANTIC_SIMILARITY_FLOOR: float = 0.30


def _semantic_recall_enabled() -> bool:
    return os.environ.get(SEMANTIC_RECALL_ENV, "") == "1"


SearchValue: TypeAlias = str | float | list[str] | dict[str, float]
SearchRow: TypeAlias = dict[str, SearchValue]


class ProjectRootNotFoundError(RuntimeError):
    """Raised when project-scope search runs outside a SyberMem project root."""

    def __init__(self) -> None:
        super().__init__("No SyberMem project root found.")


# Process-local parsed-record cache: root -> (fingerprint, rows).
# Transparent: results are identical to re-parsing; only avoids redundant work
# within a single process (e.g. search_project + its compact fallback).
_ROW_CACHE: dict[str, tuple[float, list[SearchRow]]] = {}


def _records_fingerprint(root: Path) -> float:
    latest = 0.0
    for subdir in ("changes", "decisions", "requirements", "bugs", "norms", "digests", "theme-digests"):
        record_dir = root / ".sybermem" / subdir
        if not record_dir.is_dir():
            continue
        try:
            latest = max(latest, record_dir.stat().st_mtime)
            for path in record_dir.glob("*.md"):
                latest = max(latest, path.stat().st_mtime)
        except OSError:
            continue
    return latest


def _load_all_rows(root: Path, project_id: str, slug: str) -> list[SearchRow]:
    """Return freshly-copied parsed record rows, reusing a cached parse when unchanged.

    Callers mutate the returned rows (score/matched_fields), so we always hand out
    shallow copies of each row dict. The cache holds pristine parses keyed by the
    record directories' mtime fingerprint, making it transparent to results.
    """
    key = str(root)
    fingerprint = _records_fingerprint(root)
    cached = _ROW_CACHE.get(key)
    if cached is not None and cached[0] == fingerprint:
        pristine = cached[1]
    else:
        pristine = [_search_row(parse_record_file(rf, project_id, slug)) for rf in iter_record_files(root)]
        _ROW_CACHE[key] = (fingerprint, pristine)
    return [dict(row) for row in pristine]


def _with_retrieval_metadata(
    row: SearchRow,
    *,
    match_reason: str,
    related_digest: str = "",
    archived: bool = False,
) -> SearchRow:
    enriched = dict(row)
    metadata = derive_continuity_metadata(row, match_reason=match_reason, related_digest=related_digest, archived=archived)
    enriched["source_kind"] = metadata["source_kind"]
    enriched["authority"] = metadata["authority"]
    enriched["lifecycle"] = metadata["lifecycle"]
    enriched["freshness"] = metadata["freshness"]
    enriched["match_reason"] = metadata["match_reason"]
    enriched["related_digest"] = metadata["related_digest"]
    enriched["conflict_note"] = metadata["conflict_note"]
    enriched["summary"] = metadata["summary"]
    return enriched


def _text(row: SearchRow, key: str) -> str:
    value = row.get(key, "")
    return value if isinstance(value, str) else str(value)


def _score_input(row: SearchRow) -> dict[str, str]:
    return {key: _text(row, key) for key in ("record_id", "title", "content", "topics", "fixes", "implements", "related", "superseded_by", "supersedes", "key_conclusion", "related_files")}


def _apply_overlap_score(row: SearchRow, overlap) -> None:
    row["score"] = overlap.score
    row["matched_fields"] = str(overlap.matched_fields)
    row["matched_fields_detail"] = list(overlap.matched_fields_detail)
    row["score_breakdown"] = overlap.score_breakdown


def _search_row(row: dict[str, str]) -> SearchRow:
    converted: SearchRow = {}
    for key, value in row.items():
        converted[key] = value
    return converted


def _record_keys(row: SearchRow) -> set[str]:
    normalized = _text(row, "path").replace("\\", "/")
    keys = {_text(row, "record_id"), Path(normalized).name}
    if "/.sybermem/" in normalized:
        keys.add(normalized.split("/.sybermem/", 1)[1])
    return {key for key in keys if key}


def _digest_coverage(rows: list[SearchRow]) -> dict[str, str]:
    coverage: dict[str, str] = {}
    for row in rows:
        if classify_source_kind(_text(row, "path"), _text(row, "title"), _text(row, "content")) != "digest":
            continue
        digest_id = _text(row, "record_id")
        in_sources = False
        for line in _text(row, "content").splitlines():
            stripped = line.strip()
            if stripped == "source_records:":
                in_sources = True
                continue
            if in_sources and stripped.startswith("-"):
                coverage[stripped.lstrip("- ").strip()] = digest_id
                continue
            if in_sources and stripped and not line.startswith(" "):
                in_sources = False
    return coverage


def _related_digest(row: SearchRow, coverage: dict[str, str]) -> str:
    for key in _record_keys(row):
        if key in coverage:
            return coverage[key]
    return ""


def _archived_record_ids(root: Path) -> set[str]:
    index = root / ".sybermem" / "INDEX.md"
    if not index.is_file():
        return set()
    archived: set[str] = set()
    in_archived = False
    for line in index.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            in_archived = stripped == "## Archived Conclusions"
            continue
        if not in_archived:
            continue
        if stripped.startswith("- [") and "]" in stripped:
            archived.add(stripped.split("[", 1)[1].split("]", 1)[0])
    return archived


def _annotate_conflicts(rows: list[SearchRow]) -> None:
    related_authoritative_ranks: dict[str, int] = {}
    for row in rows:
        if row.get("authority") != "authoritative":
            continue
        for digest_id in _related_digest_ids(row):
            related_authoritative_ranks[digest_id] = max(related_authoritative_ranks.get(digest_id, 0), _created_rank(row))
    for row in rows:
        digest_id = _text(row, "record_id")
        if row.get("source_kind") == "digest" and related_authoritative_ranks.get(digest_id, 0) > _created_rank(row):
            row["freshness"] = "stale"
            row["conflict_note"] = "historical digest; newer authoritative record exists"
    equal_strength: dict[tuple[str, str, str, int], int] = {}
    for row in rows:
        if _text(row, "authority") != "authoritative" or _text(row, "freshness") != "current":
            continue
        key = (_text(row, "authority"), _text(row, "freshness"), str(row.get("score", "")), _created_rank(row))
        equal_strength[key] = equal_strength.get(key, 0) + 1
    for row in rows:
        key = (_text(row, "authority"), _text(row, "freshness"), str(row.get("score", "")), _created_rank(row))
        if equal_strength.get(key, 0) > 1 and not row.get("conflict_note"):
            row["freshness"] = "conflicted"
            row["conflict_note"] = "parallel authoritative records match; review before relying on either"


def _annotate_digest_coverage(root: Path, rows: list[SearchRow]) -> None:
    """Mechanically flag digests whose declared source records have changed (E3).

    Only digests carrying a `coverage_hash` are checkable; legacy digests without it
    are left untouched (verdict "unknown"). A stale digest is marked historical so
    recall stops treating a drifted summary as current authoritative context.
    """
    for row in rows:
        if row.get("source_kind") != "digest":
            continue
        verdict = digest_coverage_verdict(root, _text(row, "content"))
        if verdict == "stale":
            row["freshness"] = "stale"
            if not row.get("conflict_note"):
                row["conflict_note"] = "digest source records changed after this digest was written; regenerate before relying on it"


def _match_type(row: SearchRow, terms: QueryTerms) -> str:
    record_id = _text(row, "record_id").lower()
    if record_id and record_id in terms.ascii:
        return "record-id"
    relation_text = f"{_text(row, 'fixes')} {_text(row, 'implements')} {_text(row, 'related')}".lower()
    if any(target in terms.ascii for target in record_ids(relation_text)):
        return "relation"
    topics = _text(row, "topics").lower()
    if any(term in topics for term in terms.all):
        return "topic"
    return "keyword"


def _created_rank(row: SearchRow) -> int:
    created = _text(row, "created_at")
    return int(created.replace("-", "")) if created else 0


def _related_digest_ids(row: SearchRow) -> set[str]:
    ids = {value for value in (_text(row, "related_digest"),) if value}
    for field in ("fixes", "implements", "related"):
        ids.update(part for part in _text(row, field).replace(",", " ").split() if part.startswith("digest-"))
    return ids


def _compact_match_allowed(row: SearchRow) -> bool:
    if row.get("exact_match") or row.get("match") in {"record-id", "relation", "semantic"}:
        return True
    return float(row.get("score", 0.0)) >= 5 and int(_text(row, "matched_fields") or "0") >= 2


def _exact_match(row: SearchRow, field: str, score: float) -> None:
    row["exact_match"] = field
    row["score"] = score
    row["matched_fields"] = "1"
    row["matched_fields_detail"] = [field]
    row["score_breakdown"] = {field: score}


def _promote_unique_topics(query: str, rows: list[SearchRow]) -> None:
    candidates: dict[str, list[SearchRow]] = {}
    for row in rows:
        if row.get("match") != "topic" or row.get("authority") != "authoritative" or row.get("freshness") != "current":
            continue
        for topic in set(_text(row, "topics").split(",")):
            if len(topic) >= 4 and topic in query and CJK_RE.fullmatch(topic):
                candidates.setdefault(topic, []).append(row)
    for matches in candidates.values():
        if len(matches) == 1:
            row = matches[0]
            if not _compact_match_allowed(row) or not _is_high_signal(row):
                _exact_match(row, "topic", max(float(row["score"]), HIGH_SIGNAL_SCORE_FLOOR))


def _add_semantic_supplement(query: str, lexical_rows: list[SearchRow]) -> list[SearchRow]:
    """Append semantic-only recall candidates lexical scoring missed (E2, opt-in).

    Char n-gram cosine recovers synonym-ish / rephrased / typo'd hits. Supplements are
    tagged match="semantic" with a bounded score kept below the high-signal floor, so
    they surface in explicit search but never auto-inject on the recall hot path.
    """
    root = resolve_project_root()
    if root is None:
        return lexical_rows
    meta = parse_project_yaml(root)
    project_id = meta.get("project_id", "")
    slug = meta.get("slug", root.name)
    all_rows = _load_all_rows(root, project_id, slug)
    scored = semantic_scores(query, [{"title": _text(r, "title"), "topics": _text(r, "topics"), "content": _text(r, "content")} for r in all_rows])
    if not scored:
        return lexical_rows
    seen = {_text(row, "record_id") for row in lexical_rows}
    digest_coverage = _digest_coverage(all_rows)
    archived_ids = _archived_record_ids(root)
    supplemented = list(lexical_rows)
    for index, similarity in scored:
        if similarity < SEMANTIC_SIMILARITY_FLOOR:
            break  # scored is descending; nothing further can clear the floor
        row = all_rows[index]
        record_id = _text(row, "record_id")
        if record_id in seen:
            continue
        # Map similarity in [floor, 1] to a bounded score in [5, 10) — admitted by the
        # compact gate but always below the high-signal floor (12), so never auto-injected.
        row["score"] = round(5.0 + 5.0 * min(similarity, 0.99), 3)
        row["matched_fields"] = "2"
        enriched = _with_retrieval_metadata(row, match_reason="semantic", related_digest=_related_digest(row, digest_coverage), archived=record_id in archived_ids)
        enriched["match"] = "semantic"
        supplemented.append(enriched)
        seen.add(record_id)
    return supplemented


# High-signal recall gate (E1). Automatic prompt-time injection is far more costly in
# trust than a missed hint: a wrong hint pollutes the agent's context, a missing hint
# costs nothing. So the hot-path hook injects ONLY strong matches — exact record-id,
# an explicit relation match, or a lexical score clearly above the compact floor.
# Bare keyword overlap, however current/authoritative, stays silent on the hook path;
# explicit `/sybermem-search` still surfaces it.
HIGH_SIGNAL_SCORE: TypeAlias = float
HIGH_SIGNAL_SCORE_FLOOR: HIGH_SIGNAL_SCORE = 12.0


def _is_high_signal(row: SearchRow) -> bool:
    match = _text(row, "match")
    if match in {"record-id", "relation"}:
        return True
    score = float(row.get("score", 0.0) or 0.0)
    return score >= HIGH_SIGNAL_SCORE_FLOOR


def high_signal_recall_hints(query: str, limit: int = 3) -> tuple[list[SearchRow], str]:
    """Return only high-signal recall rows for automatic prompt injection (E1).

    Returns (rows, abstention_reason). When rows is empty, abstention_reason explains
    why in one bounded phrase for local debug logging; it is never injected into the
    prompt. Current non-evidence relation expansions may follow qualifying seed rows.
    """
    try:
        candidates = search_project(query, automatic=True)
    except ProjectRootNotFoundError:
        return [], "no candidate records matched the prompt"
    rows = _compact_rows(query, candidates, limit, include_abstention=True)
    if rows and _text(rows[0], "result") == "no_reliable_recall":
        return [], _text(rows[0], "reason")
    high_signal = [row for row in rows if _is_high_signal(row) and _text(row, "freshness") in {"current", "conflicted"}]
    if high_signal:
        seed_ids = {_text(row, "record_id") for row in high_signal if _text(row, "match") in {"record-id", "relation"}}
        expanded: list[SearchRow] = []
        expanded_seeds: set[str] = set()
        for row in candidates:
            seed_id = _text(row, "expanded_from")
            if (
                _text(row, "match") != "relation-expanded"
                or seed_id not in seed_ids
                or seed_id in expanded_seeds
                or _text(row, "authority") == "evidence"
                or _text(row, "freshness") not in {"current", "conflicted"}
            ):
                continue
            expanded.append(row)
            expanded_seeds.add(seed_id)
            if len(expanded) == 2:
                break
        return [*high_signal, *expanded][:limit], ""
    if rows:
        return [], "matched rows were keyword-only and below the high-signal floor"
    return [], "no candidate records matched the prompt"


def search_project(query: str, *, automatic: bool = False) -> list[SearchRow]:
    root = resolve_project_root()
    if root is None:
        raise ProjectRootNotFoundError()
    meta = parse_project_yaml(root)
    project_id = meta.get("project_id", "")
    slug = meta.get("slug", root.name)
    results: list[SearchRow] = []
    q = query.strip().lower()
    terms = query_terms(query)
    id_query = RECORD_ID_RE.fullmatch(q)
    id_prompt = bool(RECORD_ID_RE.search(q))
    all_rows = _load_all_rows(root, project_id, slug)
    digest_coverage = _digest_coverage(all_rows)
    archived_ids = _archived_record_ids(root)
    guidance_rows = [_with_retrieval_metadata(row, match_reason="", related_digest=_related_digest(row, digest_coverage), archived=_text(row, "record_id") in archived_ids) for row in all_rows]
    exact_title_rows = [
        row for row in all_rows
        if not id_prompt and terms.is_meaningful and q == _text(row, "title").strip().lower()
    ]
    for row in (exact_title_rows or all_rows):
        if not terms.all and _text(row, "record_id").lower() != q:
            continue
        haystack = f"{_text(row, 'record_id')} {_text(row, 'title')} {_text(row, 'content')} {_text(row, 'topics')} {_text(row, 'fixes')} {_text(row, 'implements')} {_text(row, 'related')}".lower()
        if id_query and (q not in haystack or q not in record_ids(haystack)):
            continue
        if q in haystack:
            match = _match_type(row, terms)
            if match == "record-id":
                row["score"] = 100.0
                row["matched_fields"] = "1"
            elif terms.is_meaningful and q == _text(row, "title").strip().lower():
                _exact_match(row, "title", 21.0)
            else:
                row["score"] = 10.0
                row["matched_fields"] = "2"
            enriched = _with_retrieval_metadata(row, match_reason=match, related_digest=_related_digest(row, digest_coverage), archived=_text(row, "record_id") in archived_ids)
            enriched["match"] = match
            results.append(enriched)
            continue
        overlap = score_row(_score_input(row), terms)
        if overlap is not None:
            _apply_overlap_score(row, overlap)
            enriched = _with_retrieval_metadata(row, match_reason=overlap.match, related_digest=_related_digest(row, digest_coverage), archived=_text(row, "record_id") in archived_ids)
            enriched["match"] = overlap.match
            results.append(enriched)
    if id_prompt and any(_text(row, "match") == "record-id" for row in results):
        results = [row for row in results if _text(row, "match") == "record-id"]
    if _semantic_recall_enabled() and not id_prompt:
        results = _add_semantic_supplement(query, results)
    expanded_rows, replaced_ids = expand_typed_relations(all_rows, results)
    if expanded_rows:
        results = [row for row in results if _text(row, "record_id") not in replaced_ids]
        for row in expanded_rows:
            enriched = _with_retrieval_metadata(row, match_reason="relation-expanded", related_digest=_related_digest(row, digest_coverage), archived=_text(row, "record_id") in archived_ids)
            enriched["match"] = "relation-expanded"
            results.append(enriched)
    apply_successor_guidance(results, guidance_rows)
    if terms.cjk:
        _promote_unique_topics(q, results)
    if automatic:
        current = {_text(item, "record_id"): item for item in guidance_rows}
        replacements: dict[str, SearchRow] = {}
        for row in results:
            successor = _text(row, "successor_record")
            if (not successor or successor not in current or _text(row, "lifecycle") != "superseded"
                    or _text(row, "authority") == "evidence" or not _compact_match_allowed(row) or not _is_high_signal(row)):
                continue
            source = _text(row, "record_id")
            replacements[successor] = {**current[successor], "match": "successor", "match_reason": "successor",
                                       "score": row["score"], "matched_fields": "2",
                                       "current_guidance": f"Replaces {source}. Use this record for current guidance."}
        if replacements:
            results = [item for item in results if _text(item, "record_id") not in replacements]
            results.extend(replacements.values())
    _annotate_digest_coverage(root, results)
    _annotate_conflicts(results)
    results.sort(key=_explicit_sort_key)
    return results


def compact_project_search(query: str, limit: int = 3, *, include_abstention: bool = False) -> list[SearchRow]:
    try:
        rows = search_project(query)
    except ProjectRootNotFoundError:
        # Hot-path hook caller: degrade silently when outside a project root.
        return []
    return _compact_rows(query, rows, limit, include_abstention=include_abstention)


def _compact_rows(query: str, rows: list[SearchRow], limit: int, *, include_abstention: bool) -> list[SearchRow]:
    candidates = rows
    rows = [row for row in rows if _text(row, "authority") != "evidence" and _compact_match_allowed(row)]
    has_current = any(_text(row, "freshness") in {"current", "conflicted"} for row in rows)
    if not has_current:
        rows = []
    _annotate_conflicts(rows)
    if not rows and include_abstention and candidates:
        return [compact_abstention_row(query, candidates)]

    rows.sort(key=_compact_sort_key)
    return rows[:limit]


# E5: rank by match *specificity* before freshness/recency. Authority still leads (we
# never float low-trust evidence above authoritative), but among trustworthy hits a
# precisely-matched record (exact id > relation > topic > keyword) must not be buried
# under a newer, generically-matched one. Recency is only the final tiebreak.
_MATCH_SPECIFICITY: dict[str, int] = {"record-id": 0, "successor": 0, "relation": 1, "topic": 2, "keyword": 3}


def _digest_staleness_rank(row: SearchRow) -> int:
    if _text(row, "source_kind") != "digest":
        return 0
    if _text(row, "freshness") == "stale" or _text(row, "lifecycle") == "archived":
        return 1
    return 0


def _compact_sort_key(row: SearchRow) -> tuple[int, int, int, int, int, int]:
    authority_rank = {"authoritative": 0, "summarized": 1, "evidence": 2}.get(_text(row, "authority") or "summarized", 3)
    specificity_rank = _MATCH_SPECIFICITY.get(_text(row, "match"), 4)
    if row.get("exact_match") == "title":
        specificity_rank = 1
    digest_staleness_rank = _digest_staleness_rank(row)
    freshness_rank = {"current": 0, "historical": 1, "stale": 2}.get(_text(row, "freshness") or "historical", 3)
    match_rank = -int(float(row.get("score", 0.0) or 0.0))
    created_rank = -_created_rank(row)
    return (authority_rank, specificity_rank, digest_staleness_rank, freshness_rank, match_rank, created_rank)


# Explicit `sybermem search` sort: unlike compact recall (which leads with trust so a
# wrong hint never outranks an authoritative one on the hot path), user-facing search
# should surface the most *relevant* record first. Rank by raw score, then match
# specificity (exact id > relation > topic > keyword), then recency as the tiebreak.
def _explicit_sort_key(row: SearchRow) -> tuple[int, float, int, int]:
    expansion_rank = 1 if _text(row, "match") == "relation-expanded" else 0
    score_rank = -float(row.get("score", 0.0) or 0.0)
    specificity_rank = _MATCH_SPECIFICITY.get(_text(row, "match"), 4)
    created_rank = -_created_rank(row)
    return (expansion_rank, score_rank, specificity_rank, created_rank)
