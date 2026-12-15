import httpx

from app.config import get_settings
from app.services.literature.base import CandidateStudy

S2_SEARCH = "https://api.semanticscholar.org/graph/v1/paper/search"


async def search_semantic_scholar(
    client: httpx.AsyncClient, query: str, limit: int = 5
) -> list[CandidateStudy]:
    settings = get_settings()
    headers: dict[str, str] = {}
    if settings.semantic_scholar_api_key:
        headers["x-api-key"] = settings.semantic_scholar_api_key

    params = {
        "query": query,
        "limit": limit,
        "fields": "title,year,authors,venue,citationCount,abstract,isOpenAccess,openAccessPdf,externalIds,url,publicationTypes",
    }
    resp = await client.get(S2_SEARCH, params=params, headers=headers, timeout=15.0)
    resp.raise_for_status()
    papers = resp.json().get("data", [])

    results: list[CandidateStudy] = []
    for idx, p in enumerate(papers):
        title = (p.get("title") or "").strip()
        if not title:
            continue
        ext_ids = p.get("externalIds") or {}
        doi = ext_ids.get("DOI")
        pmid = str(ext_ids.get("PubMed")) if ext_ids.get("PubMed") else None
        authors = ", ".join(a.get("name", "") for a in (p.get("authors") or [])[:4] if a.get("name"))
        pub_types = p.get("publicationTypes") or []
        oa_pdf = (p.get("openAccessPdf") or {}).get("url")
        url = oa_pdf or (f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else p.get("url") or "")

        results.append(
            CandidateStudy(
                temp_id=f"s2_{idx}_{p.get('year', '')}",
                pmid=pmid,
                doi=doi,
                title=title,
                authors=authors,
                year=p.get("year"),
                journal=p.get("venue") or "",
                study_type=", ".join(pub_types[:2]) if pub_types else "Research Paper",
                sample_size=None,
                citation_count=p.get("citationCount"),
                abstract=(p.get("abstract") or "")[:2000],
                url=url,
                is_open_access=bool(p.get("isOpenAccess")),
                source="semantic_scholar",
            )
        )
    return results
