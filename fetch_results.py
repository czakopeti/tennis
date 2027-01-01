"""
fetch_results.py — Lezart meccsek eredmenyenek automatikus rogzitese.

Mukodes:
  1. Betolti a data/history/YYYY-MM-DD.json napi pillanatkepet
     (ezt a main.py menti el meccs elott: MINDEN meccs, nem csak a jeloltek).
  2. Lehuzza a TennisExplorer eredmeny-oldalat az adott napra.
  3. Osszeparositja a jatekosneveket, es bejegyzi:
        winner (1/2), score ("6-4 7-6"), sets ([2,1]), tiebreaks
  4. Visszamenti a fajlt.

Igy visszamenoleg elemezheto: a badge-es (kivalasztott) meccsek hogyan
teljesitettek a badge nelkuliekhez (kihagyottakhoz) kepest.
"""
import re, sys, json, time, random, argparse
from pathlib import Path
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup

ROOT     = Path(__file__).parent
HIST_DIR = ROOT / "data" / "history"
# FORRAS: BetExplorer (2027-01-01 ota; a TennisExplorer megszunt).
# Ugyanazt a sor-szerkezetet olvassuk, mint a meccslistanal, ezert a
# feldolgozast a fetch_matches.parse_rows vegzi — egy parser, egy helyen.
#
# KORLAT: a lista-oldalak csak a kozelmultat hozzak (nagyjabol tegnaptol),
# datum szerinti archiv oldal nincs. A napi futas ezt bonven lefedi; egy
# REGEBBI, kimaradt nap viszont innen nem potolhato — ezt a script kiirja.

sys.path.insert(0, str(ROOT))
from value_calc import _key   # normalizalt nevkulcs (ekezet/aposztrof nelkul)
from fetch_matches import (get_html, parse_rows,
                           BASE_RESULTS_URL, BASE_NEXT_URL)


# ══ Letoltes ═════════════════════════════════════════════════════════════

def fetch_rows():
    """
    Lehuzza a BetExplorer eredmeny- es kovetkezo-meccs oldalat, es visszaadja
    a lezart meccsek sorait.  A ket oldal atfed, ezert egyben kezeljuk oket.
    """
    rows = []
    for url, label in ((BASE_RESULTS_URL, "results"), (BASE_NEXT_URL, "next")):
        print("\n[results] %s" % url)
        try:
            html = get_html(url)
        except Exception as e:
            print("[results] HIBA: %s" % e)
            continue
        parsed, _ = parse_rows(html, label)
        rows.extend(parsed)
    # csak a lezart, egyertelmu eredmenyu sorok erdekesek
    done = [r for r in rows if r.get("winner") or r.get("sets")]
    print("[results] %d sor, ebbol %d lezart" % (len(rows), len(done)))
    return done


def index_results(rows):
    """
    (kulcs1, kulcs2) -> (sor, forditott?)  — mindket sorrendben.
    A datumot is eltaroljuk, hogy a megfelelo naphoz parositsunk.
    """
    index = {}
    for r in rows:
        k1, k2 = _key(r["player1"]), _key(r["player2"])
        d = r["dt"].strftime("%Y-%m-%d")
        index[(d, k1, k2)] = (r, False)
        index[(d, k2, k1)] = (r, True)
    return index


# ══ Osszefuzes a pillanatkeppel ══════════════════════════════════════════

def merge_into_history(date_str):
    path = HIST_DIR / ("%s.json" % date_str)
    if not path.exists():
        print("[merge] Nincs pillanatkep: %s" % path)
        return False

    snap = json.loads(path.read_text())
    rows = snap.get("matches", [])
    if not rows:
        print("[merge] Ures pillanatkep")
        return False

    # Ha mar minden meccsnek van eredmenye, ne terheljuk a szervert.
    pending = [m for m in rows
               if m.get("winner") is None and not m.get("retired")]
    if not pending:
        print("[merge] %s — mar teljes (%d meccs), kihagyva" % (date_str, len(rows)))
        return True

    print("[merge] %s — %d/%d meccs var eredmenyre"
          % (date_str, len(pending), len(rows)))
    index = index_results(fetch_rows())
    if not index:
        print("[merge] Nincs eredmeny adat")
        return False

    matched = 0
    for m in rows:
        if m.get("winner") is not None:
            matched += 1
            continue
        k1, k2 = _key(m.get("player1", "")), _key(m.get("player2", ""))
        hit = index.get((date_str, k1, k2))
        if not hit:
            continue
        r, flipped = hit
        sets = r.get("sets")
        if not sets or sets[0] == sets[1]:
            # feladas / felbeszakadas: nincs ervenyes szettarany
            m["winner"]  = None
            m["score"]   = r.get("score")
            m["retired"] = True
            continue
        w = 1 if sets[0] > sets[1] else 2
        if flipped:
            w = 1 if w == 2 else 2
            m["sets"]  = [sets[1], sets[0]]
            m["score"] = " ".join(
                "-".join(reversed(x.split("-"))) for x in (r.get("score") or "").split()
                if "-" in x) or None
        else:
            m["sets"]  = list(sets)
            m["score"] = r.get("score")
        m["winner"]  = w
        m["retired"] = False
        matched += 1

    if matched == len(rows) - len(pending):
        print("[merge] %s — a lista-oldalak nem hoztak eredmenyt erre a napra "
              "(valoszinuleg tul regi; datum szerinti archiv oldal nincs)"
              % date_str)

    snap["results_fetched_at"] = datetime.now(timezone.utc).isoformat()
    snap["matched"] = matched
    snap["total"]   = len(rows)
    path.write_text(json.dumps(snap, indent=2, ensure_ascii=False))
    print("\n[merge] %s — %d/%d meccs eredmennyel" % (date_str, matched, len(rows)))
    return True


