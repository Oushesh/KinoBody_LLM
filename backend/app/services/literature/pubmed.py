import xml.etree.ElementTree as ET

import httpx

from app.config import get_settings
from app.services.literature.base import CandidateStudy

PUBMED_ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
PUBMED_EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"


async def search_pubmed(
    client: httpx.AsyncClient, query: str, limit: int = 5
) -> list[CandidateStudy]:
    settings = get_settings()
    params: dict[str, str | int] = {
        "db": "pubmed",
        "term": query,
        "retmax": limit,
        "retmode": "json",
        "sort": "relevance",
    }
    if settings.ncbi_api_key:
        params["api_key"] = settings.ncbi_api_key

    resp = await client.get(PUBMED_ESEARCH, params=params, timeout=15.0)
    resp.raise_for_status()
    pmids: list[str] = resp.json().get("esearchresult", {}).get("idlist", [])
    if not pmids:
        return []

    fetch_params: dict[str, str] = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "xml",
    }
    if settings.ncbi_api_key:
        fetch_params["api_key"] = settings.ncbi_api_key

    xml_resp = await client.get(PUBMED_EFETCH, params=fetch_params, timeout=20.0)
    xml_resp.raise_for_status()
    return _parse_pubmed_xml(xml_resp.text)


def _parse_pubmed_xml(xml_text: str) -> list[CandidateStudy]:
    root = ET.fromstring(xml_text)
    results: list[CandidateStudy] = []

    for article in root.findall(".//PubmedArticle"):
        pmid = (article.findtext(".//MedlineCitation/PMID") or "").strip()
        title = "".join(article.find(".//ArticleTitle").itertext()).strip() if article.find(".//ArticleTitle") is not None else ""
        if not title:
            continue

        abstract_parts = [
            "".join(el.itertext()).strip() for el in article.findall(".//Abstract/AbstractText")
        ]
        abstract = " ".join(p for p in abstract_parts if p)

        journal = (article.findtext(".//Journal/Title") or "").strip()
        year_text = (
            article.findtext(".//JournalIssue/PubDate/Year")
            or article.findtext(".//JournalIssue/PubDate/MedlineDate")
            or ""
        )
        year = int(year_text[:4]) if len(year_text) >= 4 and year_text[:4].isdigit() else None

        author_names: list[str] = []
        for author in article.findall(".//AuthorList/Author")[:4]:
            last = author.findtext("LastName") or ""
            initials = author.findtext("Initials") or ""
            if last:
                author_names.append(f"{last} {initials}".strip())
        authors = ", ".join(author_names)

        pub_types = [
            (pt.text or "").strip()
            for pt in article.findall(".//PublicationTypeList/PublicationType")
            if pt.text
        ]
        study_type = ", ".join(pub_types[:2]) if pub_types else "Journal Article"

        doi: str | None = None
        pmc_id: str | None = None
        for aid in article.findall(".//ArticleIdList/ArticleId"):
            id_type = aid.attrib.get("IdType")
            if id_type == "doi" and aid.text:
                doi = aid.text.strip()
            elif id_type == "pmc" and aid.text:
                pmc_id = aid.text.strip()

        results.append(
            CandidateStudy(
                temp_id=f"pmid_{pmid}",
                pmid=pmid or None,
                doi=doi,
                title=title,
                authors=authors,
                year=year,
                journal=journal,
                study_type=study_type,
                sample_size=None,
                citation_count=None,
                abstract=abstract[:2000],
                url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else "",
                is_open_access=bool(pmc_id),
                source="pubmed",
            )
        )
    return results
