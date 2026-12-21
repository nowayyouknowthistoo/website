"""SQLite storage: every listing any search has found (kept forever, so each search is an all-time list),
which searches found it, and what counted as new.

"New" means newly POSTED since you last ran that search: a listing whose site number / posting time is
newer than anything that search saw last time. Old listings that turn up because a search dug deeper, or
because a site shuffled its results, are not new. The first time you run a search, listings posted in the last
config.NEW_FIRST_TIME_HOURS count as new.
"""

import json
import sqlite3
import threading
import time
from pathlib import Path

from . import config, dates
from .vintage import analyse

SCHEMA = """
create table if not exists items (
  key text primary key, fam text, site text, url text, title text, price real, was real, local_price real,
  currency text, size text, brand text, image text, descr text, band text, score int, modern int, flags text,
  tag text, clothing int, posted_at real, posted_est int, ord real, first_seen real, last_seen real
);
create table if not exists hits (q text, key text, first_seen real, run_at real, new int, primary key (q, key));
create index if not exists hits_by_key on hits(key);
create table if not exists searches (q text primary key, label text, last_at real, prev_at real, runs int,
                                     found int, new int, depth text);
create table if not exists marks (q text, site text, top real, at real, primary key (q, site));
create table if not exists anchors (fam text primary key, top real, at real, per_day real);
create table if not exists runs (site text, query text, at real, found int, new int, error text);
"""

COLS = ("key fam site url title price was local_price currency size brand image descr band score modern flags tag "
        "clothing posted_at posted_est ord first_seen last_seen").split()


def norm(q):
    return " ".join(str(q or "").lower().split())[:100]


