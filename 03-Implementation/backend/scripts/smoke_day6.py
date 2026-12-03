"""Start real Uvicorn twice, exercise actual HTTP and SQLite persistence.
No model inference: image evidence is explicitly synthetic MockCV fixtures.
Portable Python; no curl, shell syntax, network services or user DB writes.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import socket
import sqlite3
from contextlib import closing
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.repositories.sqlite_repository import SqliteRepository

CASES = [
    ('clean', 'DEMO-LST-001', 'Blue shirt', 'MATCH', 'MATCH', 'READY'),
    ('category_mismatch', 'DEMO-LST-003', 'Blue sneakers', 'MISMATCH', 'MATCH', 'NEEDS_REVIEW'),
    ('color_mismatch', 'DEMO-LST-002', '  Red   shirt  ', 'MATCH', 'MISMATCH', 'NEEDS_REVIEW'),
    ('missing_color', 'DEMO-LST-004', 'Summer dress', 'MATCH', 'MISSING', 'READY'),
    ('low_confidence', 'DEMO-LST-005', 'Blue dress', 'UNDETERMINED', 'UNDETERMINED', 'NEEDS_REVIEW'),
    ('ambiguous_color', 'DEMO-LST-006', 'Red Blue shirt', 'MATCH', 'UNDETERMINED', 'NEEDS_REVIEW'),
    ('unmapped_visual_type', 'DEMO-UNSUPPORTED-TYPE', 'Blue shirt', 'UNDETERMINED', 'MATCH', 'NEEDS_REVIEW'),
    ('unknown_text_type', 'DEMO-LST-010', 'Blue spaceship', 'UNDETERMINED', 'MATCH', 'NEEDS_REVIEW'),
    ('ambiguous_mapping', 'DEMO-LST-013', 'White T-shirt', 'UNDETERMINED', 'MATCH', 'NEEDS_REVIEW'),
    ('cv_provider_exception', 'DEMO-FAIL-CV', 'Blue shirt', 'UNDETERMINED', 'UNDETERMINED', 'NEEDS_REVIEW'),
    ('cv_invalid_output', 'DEMO-MALFORMED-CV', 'Blue shirt', 'UNDETERMINED', 'UNDETERMINED', 'NEEDS_REVIEW'),
    ('cv_unavailable_attribute', 'DEMO-UNKNOWN-CV', 'Blue shirt', 'UNDETERMINED', 'UNDETERMINED', 'NEEDS_REVIEW'),
    ('arabic_title', 'DEMO-AR-002', '  فُسْتَان أَحْمَر  ', 'MATCH', 'MISMATCH', 'NEEDS_REVIEW'),
    ('mixed_language_title', 'DEMO-AR-001', 'فستان Red', 'MATCH', 'MISMATCH', 'NEEDS_REVIEW'),
    ('unicode_title', 'DEMO-UNI-001', 'Café 👗 Red Dress ✨', 'MATCH', 'MISMATCH', 'NEEDS_REVIEW'),
]


def listing(lid,title):
    return {'listing_id':lid,'product_id':'SYNTHETIC-'+lid,'image_path_or_upload_ref':'upload://synthetic/'+lid+'.jpg',
            'seller_title':title,'seller_description':None,'seller_category':None}


def request(base,method,path,body=None):
    data=None if body is None else json.dumps(body,ensure_ascii=False).encode('utf-8')
    req=Request(base+path,data=data,method=method,headers={'Content-Type':'application/json'})
    try:
        with urlopen(req,timeout=15) as response:
            return response.status,json.loads(response.read())
    except HTTPError as e:
        return e.code,json.loads(e.read())


def start(db,log):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    env=os.environ.copy();env.update(SMARTLISTING_PROVIDER_MODE='REAL_NLP',SMARTLISTING_STORAGE_MODE='SQLITE',
                                     SMARTLISTING_SQLITE_PATH=str(db),SMARTLISTING_IMAGE_UPLOAD_ROOT=str(db.parent/'uploads'),
                                     SMARTLISTING_REVIEW_POLICY='INTERIM',SMARTLISTING_CROSS_MASTER_SEVERITY='MAJOR',
                                     SMARTLISTING_TYPE_CONFIDENCE_THRESHOLD='0.70',SMARTLISTING_COLOR_CONFIDENCE_THRESHOLD='0.70',
                                     SMARTLISTING_IMAGE_MIN_SIDE='',SMARTLISTING_IMAGE_MIN_LUMINANCE='',SMARTLISTING_IMAGE_MIN_EDGE_VARIANCE='',
                                     PYTHONUTF8='1',PYTHONUNBUFFERED='1')
    proc=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)],
                          cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
    try:
        deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            if proc.poll() is not None:raise RuntimeError('Uvicorn exited before readiness; inspect server log')
            try:
                status,health=request(base,'GET','/health')
                if status==200:return proc,base,health
            except (OSError,URLError,ValueError):pass
            time.sleep(.1)
        raise RuntimeError('Uvicorn did not become ready; inspect server log')
    except BaseException:
        stop(proc);raise


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:proc.wait(timeout=10)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()


def require(checks):
    bad=[k for k,v in checks.items() if not v]
    if bad:raise AssertionError(', '.join(bad))



class SafeTemporaryDirectory(tempfile.TemporaryDirectory):
    def cleanup(self):
        import gc

        for attempt in range(20):
            gc.collect()
            try:
                super().cleanup()
                return
            except (PermissionError, NotADirectoryError):
                if attempt == 19:
                    raise
                time.sleep(0.5)

def run(output):
    output=output.resolve();output.parent.mkdir(parents=True,exist_ok=True)
    log_path=output.with_name(output.stem+'_server.log')
    evidence={'status':'FAIL','started_at':datetime.now(timezone.utc).isoformat(),
              'configuration':'REAL_NLP + deterministic canonical mismatch + SQLITE + explicit MOCK CV',
              'warning':'Synthetic CV fixtures; not real multimodal model evaluation. Missing-claim READY is the existing provisional policy.',
              'scenarios':[],'decisions':[],'reopened':[],'server_log':log_path.name}
    try:
        with SafeTemporaryDirectory(prefix='smartlisting-day6-') as tmp,log_path.open('w',encoding='utf-8') as log:
            db=Path(tmp)/'smoke.db';responses={};decisions=[]
            proc,base,health=start(db,log)
            try:
                evidence['health']=health
                require({'aggregate not REAL':health['mode']=='STUB','cv mock':health['providers']['cv']['is_stub'],
                         'nlp real':health['providers']['nlp']['mode']=='REAL','mismatch real':health['providers']['mismatch']['mode']=='REAL',
                         'db connected':health['real_integrations']['database']=='CONNECTED' and health['storage']['durable']})
                from PIL import Image
                import io
                image = io.BytesIO(); Image.new('RGB',(32,24),(120,120,120)).save(image,format='PNG')
                def raw_upload(data, media):
                    req=Request(base+'/uploads/images',data=data,method='POST',headers={'Content-Type':media})
                    try:
                        with urlopen(req,timeout=15) as result:return result.status,json.loads(result.read())
                    except HTTPError as exc:return exc.code,json.loads(exc.read())
                us, upload=raw_upload(image.getvalue(),'image/png'); bads,bad=raw_upload(b'not an image','image/png')
                evidence['image_upload']={'http_status':us,'response':upload,'corrupt_http_status':bads,'corrupt_response':bad}
                require({'raw upload 201':us==201,'image dimensions':(upload['width'],upload['height'])==(32,24),'corrupt image rejected':bads==422})
                open_status,openapi=request(base,'GET','/openapi.json')
                evidence['openapi']={'http_status':open_status,'paths':sorted(openapi.get('paths',{}))}
                require({'OpenAPI available':open_status==200,'upload and decisions schema':'/uploads/images' in openapi.get('paths',{}) and 'get' in openapi['paths']['/listings/{listing_id}/decisions']})
                for name,lid,title,ty,co,state in CASES:
                    body=listing(lid,title)
                    if name=='clean':body['image_path_or_upload_ref']=upload['image_path_or_upload_ref']
                    status,response=request(base,'POST','/assess',body)
                    rs,stored=request(base,'GET',f'/listings/{lid}')
                    row={'case':name,'input':body,'http_status':status,'response':response,'retrieval_http_status':rs,
                         'expected':{'PRODUCT_TYPE':ty,'COLOR':co,'review_state':state}}
                    evidence['scenarios'].append(row)
                    fs={f['name']:f['status'] for f in response.get('mismatch_report',{}).get('attributes',[])}
                    checks={'assessment HTTP 200':status==200,'retrieval HTTP 200':rs==200,'type status':fs.get('PRODUCT_TYPE')==ty,
                            'color status':fs.get('COLOR')==co,'review state':response.get('assessment',{}).get('review_state')==state,
                            'aggregate mode STUB':response.get('mode')=='STUB','durable':response.get('storage',{}).get('durable') is True,
                            'stored assessment matches':stored.get('assessment')==response.get('assessment'),
                            'original title stored':stored.get('listing',{}).get('seller_title')==title,
                            'spans exact':all(title[s['start']:s['end']]==s['text'] for s in (response.get('text_claims') or {}).get('source_spans',[]))}
                    row['checks']=checks;row['result']='PASS' if all(checks.values()) else 'FAIL';require(checks)
                    responses[lid]=response
                status,queue=request(base,'GET','/review-queue?limit=100');evidence['queue']={'http_status':status,'response':queue}
                actual={x['listing']['listing_id'] for x in queue.get('items',[])}
                expected={lid for _,lid,_,_,_,state in CASES if state!='READY'}
                require({'queue 200':status==200,'queue membership':actual==expected,'queue durable':queue['queue_status']=='SQLITE_DURABLE'})
                for lid,choice,terminal in [('DEMO-LST-002','ACCEPT','ACCEPTED'),('DEMO-AR-002','EDIT','EDITED'),('DEMO-UNI-001','IGNORE','IGNORED')]:
                    fix=next(f for f in responses[lid]['suggested_fixes'] if f['field']=='COLOR')
                    d={'decision_id':'SMOKE-'+choice,'listing_id':lid,'suggestion_id':fix['suggestion_id'],'choice':choice,
                       'decided_at':datetime.now(timezone.utc).isoformat()}
                    path=f'/listings/{lid}/decisions';invalid=None
                    if choice=='EDIT':
                        invalid,_=request(base,'POST',path,d);d['edited_text']='فستان أزرق'
                    status,res=request(base,'POST',path,d)
                    replay_status,replay=request(base,'POST',path,d)
                    conflict_status,conflict=request(base,'POST',path,{**d,'decision_id':'CONFLICT-'+choice})
                    checks={'decision 201':status==201,'persisted':res.get('persisted') is True,'not published':res.get('published') is False,
                            'terminal status':res.get('suggestion_status')==terminal,'replay':replay_status==201 and replay.get('replay') is True,
                            'conflict 409':conflict_status==409,'EDIT invalid 422':invalid==422 if choice=='EDIT' else True}
                    evidence['decisions'].append({'request':d,'http_status':status,'response':res,'replay_status':replay_status,
                                                 'replay_response':replay,'conflict_status':conflict_status,'conflict_response':conflict,
                                                 'invalid_edit_status':invalid,'checks':checks,'result':'PASS' if all(checks.values()) else 'FAIL'})
                    require(checks);decisions.append(d)
                invalid_status,invalid=request(base,'POST','/assess',listing('INVALID','   '))
                evidence['invalid_input']={'http_status':invalid_status,'response':invalid};require({'invalid input rejected':invalid_status==422})
            finally:stop(proc)
            proc,base,health=start(db,log)
            try:
                evidence['reopened_health']=health
                for d in decisions:
                    lid=d['listing_id'];s,rec=request(base,'GET',f'/listings/{lid}')
                    rs,replay=request(base,'POST',f'/listings/{lid}/decisions',d)
                    hs,hist=request(base,'GET',f'/listings/{lid}/decisions')
                    original=next(title for _,i,title,*_ in CASES if i==lid)
                    checks={'GET after restart':s==200,'assessment unchanged':rec.get('assessment')==responses[lid]['assessment'],
                            'title unchanged':rec.get('listing',{}).get('seller_title')==original,
                            'decision replay after restart':rs==201 and replay.get('replay') is True,
                            'decision history after restart':hs==200 and len(hist['decisions'])==1 and hist['effective_status'].get(d['suggestion_id'])==replay.get('suggestion_status')}
                    evidence['reopened'].append({'listing_id':lid,'http_status':s,'record':rec,'replay_status':rs,'replay':replay,
                                                 'history_http_status':hs,'history':hist,'checks':checks,'result':'PASS' if all(checks.values()) else 'FAIL'});require(checks)
                status,queue_after=request(base,'GET','/review-queue?limit=100')
                require({'queue survives restart':status==200 and {x['listing']['listing_id'] for x in queue_after['items']}==expected})
            finally:stop(proc)
            with SqliteRepository(db) as repo:
                history={d['listing_id']:[x.model_dump(mode='json') for x in repo.get_seller_decisions(d['listing_id'])] for d in decisions}
                evidence['database_reopened']={'schema_version':repo.schema_version(),'decision_history':history}
                require({'one decision per test listing':all(len(v)==1 for v in history.values()),'schema migration 1':repo.schema_version()==1})
            with closing(sqlite3.connect(db)) as conn:
                counts={t:conn.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in ('listings','assessments','assessment_findings','suggested_fixes','seller_decisions','schema_migrations')}
                fk=conn.execute('PRAGMA foreign_key_check').fetchall();integrity=conn.execute('PRAGMA integrity_check').fetchone()[0]
                evidence['database_reopened'].update(counts=counts,foreign_key_check=fk,integrity_check=integrity)
                require({'no FK violations':not fk,'integrity':integrity=='ok','all listings':counts['listings']==len(CASES),'decisions':counts['seller_decisions']==3})
        evidence['status']='PASS'
    except Exception as exc:
        __import__('traceback').print_exc()
        evidence['traceback']=__import__('traceback').format_exc()
        evidence['failure']=f'{type(exc).__name__}: {exc}'
    finally:
        evidence['finished_at']=datetime.now(timezone.utc).isoformat()
        output.write_text(json.dumps(evidence,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(f"{evidence['status']}: {sum(r.get('result')=='PASS' for r in evidence['scenarios'])}/{len(CASES)} assessments, {sum(r.get('result')=='PASS' for r in evidence['decisions'])}/3 decisions, {len(evidence['reopened'])}/3 reopen cases. Evidence: {output}")
    if evidence['status']!='PASS':print(evidence.get('failure','Unknown failure'))
    return 0 if evidence['status']=='PASS' else 1


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=ROOT/'evidence/day6_http_smoke.json')
    raise SystemExit(run(p.parse_args().output))
