import sys
from app.config import Settings
from app.enums import ReviewState, Severity
from app.main import create_app
from fastapi.testclient import TestClient
from scripts import start_real


def test_real_launcher_uses_candidate_and_keeps_thresholds(monkeypatch, tmp_path):
    import uvicorn
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, 'argv', ['start_real.py','--database',str(tmp_path/'db.sqlite'),'--uploads',str(tmp_path/'uploads')])
    monkeypatch.setenv('SMARTLISTING_REVIEW_POLICY','INTERIM')
    monkeypatch.setenv('SMARTLISTING_EXPERIMENTAL_VISION','1')
    monkeypatch.setenv('SMARTLISTING_CLIP_DIR',str(tmp_path/'clip'))
    monkeypatch.setenv('SMARTLISTING_COLOR_CONFIDENCE_THRESHOLD','0.12')
    # The launcher clears stale env vars, so establish the keys as monkeypatch-managed.
    import os
    original=dict(os.environ)
    def capture(*args, **kwargs):
        assert os.getenv("SMARTLISTING_EXPERIMENTAL_VISION")=="1"
        assert os.getenv("SMARTLISTING_CLIP_DIR")==str(tmp_path/"clip")
        settings=Settings()
        assert settings.provider_mode=='REAL'
        assert settings.review_policy.policy_id=='M4-APPROVED-1'
        assert settings.review_policy.policy_status=='M4_APPROVED'
        assert settings.review_policy.route(Severity.NONE,False,n_missing=1)==ReviewState.NEEDS_REVIEW
        assert settings.review_policy.multiple_major_routes_to==ReviewState.HIGH_PRIORITY
        assert settings.type_confidence_threshold==settings.color_confidence_threshold==.70
    monkeypatch.setattr(uvicorn,'run',capture)
    try:start_real.main()
    finally:
        os.environ.clear();os.environ.update(original)


def test_openapi_explains_real_and_parallel_timing():
    with TestClient(create_app(settings=Settings())) as client:
        schema=client.get('/openapi.json').json()
    assert 'REAL or STUB' in schema['paths']['/assess']['post']['summary']
    desc=schema['components']['schemas']['ExecutionInfo']['properties']['duration_ms']['description']
    assert 'concurrently' in desc and 'not a sum' in desc
