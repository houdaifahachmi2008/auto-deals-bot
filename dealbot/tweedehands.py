import html as htmllib
import json
import re

from . import http
from .model import Car, norm_fuel, norm_gearbox

SITE = "2dehands.be"
BASE = "https://www.2dehands.be"
API = BASE + "/lrp/api/search"
OK_PRICE = {"FIXED": "", "MIN_BID": "bieden vanaf"}

_brands = {}  # l2 id -> (key, name)


def _attrs(l):
    return {a["key"]: a.get("value") for a in l.get("attributes", [])}


def _int(v):
    try:
        return int(str(v).replace(".", "").strip())
    except (TypeError, ValueError):
        return None


def _parse(l):
    pi = l.get("priceInfo") or {}
    if pi.get("priceType") not in OK_PRICE:
        return None
    a = _attrs(l)
    brand = _brands.get(l.get("categoryId"), ("", ""))
    img = (l.get("imageUrls") or [""])[0]
    return Car(
        site=SITE, id=l["itemId"], url=BASE + l.get("vipUrl", ""), title=l.get("title", ""),
        make=brand[1], model=a.get("model") or "", price=int(pi.get("priceCents", 0) / 100),
        year=_int(a.get("constructionYear")), km=_int(a.get("mileage")),
        fuel=norm_fuel(a.get("fuel")), gearbox=norm_gearbox(a.get("transmission")),
        city=(l.get("location") or {}).get("cityName", ""), price_note=OK_PRICE[pi["priceType"]],
        text=f"{l.get('title', '')} {l.get('description', '')}",
        image=("https:" + img) if img.startswith("//") else img,
        extra={"brand_id": l.get("categoryId"), "priority": l.get("priorityProduct")},
    )


def _search(params):
    p = {"l1CategoryId": 91, "limit": 30, "viewOptions": "list-view"}
    p.update(params)
    r = http.get(API, params=p)
    if not r:
        raise RuntimeError("2dehands zoekopdracht mislukt")
    d = r.json()
    if "listings" not in d:
        raise RuntimeError("2dehands gaf onverwacht antwoord")
    for c in d.get("searchCategoryOptions", []):
        if c.get("parentId") == 91:
            _brands[c["id"]] = (c["key"], c["name"])
    return d


def new_listings(db, max_pages=12):
    """Nieuwste advertenties (sinds gisteren), tot we enkel nog gekende zien."""
    out = []
    for page in range(max_pages):
        d = _search({"offset": page * 30, "sortBy": "SORT_INDEX", "sortOrder": "DECREASING",
                     "attributesByKey[]": "offeredSince:Gisteren"})
        listings = d.get("listings", [])
        fresh = 0
        for l in listings:
            if db.is_seen(SITE, l["itemId"]):
                continue
            fresh += 1
            db.mark_seen(SITE, l["itemId"])
            car = _parse(l)
            if car:
                out.append(car)
        regular = [l for l in listings if l.get("priorityProduct") in (None, "NONE")]
        if not listings or (regular and all(db.is_seen(SITE, l["itemId"]) for l in regular) and fresh == 0):
            break
    return out


def _model_ids(db, brand_id):
    key = f"2dh_models_{brand_id}"
    cached = db.cache_get(key, 7 * 86400)
    if cached is not None:
        return cached
    brand_key = _brands.get(brand_id, ("", ""))[0]
    ids = {}
    if brand_key:
        r = http.get(f"{BASE}/l/auto-s/{brand_key}/")
        if r:
            pat = rf'href="/l/auto-s/{re.escape(brand_key)}/f/[^/"]+/(\d+)/[^"]*"[^>]*>([^<]+)<'
            for mid, label in re.findall(pat, r.text):
                ids[htmllib.unescape(label).strip()] = int(mid)
    db.cache_put(key, ids)
    return ids


def comparables(db, car):
    brand_id = car.extra.get("brand_id")
    mid = _model_ids(db, brand_id).get(car.model)
    if not (brand_id and mid and car.year and car.km is not None):
        return []
    lo, hi = _km_band(car.km)
    ck = f"2dhv2_comps_{mid}_{car.year}_{lo}_{hi}"
    cached = db.cache_get(ck, 12 * 3600)
    if cached is None:
        cached = []
        for page in range(3):
            d = _search({"offset": page * 30, "l2CategoryIds": brand_id, "attributesById[]": mid,
                         "attributeRanges[]": [f"constructionYear:{car.year - 1}:{car.year + 1}",
                                               f"mileage:{lo}:{hi}"]})
            for l in d.get("listings", []):
                c = _parse(l)
                if c and c.price > 300 and c.model == car.model:
                    cached.append(dict(site=SITE, id=c.id, year=c.year, km=c.km, fuel=c.fuel,
                                       gearbox=c.gearbox, price=c.price, url=c.url, title=c.title))
            if len(d.get("listings", [])) < 30:
                break
        db.cache_put(ck, cached)
    return cached


def _km_band(km):
    return max(0, int(km * 0.65) - 15000) // 5000 * 5000, (int(km * 1.35) + 15000) // 5000 * 5000


def details(car):
    """Volledige beschrijving + type verkoper ophalen."""
    r = http.get(car.url)
    if not r:
        return
    m = re.search(r'data-collapsable="description">(.*?)</div>', r.text, re.S)
    if m:
        desc = htmllib.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))
        car.text = f"{car.title} {desc}"
    m = re.search(r'"SellerType","scopeLevel":\d+,"value":"(\w+)"', r.text)
    if m:
        car.seller = "particulier" if m.group(1) == "CONSUMER" else "handelaar"
    m = re.search(r'window\.__CONFIG__\s*=\s*(\{.*?\});\s*</script>', r.text, re.S)
    if m:
        try:
            cd = json.loads(m.group(1))["listing"].get("carDetails") or {}
            if cd.get("hasNapStatus"):
                car.extra["nap"] = True
        except (ValueError, KeyError):
            pass
