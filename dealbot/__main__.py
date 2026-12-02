import os
import time
import traceback
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from . import autoscout, notify, tweedehands
from .db import DB
from .valuation import check

TZ = ZoneInfo("Europe/Brussels")
SOURCES = [tweedehands, autoscout]


def env_int(name, default):
    try:
        return int(os.environ.get(name) or default)
    except ValueError:
        return default


@dataclass
class Config:
    min_profit: int = env_int("MIN_WINST", 1000)
    costs: int = env_int("KOSTEN", 400)              # poetsen, keuring, kleine herstelling
    resale_factor: float = env_int("VERKOOP_PROCENT", 95) / 100  # je verkoopt iets onder de marktprijs
    min_price: int = env_int("MIN_PRIJS", 1500)
    max_price: int = env_int("MAX_PRIJS", 40000)
    min_year: int = env_int("MIN_BOUWJAAR", 2006)
    max_km: int = env_int("MAX_KM", 250000)
    min_km: int = env_int("MIN_KM", 5000)            # (bijna) nieuwe wagens zijn geen doorverkoop-deals
    min_comps: int = env_int("MIN_VERGELIJKBARE", 6)
    min_ratio: float = env_int("MIN_PROCENT_VAN_MARKT", 40) / 100
    interval: int = env_int("INTERVAL_SECONDEN", 240)
    run_minutes: int = env_int("RUN_MINUTEN", 345)


def process(db, src, car, cfg, stats):
    db.add_obs(car)
    if db.was_sent(car.site, car.id):
        return
    local = db.comps(car.key, car.year or 0, int((car.km or 0) * 0.65) - 15000, int((car.km or 0) * 1.35) + 15000)
    # Snelle voorselectie met eigen database om onnodige opzoekingen te vermijden.
    val, reason = check(car, local, cfg)
    if reason in ("onvolledig", "prijsgrens", "te oud / te veel km", "onbekend model") or reason.startswith("staat"):
        return
    if val is None and len(local) >= 12 and reason.startswith("winst") and int(reason.split()[1]) < -1500:
        return
    comps = local + src.comparables(db, car)
    stats["evaluated"] += 1
    val, reason = check(car, comps, cfg)
    if not val:
        return
    src.details(car)  # volledige beschrijving: nogmaals op schade checken
    val, reason = check(car, comps, cfg)
    if not val:
        print(f"  afgekeurd na details: {car.title} ({reason})")
        return
    print(f"  DEAL {car.site} {car.title} {car.price} winst {int(val['profit'])}")
    if notify.send(notify.deal_message(car, val, cfg)):
        db.mark_sent(car.site, car.id)
    stats["deals"] += 1


def daily(db, stats, errors):
    now = datetime.now(TZ)
    today = now.strftime("%Y-%m-%d")
    day = db.meta_get("day", {})
    if day.get("date") != today:
        day = {"date": today, "scanned": 0, "deals": 0, "reported": False}
    day["scanned"] += stats["scanned"]
    day["deals"] += stats["deals"]
    if now.hour >= 21 and not day["reported"]:
        msg = (f"✅ Auto-dealbot draait. Vandaag {day['scanned']} nieuwe advertenties bekeken, "
               f"{day['deals']} deal(s) gestuurd.")
        if errors:
            msg += "\n⚠️ Problemen: " + "; ".join(f"{k} ({v}x)" for k, v in errors.items())
        notify.send(msg, preview=False)
        day["reported"] = True
    db.meta_set("day", day)


def main():
    cfg = Config()
    db = DB(os.environ.get("DB_PATH", "state/bot.db"))
    if not db.meta_get("welcomed") and notify.send("🤖 Auto-dealbot staat aan! Ik scan 2dehands.be/2ememain.be en AutoScout24 elke paar "
                    f"minuten en stuur je een bericht bij ≥ €{cfg.min_profit} geschatte winst.", preview=False):
        db.meta_set("welcomed", True)
    end = time.time() + cfg.run_minutes * 60
    errors = {}
    while True:
        start = time.time()
        stats = {"scanned": 0, "evaluated": 0, "deals": 0}
        for src in SOURCES:
            try:
                cars = src.new_listings(db)
                print(f"{src.SITE}: {len(cars)} nieuwe advertenties", flush=True)
                stats["scanned"] += len(cars)
                for i, car in enumerate(cars):
                    if i % 20 == 0:
                        db.commit()
                    try:
                        process(db, src, car, cfg, stats)
                    except Exception:
                        traceback.print_exc()
                db.commit()
            except Exception as e:
                errors[src.SITE] = errors.get(src.SITE, 0) + 1
                print(f"fout bij {src.SITE}: {e}")
        daily(db, stats, errors)
        db.commit()
        print(f"{datetime.now(TZ):%H:%M} nieuw={stats['scanned']} beoordeeld={stats['evaluated']} "
              f"deals={stats['deals']} ({time.time() - start:.0f}s)", flush=True)
        if time.time() + cfg.interval > end:
            break
        time.sleep(max(10, cfg.interval - (time.time() - start)))
    if datetime.now(TZ).day == 1:
        db.prune()


if __name__ == "__main__":
    main()
