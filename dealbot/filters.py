import re

NEGATED = re.compile(
    r"\b(geen|zonder|nooit|niet|aucune?|pas\s+d[e']?|sans|jamais|non|no|zero|0)\s+(\w+\s+)?"
    r"(schade\w*|ongeval\w*|accident\w*|problee?m\w*|problème\w*|probleme\w*|panne\w*|défaut\w*|defect\w*|"
    r"krassen|deuken|lek\w*|fuite\w*|rouille|roest|sinistre\w*)",
    re.I)

BAD = [
    r"defect", r"defekt", r"kapot", r"schade", r"beschadigd", r"ongeval", r"accident", r"sinistr",
    r"\bpanne\b", r"motorprobl", r"motor\s*probl", r"probl[eè]me?\s+(moteur|bo[iî]te|embrayage|turbo)",
    r"bo[iî]te\s+(de\s+vitesse\s+)?(hs|cass)", r"\bhs\b", r"hors\s+service", r"onderdelen", r"pi[eè]ces",
    r"\bexport", r"marchand", r"handelaar", r"zonder\s+keuring", r"niet\s+gekeurd", r"sans\s+(contr[oô]le|ct)",
    r"rijdt\s+niet", r"start\s+niet", r"d[ée]marre\s+pas", r"ne\s+roule\s+pas", r"opknapper", r"projectwagen",
    r"\bepave\b", r"[ée]pave", r"carcasse", r"brandschade", r"waterschade", r"hagel", r"gr[eê]l",
    r"rood\s+(formulier|kaart)", r"carte\s+rouge", r"motor\s+(lampje|lamp|brandt)", r"voyant", r"rammel",
    r"koppeling\s+(versleten|moet|kapot)", r"embrayage\s+(us|à\s+changer|a\s+changer)", r"te\s+herstellen",
    r"à\s+r[ée]parer", r"a\s+reparer", r"mechanic\w*\s+probl", r"needs\s+repair", r"damaged", r"for\s+parts",
    r"\bleasing\b", r"per\s+maand", r"/\s*maand", r"par\s+mois", r"/\s*mois", r"\bp/m\b", r"huurkoop",
    r"\bruil\b", r"[ée]change\b", r"inkoop", r"wij\s+kopen", r"nous\s+achetons", r"rachat", r"gezocht", r"cherche",
]
BAD_RE = re.compile("|".join(BAD), re.I)


def problems(text):
    cleaned = NEGATED.sub(" ", text or "")
    return sorted({m.group(0).lower().strip() for m in BAD_RE.finditer(cleaned)})
