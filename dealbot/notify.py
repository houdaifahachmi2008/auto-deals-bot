import html
import os

import requests

TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
OWNERS = [c.strip() for c in CHAT_ID.split(",") if c.strip()]
members = []  # extra ontvangers die de eigenaar heeft goedgekeurd


def send(text, preview=True, preview_url=None, to=None):
    """Stuurt naar `to`, of anders naar de eigenaar(s) en alle goedgekeurde leden."""
    if not (TOKEN and OWNERS):
        print("[telegram niet ingesteld]\n" + text)
        return False
    for chat in to or OWNERS + [m for m in members if m not in OWNERS]:
        try:
            requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", timeout=20, json={
                "chat_id": chat, "text": text, "parse_mode": "HTML",
                "link_preview_options": {"is_disabled": not preview, "prefer_large_media": True,
                                         **({"url": preview_url} if preview_url else {})},
            })
        except requests.RequestException as e:
            print("telegram fout:", e)
    return True


def updates(offset):
    if not TOKEN:
        return []
    try:
        r = requests.get(f"https://api.telegram.org/bot{TOKEN}/getUpdates",
                         params={"offset": offset, "timeout": 0}, timeout=20)
        return r.json().get("result", [])
    except (requests.RequestException, ValueError):
        return []


def eur(v):
    return "€" + f"{int(round(v)):,}".replace(",", ".")


def deal_message(car, val, cfg):
    e = html.escape
    km = f"{car.km:,}".replace(",", ".") + " km" if car.km is not None else "? km"
    specs = " · ".join(x for x in (str(car.year or "?"), km, car.fuel, car.gearbox) if x)
    where = " · ".join(x for x in (car.city, car.seller) if x)
    lines = [
        f"🚗 <b>DEAL: {e(car.title[:90])}</b>",
        "",
        f"💶 Prijs: <b>{eur(car.price)}</b>" + (f" ({e(car.price_note)})" if car.price_note else ""),
        f"📊 Marktwaarde: ±{eur(val['median'])} ({val['n']} vergelijkbare, {eur(val['p25'])}–{eur(val['p75'])})",
        f"💰 Geschatte winst: <b>{eur(val['profit'])}</b> (na ±{eur(cfg.costs)} kosten)",
        f"📅 {e(specs)}",
    ]
    if where:
        lines.append(f"📍 {e(where)}")
    if car.extra.get("price_label"):
        lines.append(f"🏷️ AutoScout24-label: {e(car.extra['price_label'])}")
    for w in val.get("warnings", []):
        lines.append(f"⚠️ {e(w)}")
    if val.get("examples"):
        lines += ["", "📈 <b>Vergelijkbare auto's die duurder te koop staan:</b>"]
        for c in val["examples"]:
            ckm = f"{c['km']:,}".replace(",", ".") + " km" if c.get("km") is not None else "? km"
            lines.append(f"• <a href=\"{e(c['url'])}\">{e((c.get('title') or '')[:45])}</a>\n"
                         f"   {c.get('year') or '?'} · {ckm} · <b>{eur(c['price'])}</b> (+{eur(c['price'] - car.price)})")
    lines += ["", f"🔗 <a href=\"{e(car.url)}\">Bekijk deze deal op {e(car.site)}</a>"]
    return "\n".join(lines)
