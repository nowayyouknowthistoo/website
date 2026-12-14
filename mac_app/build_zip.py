"""Builds VintageFinder.zip: the installer, the read-me and the app, ready to download on a Mac.

  python3 mac_app/build_zip.py [OUT.zip]
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "mac_app"
TOP = "Vintage Finder Download"  # not "VintageFinder": that is the installed app's folder, and replacing it deletes it


def add(z, src, arc, mode=0o644):
    info = zipfile.ZipInfo(f"{TOP}/{arc}", date_time=(2026, 12, 14, 12, 0, 0))
    info.external_attr = (0o100000 | mode) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(info, Path(src).read_bytes())


def build(out):
    with zipfile.ZipFile(out, "w") as z:
        add(z, HERE / "Install Vintage Finder.command", "Install Vintage Finder.command", 0o755)
        add(z, HERE / "READ ME FIRST.txt", "READ ME FIRST.txt")
        add(z, HERE / "run.command", "app/run.command", 0o755)
        add(z, HERE / "launch.sh", "app/launch.sh", 0o755)
        add(z, HERE / "icon.png", "app/icon.png")
        add(z, HERE / "ebay_keys.txt", "app/ebay_keys.txt")
        add(z, ROOT / "requirements.txt", "app/requirements.txt")
        for f in sorted((ROOT / "vintage_finder").rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and "tests" not in f.parts and f.suffix != ".pyc":
                add(z, f, "app/" + str(f.relative_to(ROOT)))
    return out


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else ROOT / "VintageFinder.zip"))
