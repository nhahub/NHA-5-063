"""Actual HTTP smoke using the shipped frontend ApiClient and presenters.
No Streamlit required. Uses disposable database/uploads and the frozen M3 model.
The screenshot crop is not the original image; this is functional QA, not accuracy.
"""
import argparse,json,subprocess,sys,tempfile,time,socket
from pathlib import Path
from datetime import datetime,timezone
from dataclasses import asdict
from PIL import Image, ImageEnhance, ImageFilter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'frontend'))
from smartlisting_ui.api import ApiClient,ApiError
from smartlisting_ui.models import ListingInfo,parse_assess,parse_listing
from smartlisting_ui.presenters import comparison_rows, outcome, finding_notes, review_chips
TITLE="Oversize Men's Black Relaxed Fit Round Neck Short Sleeve Casual Everyday T-Shirt"

def run():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix='smartlisting-smoke-') as d:
        tmp=Path(d); log=tmp/'server.log'
        client=ApiClient(f'http://127.0.0.1:{port}')
        args=[sys.executable,str(ROOT/'backend/scripts/start_real.py'),'--port',str(port),'--database',str(tmp/'smoke.db'),'--uploads',str(tmp/'uploads')]
        proc=None
        def launch():
            with log.open('a',encoding='utf8') as f:
                proc=subprocess.Popen(args,cwd=ROOT/'backend',stdout=f,stderr=subprocess.STDOUT)
            for _ in range(120):
                if proc.poll() is not None:raise RuntimeError(log.read_text())
                try:
                    h=client.health()
                    assert h['mode']=='REAL' and h['storage']['durable']
                    assert all(p['available'] and not p['is_stub'] for p in h['providers'].values())
                    return proc,h
                except ApiError:time.sleep(.25)
            proc.terminate();proc.wait(timeout=15);raise RuntimeError('Server failed to become ready: '+log.read_text())
        def stop():
            if proc is not None and proc.poll() is None:
                proc.terminate();proc.wait(timeout=20)
        out={'purpose':'real HTTP integration smoke; screenshot crop and bundled demo images; not independent metrics','cases':[]}
        try:
            proc,h=launch();out['health']=h
            crop=ROOT/'backend/evidence/frontend_integration/rowan_screenshot_product_crop.jpg'
            bag=ROOT/'frontend/assets/samples/21954.jpg'
            flip=ROOT/'frontend/assets/samples/3821.jpg'
            cases=[('tee-match',crop,TITLE,'apparel','apparel','black'),('tee-color-conflict',crop,'Men Red T-Shirt','apparel','apparel','red'),('tee-type-conflict',crop,'Black handbag',None,'accessories','black'),('tee-ambiguous',crop,'Black T-shirt and handbag',None,None,'black'),('bag',bag,'Fossil Women White Handbag','accessories','accessories','white'),('flip-flop',flip,'Crocs Men Red Flip Flops','footwear','footwear','red'),('bag-match',bag,'Fossil Women Black Handbag','accessories','accessories','black')]
            darkened=tmp/'darkened.jpg'; blurred=tmp/'blurred.jpg'
            with Image.open(crop) as im:
                ImageEnhance.Brightness(im.convert('RGB')).enhance(.25).save(darkened,quality=95)
                im.convert('RGB').filter(ImageFilter.GaussianBlur(12)).save(blurred,quality=95)
            cases += [('darkened-tee',darkened,'Men Red T-Shirt',None,'apparel','red'),
                      ('blurred-tee',blurred,'Men Red T-Shirt',None,'apparel','red')]
            decision=None
            for lid,image,title,cat,expected_type,expected_color in cases:
                ref=client.upload_image(image.read_bytes(),'image/jpeg')['image_path_or_upload_ref']
                body={'listing_id':lid,'product_id':lid,'seller_title':title,'seller_category':cat,'seller_description':None,'image_path_or_upload_ref':ref}
                data=client.assess(body);assert data['mode']=='REAL' and not data['provider_issues'],data
                assert all(v['status']=='OK' and not v['is_stub'] for v in data['provider_status'].values())
                assert data['text_claims']['claimed_type']==expected_type,(lid,data['text_claims'])
                assert data['text_claims']['claimed_color']==expected_color,(lid,data['text_claims'])
                assert all(title[s['start']:s['end']]==s['text'] for s in data['text_claims']['source_spans'])
                view=parse_assess(data,ListingInfo(lid,title,category=cat));rows=comparison_rows(view)
                stored=client.get_listing(lid);reopened=parse_listing(stored)
                assert reopened and comparison_rows(reopened)==rows
                finding=data['mismatch_report']['attributes'][0]
                if expected_type is not None:assert finding['reason_code']!='TEXT_CLAIM_UNCERTAIN'
                else:
                    assert finding['reason_code']=='TEXT_CLAIM_UNCERTAIN' and finding['status']=='UNDETERMINED'
                    if finding['image_value'] is not None:assert rows[0].image.text!='Unavailable'
                if lid in {'tee-match','tee-color-conflict','tee-type-conflict','bag','bag-match'}:
                    statuses=[f['status'] for f in data['mismatch_report']['attributes']]
                    expected={'tee-match':['MATCH','MATCH'],'tee-color-conflict':['MATCH','MISMATCH'],'tee-type-conflict':['MISMATCH','MATCH'],'bag':['MATCH','MISMATCH'],'bag-match':['MATCH','MATCH']}[lid]
                    assert statuses==expected,(lid,statuses)
                if lid in {'tee-match','tee-color-conflict'}:
                    assert 'IMAGE_LOW_BRIGHTNESS' not in view.evidence_flags, view.evidence_flags
                    assert 'IMAGE_DARK_FOREGROUND_RECHECK_PASSED' in view.evidence_flags
                    if lid=='tee-match': assert view.review_state=='READY' and not data['suggested_fixes']
                    else: assert any(f['proposed_text']=='Men Black T-Shirt' for f in data['suggested_fixes']), data['suggestion_skipped']
                assert view.policy_status=='M4_APPROVED' and data['policy']['policy_id']=='M4-APPROVED-1'
                assert any(c.value=='M4 approved' for c in review_chips(view))
                if lid=='bag-match':assert view.review_state=='READY'
                if lid in {'darkened-tee','blurred-tee'}:
                    expected_flag='IMAGE_LOW_BRIGHTNESS' if lid=='darkened-tee' else 'IMAGE_BLUR'
                    assert expected_flag in view.evidence_flags, (lid,view.evidence_flags)
                    assert 'IMAGE_DARK_FOREGROUND_RECHECK_PASSED' not in view.evidence_flags
                    assert view.review_state!='READY' and not data['suggested_fixes'], (lid,data['suggested_fixes'])
                if data['suggested_fixes'] and decision is None:
                    sid=data['suggested_fixes'][0]['suggestion_id']
                    decision=(lid,sid)
                    response=client.post_decision(lid,{'decision_id':'smoke-accept','listing_id':lid,'suggestion_id':sid,'choice':'ACCEPT','edited_text':None,'decided_at':datetime.now(timezone.utc).isoformat()})
                    assert response['persisted'] and not response['published'] and response['suggestion_status']=='ACCEPTED'
                    out['seller_decision']=response
                out['cases'].append({'id':lid,'image':image.name,'title':title,'visual_evidence':data['visual_evidence'],'text_claims':data['text_claims'],'findings':data['mismatch_report']['attributes'],'review_state':view.review_state,'ui_rows':[asdict(r) for r in rows],'ui_outcome':asdict(outcome(view)),'ui_notes':[asdict(n) for n in finding_notes(view)],'ui_chips':[asdict(n) for n in review_chips(view)],'evidence_flags':list(view.evidence_flags),'stored_readback':'PASS','provider_status':data['provider_status'],'policy':data['policy'],'suggested_fixes':data['suggested_fixes'],'suggestion_skipped':data['suggestion_skipped']})
            assert decision is not None,'No actionable suggestion in smoke set'
            q=client.review_queue(state=None,sort='priority',limit=50,offset=0)
            queue_ids={x['listing']['listing_id'] for x in q['items']}
            assert queue_ids=={x['id'] for x in out['cases'] if x['review_state'] in {'NEEDS_REVIEW','HIGH_PRIORITY'}}
            out['queue_ids']=sorted(queue_ids)
            stop();proc,h=launch()
            lid,sid=decision
            assert client.decisions(lid)['effective_status'][sid]=='ACCEPTED'
            assert all(client.get_listing(c['id'])['listing']['listing_id']==c['id'] for c in out['cases'])
            out['restart_readback']='PASS';out['status']='PASS';return out
        finally:
            stop();client.close()

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path);args=ap.parse_args()
    data=run();s=json.dumps(data,ensure_ascii=False,indent=2)
    if args.output:args.output.write_text(s+'\n',encoding='utf-8')
    for c in data['cases']:
        v=c['visual_evidence'];print(c['id'], v['predicted_type'],v['type_confidence'],v['predicted_color'],v['color_confidence'],[(f['status'],f['reason_code']) for f in c['findings']],c['review_state'])
    print('HTTP integration, queue, seller decision and restart:',data['status'])
