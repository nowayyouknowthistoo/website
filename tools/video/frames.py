"""Snapshot sheets from a YouTube video, run by .github/workflows/video_frames.yml.

Downloads a low-quality copy with yt-dlp, takes one frame every N seconds with ffmpeg, stamps the time on it, and
tiles 12 frames per sheet (3 across, 640 px each) into data/videos/<video id>/sheet_001.jpg ... The video file is
deleted afterwards. Also saves info.json (title, channel, length, description) and log.txt.

Usage: python tools/video/frames.py <youtube url> [seconds between frames]
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def run(cmd, log):
    p = subprocess.run(cmd, capture_output=True, text=True)
    log.write("$ " + " ".join(cmd) + "\n" + p.stdout[-3000:] + p.stderr[-3000:] + "\n")
    return p


def main():
    url, every = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 3.0
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", url)
    vid = m.group(1) if m else re.sub(r"\W", "_", url)[-20:]
    out = os.path.join(ROOT, "data/videos", vid)
    os.makedirs(out, exist_ok=True)
    tmp = tempfile.mkdtemp()
    with open(os.path.join(out, "log.txt"), "w") as log:
        p = run(["yt-dlp", "--no-playlist", "-f", "bv*[height<=720][ext=mp4]/bv*[height<=720]/b[height<=720]/b",
                 "--write-info-json", "-o", os.path.join(tmp, "v.%(ext)s"), url], log)
        vids = [f for f in os.listdir(tmp) if f.startswith("v.") and not f.endswith(".json")]
        info = {}
        if os.path.exists(os.path.join(tmp, "v.info.json")):
            j = json.load(open(os.path.join(tmp, "v.info.json")))
            info = {k: j.get(k) for k in ("title", "channel", "uploader", "duration", "upload_date", "description",
                                          "webpage_url", "chapters")}
        json.dump({"url": url, "every_seconds": every, "download_ok": bool(vids), **info},
                  open(os.path.join(out, "info.json"), "w"), indent=1, ensure_ascii=False)
        if not vids:
            print("download failed; see log.txt")
            print(p.stderr[-2000:])
            return 0
        src = os.path.join(tmp, vids[0])
        stamp = (f",drawtext=fontfile={FONT}:text='%{{pts\\:hms}}':x=8:y=8:fontsize=22:fontcolor=yellow:"
                 "box=1:boxcolor=black@0.6") if os.path.exists(FONT) else ""
        vf = f"fps=1/{every},scale=640:-2{stamp},tile=3x4:padding=4:color=white"
        p = run(["ffmpeg", "-loglevel", "error", "-i", src, "-vf", vf, "-q:v", "4",
                 os.path.join(out, "sheet_%03d.jpg")], log)
        if p.returncode and stamp:                       # font problem: try again without timestamps
            run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-vf", vf.replace(stamp, ""), "-q:v", "4",
                 os.path.join(out, "sheet_%03d.jpg")], log)
    shutil.rmtree(tmp, ignore_errors=True)
    print(len([f for f in os.listdir(out) if f.startswith("sheet_")]), "sheets in", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
