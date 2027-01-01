"""
test_tournament_map.py — A TOURNAMENT_MAP regresszios tesztje.

Miert kell:  a terkep kezzel karbantartott, es ha egy torna nem illeszkedik,
a meccs NEM hibara fut, hanem CSENDBEN kimarad.  Ha pedig rossz a boritas, a
modell rossz Elo-val szamol — szinten nemaan.  Mindketto megtortent mar:
  - a 2026-os ATP Finals teljes hete kimaradt (nevkonvencio);
  - a Lyon 2026-ban salakkent szerepelt, holott fedett kemenyre valtott;
  - a "halle" kulcsszo raillett a "verizon-tennis-challenge" slugra, mert a
    "c-HALLE-nge" szo tartalmazza -> ezert SZOHATAROS az illeszkedes.

A bemenet a BetExplorer torna-SLUGJA (/tennis/atp-singles/<slug>/...), nem
megjelenitett nev.  A slugok a forras sajat torna-listajabol valok
(tools/probe_slugs.py, 2027-01-01: 203 ATP + 232 WTA slug), a kategoriak es a
boritasok a 2027-es HIVATALOS naptarbol, ket fuggetlen forrasbol egyeztetve.

Futtatas:   python tests/test_tournament_map.py      (0 = rendben, 1 = hiba)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fetch_matches import (ATP_MAP, WTA_MAP, ATP_VALID, WTA_VALID, EXCLUDE,
                           classify, surface_sanity_warning, slug_words)
from value_calc import TEST_CATEGORIES, is_test_pool

SKIP = (None, None, None)

# (slug, boritas, kategoria, naptari honap)
ATP_CASES = [
    ("australian-open",  "hard",  "GS",      1),
    ("brisbane",         "hard",  "A250",    1),
    ("hong-kong",        "hard",  "A250",    1),
    ("adelaide",         "hard",  "A250",    1),
    ("auckland",         "hard",  "A250",    1),
    ("montpellier",      "hard",  "A250",    2),
    ("dallas",           "hard",  "A500",    2),
    ("rotterdam",        "hard",  "A500",    2),
    ("buenos-aires",     "clay",  "A250",    2),
    ("doha",             "hard",  "A500",    2),
    ("rio-de-janeiro",   "clay",  "A500",    2),
    ("delray-beach",     "hard",  "A250",    2),
    ("acapulco",         "hard",  "A500",    2),
    ("dubai",            "hard",  "A500",    2),
    ("santiago",         "clay",  "A250",    2),
    ("indian-wells",     "hard",  "M1000",   3),
    ("miami",            "hard",  "M1000",   3),
    ("bucharest",        "clay",  "A250",    3),
    ("houston",          "clay",  "A250",    3),
    ("marrakech",        "clay",  "A250",    3),
    ("monte-carlo",      "clay",  "M1000",   4),
    ("barcelona",        "clay",  "A500",    4),
    ("munich",           "clay",  "A500",    4),
    ("madrid",           "clay",  "M1000",   4),
    ("rome",             "clay",  "M1000",   5),
    ("hamburg",          "clay",  "A500",    5),
    ("geneva",           "clay",  "A250",    5),
    ("french-open",      "clay",  "GS",      5),
    ("hertogenbosch",    "grass", "A250",    6),
    ("stuttgart",        "grass", "A250",    6),
    ("halle",            "grass", "A500",    6),
    ("london",           "grass", "A500",    6),   # Queen's
    ("mallorca",         "grass", "A250",    6),
    ("eastbourne",       "grass", "A250",    6),
    ("wimbledon",        "grass", "GS",      6),
    ("bastad",           "clay",  "A250",    7),
    ("gstaad",           "clay",  "A250",    7),
    ("umag",             "clay",  "A250",    7),
    ("kitzbuhel",        "clay",  "A250",    7),
    ("estoril",          "clay",  "A250",    7),
    ("washington",       "hard",  "A500",    7),
    ("los-cabos",        "hard",  "A250",    7),
    ("toronto",          "hard",  "M1000",   8),
    ("montreal",         "hard",  "M1000",   8),
    ("cincinnati",       "hard",  "M1000",   8),
    ("winston-salem",    "hard",  "A250",    8),
    ("us-open",          "hard",  "GS",      8),
    ("chengdu",          "hard",  "A250",    9),
    ("hangzhou",         "hard",  "A250",    9),
    ("tokyo",            "hard",  "A500",    9),
    ("beijing",          "hard",  "A500",    9),
    ("shanghai",         "hard",  "M1000",  10),
    ("almaty",           "hard",  "A250",   10),
    ("stockholm",        "hard",  "A250",   10),
    ("lyon",             "hard",  "A250",   10),   # 2026-tol fedett kemeny
    ("basel",            "hard",  "A500",   10),
    ("vienna",           "hard",  "A500",   10),
    ("paris",            "hard",  "M1000",  11),
    ("brussels",         "hard",  "A250",   11),
    ("finals-turin",     "hard",  "AFINALS", 11),
]

WTA_CASES = [
    ("australian-open",  "hard",  "GS",      1),
    ("brisbane",         "hard",  "W500",    1),
    ("auckland",         "hard",  "W250",    1),
    ("adelaide",         "hard",  "W500",    1),
    ("hobart",           "hard",  "W250",    1),
    ("abu-dhabi",        "hard",  "W500",    2),
    ("ostrava",          "hard",  "W250",    2),
    ("cluj-napoca",      "hard",  "W250",    2),
    ("doha",             "hard",  "W1000",   2),
    ("dubai",            "hard",  "W1000",   2),
    ("merida",           "hard",  "W500",    2),
    ("austin",           "hard",  "W250",    2),
    ("indian-wells",     "hard",  "W1000",   3),
    ("miami",            "hard",  "W1000",   3),
    ("charleston",       "clay",  "W500",    3),
    ("bogota",           "clay",  "W250",    3),
    ("linz",             "clay",  "W500",    4),   # 2026-tol FEDETT SALAK
    ("stuttgart",        "clay",  "W500",    4),
    ("rouen",            "clay",  "W250",    4),
    ("madrid",           "clay",  "W1000",   4),
    ("rabat",            "clay",  "W250",    4),
    ("rome",             "clay",  "W1000",   5),
    ("strasbourg",       "clay",  "W500",    5),
    ("french-open",      "clay",  "GS",      5),
    ("london",           "grass", "W500",    6),   # Queen's (2025 ota)
    ("hertogenbosch",    "grass", "W250",    6),
    ("berlin",           "grass", "W500",    6),
    ("nottingham",       "grass", "W250",    6),
    ("bad-homburg",      "grass", "W500",    6),
    ("eastbourne",       "grass", "W250",    6),
    ("wimbledon",        "grass", "GS",      6),
    ("hamburg",          "clay",  "W250",    7),   # 2027-tol 250-es
    ("athens",           "hard",  "W250",    7),
    ("prague",           "hard",  "W250",    7),
    ("iasi",             "clay",  "W250",    7),
    ("washington",       "hard",  "W500",    7),
    ("memphis",          "hard",  "W250",    7),
    ("montreal",         "hard",  "W1000",   8),
    ("cincinnati",       "hard",  "W1000",   8),
    ("monterrey",        "hard",  "W500",    8),
    ("us-open",          "hard",  "GS",      8),
    ("guadalajara",      "hard",  "W500",    9),
    ("sao-paulo",        "hard",  "W250",    9),
    ("singapore",        "hard",  "W500",    9),
    ("seoul",            "hard",  "W250",    9),   # 2027-tol 250-es
    ("beijing",          "hard",  "W1000",   9),
    ("wuhan",            "hard",  "W1000",  10),
    ("ningbo",           "hard",  "W500",   10),
    ("osaka",            "hard",  "W250",   10),
    ("tokyo",            "hard",  "W500",   10),
    ("guangzhou",        "hard",  "W250",   10),
    ("hong-kong",        "hard",  "W250",   11),
    ("manila",           "hard",  "W250",   11),
    ("finals-charlotte", "hard",  "WFINALS", 11),
]

# Amiknek KI KELL esniuk. A slug-alapu olvasas miatt az ITF/challenger/paros
# mar a tura-uton kiesik; ezek azok, amik AZ atp-singles / wta-singles alatt
# vannak, megis mas populacio.
MUST_SKIP = [
    "united-cup",
    "davis-cup-world-group",
    "davis-cup-group-i",
    "laver-cup",
    "hopman-cup",
    "atp-cup",
    "next-gen-finals-reggio-calabria",
    "billie-jean-king-cup",
]

# Amire korabban ELESEN ramentunk, es NEM szabad illeszkednie.
# A "c-HALLE-nge" a valodi eset: substring-keresessel fuves ATP 500 lett volna.
MUST_NOT_MATCH = [
    ("verizon-tennis-challenge", "halle"),
    ("melbourne-summer-set",     "australian-open"),
    ("melbourne-yarra-valley-classic", "australian-open"),
]


def run():
    errors = []

    for label, cases, tmap, valid in (("ATP", ATP_CASES, ATP_MAP, ATP_VALID),
                                      ("WTA", WTA_CASES, WTA_MAP, WTA_VALID)):
        for slug, surf, cat, month in cases:
            got = classify(slug, tmap, valid)
            if got != (surf, cat, label):
                errors.append("%s '%s': vart (%s,%s) -> kapott %s"
                              % (label, slug, surf, cat, got[:2]))
                continue
            w = surface_sanity_warning(slug, surf, month)
            if w:
                errors.append("%s '%s': szezonalis figyelmeztetes a sajat "
                              "naptari honapjaban (%d)" % (label, slug, month))

    for slug in MUST_SKIP:
        for label, tmap, valid in (("ATP", ATP_MAP, ATP_VALID),
                                   ("WTA", WTA_MAP, WTA_VALID)):
            got = classify(slug, tmap, valid)
            if got != SKIP:
                errors.append("%s '%s': ki kellett volna esnie, de %s lett"
                              % (label, slug, got))

    # Szohataros illeszkedes: ezek a slugok NEM eshetnek a megadott tornara
    for slug, forbidden in MUST_NOT_MATCH:
        for label, tmap, valid in (("ATP", ATP_MAP, ATP_VALID),
                                   ("WTA", WTA_MAP, WTA_VALID)):
            got = classify(slug, tmap, valid)
            ref = classify(forbidden, tmap, valid)
            if got != SKIP and got == ref and ref != SKIP:
                errors.append("%s '%s': tevesen a(z) '%s' soraba esett (%s)"
                              % (label, slug, forbidden, got[:2]))

    # A terkep belso konzisztenciaja
    for label, tmap, valid in (("ATP", ATP_MAP, ATP_VALID),
                               ("WTA", WTA_MAP, WTA_VALID)):
        for kws, surf, cat, tour in tmap:
            if cat not in valid:
                errors.append("%s terkep: '%s' kategoriaja (%s) nincs a VALID "
                              "halmazban" % (label, kws[0], cat))
            if surf not in ("hard", "clay", "grass"):
                errors.append("%s terkep: '%s' boritasa ervenytelen (%s)"
                              % (label, kws[0], surf))
            if tour != label:
                errors.append("%s terkep: '%s' tour mezoje %s"
                              % (label, kws[0], tour))
            for k in kws:
                if k != k.lower().strip() or "-" in k:
                    errors.append("%s terkep: '%s' kulcsszo nem normalizalt "
                                  "(kisbetus, kotojel nelkuli kell)" % (label, k))

    # A ket ev vegi torna AZONOS elbiralas alatt
    for cat in ("AFINALS", "WFINALS"):
        if not is_test_pool(cat):
            errors.append("%s nincs a TEST_CATEGORIES-ben — az ATP es a WTA "
                          "Finals elbiralasanak azonosnak kell lennie" % cat)

    # A donto-sornak a lista ELEJEN kell allnia, kulonben a "finals-indian-wells"
    # az Indian Wells soraba esik
    for label, tmap, valid, exp in (("ATP", ATP_MAP, ATP_VALID, "AFINALS"),
                                    ("WTA", WTA_MAP, WTA_VALID, "WFINALS")):
        got = classify("finals-indian-wells", tmap, valid)
        if got[1] != exp:
            errors.append("%s 'finals-indian-wells': %s helyett %s — a donto-sor "
                          "nincs elol a terkepben" % (label, exp, got[1]))

    n = (len(ATP_CASES) + len(WTA_CASES) + len(MUST_SKIP) * 2
         + len(MUST_NOT_MATCH) * 2 + 4)
    if errors:
        print("HIBA — %d eset bukott a %d-bol:" % (len(errors), n))
        for e in errors:
            print("  ✗ " + e)
        return 1
    print("OK — %d eset rendben (%d ATP, %d WTA, %d kizarando, %d szohatar)."
          % (n, len(ATP_CASES), len(WTA_CASES), len(MUST_SKIP),
             len(MUST_NOT_MATCH)))
    print("Teszt-medence kategoriak: %s" % ", ".join(sorted(TEST_CATEGORIES)))
    return 0


if __name__ == "__main__":
    sys.exit(run())
