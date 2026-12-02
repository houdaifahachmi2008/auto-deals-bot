import re
from dataclasses import dataclass, field


@dataclass
class Car:
    site: str
    id: str
    url: str
    title: str
    make: str
    model: str
    price: int
    year: int | None
    km: int | None
    fuel: str = ""
    gearbox: str = ""
    city: str = ""
    seller: str = ""          # "particulier" / "handelaar"
    price_note: str = ""      # bv. "bieden vanaf"
    text: str = ""            # titel + beschrijving (voor schade-woorden)
    image: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def key(self):
        return model_key(self.make, self.model)


def norm(s):
    s = (s or "").lower()
    s = s.replace("ë", "e").replace("é", "e").replace("è", "e")
    return re.sub(r"[^a-z0-9]", "", s)


def model_key(make, model):
    m = norm(model)
    for suffix in ("klasse", "reeks", "serie", "series", "class"):
        if m.endswith(suffix) and len(m) > len(suffix):
            m = m[: -len(suffix)]
    return f"{norm(make)}|{m}"


FUEL_MAP = {
    "benzine": "benzine", "essence": "benzine", "b": "benzine",
    "diesel": "diesel", "d": "diesel",
    "elektrisch": "elektrisch", "electrique": "elektrisch", "e": "elektrisch",
    "lpg": "lpg", "cng": "cng", "l": "lpg", "c": "cng",
}


def norm_fuel(s):
    s = norm(s)
    if not s:
        return ""
    if "hybr" in s or s in ("2", "m", "o"):
        return "hybride"
    for k, v in FUEL_MAP.items():
        if s == k or s.startswith(k):
            return v
    return s


def norm_gearbox(s):
    s = norm(s)
    if not s:
        return ""
    if "auto" in s:
        return "automaat"
    if "hand" in s or "manu" in s:
        return "manueel"
    return s
