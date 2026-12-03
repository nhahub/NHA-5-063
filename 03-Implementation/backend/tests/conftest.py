import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client():
    return TestClient(create_app(), raise_server_exceptions=False)


def listing_payload(lid="DEMO-LST-002", **kw):
    d = {"listing_id": lid, "product_id": "DEMO-PROD-002", "image_path_or_upload_ref": "upload://demo/x.jpg",
         "seller_title": "DEMO Red Summer Dress"}
    d.update(kw)
    return d
