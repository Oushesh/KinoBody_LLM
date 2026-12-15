from dataclasses import dataclass


@dataclass
class CandidateStudy:
    temp_id: str
    title: str
    authors: str
    year: int | None
    journal: str
    study_type: str
    sample_size: int | None
    citation_count: int | None
    abstract: str
    url: str
    is_open_access: bool
    source: str
    pmid: str | None = None
    doi: str | None = None
    nct_id: str | None = None

    @property
    def dedup_key(self) -> str:
        if self.doi:
            return f"doi:{self.doi.lower().strip()}"
        if self.pmid:
            return f"pmid:{self.pmid.strip()}"
        return f"title:{' '.join(self.title.lower().split())[:100]}"
