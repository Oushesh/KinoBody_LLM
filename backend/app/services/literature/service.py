import asyncio
import logging

import httpx

from app.services.literature.base import CandidateStudy
from app.services.literature.openalex import search_openalex
from app.services.literature.pubmed import search_pubmed
from app.services.literature.semantic_scholar import search_semantic_scholar

logger = logging.getLogger(__name__)


class LiteratureService:
    """Fetches and deduplicates candidate longevity studies across PubMed, OpenAlex, and Semantic Scholar."""

    async def search_for_claim(
        self,
        intervention: str,
        outcome: str,
        claim_text: str,
        cited_study_hint: str = "",
        max_studies: int = 5,
    ) -> list[CandidateStudy]:
        query = self._build_query(intervention, outcome, claim_text, cited_study_hint)

        async with httpx.AsyncClient(follow_redirects=True) as client:
            results = await asyncio.gather(
                search_pubmed(client, query, limit=4),
                search_openalex(client, query, limit=4),
                search_semantic_scholar(client, query, limit=4),
                return_exceptions=True,
            )

        merged: dict[str, CandidateStudy] = {}
        for source_name, batch in zip(["pubmed", "openalex", "semantic_scholar"], results):
            if isinstance(batch, Exception):
                logger.warning("Literature source %s failed gracefully: %s", source_name, batch)
                continue
            for study in batch:
                key = study.dedup_key
                existing = merged.get(key)
                if existing is None:
                    merged[key] = study
                else:
                    # Enrich existing entry with missing metadata (citations, abstract, PMID/DOI)
                    if not existing.abstract and study.abstract:
                        existing.abstract = study.abstract
                    if existing.citation_count is None and study.citation_count is not None:
                        existing.citation_count = study.citation_count
                    if not existing.pmid and study.pmid:
                        existing.pmid = study.pmid
                    if not existing.doi and study.doi:
                        existing.doi = study.doi
                    if study.is_open_access:
                        existing.is_open_access = True

        # Prioritize studies that have abstracts, clinical/meta-analysis labels, and citations
        ranked = sorted(
            merged.values(),
            key=lambda s: (
                1 if s.abstract else 0,
                1 if any(k in s.study_type.lower() for k in ("meta", "randomized", "clinical")) else 0,
                s.citation_count or 0,
            ),
            reverse=True,
        )

        selected = ranked[:max_studies]
        for idx, st in enumerate(selected, start=1):
            st.temp_id = f"S{idx}"
        return selected

    @staticmethod
    def _build_query(
        intervention: str, outcome: str, claim_text: str, cited_study_hint: str
    ) -> str:
        parts = [p.strip() for p in (intervention, outcome) if p and p.strip()]
        if parts:
            base = " ".join(parts)
            if cited_study_hint and len(cited_study_hint.split()) <= 6:
                return f"{base} {cited_study_hint}".strip()
            return base
        return " ".join(claim_text.split()[:12])
