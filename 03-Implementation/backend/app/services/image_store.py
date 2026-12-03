"""Local, bounded image upload contract; limits are provisional engineering defaults."""
import hashlib
import io
import re
from pathlib import Path
from PIL import Image, ImageStat, ImageFilter, UnidentifiedImageError

MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 20_000_000
REF = re.compile(r'upload://([a-f0-9]{64})\.(jpg|png)\Z')

class ImageInputError(ValueError):
    pass

class ImageStore:
    def __init__(self, root, min_side=None, min_luminance=None, min_edge_variance=None):
        self.root = Path(root)
        self.min_side = min_side
        self.min_luminance = min_luminance
        self.min_edge_variance = min_edge_variance
        import math
        for value, maximum in ((min_side, MAX_PIXELS), (min_luminance, 255), (min_edge_variance, 65025)):
            if value is not None and (not math.isfinite(value) or not 0 <= value <= maximum):
                raise ValueError("Invalid image quality threshold")

    def inspect(self, data):
        if not data or len(data) > MAX_BYTES:
            raise ImageInputError('Empty or oversized image')
        try:
            with Image.open(io.BytesIO(data)) as im:
                fmt = im.format
                if fmt not in {'JPEG', 'PNG'} or getattr(im, 'n_frames', 1) != 1 or im.width * im.height > MAX_PIXELS:
                    raise ImageInputError('Unsupported image format, frame count or dimensions')
                im.verify()
            with Image.open(io.BytesIO(data)) as im:
                im.load()
                gray = im.convert('L')
                small = gray.copy(); small.thumbnail((512, 512))
                edges = small.filter(ImageFilter.FIND_EDGES)
                if edges.width > 2 and edges.height > 2:
                    edges = edges.crop((1, 1, edges.width-1, edges.height-1))
                luminance = round(ImageStat.Stat(gray).mean[0], 3)
                edge_variance = round(ImageStat.Stat(edges).var[0], 3)
                flags = []
                if self.min_side is not None and min(im.size) < self.min_side: flags.append('IMAGE_LOW_RESOLUTION')
                if self.min_luminance is not None and luminance < self.min_luminance: flags.append('IMAGE_LOW_BRIGHTNESS')
                if self.min_edge_variance is not None and edge_variance < self.min_edge_variance: flags.append('IMAGE_BLUR')
                return {'format': fmt, 'width': im.width, 'height': im.height,
                        'mean_luminance': luminance, 'edge_variance': edge_variance, 'image_flags': flags,
                        'quality_threshold_status': 'CONFIGURED_UNAPPROVED' if any(x is not None for x in (self.min_side, self.min_luminance, self.min_edge_variance)) else 'NOT_APPROVED'}
        except (OSError, SyntaxError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
            raise ImageInputError('Unreadable image') from exc

    def put(self, data):
        info = self.inspect(data)
        digest = hashlib.sha256(data).hexdigest()
        ext = 'jpg' if info['format'] == 'JPEG' else 'png'
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / f'{digest}.{ext}'
        import tempfile, os
        name = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.root, delete=False) as f:
                name = f.name
                f.write(data)
            os.replace(name, path)
        finally:
            if name is not None:
                Path(name).unlink(missing_ok=True)
        return {'image_path_or_upload_ref': f'upload://{path.name}', 'sha256': digest, **info}

    def resolve_with_quality(self, ref):
        match = REF.fullmatch(ref)
        if not match:
            raise ImageInputError('A validated local upload reference is required')
        digest, ext = match.groups()
        path = self.root / f'{digest}.{ext}'
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
                raise ImageInputError('Missing or invalid upload')
            with path.open('rb') as f:
                data = f.read(MAX_BYTES + 1)
        except OSError as exc:
            raise ImageInputError('Upload not readable') from exc
        if hashlib.sha256(data).hexdigest() != digest:
            raise ImageInputError('Upload integrity check failed')
        info = self.inspect(data)
        if info['format'] != ('JPEG' if ext == 'jpg' else 'PNG'):
            raise ImageInputError('Upload format mismatch')
        return path.resolve(), info

    def resolve(self, ref):
        return self.resolve_with_quality(ref)[0]
