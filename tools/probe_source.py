"""
probe_source.py — Uj adatforras felderitese.

A TennisExplorer 2026 vegen megszunt (a Flashscore-ra iranyit at, JS-bol
renderel, a HTML-ben nulla <tr>). Ez a szonda vegigprobal tobb jelolt URL-t,
es kiirja, amibol a parsert meg lehet irni: statusz, title, tabla-szerkezet,
gyakori class-nevek, es nehany minta-sor.

Futtatas: GitHub Actions -> "Forras szonda" workflow (kezi inditas).
Helyben nem fut: a konteneri proxy tiltja ezeket a hostokat.
"""
import re, sys, time, random
from collections import Counter

from bs4 import BeautifulSoup

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

CANDIDATES = [
    # BetExplorer — a TennisExplorer testveroldala, szerveroldali HTML + odds
    "https://www.betexplorer.com/tennis/",
    "https://www.betexplorer.com/next/tennis/",
    "https://www.betexplorer.com/tennis/atp-singles/",
    "https://www.betexplorer.com/results/tennis/",
    # naptari nezetek (ha vannak)
    "https://www.betexplorer.com/tennis/?date=2027-01-01",
    # a regi forras — csak hogy a logban fekete-feheren ott legyen
    "https://www.tennisexplorer.com/matches/?type=atp-single",
]

MAXLEN = 1200


def fetch(url):
    try:
        import cloudscraper
        s = cloudscraper.create_scraper(
            browser={"browser": "chrome", "platform": "windows", "mobile": False})
        # BetExplorer 18+ kapu: cookie-val atugorhato
        s.cookies.set("beget", "1", domain=".betexplorer.com")
        s.cookies.set("adult", "1", domain=".betexplorer.com")
        time.sleep(random.uniform(1.5, 3.0))
        r = s.get(url, timeout=30, headers={"User-Agent": UA,
                                           "Referer": "https://www.google.com/"})
        return r.status_code, r.text, "cloudscraper"
    except Exception as e:
        return None, "", "cloudscraper kivetel: %s" % e


def title_of(html):
    m = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.I | re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip()[:140] if m else "(nincs)"


def report(url):
    print("\n" + "=" * 78)
    print("URL: %s" % url)
    print("=" * 78)
    code, html, how = fetch(url)
    if code is None:
        print("  !! %s" % how)
        return
    print("  HTTP %s | %d kar | %s" % (code, len(html), how))
    print("  title: %s" % title_of(html))
    if not html or len(html) < 2000:
        print("  (tul rovid, nincs mit elemezni)")
        return

    soup = BeautifulSoup(html, "lxml")
    trs    = soup.find_all("tr")
    tables = soup.find_all("table")
    print("  <table>=%d  <tr>=%d  <a href*=/tennis/>=%d"
          % (len(tables), len(trs),
             len([a for a in soup.find_all("a") if "/tennis/" in (a.get("href") or "")])))

    # Gyakori class-nevek — ebbol latszik a sorok/cellak szerkezete
    for tag in ("table", "tr", "td", "div"):
        cnt = Counter()
        for el in soup.find_all(tag):
            cls = " ".join(el.get("class") or [])
            if cls:
                cnt[cls] += 1
        if cnt:
            top = ", ".join("%s(%d)" % (k, v) for k, v in cnt.most_common(8))
            print("  %-6s class: %s" % ("<%s>" % tag, top))

    # Odds-gyanus cellak: tizedespontos szamok 1.01-99.00 kozott
    odds_like = [td.get_text(strip=True) for td in soup.find_all("td")
                 if re.match(r"^\d{1,2}\.\d{2}$", td.get_text(strip=True) or "")]
    print("  odds-gyanus <td>: %d  (pl. %s)" % (len(odds_like), odds_like[:8]))

    # Idopont-gyanus cellak
    time_like = [td.get_text(strip=True) for td in soup.find_all("td")
                 if re.search(r"\b\d{1,2}:\d{2}\b", td.get_text(strip=True) or "")]
    print("  ido-gyanus <td>:  %d  (pl. %s)" % (len(time_like), time_like[:6]))

    # Minta-sorok: az elso nehany sor, amiben van link ES (ido VAGY odds)
    shown = 0
    for tr in trs:
        txt = tr.get_text(" ", strip=True)
        if not tr.find("a"):
            continue
        if not (re.search(r"\b\d{1,2}:\d{2}\b", txt) or
                re.search(r"\b\d{1,2}\.\d{2}\b", txt)):
            continue
        raw = re.sub(r"\s+", " ", str(tr))
        print("  --- minta sor %d ---" % (shown + 1))
        print("  %s" % raw[:MAXLEN])
        shown += 1
        if shown >= 3:
            break
    if not shown:
        # nincs tablazatos sor: mutassuk a linkek elejet, hatha lista-szerkezet
        links = [(a.get("href"), re.sub(r"\s+", " ", a.get_text(strip=True))[:40])
                 for a in soup.find_all("a") if "/tennis/" in (a.get("href") or "")]
        print("  (nincs tablazatos meccssor) elso linkek: %s" % links[:10])


if __name__ == "__main__":
    urls = sys.argv[1:] or CANDIDATES
    for u in urls:
        try:
            report(u)
        except Exception as e:
            print("  !! hiba %s: %s" % (u, e))
    print("\n[probe] kesz")
