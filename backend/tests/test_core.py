from app.models.schemas import Rubric7Categories
from app.services.metadata import parse_youtube_id


def test_parse_youtube_id_variants():
    assert parse_youtube_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert parse_youtube_id("https://youtu.be/dQw4w9WgXcQ?t=42") == "dQw4w9WgXcQ"
    assert parse_youtube_id("https://youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert parse_youtube_id("https://vimeo.com/123456") is None


def test_rubric_7_categories_schema_validates():
    rubric = Rubric7Categories.model_validate(
        {
            "evidence_ladder": {
                "tier": "observational_cohort",
                "score": 60,
                "summary": "Large Finnish cohort study.",
            },
            "causality": {
                "status": "correlation_only",
                "overstated_by_video": True,
                "confounder_risk": "high",
                "summary": "Observational correlation framed as causal.",
            },
            "risk_framing": {
                "framing_type": "relative_only_misleading",
                "relative_metric": "40% lower risk",
                "absolute_metric": None,
                "nnt": None,
                "summary": "Only relative risk mentioned.",
            },
            "statistical_power": {
                "rating": "well_powered",
                "sample_size_n": 2315,
                "duration": "20.7 years",
                "summary": "Adequately powered prospective cohort.",
            },
            "outcome_type": {
                "classification": "hard_clinical_outcome",
                "measured_endpoint": "All-cause mortality",
                "summary": "Hard clinical endpoint.",
            },
            "replication": {
                "status": "mixed_or_conflicting",
                "citation_count": 480,
                "citation_context": "Cited widely; lacks large RCT replication.",
                "summary": "Consistent observational cohorts, no large RCT.",
            },
            "raw_data_transparency": {
                "video_cites_specific_study": True,
                "video_shows_data": False,
                "study_open_access": True,
                "summary": "Study cited by name; no raw rates shown on screen.",
            },
        }
    )
    assert rubric.evidence_ladder.tier == "observational_cohort"
    assert rubric.causality.overstated_by_video is True
