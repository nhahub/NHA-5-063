"""Local REAL-model smoke test of the quality features; uses a temporary SQLite database.
Run from the root with backend/.venv/Scripts/python.exe smoke_quality_features.py.
No CLIP download, model training, or production DB writes.
"""
from datetime import datetime, timezone
from pathlib import Path
import json, os, sys, tempfile

ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'backend'),str(ROOT/'frontend')]
for key in list(os.environ):
    if key.startswith('SMARTLISTING_'):
        del os.environ[key]
os.environ['SMARTLISTING_REVIEW_POLICY']='M4_APPROVED'
os.environ['SMARTLISTING_EXPERIMENTAL_VISION']='0'
os.chdir(ROOT/'backend')
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from smartlisting_ui.api import ApiClient
from smartlisting_ui.models import ListingInfo, parse_assess
from smartlisting_ui.quality import quality_score, reassess_correction, report_bytes, report_html
from smartlisting_ui.seller_guide import recommend, seller_rows, grounded_answer, seller_score
from smartlisting_ui.components import comparison as render_comparison
from smartlisting_ui.conversational_agent import answer_question


def main():
    with tempfile.TemporaryDirectory() as temp:
        settings=Settings(provider_mode='REAL',cv_factory='app.providers.real_cv:M3CVProvider',mode='SQLITE',sqlite_path=str(Path(temp)/'quality.db'),image_upload_root=str(Path(temp)/'images'),cross_master_severity='CRITICAL')
        app=create_app(settings=settings)
        with TestClient(app) as transport:
            client=ApiClient('http://testserver');client._http.close();client._http=transport
            image=ROOT/'backend/tests/real_images/50613.jpg'
            upload=client.upload_image(image.read_bytes(),'image/jpeg')
            body={'listing_id':'LST-QUALITY-SMOKE','product_id':'PRD-QUALITY-SMOKE','seller_title':'Blue shirt','seller_description':'Everyday apparel','seller_category':'apparel','image_path_or_upload_ref':upload['image_path_or_upload_ref']}
            assessed=client.assess(body)
            before=parse_assess(assessed,ListingInfo(body['listing_id'],body['seller_title'],body['seller_description'],body['seller_category']))
            assert not before.has_provider_failure and before.mode=='REAL'
            assert quality_score(before).label=='50', assessed
            assert seller_score(before)['label']=='50/100' and recommend(before).topic=='correction'
            assert any(r.attribute=='Color' and r.status=='MISMATCH' for r in seller_rows(before))
            assert grounded_answer(before,'why')['sentences']
            seller_html=render_comparison(seller_rows(before),[],seller=True)
            assert 'Photo suggests' in seller_html and 'CLIP' not in seller_html
            suggestion=next(s for s in before.suggestions if s.is_replacement)
            answer=answer_question(before,'Why am I seeing this result?')
            assert '50/100' in ' '.join(answer['sentences']) and answer['suggested_title']==suggestion.proposed_text
            assert answer['review_state']==before.review_state and not answer['published']
            assert not answer['llm_used']  # Actual local Ollama is a separate Windows acceptance check.
            decision={'decision_id':'DEC-QUALITY-SMOKE','listing_id':before.listing_id,'suggestion_id':suggestion.suggestion_id,'choice':'ACCEPT','decided_at':datetime.now(timezone.utc).isoformat()}
            saved=client.post_decision(before.listing_id,decision)
            assert saved['persisted'] and not saved['published']
            assert transport.get('/review-queue').json()['total_matching']==1  # Accept alone cannot resolve.
            comparison=reassess_correction(client,before,suggestion)
            assert comparison['before_state']=='NEEDS_REVIEW' and comparison['after_state']=='READY', comparison
            assert comparison['before_score']['lower']==50 and comparison['after_score']['lower']==100
            assert not comparison['after_provider_failure']
            assert transport.get('/review-queue').json()['total_matching']==0
            resolved=transport.get('/review-queue?lifecycle=resolved').json()
            assert resolved['total_matching']==1 and resolved['resolutions'][before.listing_id]['corrected_title']==suggestion.proposed_text
            assert resolved['resolutions'][before.listing_id]['before_lower']==50
            assert resolved['resolutions'][before.listing_id]['after_score']==100
            assert transport.get('/review-queue?lifecycle=all').json()['total_matching']==1
            after_answer=answer_question(before,'Did it improve after correction?',comparison=comparison,effective={suggestion.suggestion_id:'ACCEPTED'})
            assert '50/100' in ' '.join(after_answer['sentences']) and '100/100' in ' '.join(after_answer['sentences'])
            assert not after_answer['published']
            original=client.get_listing(before.listing_id)['listing']
            new=client.get_listing(comparison['new_listing_id'])['listing']
            assert original['seller_title']=='Blue shirt' and new['seller_title']==suggestion.proposed_text
            assert original['image_path_or_upload_ref']==new['image_path_or_upload_ref']
            assert original['product_id']==new['product_id']
            history=client.decisions(before.listing_id)
            assert json.loads(report_bytes(before,history,comparison))['seller_decision_history']==history
            seller_report=report_html(before,history,comparison)
            assert b'Quality report' in seller_report and b'Accepted suggestion:' in seller_report and b'Before and after' in seller_report
            assert b'CLIP' not in seller_report and b'CNN' not in seller_report
            analytics=client.quality_analytics()
            assert analytics['listings_assessed']==2 and analytics['review_states']=={'NEEDS_REVIEW':1,'READY':1},analytics
            assert analytics['recorded_decisions']=={'ACCEPT':1}
        with TestClient(create_app(settings=settings,cv=app.state.cv.provider)) as transport:
            assert transport.get('/quality-analytics').json()==analytics
            assert transport.get('/review-queue').json()['total_matching']==0
            assert transport.get('/review-queue?lifecycle=resolved').json()['total_matching']==1
            from smartlisting_ui.quality import restore_comparison
            reopened=ApiClient('http://testserver'); reopened._http.close(); reopened._http=transport
            assert restore_comparison(reopened,before.listing_id)==comparison
            assert transport.get('/listings/'+comparison['new_listing_id']).status_code==200
            assert transport.get('/listings/'+before.listing_id+'/decisions').json()['effective_status'][suggestion.suggestion_id]=='ACCEPTED'
        print(json.dumps({'comparison':comparison,'analytics':analytics,'storage_reopen':'PASS'},indent=2))
        print('PASS: REAL quality features + contextual assistant smoke test (experimental readers and Ollama disabled).')

if __name__=='__main__':main()
