import random
import time

import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

_session = requests.Session()
_session.headers.update({"User-Agent": UA, "Accept-Language": "nl-BE,nl;q=0.9,fr;q=0.8"})
_last = 0.0


def get(url, params=None, min_gap=1.5, tries=3):
    """Polite GET: at least `min_gap` seconds between requests, simple retry."""
    global _last
    for attempt in range(tries):
        wait = _last + min_gap + random.random() - time.time()
        if wait > 0:
            time.sleep(wait)
        _last = time.time()
        try:
            r = _session.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r
            if r.status_code in (403, 429, 503):
                time.sleep(20 * (attempt + 1))
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
    return None
