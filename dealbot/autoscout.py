import json
import re

from . import http
from .model import Car, norm_fuel, norm_gearbox

SITE = "AutoScout24"
BASE = "https://www.autoscout24.be"
LABELS = {"top-price": "topprijs", "good-price": "goede prijs", "fair-price": "eerlijke prijs",
          "toolow-price": "verdacht lage prijs", "somewhat-expensive": "iets duur", "expensive": "duur"}
FUEL_PARAM = {"diesel": "D", "benzine": "B", "elektrisch": "E", "lpg": "L", "cng": "C"}


def _page(params):
    r = http.get(BASE + "/nl/lst", params=params, min_gap=2.5)
    if not r:
        raise RuntimeError("AutoScout24 zoekopdracht mislukt")
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', r.text, re.S)
    if not m:
        raise RuntimeError("AutoScout24: geen data op pagina")
    return json.loads(m.group(1))["props"]["pageProps"]


def _parse(x):
    v, t, p = x.get("vehicle", {}), x.get("tracking", {}), x.get("price", {})
    reg = t.get("firstRegistration") or ""
    year = int(reg[-4:]) if re.fullmatch(r"\d{2}-\d{4}", reg) else None
    try:
        km = int(t.get("mileage"))
    except (TypeError, ValueError):
        km = None
    tax = dict(re.findall(r"(\w+):(\d*)", t.get("modelTaxonomy", "")))
    price = p.get("priceRaw") or 0
    if not price or p.get("isConditionalPrice"):
        return None
    seller = x.get("seller", {})
    label = (t.get("priceLabel") or "").strip()
    return Car(
        site=SITE, id=x["id"], url=BASE + x.get("url", ""),
        title=" ".join(s for s in (v.get("make"), v.get("model"), v.get("modelVersionInput")) if s),
        make=v.get("make", ""), model=v.get("modelGroup") or v.get("model") or "", price=int(price),
        year=year, km=km, fuel=norm_fuel(v.get("fuel") or t.get("fuelType")),
        gearbox=norm_gearbox(v.get("transmission")), city=x.get("location", {}).get("city", ""),
        seller="particulier" if seller.get("type") == "PrivateSeller" else "handelaar",
        text=" ".join(str(s) for s in (v.get("modelVersionInput"), v.get("subtitle")) if s),
        image=(x.get("images") or [""])[0],
        extra={"make_id": tax.get("make_id"), "model_id": tax.get("model_group_id"),
               "price_label": LABELS.get(label, ""), "raw_label": label},
    )


def new_listings(db, max_pages=8):
    out = []
    for page in range(1, max_pages + 1):
        pp = _page({"atype": "C", "cy": "B", "sort": "age", "desc": 1, "ustate": "N,U", "page": page})
        listings = pp.get("listings", [])
        fresh = 0
        for x in listings:
            if db.is_seen(SITE, x["id"]):
                continue
            fresh += 1
            db.mark_seen(SITE, x["id"])
            car = _parse(x)
            if car:
                out.append(car)
        if not listings or fresh == 0:
            break
    return out


def comparables(db, car):
    mk, md = car.extra.get("make_id"), car.extra.get("model_id")
    if not (mk and md and car.year and car.km is not None):
        return []
    lo = max(0, int(car.km * 0.65) - 15000) // 5000 * 5000
    hi = (int(car.km * 1.35) + 15000) // 5000 * 5000
    fuel = FUEL_PARAM.get(car.fuel, "")
    ck = f"as24v2_comps_{mk}_{md}_{car.year}_{lo}_{hi}_{fuel}"
    cached = db.cache_get(ck, 12 * 3600)
    if cached is None:
        cached = []
        for page in (1, 2):
            params = {"atype": "C", "cy": "B", "mmmv": f"{mk}|{md}||", "fregfrom": car.year - 1,
                      "fregto": car.year + 1, "kmfrom": lo, "kmto": hi, "ustate": "N,U", "page": page}
            if fuel:
                params["fuel"] = fuel
            pp = _page(params)
            for x in pp.get("listings", []):
                c = _parse(x)
                if c and c.price > 300:
                    cached.append(dict(site=SITE, id=c.id, year=c.year, km=c.km, fuel=c.fuel,
                                       gearbox=c.gearbox, price=c.price, url=c.url, title=c.title))
            if (pp.get("numberOfPages") or 1) <= page:
                break
        db.cache_put(ck, cached)
    return cached


def details(car):
    pass
