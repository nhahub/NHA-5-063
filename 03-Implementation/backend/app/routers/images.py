from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from ..api_models import ImageUploadResponse, ErrorResponse
from ..services.image_store import MAX_BYTES, ImageInputError

router = APIRouter(tags=['images'])

@router.post('/uploads/images', status_code=201, response_model=ImageUploadResponse,
             responses={code: {'model': ErrorResponse} for code in (413, 415, 422, 503)},
             openapi_extra={'requestBody': {'required': True, 'content': {media: {'schema': {'type': 'string', 'format': 'binary'}} for media in ('image/jpeg', 'image/png', 'application/octet-stream')}}},
             summary='Validate and store one JPEG or PNG image')
async def upload_image(request: Request):
    if request.headers.get('content-type', '').split(';')[0].strip().lower() not in {'image/jpeg', 'image/png', 'application/octet-stream'}:
        raise HTTPException(415, detail={'code':'UNSUPPORTED_IMAGE_MEDIA_TYPE','message':'Send raw JPEG or PNG bytes'})
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, detail={'code':'IMAGE_TOO_LARGE','message':'Image exceeds provisional byte limit'})
        data.extend(chunk)
    try:
        return await run_in_threadpool(request.app.state.image_store.put, bytes(data))
    except ImageInputError as exc:
        raise HTTPException(422, detail={'code':'INVALID_IMAGE','message':str(exc)}) from exc
    except OSError as exc:
        raise HTTPException(503, detail={'code':'IMAGE_STORAGE_UNAVAILABLE','message':'Image could not be stored'}) from exc
