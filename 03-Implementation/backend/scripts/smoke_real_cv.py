"""Run one explicitly supplied real image against a locally running REAL-mode server. Not a metric evaluation."""
import argparse,json,uuid
from pathlib import Path
import httpx

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',type=Path,required=True);p.add_argument('--title',required=True)
    p.add_argument('--expected-type',required=True);p.add_argument('--expected-color',required=True)
    p.add_argument('--model-version',required=True);p.add_argument('--port',type=int,default=8000)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    result={'status':'FAIL','purpose':'single operator-supplied real CV integration smoke; not accuracy metrics'}
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{a.port}',timeout=60) as c:
            h=c.get('/health');h.raise_for_status();health=h.json();result['health']=health
            if health['mode']!='REAL' or any(x['is_stub'] or not x['available'] for x in health['providers'].values()):raise ValueError('All providers must be registered REAL and available')
            if not health['storage']['durable'] or health['real_integrations']['database']!='CONNECTED':raise ValueError('SQLite durability is required for this smoke')
            r=c.post('/uploads/images',content=a.image.read_bytes(),headers={'Content-Type':'application/octet-stream'});r.raise_for_status();result['upload']=r.json()
            lid='REAL-SMOKE-'+uuid.uuid4().hex[:16]
            r=c.post('/assess',json={'listing_id':lid,'product_id':lid,'seller_title':a.title,'image_path_or_upload_ref':result['upload']['image_path_or_upload_ref']});r.raise_for_status();assessment=r.json();result['assessment']=assessment
            visual=assessment.get('visual_evidence') or {};meta=visual.get('provider_meta') or {}
            if assessment['mode']!='REAL' or assessment['provider_issues'] or meta.get('is_stub') is not False or visual.get('model_version')!=a.model_version:raise ValueError('Invalid real inference provenance or provider error')
            if visual.get('predicted_type')!=a.expected_type or visual.get('predicted_color')!=a.expected_color:raise ValueError('Output differs from operator-supplied smoke expectation')
            if any(visual.get(x) is None for x in ('type_confidence','color_confidence')):raise ValueError('Missing confidence')
            s=c.get('/listings/'+lid);s.raise_for_status()
            if s.json()['assessment']!=assessment['assessment']:raise ValueError('Stored assessment differs')
            result['status']='PASS'
    except (OSError,ValueError,KeyError,httpx.HTTPError) as exc:result['failure']=str(exc)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(result['status']+': '+str(a.output));return 0 if result['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
