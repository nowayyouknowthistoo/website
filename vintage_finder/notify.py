"""Mac notifications ("3 new shirts posted: Nirvana tee $25 ...") when new listings turn up."""

import subprocess
import sys
import time

from . import config


def send(title, text):
    """Shows a notification in the Mac's corner. Does nothing on other computers."""
    if sys.platform != "darwin":
        return False
    clean = lambda s: str(s).replace("\\", "").replace('"', "'")[:230]  # noqa: E731
    try:
        subprocess.run(["osascript", "-e", f'display notification "{clean(text)}" with title "{clean(title)}" '
                        'sound name "Glass"'], timeout=10, capture_output=True)
        return True
    except Exception:
        return False


def summary(rows):
    """('3 new shirts posted', 'Nirvana tee $25 (depop) · ...') for newly posted, non-modern listings."""
    rows = [r for r in rows if not r.get("modern")]
    if not rows:
        return None
    rows.sort(key=lambda r: -(r.get("score") or 0))
    bits = []
    for r in rows[:3]:
        price = f" ${r['price']:.0f}" if isinstance(r.get("price"), (int, float)) else ""
        bits.append(f"{str(r.get('title') or '')[:40]}{price} ({r.get('site')})")
    n = len(rows)
    return f"{n} new shirt{'s' if n != 1 else ''} posted", " · ".join(bits)


def watch(store, stop=None, send_fn=None):
    """Every config.NOTIFY_EVERY_SECONDS, tells you about shirts newly posted since the last look."""
    send_fn = send_fn or send
    last = time.time()
    while not (stop and stop.is_set()):
        (stop.wait if stop else time.sleep)(config.NOTIFY_EVERY_SECONDS)
        if not config.NOTIFY:
            continue
        now = time.time()
        try:
            got = summary(store.listings(after=last))
        except Exception:
            got = None
        last = now
        if got:
            send_fn(*got)
