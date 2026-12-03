"""Real-model integration check, with an optional external dress screenshot crop.

Uses a temporary SQLite database. No training, CLIP download or production storage.
Run from the root using the existing backend venv: python smoke_category_guard.py
Optional: --dress-image path/to/product-photo.png
"""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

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
from smartlisting_ui.models import ListingInfo, parse_assess
from smartlisting_ui.quality import quality_score


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dress-image',type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        cfg=Settings(provider_mode='REAL',cv_factory='app.providers.real_cv:M3CVProvider',mode='SQLITE',sqlite_path=str(Path(temp)/'scope.db'),image_upload_root=str(Path(temp)/'images'),cross_master_severity='CRITICAL')
        with TestClient(create_app(settings=cfg)) as c:
            def run(image, specs, prefix):
                content_type='image/png' if image.suffix.lower()=='.png' else 'image/jpeg'
                ref=c.post('/uploads/images',content=image.read_bytes(),headers={'content-type':content_type}).json()['image_path_or_upload_ref']
                results=[]
                for i,(title,category) in enumerate(specs):
                    body=dict(listing_id=f'LST-{prefix}-{i}',product_id='PRD-'+prefix,seller_title=title,seller_description='Image only visual test',seller_category=category,image_path_or_upload_ref=ref)
                    response=c.post('/assess',json=body);assert response.status_code==200,response.text
                    a=response.json(); assert not a['provider_issues'], a['provider_issues']
                    view=parse_assess(a,ListingInfo(body['listing_id'],title,body['seller_description'],category))
                    v=a['visual_evidence']; f={x['name']:x for x in a['mismatch_report']['attributes']}
                    results.append(dict(title=title,seller_category=category,visual={k:v[k] for k in ('predicted_type','type_confidence','predicted_color','color_confidence')},type_finding=f['PRODUCT_TYPE'],color_finding=f['COLOR'],review_state=a['assessment']['review_state'],consistency=quality_score(view).label,flags=a['evidence_flags']))
                assert all(x['visual']==results[0]['visual'] for x in results),'Seller input altered visual prediction'
                return results
            real=run(ROOT/'backend/tests/real_images/50613.jpg',[('Grey shirt','apparel'),('Grey running shoes','footwear'),('Grey shirt','footwear')],'SCOPE-SMOKE')
            assert real[0]['type_finding']['status']=='MATCH' and real[0]['review_state']=='READY',real
            assert real[1]['type_finding']['reason_code']=='TYPE_CONFLICT' and real[1]['type_finding']['image_value']=='apparel' and real[1]['review_state']=='HIGH_PRIORITY',real
            assert real[2]['type_finding']['status']=='MATCH' and real[2]['review_state']=='NEEDS_REVIEW' and 'IMAGE_SELLER_CATEGORY_CONFLICT' in real[2]['flags'],real
            assert all('UNSUPPORTED_CATEGORY' not in x['flags'] for x in real)
            result={'source':'packaged real image 50613.jpg','mode':'REAL','optional_readers':'disabled to isolate scope fix','packaged_image_results':real}
            if args.dress_image:
                dress=run(args.dress_image,[('Women\'s Yellow Summer Dress','apparel'),('Women\'s Black Running Shoes','footwear')],'DRESS-CROP')
                assert all('UNSUPPORTED_CATEGORY' not in x['flags'] for x in dress)
                result['optional_dress_image_results']=dress
            print(json.dumps(result,indent=2)); print('PASS: independent REAL type comparison and seller-category review.')

if __name__=='__main__':main()
