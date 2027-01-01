"""
probe_slugs.py — A BetExplorer osszes ATP/WTA torna-slugja, es a
TOURNAMENT_MAP kulcsszavainak illeszkedes-ellenorzese.

A BetExplorer az URL-ben hordozza a turat es a tornat:
    /tennis/atp-singles/<slug>/...
Ez stabilabb, mint a megjelenitett nev, de KOTOJELES ("monte-carlo"),
a terkep kulcsszavai viszont szokozosek ("monte carlo"). Ez a szonda
megmondja, melyik kulcsszo nem talal egyetlen slugra sem.
"""
import re, sys, time, random
sys.path.insert(0, ".")

from bs4 import BeautifulSoup
from fetch_matches import ATP_MAP, WTA_MAP, EXCLUDE

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


def fetch(url):
    import cloudscraper
    s = cloudscraper.create_scraper(
        browser={"browser": "chrome", "platform": "windows", "mobile": False})
    time.sleep(random.uniform(1.5, 3.0))
    r = s.get(url, timeout=30, headers={"User-Agent": UA,
                                       "Referer": "https://www.google.com/"})
    return r.text if r.status_code == 200 else ""


def slugs_for(tour_path):
    """tour_path: 'atp-singles' | 'wta-singles'. Visszaad: {slug: megjelenitett nev}"""
    out = {}
    for url in ("https://www.betexplorer.com/tennis/%s/" % tour_path,
                "https://www.betexplorer.com/tennis/%s/archive/" % tour_path):
        html = fetch(url)
        if not html:
            print("   (%s: nem jott le)" % url)
            continue
        soup = BeautifulSoup(html, "lxml")
        pat = re.compile(r"^/tennis/%s/([^/]+)/?$" % re.escape(tour_path))
        for a in soup.find_all("a"):
            m = pat.match(a.get("href") or "")
            if m:
                out.setdefault(m.group(1),
                               re.sub(r"\s+", " ", a.get_text(strip=True))[:48])
    return out


def check(label, tour_map, slugs):
    print("\n" + "=" * 78)
    print("%s — %d torna-slug a BetExplorerrol" % (label, len(slugs)))
    print("=" * 78)
    for s in sorted(slugs):
        print("   %-34s %s" % (s, slugs[s]))

    # normalizalt slug, ahogy a classify() latna
    norm = {s: s.replace("-", " ") for s in slugs}

    print("\n--- kulcsszo-illeszkedes ---")
    unmatched = []
    for kws, surf, cat, tour in tour_map:
        hits = sorted(s for s, n in norm.items() if any(k in n for k in kws))
        if not hits:
            unmatched.append((kws, surf, cat))
            print("   ✗ NINCS TALALAT  %-13s %-7s %s" % (surf, cat, kws))
        elif len(hits) > 1:
            print("   ! TOBB TALALAT   %-13s %-7s %s -> %s" % (surf, cat, kws[0], hits))

    print("\n--- slug, amit a terkep NEM ismer (es nem EXCLUDE) ---")
    for s in sorted(slugs):
        n = norm[s]
        if any(x in n for x in EXCLUDE):
            continue
        if not any(any(k in n for k in kws) for kws, _, _, _ in tour_map):
            print("   ? %-34s %s" % (s, slugs[s]))

    print("\n%s osszegzes: %d kulcsszo-sor nem talal slugot." % (label, len(unmatched)))


if __name__ == "__main__":
    atp = slugs_for("atp-singles")
    wta = slugs_for("wta-singles")
    check("ATP", ATP_MAP, atp)
    check("WTA", WTA_MAP, wta)
    print("\n[probe_slugs] kesz")
