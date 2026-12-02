import statistics

from .filters import problems


def _pct(sorted_vals, q):
    i = (len(sorted_vals) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (i - lo)


def pick(car, comps):
    seen, out = {}, []
    for c in comps:
        k = (c["site"], c["id"])
        if k in seen:
            if c.get("url") and not seen[k].get("url"):
                seen[k].update(c)
            continue
        if c["id"] == car.id or (car.fuel and c.get("fuel") and c["fuel"] != car.fuel):
            continue
        c = dict(c)
        seen[k] = c
        out.append(c)
    same_gear = [c for c in out if not car.gearbox or not c.get("gearbox") or c["gearbox"] == car.gearbox]
    return same_gear if len(same_gear) >= 6 else out


def examples(car, comps, med, n=3):
    """Vergelijkbare advertenties (met link) die duurder te koop staan, dicht bij de marktwaarde."""
    pricier = [c for c in comps if c.get("url") and c["price"] >= car.price + 500]
    pricier.sort(key=lambda c: abs(c["price"] - med))
    return sorted(pricier[:n], key=lambda c: c["price"])


def value(car, comps, cfg):
    comps = pick(car, comps)
    prices = sorted(c["price"] for c in comps)
    if len(prices) < cfg.min_comps:
        return None
    med = statistics.median(prices)
    lo, hi = 0.45 * med, 2.2 * med
    prices = [p for p in prices if lo <= p <= hi]  # rare uitschieters weg
    if len(prices) < cfg.min_comps:
        return None
    med = statistics.median(prices)
    # Voorzichtig rekenen: 40e percentiel i.p.v. mediaan, en verkopen iets onder die prijs.
    resale = _pct(prices, 0.4) * cfg.resale_factor
    val = dict(n=len(prices), median=med, p25=_pct(prices, 0.25), p75=_pct(prices, 0.75),
               profit=resale - car.price - cfg.costs, ratio=car.price / med, warnings=[],
               examples=examples(car, [c for c in comps if lo <= c["price"] <= hi], med))
    if val["ratio"] < 0.55:
        val["warnings"].append("Prijs is opvallend laag: check goed op oplichting of verborgen schade.")
    if car.price_note:
        val["warnings"].append("Prijs is 'bieden vanaf': de echte prijs ligt mogelijk hoger.")
    if car.km is not None and car.km < 1000 and car.year and car.year < 2024:
        val["warnings"].append("Kilometerstand lijkt niet juist ingevuld.")
    return val


def check(car, comps, cfg):
    """Geeft (val, reden) terug; val is None als het geen deal is."""
    if not (car.year and car.km is not None and car.model):
        return None, "onvolledig"
    if not (cfg.min_price <= car.price <= cfg.max_price):
        return None, "prijsgrens"
    if car.year < cfg.min_year or not (cfg.min_km <= car.km <= cfg.max_km):
        return None, "te oud / te veel km"
    if car.model.lower().startswith("overige"):
        return None, "onbekend model"
    bad = problems(car.text)
    if bad:
        return None, "staat: " + ", ".join(bad[:3])
    val = value(car, comps, cfg)
    if not val:
        return None, "te weinig vergelijkbare"
    if val["ratio"] < cfg.min_ratio:
        return None, "te goedkoop om waar te zijn"
    if val["profit"] < cfg.min_profit:
        return None, f"winst {int(val['profit'])}"
    return val, "deal"
