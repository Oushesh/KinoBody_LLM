from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import Rubric7Categories
from app.services.llm.grader import GradedClaimItem
from app.services.metadata import parse_youtube_id
from app.services.pipeline import _compute_summary_flags


def _sample_rubric_dict() -> dict:
    return {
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


def test_parse_youtube_id_variants():
    assert parse_youtube_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert parse_youtube_id("https://youtu.be/dQw4w9WgXcQ?t=42") == "dQw4w9WgXcQ"
    assert parse_youtube_id("https://youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert parse_youtube_id("https://vimeo.com/123456") is None


def test_rubric_7_categories_schema_validates():
    rubric = Rubric7Categories.model_validate(_sample_rubric_dict())
    assert rubric.evidence_ladder.tier == "observational_cohort"
    assert rubric.causality.overstated_by_video is True


def test_summary_flags_detects_relative_risk_and_causality():
    rubric = Rubric7Categories.model_validate(_sample_rubric_dict())
    graded = GradedClaimItem(
        claim_index=0,
        verdict="overstated",
        evidence_score=60,
        creator_accuracy_score=40,
        overall_explanation="Observational study presented as causal.",
        rubric_7_categories=rubric,
        used_studies=[],
    )
    flags = _compute_summary_flags([graded])
    assert any("Relative Risk" in f for f in flags)
    assert any("correlation as causation" in f for f in flags)


def test_api_health_and_error_handlers():
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        data = health.json()
        assert data["status"] == "ok"
        assert data["database_url_kind"] == "sqlite"

        videos = client.get("/api/videos")
        assert videos.status_code == 200
        assert isinstance(videos.json(), list)

        bad_url = client.post("/api/videos", json={"url": "not-a-valid-url"})
        assert bad_url.status_code == 400
        assert bad_url.json()["code"] == "INVALID_VIDEO_URL"

        missing = client.get("/api/videos/does-not-exist")
        assert missing.status_code == 404
        assert missing.json()["code"] == "VIDEO_NOT_FOUND"
