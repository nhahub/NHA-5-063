from pathlib import Path
import sys, tempfile, zipfile, json, hashlib
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import os
os.chdir(root)
os.environ["SMARTLISTING_REVIEW_POLICY"]="M4_APPROVED"
from fastapi.testclient import TestClient
from app.main import create_app
from app.config import Settings
with tempfile.TemporaryDirectory() as d, zipfile.ZipFile(sys.argv[1]) as z:
    s=Settings(provider_mode='REAL',cv_factory='app.providers.real_cv:M3CVProvider',mode='SQLITE',sqlite_path=d+'/db.sqlite',image_upload_root=d+'/images',cross_master_severity='CRITICAL')
    app=create_app(settings=s); out=[]
    with TestClient(app) as c:
      for pid in ['4340','10173']:
        b=z.read('val/'+pid+'.jpg'); r=c.post('/uploads/images',content=b,headers={'content-type':'image/jpeg'}); assert r.status_code==201,r.text
        for color in ['Black','Red']:
          lid=pid+'-'+color; response=c.post('/assess',json={'listing_id':lid,'product_id':pid,'seller_title':'Men '+color+' Shoes','image_path_or_upload_ref':r.json()['image_path_or_upload_ref']}); assert response.status_code==200,response.text
          x=response.json();v=x['visual_evidence']; assert not x['provider_issues']; assert v['predicted_color'] is None and v['color_confidence'] is None; assert x['assessment']['review_state']!='READY'; assert not x['suggested_fixes']; out.append({'id':lid,'visual':v,'findings':x['mismatch_report']['attributes'],'review_state':x['assessment']['review_state'],'suggestions':x['suggested_fixes']})
        assert out[-2]['visual']['image_flags']==out[-1]['visual']['image_flags']
    print(json.dumps(out,indent=2))
