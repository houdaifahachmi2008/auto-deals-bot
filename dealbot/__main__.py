import html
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
    if notify.send(notify.deal_message(car, val, cfg), preview_url=car.url):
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


HELP = ("Commando's:\n/budget 5000 – maximumprijs van de auto\n/winst 1000 – minimum winst\n"
        "/instellingen – huidige instellingen\n/leden – wie krijgt de meldingen")


def settings_text(cfg):
    return (f"⚙️ Budget (max prijs): {notify.eur(cfg.max_price)}\n"
            f"💰 Minimum winst: {notify.eur(cfg.min_profit)}\n"
            f"🔧 Kosten ingerekend: {notify.eur(cfg.costs)}")


def apply_settings(db, cfg):
    s = db.meta_get("settings", {})
    cfg.max_price = s.get("max_price", cfg.max_price)
    cfg.min_profit = s.get("min_profit", cfg.min_profit)


_last_cmd = 0


def _name(msg):
    f = msg.get("from") or msg.get("chat") or {}
    n = " ".join(x for x in (f.get("first_name"), f.get("last_name")) if x) or "Onbekend"
    return n + (f" (@{f['username']})" if f.get("username") else "")


def load_members(db):
    notify.members = list(db.meta_get("members", {}))


def member_command(db, cid, cmd, msg):
    members, pending = db.meta_get("members", {}), db.meta_get("pending", {})
    if cid in members:
        if cmd == "stop":
            members.pop(cid)
            notify.send("Je ontvangt geen meldingen meer. Stuur /start om opnieuw aan te vragen.", to=[cid])
        else:
            notify.send("✅ Je bent ingeschreven en krijgt de deals automatisch. Stuur /stop om uit te schrijven.", to=[cid])
    else:
        if cid not in pending:
            pending[cid] = _name(msg)
            for o in notify.OWNERS:
                notify.send(f"👤 {html.escape(pending[cid])} wil de deal-meldingen ontvangen.\n"
                            f"Tik op /toevoegen_{cid} om goed te keuren.", to=[o])
        notify.send("📨 Je aanvraag is naar de eigenaar gestuurd. Je krijgt een bericht zodra je bent goedgekeurd.", to=[cid])
    db.meta_set("members", members)
    db.meta_set("pending", pending)
    load_members(db)


def owner_command(db, cfg, cid, cmd, arg):
    members, pending = db.meta_get("members", {}), db.meta_get("pending", {})
    num = int("".join(ch for ch in arg if ch.isdigit()) or 0)
    s = db.meta_get("settings", {})
    reply = None
    if cmd in ("budget", "max", "maxprijs") and num >= cfg.min_price:
        s["max_price"] = num
        reply = f"✅ Budget aangepast: ik zoek nu auto's tot {notify.eur(num)}."
    elif cmd in ("budget", "max", "maxprijs"):
        reply = f"Geef een bedrag vanaf {notify.eur(cfg.min_price)}, bv. /budget 5000"
    elif cmd in ("winst", "minwinst") and num > 0:
        s["min_profit"] = num
        reply = f"✅ Minimum winst aangepast naar {notify.eur(num)}."
    elif cmd in ("instellingen", "status", "settings"):
        reply = settings_text(cfg) if not (members or pending) else None
    elif cmd == "toevoegen" and arg in pending:
        members[arg] = pending.pop(arg)
        reply = f"✅ {html.escape(members[arg])} krijgt nu ook de meldingen."
        notify.send("✅ Je bent goedgekeurd! Je krijgt vanaf nu de auto-deals. Stuur /stop om uit te schrijven.", to=[arg])
    elif cmd == "verwijderen" and arg in members:
        reply = f"🗑️ {html.escape(members.pop(arg))} krijgt geen meldingen meer."
        notify.send("Je ontvangt geen meldingen meer van deze bot.", to=[arg])
    elif cmd in ("toevoegen", "verwijderen"):
        reply = "Die persoon staat niet in de lijst. Stuur /leden voor het overzicht."
    elif cmd != "leden":
        reply = HELP
    if reply is None:
        lines = [settings_text(cfg), "", "👥 Leden:"] if cmd != "leden" else ["👥 Leden:"]
        lines += [f"• {html.escape(n)} – /verwijderen_{i}" for i, n in members.items()] or ["(nog niemand)"]
        lines += [f"⏳ {html.escape(n)} wacht – /toevoegen_{i}" for i, n in pending.items()]
        reply = "\n".join(lines)
    db.meta_set("settings", s)
    db.meta_set("members", members)
    db.meta_set("pending", pending)
    apply_settings(db, cfg)
    load_members(db)
    notify.send(reply, preview=False, to=[cid])


def commands(db, cfg, every=30):
    """Telegram-berichten verwerken: instellingen van de eigenaar en aanvragen van anderen."""
    global _last_cmd
    if time.time() - _last_cmd < every:
        return
    _last_cmd = time.time()
    offset = db.meta_get("tg_offset", 0)
    for u in notify.updates(offset):
        db.meta_set("tg_offset", u["update_id"] + 1)
        msg = u.get("message") or {}
        chat = msg.get("chat") or {}
        cid = str(chat.get("id"))
        parts = (msg.get("text") or "").strip().split(maxsplit=1)
        if not parts or chat.get("type") not in (None, "private"):
            continue
        cmd, _, arg = parts[0].lstrip("/").split("@")[0].lower().partition("_")
        arg = (arg or (parts[1] if len(parts) > 1 else "")).strip()
        try:
            if cid in notify.OWNERS:
                owner_command(db, cfg, cid, cmd, arg)
            else:
                member_command(db, cid, cmd, msg)
        except Exception:
            traceback.print_exc()
    db.commit()


def main():
    cfg = Config()
    db = DB(os.environ.get("DB_PATH", "state/bot.db"))
    apply_settings(db, cfg)
    load_members(db)
    if not db.meta_get("welcomed") and notify.send("🤖 Auto-dealbot staat aan! Ik scan 2dehands.be/2ememain.be en AutoScout24 elke paar "
                    f"minuten en stuur je een bericht bij ≥ €{cfg.min_profit} geschatte winst.", preview=False):
        db.meta_set("welcomed", True)
    end = time.time() + cfg.run_minutes * 60
    errors = {}
    while True:
        start = time.time()
        stats = {"scanned": 0, "evaluated": 0, "deals": 0}
        try:
            commands(db, cfg)
        except Exception:
            traceback.print_exc()
        for src in SOURCES:
            try:
                cars = src.new_listings(db)
                print(f"{src.SITE}: {len(cars)} nieuwe advertenties", flush=True)
                stats["scanned"] += len(cars)
                for i, car in enumerate(cars):
                    if i % 20 == 0:
                        db.commit()
                    try:
                        commands(db, cfg)
                    except Exception:
                        traceback.print_exc()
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
        wake = start + max(cfg.interval, time.time() - start + 10)
        while time.time() < wake:  # tijdens het wachten blijven reageren op Telegram
            time.sleep(min(10, max(0, wake - time.time())))
            try:
                commands(db, cfg, every=10)
            except Exception:
                traceback.print_exc()
    if datetime.now(TZ).day == 1:
        db.prune()


if __name__ == "__main__":
    main()
