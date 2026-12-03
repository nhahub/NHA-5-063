# Prevent developer shell settings from changing deterministic test defaults.
import os

def pytest_configure(config):
    for key in list(os.environ):
        if key.startswith('SMARTLISTING_'):
            del os.environ[key]
