from datetime import timedelta
import pytest
from app.enums import AttributeName, DecisionChoice, ReviewState, MismatchStatus
from app.repositories.sqlite_repository import SqliteRepository
from app.services.review_queue import ReviewQueueService
from tests.test_sqlite_repository import mk_listing, mk_assessment, mk_fix, mk_decision, T0


def seed(repo, choice=DecisionChoice.ACCEPT):
    listing=mk_listing('L1')
    before=mk_assessment('L1', flags=())
    fix=mk_fix('S1','L1',proposed='Black cotton shirt',field=AttributeName.COLOR,template_id='COLOR_CONFLICT_REPLACE_V1')
    repo.save_listing_assessment(listing,before,[fix])
    decision=mk_decision(choice=choice)
    repo.save_seller_decision_once(decision)
    return listing


def link(repo, state, lid='L2', complete=True):
    original, before_id, title=repo.reassessment_source('L1','D1')
    after_listing=original.model_copy(update={'listing_id':lid,'seller_title':title})
    after=mk_assessment(lid,state,at=T0+timedelta(minutes=1), flags=())
    if state == ReviewState.READY and complete:
        findings=after.mismatch_report.attributes
        findings[1]=findings[1].model_copy(update={'status':MismatchStatus.MATCH,'text_value':'blue','confidence':.9,'reason_code':'COLOR_MATCH'})
    repo.save_listing_assessment(after_listing,after,[])
    repo.record_reassessment(original,before_id,after_listing,'D1')
    return after_listing


def test_resolution_is_durable_and_original_retained(tmp_path):
    db=tmp_path/'review.db'
    with SqliteRepository(db) as repo:
        original=seed(repo)
        queue=ReviewQueueService(repo)
        assert queue.page().total_matching==1
        assert queue.page(lifecycle='resolved').total_matching==0
        after=link(repo,ReviewState.READY)
        assert queue.page().total_matching==0
        page=queue.page(lifecycle='resolved')
        assert page.total_matching==1
        assert page.resolutions['L1']['corrected_title']==after.seller_title
        assert page.resolutions['L1']['after_score']==100
        assert repo.get_listing('L1').listing==original
        assert repo.get_assessment('L1').review_state==ReviewState.NEEDS_REVIEW
    with SqliteRepository(db) as repo:
        assert ReviewQueueService(repo).page(lifecycle='resolved').total_matching==1
        assert repo.latest_reassessment('L1')[1].listing==after
        assert len(repo.get_seller_decisions('L1'))==1


@pytest.mark.parametrize('state,complete',[(ReviewState.NEEDS_REVIEW,False),(ReviewState.READY,False)])
def test_failed_or_incomplete_recheck_does_not_resolve(tmp_path,state,complete):
    with SqliteRepository(tmp_path/'review.db') as repo:
        seed(repo);link(repo,state,complete=complete)
        assert ReviewQueueService(repo).page(lifecycle='resolved').total_matching==0
        assert any(x.listing.listing_id=='L1' for x in ReviewQueueService(repo).page().items)


def test_ignore_cannot_reassess(tmp_path):
    with SqliteRepository(tmp_path/'review.db') as repo:
        seed(repo,DecisionChoice.IGNORE)
        with pytest.raises(ValueError):repo.reassessment_source('L1','D1')


def test_latest_failure_and_stale_version_not_resolved(tmp_path):
    with SqliteRepository(tmp_path/'review.db') as repo:
        seed(repo);link(repo,ReviewState.READY);link(repo,ReviewState.NEEDS_REVIEW,'L3')
        assert ReviewQueueService(repo).page(lifecycle='resolved').total_matching==0
        corrected=link(repo,ReviewState.READY,'L4')
        assert ReviewQueueService(repo).page(lifecycle='resolved').total_matching==1
        repo.save_listing(corrected.model_copy(update={'seller_title':'Changed title'}))
        assert ReviewQueueService(repo).page(lifecycle='resolved').total_matching==0
