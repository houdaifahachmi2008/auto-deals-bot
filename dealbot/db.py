import json
import sqlite3
import time

SCHEMA = """
create table if not exists seen (site text, id text, ts real, primary key (site, id));
create table if not exists obs (site text, id text, key text, year int, km int, fuel text,
    price int, ts real, primary key (site, id));
create index if not exists obs_key on obs (key, year);
create table if not exists sent (site text, id text, ts real, primary key (site, id));
create table if not exists cache (k text primary key, v text, ts real);
create table if not exists meta (k text primary key, v text);
"""


class DB:
    def __init__(self, path):
        self.c = sqlite3.connect(path)
        self.c.executescript(SCHEMA)

    def commit(self):
        self.c.commit()

    def is_seen(self, site, id_):
        return self.c.execute("select 1 from seen where site=? and id=?", (site, id_)).fetchone() is not None

    def mark_seen(self, site, id_):
        self.c.execute("insert or ignore into seen values (?,?,?)", (site, id_, time.time()))

    def add_obs(self, car):
        if not (car.price and car.year and car.km is not None and car.model):
            return
        self.c.execute("insert or replace into obs values (?,?,?,?,?,?,?,?)",
                       (car.site, car.id, car.key, car.year, car.km, car.fuel, car.price, time.time()))

    def comps(self, key, year, km_lo, km_hi, max_age_days=45):
        rows = self.c.execute(
            "select site, id, year, km, fuel, price from obs where key=? and year between ? and ? "
            "and km between ? and ? and ts > ?",
            (key, year - 1, year + 1, km_lo, km_hi, time.time() - max_age_days * 86400)).fetchall()
        return [dict(site=r[0], id=r[1], year=r[2], km=r[3], fuel=r[4], price=r[5]) for r in rows]

    def was_sent(self, site, id_):
        return self.c.execute("select 1 from sent where site=? and id=?", (site, id_)).fetchone() is not None

    def mark_sent(self, site, id_):
        self.c.execute("insert or ignore into sent values (?,?,?)", (site, id_, time.time()))

    def cache_get(self, k, max_age):
        r = self.c.execute("select v, ts from cache where k=?", (k,)).fetchone()
        if r and time.time() - r[1] < max_age:
            return json.loads(r[0])
        return None

    def cache_put(self, k, v):
        self.c.execute("insert or replace into cache values (?,?,?)", (k, json.dumps(v), time.time()))

    def meta_get(self, k, default=None):
        r = self.c.execute("select v from meta where k=?", (k,)).fetchone()
        return json.loads(r[0]) if r else default

    def meta_set(self, k, v):
        self.c.execute("insert or replace into meta values (?,?)", (k, json.dumps(v)))

    def prune(self):
        old = time.time() - 60 * 86400
        for t in ("seen", "obs", "sent", "cache"):
            self.c.execute(f"delete from {t} where ts < ?", (old,))
        self.c.commit()
