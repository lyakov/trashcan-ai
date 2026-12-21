#!/usr/bin/env python3
"""Request history for the TrashCan AI dashboard (Phase 12.1). Standard library only.

One SQLite table, one row per finished request, kept for 90 days. Numbers and
labels only: model name, token counts, speeds, times, energy and how the request
ended. No prompt or answer text is ever stored.

The same request can be reported many times (the sensor helper re-reads 24 hours
of server log every 20 s, and again after a restart), so rows are unique on
(model, task, end) and repeats are ignored.

Read it on the Mac Pro (the file is owned by the dashboard's service user):
  sudo sqlite3 -header -column /var/lib/trashcan-dash/history.sqlite \
    "select datetime(end,'unixepoch','localtime') ended, model, written, write_tps, secs, wh, result
     from requests order by end desc limit 20"
"""
import sqlite3
import threading
import time

KEEP_DAYS = 90

SCHEMA = """
create table if not exists requests (
  end        real    not null,   -- unix time the server finished the request
  model      text    not null,   -- preset name, e.g. quality-next
  task       integer not null,   -- server task id (restarts at 0 when the server restarts)
  prompt     integer,            -- prompt tokens, cached ones included
  cached     integer,            -- prompt tokens reused from cache
  written    integer,            -- tokens written, thinking included
  read_tps   real,
  write_tps  real,
  secs       integer,            -- server time: reading plus writing
  ctx_used   integer,
  ctx_total  integer,
  result     text,               -- done, cut off: token limit, cut off: context full
  wh         real,               -- whole-system energy during the request (SMC estimate)
  avg_w      real,
  unique (model, task, end)
);
create index if not exists requests_end on requests(end);
"""

FIELDS = ("end", "model", "task", "prompt", "cached", "written", "read_tps", "write_tps",
          "secs", "ctx_used", "ctx_total", "result", "wh", "avg_w")


class Store:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()
        self.cleaned = 0.0

    def add(self, rows):
        """Insert new rows; repeats are ignored. Returns the number added."""
        if not rows:
            return 0
        with self.lock:
            before = self.db.total_changes
            self.db.executemany(
                f"insert or ignore into requests ({','.join(FIELDS)}) values ({','.join('?' * len(FIELDS))})",
                [tuple(r.get(k) for k in FIELDS) for r in rows])
            self.db.commit()
            added = self.db.total_changes - before
        if time.time() - self.cleaned > 3600:
            self.clean()
        return added

    def known(self, model, task, end):
        with self.lock:
            return self.db.execute("select 1 from requests where model=? and task=? and end=?",
                                   (model, task, end)).fetchone() is not None

    def clean(self, now=None):
        now = now or time.time()
        with self.lock:
            self.db.execute("delete from requests where end < ?", (now - KEEP_DAYS * 86400,))
            self.db.commit()
        self.cleaned = now

    def recent(self, limit=20):
        with self.lock:
            rows = self.db.execute("select * from requests order by end desc limit ?", (limit,)).fetchall()
        return [dict(r) for r in reversed(rows)]

    def query(self, days=7, model=None, limit=1000):
        sql, args = "select * from requests where end >= ?", [time.time() - days * 86400]
        if model:
            sql += " and model = ?"
            args.append(model)
        sql += " order by end desc limit ?"
        args.append(limit)
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def summary(self, days=7):
        """Per model: requests, tokens written, median write speed, energy."""
        rows = self.query(days=days, limit=100000)
        out = {}
        for r in rows:
            m = out.setdefault(r["model"], {"model": r["model"], "requests": 0, "written": 0, "speeds": [],
                                            "wh": 0.0, "wh_rows": 0, "wh_written": 0, "cut_off": 0})
            m["requests"] += 1
            m["written"] += r["written"] or 0
            if r["write_tps"]:
                m["speeds"].append(r["write_tps"])
            if r["wh"] is not None:
                m["wh"] += r["wh"]
                m["wh_rows"] += 1
                m["wh_written"] += r["written"] or 0
            if (r["result"] or "").startswith("cut"):
                m["cut_off"] += 1
        res = []
        for m in sorted(out.values(), key=lambda x: -x["requests"]):
            s = sorted(m.pop("speeds"))
            med = (s[len(s) // 2] if len(s) % 2 else (s[len(s) // 2 - 1] + s[len(s) // 2]) / 2) if s else None
            m["median_write_tps"] = round(med, 1) if med is not None else None
            m["wh"] = round(m["wh"], 1) if m["wh_rows"] else None
            m["wh_per_1k"] = round(1000 * m["wh"] / m["wh_written"], 2) if m["wh_written"] else None
            res.append(m)
        with self.lock:
            total, first = self.db.execute("select count(*), min(end) from requests").fetchone()
        return {"days": days, "models": res, "stored": total, "since": first}


def energy(samples, start, end, max_gap=10):
    """Watt-hours from (time, watts) samples between start and end.

    Each sample counts for the time until the next one (at most max_gap seconds).
    Returns (wh, avg_w), or (None, None) when samples cover less than 80% of the
    request, so a missing power reading never shows as a low number.
    """
    if end <= start:
        return None, None
    pts = [(t, w) for t, w in samples if w is not None and start - max_gap <= t <= end]
    if not pts:
        return None, None
    joules = covered = 0.0
    for i, (t, w) in enumerate(pts):
        t_next = pts[i + 1][0] if i + 1 < len(pts) else end
        a, b = max(t, start), min(t_next, t + max_gap, end)
        if b > a:
            joules += w * (b - a)
            covered += b - a
    if covered < 0.8 * (end - start):
        return None, None
    return round(joules / 3600, 3), round(joules / covered, 1)
