

def _fingerprint():
    import hashlib
    from pathlib import Path
    h = hashlib.sha1()
    here = Path(__file__).parent
    for f in sorted(list(here.glob("*.py")) + list(here.glob("sources/*.py")) + [here / "page.html"]):
        try:
            h.update(f.read_bytes())
        except OSError:
            pass
    return h.hexdigest()[:12]


VERSION = _fingerprint()
