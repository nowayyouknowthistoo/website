"""Snapshot sheets from a YouTube video played in a normal Chrome (run by .github/workflows/video_browser.yml).

Opens the watch page, plays the video, jumps to every Nth second and screenshots the player, then tiles 12 frames
per sheet into data/videos/<id>/sheet_001.jpg ... If YouTube refuses to play (bot check, sign-in wall), it saves
blocked.png and the page's message and stops: no sign-in, no cookies, no attempt to get around the check.

Usage: python tools/video/browser_frames.py <youtube url> [seconds between frames]
"""
import io
import json
import os
import re
import sys
import time

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W, H = 640, 360


def font():
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    except OSError:
        return ImageFont.load_default()


def stamp(png, t, f):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    im.thumbnail((W, H))
    cell = Image.new("RGB", (W, H), "black")
    cell.paste(im, ((W - im.width) // 2, (H - im.height) // 2))
    d = ImageDraw.Draw(cell)
    label = f"{int(t) // 60:02d}:{int(t) % 60:02d}"
    d.rectangle((4, 4, 84, 34), fill="black")
    d.text((10, 7), label, fill="yellow", font=f)
    return cell


def sheet(cells, path):
    out = Image.new("RGB", (W * 3 + 8, H * 4 + 12), "white")
    for i, c in enumerate(cells):
        out.paste(c, ((i % 3) * (W + 4), (i // 3) * (H + 4)))
    out.save(path, quality=80)


def skip_ad(page):
    for _ in range(90):
        if not page.query_selector("#movie_player.ad-showing"):
            return
        b = page.query_selector(".ytp-ad-skip-button, .ytp-skip-ad-button, .ytp-ad-skip-button-modern")
        if b and b.is_visible():
            b.click()
        time.sleep(1)


def main():
    url, every = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] else 5.0
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", url)
    if not m:
        sys.exit("not a YouTube link")
    vid = m.group(1)
    out = os.path.join(ROOT, "data/videos", vid)
    os.makedirs(out, exist_ok=True)
    info = {"url": url, "every_seconds": every, "played": False, "sheets": 0}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=False,
                                    args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])
        page = browser.new_page(viewport={"width": 1280, "height": 900}, locale="en-US")
        try:
            page.goto(f"https://www.youtube.com/watch?v={vid}", wait_until="domcontentloaded", timeout=60000)
            time.sleep(5)
            for label in ("Accept all", "Reject all"):
                b = page.query_selector(f"button:has-text('{label}')")
                if b and b.is_visible():
                    b.click()
                    time.sleep(3)
                    break
            info["title"] = page.title()
            page.evaluate("() => { const v = document.querySelector('video'); if (v) { v.muted = true; v.play(); } }")
            time.sleep(8)
            skip_ad(page)
            st = page.evaluate("""() => { const v = document.querySelector('video');
                return v ? {d: v.duration, ready: v.readyState, t: v.currentTime} : null }""")
            if not st or not st["d"] or st["ready"] < 2 or st["t"] <= 0:
                msg = page.evaluate("() => document.querySelector('#movie_player, ytd-player, body').innerText")
                info["blocked_message"] = msg.strip()[:600]
                page.screenshot(path=os.path.join(out, "blocked.png"))
            else:
                info["played"], info["duration"] = True, st["d"]
                player = page.query_selector("#movie_player")
                # hide the controls and overlays so only the picture is captured
                page.add_style_tag(content=".ytp-chrome-bottom,.ytp-chrome-top,.ytp-gradient-bottom,"
                                           ".ytp-gradient-top,.ytp-ce-element,.ytp-pause-overlay{display:none!important}")
                f, cells, t, misses = font(), [], 0.0, 0
                while t < st["d"] - 1 and misses < 10:
                    skip_ad(page)
                    ok = page.evaluate("""t => new Promise(done => { const v = document.querySelector('video');
                        const end = ok => done(ok);
                        v.addEventListener('seeked', () => setTimeout(() => end(true), 700), {once: true});
                        setTimeout(() => end(false), 15000);
                        v.pause(); v.currentTime = t; })""", t)
                    if ok:
                        misses = 0
                        cells.append(stamp(player.screenshot(), t, f))
                    else:
                        misses += 1
                    if len(cells) == 12:
                        info["sheets"] += 1
                        sheet(cells, os.path.join(out, f"sheet_{info['sheets']:03d}.jpg"))
                        cells = []
                    t += every
                if cells:
                    info["sheets"] += 1
                    sheet(cells, os.path.join(out, f"sheet_{info['sheets']:03d}.jpg"))
                info["stopped_at_seconds"] = t
        except Exception as e:
            info["error"] = repr(e)[:600]
            try:
                page.screenshot(path=os.path.join(out, "blocked.png"))
            except Exception:
                pass
        browser.close()
    json.dump(info, open(os.path.join(out, "browser.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    main()