# ══ Osszesito statisztika ════════════════════════════════════════════════

def summary():
    """Kivalasztott (badge-es) vs kihagyott meccsek osszehasonlitasa."""
    files = sorted(HIST_DIR.glob("*.json"))
    if not files:
        print("Nincs elozmeny adat.")
        return

    buckets = {"A": [], "B": [], "AB": [], "none": []}
    for f in files:
        try:
            snap = json.loads(f.read_text())
        except Exception:
            continue
        for m in snap.get("matches", []):
            w = m.get("winner")
            if w is None or not m.get("elo_found"):
                continue
            s1 = set(m.get("sigs1") or [])
            s2 = set(m.get("sigs2") or [])
            # melyik jatekost jelolte a badge?
            for pick, sigs in ((1, s1), (2, s2)):
                if not sigs:
                    continue
                odds = m.get("book_odds_home") if pick == 1 else m.get("book_odds_away")
                if not odds:
                    continue
                key = "AB" if len(sigs) > 1 else list(sigs)[0]
                buckets[key].append((odds, w == pick))
            if not s1 and not s2:
                # kihagyott meccs: a bukmekeri favorit teljesitmenye
                bo1 = m.get("book_odds_home")
                bo2 = m.get("book_odds_away")
                if bo1 and bo2:
                    fav = 1 if bo1 < bo2 else 2
                    buckets["none"].append((min(bo1, bo2), w == fav))

    print("\n" + "=" * 64)
    print("OSSZESITO — kivalasztott vs kihagyott")
    print("=" * 64)
    print("%-22s %6s %8s %9s %9s" % ("Csoport", "N", "Talalat", "Elvart", "ROI"))
    print("-" * 64)
    labels = {"A": "🎯 A jelolt", "B": "🔮 B jelolt",
              "AB": "🎯+🔮 mindketto", "none": "kihagyott (favorit)"}
    for k in ("A", "B", "AB", "none"):
        rows = buckets[k]
        if not rows:
            print("%-22s %6s %8s %9s %9s" % (labels[k], 0, "—", "—", "—"))
            continue
        n   = len(rows)
        w   = sum(1 for _, ok in rows if ok)
        exp = sum(1 / o for o, _ in rows) / n
        roi = sum((o - 1) if ok else -1 for o, ok in rows) / n * 100
        print("%-22s %6d %7.1f%% %8.1f%% %+8.1f%%" %
              (labels[k], n, w / n * 100, exp * 100, roi))
    print("-" * 64)
    print("Elvart = a bukmekeri odds alapjan varhato talalati arany.")
    print("Ha a jelolt csoportok tartosan az elvart folott vannak, a szures mukodik.")


# ══ CLI ══════════════════════════════════════════════════════════════════

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="YYYY-MM-DD (alap: tegnap)")
    ap.add_argument("--days", type=int, default=7,
                    help="hany napra visszamenoleg (alap: 7 — automatikus potlas)")
    ap.add_argument("--summary", action="store_true",
                    help="csak osszesito statisztika")
    args = ap.parse_args()

    HIST_DIR.mkdir(parents=True, exist_ok=True)

    if args.summary:
        summary()
        return

    if args.date:
        dates = [args.date]
    else:
        base  = datetime.now(timezone.utc) + timedelta(hours=2)
        dates = [(base - timedelta(days=k)).strftime("%Y-%m-%d")
                 for k in range(1, args.days + 1)]

    for d in dates:
        merge_into_history(d)

    summary()


if __name__ == "__main__":
    main()
