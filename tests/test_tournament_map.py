"""
test_tournament_map.py — A TOURNAMENT_MAP regresszios tesztje.

Miert kell:  a terkep kezzel karbantartott, es ha egy torna neve nem
illeszkedik, a meccs NEM hibara fut, hanem CSENDBEN kimarad (igy esett ki a
Paris Masters 2026 novembereben egy teljes hetre, es igy maradt ki a 2026-os
ATP Finals is).  Ha pedig rossz a boritas, a modell rossz Elo-val szamol —
szinten nemaan (Lyon 2026: salak helyett fedett kemeny).

Futtatas:   python tests/test_tournament_map.py
Kilepesi kod 0 = minden rendben, 1 = van hiba.

A varhato ertekek a 2027-es HIVATALOS naptarbol jonnek (ATP + WTA, ket
fuggetlen forrasbol egyeztetve, 2027-01-01).
A TE-nevek nagy resze SAJAT SCRAPE-bol igazolt (data/history, 2026).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fetch_matches import (ATP_MAP, WTA_MAP, ATP_VALID, WTA_VALID, EXCLUDE,
                           classify, surface_sanity_warning)
from value_calc import TEST_CATEGORIES, is_test_pool

SKIP = (None, None, None)

# (TennisExplorer-nev, varhato boritas, kategoria, tour, honap)
# A honap a szezonalis ellenorzeshez kell.  "*" = ne ellenorizd a honapot.
ATP_CASES = [
    # ── sajat scrape-bol IGAZOLT nevek (data/history, 2026) ──────────────
    ("Almaty",              "hard",  "A250",  10),
    ("Basel",               "hard",  "A500",  10),
    ("Beijing",             "hard",  "A500",   9),
    ("Brussels",            "hard",  "A250",  11),
    ("Cincinnati",          "hard",  "M1000",  8),
    ("Lyon",                "hard",  "A250",  10),   # 2026-tol fedett kemeny!
    ("Paris",               "hard",  "M1000", 11),
    ("Shanghai",            "hard",  "M1000", 10),
    ("Stockholm",           "hard",  "A250",  10),
    ("Tokyo (Japan Open)",  "hard",  "A500",   9),
    ("US Open",             "hard",  "GS",     8),
    ("Vienna",              "hard",  "A500",  10),
    # ── 2027-es naptar tobbi eleme ──────────────────────────────────────
    ("Australian Open",     "hard",  "GS",     1),
    ("Brisbane",            "hard",  "A250",   1),
    ("Hong Kong",           "hard",  "A250",   1),
    ("Adelaide",            "hard",  "A250",   1),
    ("Auckland",            "hard",  "A250",   1),
    ("Montpellier",         "hard",  "A250",   2),
    ("Dallas",              "hard",  "A500",   2),
    ("Rotterdam",           "hard",  "A500",   2),
    ("Buenos Aires",        "clay",  "A250",   2),
    ("Doha",                "hard",  "A500",   2),
    ("Rio de Janeiro",      "clay",  "A500",   2),
    ("Delray Beach",        "hard",  "A250",   2),
    ("Acapulco",            "hard",  "A500",   2),
    ("Dubai",               "hard",  "A500",   2),
    ("Santiago",            "clay",  "A250",   2),
    ("Indian Wells",        "hard",  "M1000",  3),
    ("Miami",               "hard",  "M1000",  3),
    ("Bucharest",           "clay",  "A250",   3),
    ("Houston",             "clay",  "A250",   3),
    ("Marrakech",           "clay",  "A250",   3),
    ("Monte Carlo",         "clay",  "M1000",  4),
    ("Barcelona",           "clay",  "A500",   4),
    ("Munich",              "clay",  "A500",   4),
    ("Madrid",              "clay",  "M1000",  4),
    ("Rome",                "clay",  "M1000",  5),
    ("Hamburg",             "clay",  "A500",   5),
    ("Geneva",              "clay",  "A250",   5),
    ("Roland Garros",       "clay",  "GS",     5),
    ("s-Hertogenbosch",     "grass", "A250",   6),
    ("Stuttgart",           "grass", "A250",   6),
    ("Halle",               "grass", "A500",   6),
    ("London",              "grass", "A500",   6),   # Queen's — TE varosnev
    ("Mallorca",            "grass", "A250",   6),
    ("Eastbourne",          "grass", "A250",   6),
    ("Wimbledon",           "grass", "GS",     6),
    ("Bastad",              "clay",  "A250",   7),
    ("Gstaad",              "clay",  "A250",   7),
    ("Umag",                "clay",  "A250",   7),
    ("Kitzbuhel",           "clay",  "A250",   7),
    ("Kitzbühel",           "clay",  "A250",   7),
    ("Estoril",             "clay",  "A250",   7),
    ("Washington",          "hard",  "A500",   7),
    ("Los Cabos",           "hard",  "A250",   7),
    ("Toronto",             "hard",  "M1000",  8),
    ("Winston-Salem",       "hard",  "A250",   8),
    ("Chengdu",             "hard",  "A250",   9),
    ("Hangzhou",            "hard",  "A250",   9),
    # ── ev vegi torna: a TE neve "Masters Cup", NEM "Nitto ATP Finals" ──
    ("Masters Cup",         "hard",  "AFINALS", 11),
]

WTA_CASES = [
    # ── sajat scrape-bol IGAZOLT nevek ──────────────────────────────────
    ("Beijing",             "hard",  "W1000",  9),
    ("Cincinnati WTA",      "hard",  "W1000",  8),
    ("Guadalajara 2 WTA",   "hard",  "W500",   9),
    ("Hong Kong WTA",       "hard",  "W250",  11),
    ("Masters Cup WTA",     "hard",  "WFINALS", 11),
    ("Ningbo WTA",          "hard",  "W500",  10),
    ("Tokyo",               "hard",  "W500",  10),
    ("US Open",             "hard",  "GS",     8),
    ("Wuhan",               "hard",  "W1000", 10),
    # ── 2027-es naptar ──────────────────────────────────────────────────
    ("Brisbane WTA",        "hard",  "W500",   1),
    ("Auckland WTA",        "hard",  "W250",   1),
    ("Adelaide WTA",        "hard",  "W500",   1),
    ("Hobart",              "hard",  "W250",   1),
    ("Australian Open",     "hard",  "GS",     1),
    ("Abu Dhabi",           "hard",  "W500",   2),
    ("Ostrava",             "hard",  "W250",   2),
    ("Cluj-Napoca",         "hard",  "W250",   2),
    ("Doha",                "hard",  "W1000",  2),
    ("Dubai Tennis",        "hard",  "W1000",  2),
    ("Merida",              "hard",  "W500",   2),
    ("Austin",              "hard",  "W250",   2),
    ("Indian Wells",        "hard",  "W1000",  3),
    ("Miami",               "hard",  "W1000",  3),
    ("Charleston",          "clay",  "W500",   3),
    ("Bogota",              "clay",  "W250",   3),
    ("Linz",                "clay",  "W500",   4),   # 2026-tol FEDETT SALAK
    ("Stuttgart WTA",       "clay",  "W500",   4),
    ("Rouen",               "clay",  "W250",   4),
    ("Madrid",              "clay",  "W1000",  4),
    ("Rabat",               "clay",  "W250",   4),
    ("Rome",                "clay",  "W1000",  5),
    ("Strasbourg",          "clay",  "W500",   5),
    ("Roland Garros",       "clay",  "GS",     5),
    ("London WTA",          "grass", "W500",   6),   # Queen's (2025 ota)
    ("s-Hertogenbosch WTA", "grass", "W250",   6),
    ("Berlin",              "grass", "W500",   6),
    ("Nottingham",          "grass", "W250",   6),
    ("Bad Homburg",         "grass", "W500",   6),
    ("Eastbourne WTA",      "grass", "W250",   6),
    ("Wimbledon",           "grass", "GS",     6),
    ("Hamburg WTA",         "clay",  "W250",   7),   # 2027-tol 250-es
    ("Athens",              "hard",  "W250",   7),
    ("Prague",              "hard",  "W250",   7),
    ("Iasi",                "clay",  "W250",   7),
    ("Washington WTA",      "hard",  "W500",   7),
    ("Memphis",             "hard",  "W250",   7),
    ("Montreal",            "hard",  "W1000",  8),
    ("Monterrey",           "hard",  "W500",   8),
    ("Guadalajara",         "hard",  "W500",   9),
    ("Sao Paulo",           "hard",  "W250",   9),
    ("Singapore",           "hard",  "W500",   9),
    ("Seoul",               "hard",  "W250",   9),   # 2027-tol 250-es
    ("Osaka",               "hard",  "W250",  10),
    ("Guangzhou",           "hard",  "W250",  10),
    ("Manila",              "hard",  "W250",  11),
]

# Amiknek KI KELL esniuk (EXCLUDE), tourtol fuggetlenul.
MUST_SKIP = [
    "Next Gen ATP Finals",       # 21 ev alatt, rovidített pontozas
    "Davis Cup",
    "United Cup",
    "Laver Cup",
    "Billie Jean King Cup",
    "Challenger Men Oeiras",
    "ITF Men Monastir",
    "WTA Elite Trophy",
]


def run():
    errors = []

    for name, surf, cat, month in ATP_CASES:
        got = classify(name, ATP_MAP, ATP_VALID)
        if got != (surf, cat, "ATP"):
            errors.append("ATP '%s': vart (%s,%s) -> kapott %s"
                          % (name, surf, cat, got[:2]))
            continue
        w = surface_sanity_warning(name, surf, month)
        if w:
            errors.append("ATP '%s': szezonalis figyelmeztetes sajat naptari "
                          "honapjaban (%d) — %s" % (name, month, w))

    for name, surf, cat, month in WTA_CASES:
        got = classify(name, WTA_MAP, WTA_VALID)
        if got != (surf, cat, "WTA"):
            errors.append("WTA '%s': vart (%s,%s) -> kapott %s"
                          % (name, surf, cat, got[:2]))
            continue
        w = surface_sanity_warning(name, surf, month)
        if w:
            errors.append("WTA '%s': szezonalis figyelmeztetes sajat naptari "
                          "honapjaban (%d) — %s" % (name, month, w))

    for name in MUST_SKIP:
        for label, tmap, valid in (("ATP", ATP_MAP, ATP_VALID),
                                   ("WTA", WTA_MAP, WTA_VALID)):
            got = classify(name, tmap, valid)
            if got != SKIP:
                errors.append("%s '%s': ki kellett volna esnie, de %s lett"
                              % (label, name, got))

    # A terkep minden kategoriaja ervenyes-e
    for label, tmap, valid in (("ATP", ATP_MAP, ATP_VALID),
                               ("WTA", WTA_MAP, WTA_VALID)):
        for kws, surf, cat, tour in tmap:
            if cat not in valid:
                errors.append("%s terkep: '%s' kategoriaja (%s) nincs a "
                              "VALID halmazban" % (label, kws[0], cat))
            if surf not in ("hard", "clay", "grass"):
                errors.append("%s terkep: '%s' boritasa ervenytelen (%s)"
                              % (label, kws[0], surf))
            if tour != label:
                errors.append("%s terkep: '%s' tour mezoje %s"
                              % (label, kws[0], tour))

    # A ket ev vegi torna AZONOS elbiralas alatt: mindketto teszt-medence
    for cat in ("AFINALS", "WFINALS"):
        if not is_test_pool(cat):
            errors.append("%s nincs a TEST_CATEGORIES-ben — az ATP es a WTA "
                          "Finals elbiralasanak azonosnak kell lennie" % cat)

    n = len(ATP_CASES) + len(WTA_CASES) + len(MUST_SKIP) * 2
    if errors:
        print("HIBA — %d/%d eset bukott:" % (len(errors), n))
        for e in errors:
            print("  ✗ " + e)
        return 1
    print("OK — %d eset rendben (%d ATP, %d WTA, %d kizarando)."
          % (n, len(ATP_CASES), len(WTA_CASES), len(MUST_SKIP)))
    print("Teszt-medence kategoriak: %s" % ", ".join(sorted(TEST_CATEGORIES)))
    return 0


if __name__ == "__main__":
    sys.exit(run())
