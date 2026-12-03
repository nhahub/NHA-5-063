"""Trusted local configuration only. No imports from seller input, no mock fallback."""
from importlib import import_module
from ..schemas import ProviderMeta


class StrictRealCV:
    """Require output provenance at the real-mode boundary; registration alone is not model proof."""
    require_output_meta = True

    def __init__(self, provider):
        self.provider = provider
        self.meta = provider.meta

    @property
    def available(self):
        return getattr(self.provider, 'available', True)

    def predict(self, listing):
        return self.provider.predict(listing)

    def advisory(self, listing, visual):
        fn = getattr(self.provider, "advisory", None)
        return fn(listing, visual) if callable(fn) else []


def load_real_cv(target: str, provider=None):
    if provider is None:
        module, sep, factory = target.partition(':')
        if not sep or not module or not factory or not all(p.isidentifier() for p in module.split('.')) or not factory.isidentifier():
            raise ValueError('REAL mode requires SMARTLISTING_CV_FACTORY=module:factory')
        provider = getattr(import_module(module), factory)()
    meta = getattr(provider, 'meta', None)
    if not isinstance(meta, ProviderMeta) or meta.is_stub or not callable(getattr(provider, 'predict', None)):
        raise ValueError('REAL mode requires a non-stub CVProvider')
    if getattr(provider, 'available', True) is False:
        raise ValueError('Configured real CV provider is unavailable')
    return StrictRealCV(provider)
