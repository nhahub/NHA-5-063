import io
import pytest
from PIL import Image
from fastapi.testclient import TestClient
from app.main import create_app
from app.config import Settings
from app.services.image_store import ImageStore, ImageInputError, MAX_BYTES

@pytest.fixture
def png():
    b=io.BytesIO(); Image.new('RGB',(32,24),(120,120,120)).save(b,format='PNG'); return b.getvalue()

def test_upload_roundtrip(tmp_path,png):
    with TestClient(create_app(settings=Settings(image_upload_root=str(tmp_path)))) as c:
        r=c.post('/uploads/images',content=png,headers={'content-type':'image/png'})
        assert r.status_code==201
        d=r.json(); assert (d['width'],d['height'])==(32,24)
        assert d['mean_luminance']==120 and d['quality_threshold_status']=='NOT_APPROVED'
        path=ImageStore(tmp_path).resolve(d['image_path_or_upload_ref']); assert path.read_bytes()==png
        path.write_bytes(b'changed')
        with pytest.raises(ImageInputError): ImageStore(tmp_path).resolve(d['image_path_or_upload_ref'])

@pytest.mark.parametrize('body,media,code',[(b'', 'image/png',422),(b'bad','image/jpeg',422),(b'bad','text/plain',415),(b'x'*(MAX_BYTES+1),'image/png',413)], ids=["empty", "corrupt", "unsupported", "oversized"])
def test_bad_upload(tmp_path,body,media,code):
    with TestClient(create_app(settings=Settings(image_upload_root=str(tmp_path)))) as c:
        assert c.post('/uploads/images',content=body,headers={'content-type':media}).status_code==code
        assert not list(tmp_path.iterdir())

def test_real_rejects_unvalidated_reference(tmp_path):
    from app.schemas import ProviderMeta
    from app.enums import ProcessingMode
    class ContractDouble:
        meta = ProviderMeta(provider_name="contract-double", mode=ProcessingMode.REAL, is_stub=False)
        def predict(self, listing):
            raise AssertionError("must not run")
    with TestClient(create_app(cv=ContractDouble(),settings=Settings(provider_mode='REAL',image_upload_root=str(tmp_path)))) as c:
        r=c.post('/assess',json={'listing_id':'X','product_id':'X','image_path_or_upload_ref':'unvalidated.jpg','seller_title':'Blue shirt'})
        assert r.status_code==422 and r.json()['error']['code']=='INVALID_IMAGE'

@pytest.mark.parametrize('title', ['Blue dress','Red dress'])
def test_configured_quality_routes_and_blocks(tmp_path,png,title):
    cfg=Settings(provider_mode='REAL_NLP',image_upload_root=str(tmp_path),image_min_side=100,image_min_luminance=150,image_min_edge_variance=1)
    with TestClient(create_app(settings=cfg)) as c:
        d=c.post('/uploads/images',content=png,headers={'content-type':'image/png'}).json()
        assert set(d['image_flags'])=={'IMAGE_BLUR','IMAGE_LOW_RESOLUTION','IMAGE_LOW_BRIGHTNESS'}
        r=c.post('/assess',json={'listing_id':'DEMO-LST-001','product_id':'X','image_path_or_upload_ref':d['image_path_or_upload_ref'],'seller_title':title})
        assert r.status_code==200
        a=r.json(); assert a['assessment']['review_state']!='READY'
        assert set(d['image_flags']) <= set(a['evidence_flags'])
        assert 'IMAGE_IMAGE_BLUR' not in a['evidence_flags']
        assert not a['suggested_fixes']
        if title == 'Red dress':
            assert any(x['code']=='IMAGE_QUALITY_BLOCKS' for x in a['suggestion_skipped'])

@pytest.mark.parametrize('threshold',[float('nan'),-1,256])
def test_invalid_luminance_threshold(tmp_path,threshold):
    with pytest.raises(ValueError): ImageStore(tmp_path,min_luminance=threshold)
