import httpx

from app.services.literature.base import CandidateStudy

OPENALEX_WORKS = "https://api.openalex.org/works"


def _reconstruct_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    if not inverted_index:
        return ""
    words: dict[int, str] = {}
    for word, positions in inverted_index.items():
        for pos in positions:
            words[pos] = word
    return " ".join(words[i] for i in sorted(words))


async def search_openalex(
    client: httpx.AsyncClient, query: str, limit: int = 5
) -> list[CandidateStudy]:
    params = {
        "search": query,
        "per-page": limit,
        "filter": "type:article|review",
        "select": "id,doi,title,publication_year,cited_by_count,open_access,primary_location,authorships,abstract_inverted_index,type",
    }
    resp = await client.get(
        OPENALEX_WORKS,
        params=params,
        headers={"User-Agent": "KinoBodyLLM/0.1 (mailto:research@kinobody-llm.local)"},
        timeout=15.0,
    )
    resp.raise_for_status()
    works = resp.json().get("results", [])

    results: list[CandidateStudy] = []
    for idx, work in enumerate(works):
        title = (work.get("title") or "").strip()
        if not title:
            continue
        raw_doi = work.get("doi") or ""
        doi = raw_doi.replace("https://doi.org/", "").strip() or None

        authorships = work.get("authorships") or []
        authors = ", ".join(
            a.get("author", {}).get("display_name", "")
            for a in authorships[:4]
            if a.get("author", {}).get("display_name")
        )
        primary_loc = work.get("primary_location") or {}
        source_info = primary_loc.get("source") or {}
        journal = source_info.get("display_name") or ""
        oa = work.get("open_access") or {}
        url = oa.get("oa_url") or (f"https://doi.org/{doi}" if doi else work.get("id", ""))

        results.append(
            CandidateStudy(
                temp_id=f"oa_{idx}_{work.get('publication_year', '')}",
                doi=doi,
                title=title,
                authors=authors,
                year=work.get("publication_year"),
                journal=journal,
                study_type=str(work.get("type") or "article"),
                sample_size=None,
                citation_count=work.get("cited_by_count"),
                abstract=_reconstruct_abstract(work.get("abstract_inverted_index"))[:2000],
                url=url,
                is_open_access=bool(oa.get("is_oa")),
                source="openalex",
            )
        )
    return results
