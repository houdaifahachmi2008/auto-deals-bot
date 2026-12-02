import html
import os

import requests

TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")


def send(text, preview=True):
    if not (TOKEN and CHAT_ID):
        print("[telegram niet ingesteld]\n" + text)
        return False
    for chat in CHAT_ID.split(","):
        try:
            requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", timeout=20, json={
                "chat_id": chat.strip(), "text": text, "parse_mode": "HTML",
                "link_preview_options": {"is_disabled": not preview, "prefer_large_media": True},
            })
        except requests.RequestException as e:
            print("telegram fout:", e)
    return True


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
    lines += ["", f"🔗 <a href=\"{e(car.url)}\">Bekijk op {e(car.site)}</a>"]
    return "\n".join(lines)