class Store:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        try:
            self._open(path)
        except sqlite3.DatabaseError:  # damaged file (e.g. the laptop died mid-write): keep it aside, start fresh
            if getattr(self, "db", None):
                self.db.close()
            Path(path).rename(f"{path}.damaged-{int(time.time())}")
            self._open(path)
        self.lock = threading.RLock()
        for fam, top, at, per_day in self.db.execute("select fam, top, at, per_day from anchors"):
            a = dates.ANCHORS.get(fam)
            if a and top > a[0]:
                a[:] = [top, at, per_day]

    def _open(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.execute("select count(*) from items").fetchone()

    # ---- a search run ----
    def start_search(self, q, label="", depth="quick"):
        """Returns {"first": bool, "prev_at": time of the last run or None, "marks": {site: newest number seen}}."""
        k = norm(q)
        with self.lock:
            row = self.db.execute("select last_at from searches where q=?", (k,)).fetchone()
            marks = {r["site"]: r["top"] for r in self.db.execute("select site, top from marks where q=?", (k,))}
        return {"first": row is None, "prev_at": row["last_at"] if row else None, "marks": marks}

    def finish_search(self, q, label, depth, found, new, started):
        k = norm(q)
        with self.lock, self.db:
            row = self.db.execute("select runs from searches where q=?", (k,)).fetchone()
            if row:
                self.db.execute("update searches set label=?, prev_at=last_at, last_at=?, runs=runs+1, found=?, new=?, "
                                "depth=? where q=?", (label or q, started, found, new, depth, k))
            else:
                self.db.execute("insert into searches values (?,?,?,?,?,?,?,?)",
                                (k, label or q, started, None, 1, found, new, depth))
            for fam, a in dates.ANCHORS.items():
                self.db.execute("insert or replace into anchors values (?,?,?,?)", (fam, a[0], a[1], a[2]))

    def save_page(self, q, site, items, ctx, started):
        """Store one page of one site's results. Returns the rows for the page (with "new" set)."""
        k, now = norm(q), time.time()
        mark = ctx["marks"].get(site)
        first = ctx["first"] or mark is None
        cutoff = now - config.NEW_FIRST_TIME_HOURS * 3600
        out = []
        with self.lock, self.db:
            for it in items:
                if not it.get("id") or not it.get("url"):
                    continue
                dates.stamp(it)
                fam = dates.family(site)
                key = f'{fam}:{it["id"]}'
                title, brand, desc = str(it.get("title") or ""), str(it.get("brand") or ""), str(it.get("desc") or "")
                price = it.get("price") if isinstance(it.get("price"), (int, float)) else None
                v = analyse(title, brand, desc, price)
                old_hit = self.db.execute("select new, run_at from hits where q=? and key=?", (k, key)).fetchone()
                if old_hit and old_hit["run_at"] == started:
                    is_new = old_hit["new"]  # found again on another country site this same search
                elif old_hit:
                    is_new = 0
                elif first:
                    is_new = int(bool(it["posted_at"] and it["posted_at"] > cutoff))
                elif it["order"] is not None:
                    is_new = int(it["order"] > mark)
                else:
                    is_new = 1  # no way to tell its age: new to this search
                cur = self.db.execute("select first_seen from items where key=?", (key,)).fetchone()
                first_seen = cur["first_seen"] if cur else now
                row = {"key": key, "fam": fam, "site": site, "url": it["url"], "title": title, "price": price,
                       "was": it.get("was"), "local_price": it.get("local_price"), "currency": it.get("currency") or "USD",
                       "size": str(it.get("size") or ""), "brand": brand, "image": str(it.get("image") or ""),
                       "descr": desc[:500], "band": v["band"] or "", "score": v["score"], "modern": int(v["modern"]),
                       "flags": json.dumps(v["flags"]), "tag": v["tag"], "clothing": int(bool(v["shirt"])),
                       "posted_at": it["posted_at"], "posted_est": it["posted_est"], "ord": it["order"],
                       "first_seen": first_seen, "last_seen": now}
                if cur:  # keep the first country site that found it, refresh price and photo
                    self.db.execute("update items set price=?, was=?, local_price=?, image=coalesce(nullif(?, ''), image), "
                                    "last_seen=?, posted_at=coalesce(posted_at, ?) where key=?",
                                    (price, row["was"], row["local_price"], row["image"], now, row["posted_at"], key))
                else:
                    self.db.execute(f"insert into items values ({','.join('?' * len(COLS))})", [row[c] for c in COLS])
                self.db.execute("insert or replace into hits values (?,?,?,?,?)",
                                (k, key, old_hit and self._hit_first(k, key) or now, started, is_new))
                row.update(flags=v["flags"], new=is_new, q=k)
                out.append(row)
            orders = [r["ord"] for r in out if r["ord"] is not None]
            if orders:
                self.db.execute("insert into marks values (?,?,?,?) on conflict(q, site) do update set "
                                "top=max(top, excluded.top), at=excluded.at", (k, site, max(orders), now))
        return out

    def _hit_first(self, k, key):
        r = self.db.execute("select first_seen from hits where q=? and key=?", (k, key)).fetchone()
        return r["first_seen"] if r else None

    def log_run(self, site, query, found, new, error=""):
        with self.lock, self.db:
            self.db.execute("insert into runs values (?,?,?,?,?,?)", (site, query, time.time(), found, new, error or ""))

    # ---- reading ----
    def _rows(self, sql, args):
        with self.lock:
            rows = self.db.execute(sql, args).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["flags"] = json.loads(d.get("flags") or "[]")
            except ValueError:
                d["flags"] = []
            out.append(d)
        return out

    def results(self, q):
        """Everything this search has ever found (all time), with which ones were new on its latest run."""
        k = norm(q)
        with self.lock:
            s = self.db.execute("select * from searches where q=?", (k,)).fetchone()
        last = s["last_at"] if s else 0
        rows = self._rows("select i.*, h.first_seen hit_seen, (h.new and h.run_at = ?) new, h.new was_new "
                          "from hits h join items i on i.key = h.key where h.q = ?", (last, k))
        return {"search": dict(s) if s else None, "listings": rows}

    def everything(self, limit=30000):
        return self._rows("select *, 0 new from items order by coalesce(posted_at, first_seen) desc limit ?", (limit,))

    def searches(self):
        with self.lock:
            rows = self.db.execute("select s.*, (select count(*) from hits h where h.q = s.q) total "
                                   "from searches s order by last_at desc").fetchall()
        return [dict(r) for r in rows]

    def forget(self, q):
        k = norm(q)
        with self.lock, self.db:
            for t in ("searches", "hits", "marks"):
                self.db.execute(f"delete from {t} where q=?", (k,))

    def counts(self):
        with self.lock:
            r = self.db.execute("select count(*) n from items").fetchone()
        return {"total": r["n"] or 0}
