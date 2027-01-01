"""
test_name_matching.py — A forrasnev -> Elo-kanonikus nev egyeztetes tesztje.

Miert kell: ha egy jatekos neve nem talal, a meccs "Elo N/A"-t kap es
CSENDBEN kiszurkul a listarol. Igy estek ki a kettos kezdobetus nevek
("Friedsam A-L.", "Bhamidipaty S. R."): a regi kod csak az EGY betus alakot
ismerte fel.

A teszt sajat, kicsi Elo-adatbazist hasznal, hogy ne fuggjon a hetente
frissulo data/elo_ratings_*.json tartalmatol.

Futtatas: python tests/test_name_matching.py      (0 = rendben, 1 = hiba)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from value_calc import find_player_in_elo_db

# A tennisabstract nevei nem-torheto szokozt is tartalmazhatnak (\xa0).
DB = {k: {"elo": 1800, "hElo": 1800, "cElo": 1800}
      for k in [
          "Anna\xa0Lena\xa0Friedsam",
          "Rebecca Sramkova",
          "Lucia Bronzetti",
          "Sara Sorribes Tormo",
          "Grigor Dimitrov",
          "Inaki Montes De La Torre",
          "Alejandro Davidovich Fokina",
          "Shrivalli Rashmikaa Bhamidipaty",
          "Alex De Minaur",
          "Matteo Berrettini",
      ]}

CASES = [
    ("Friedsam A-L.",          "Anna\xa0Lena\xa0Friedsam"),      # kotojeles kettos
    ("Bhamidipaty S. R.",      "Shrivalli Rashmikaa Bhamidipaty"),  # ket kulon betu
    ("Sramkova R.",            "Rebecca Sramkova"),
    ("Bronzetti L.",           "Lucia Bronzetti"),
    ("Sorribes Tormo S.",      "Sara Sorribes Tormo"),           # ketszavas vezeteknev
    ("Dimitrov G.",            "Grigor Dimitrov"),
    ("Montes-De La Torre I.",  "Inaki Montes De La Torre"),      # kotojel + tobb szo
    ("Davidovich Fokina A.",   "Alejandro Davidovich Fokina"),
    ("De Minaur A.",           "Alex De Minaur"),
    ("Berrettini M.",          "Matteo Berrettini"),
]

# Akit NEM ismerunk, arra NE talaljon ki valakit. Egy teves parositas
# rosszabb a hianynal: rossz Elo-val szamolna a modell.
MUST_NOT_MATCH = ["Kovacs Z.", "Nagy B.", "Zzzz Q."]


def run():
    errors = []
    for src, expected in CASES:
        got, _ = find_player_in_elo_db(src, DB)
        if got != expected:
            errors.append("'%s': vart %r -> kapott %r" % (src, expected, got))
    for src in MUST_NOT_MATCH:
        got, _ = find_player_in_elo_db(src, DB)
        if got is not None:
            errors.append("'%s': nem kellett volna talalat, megis %r" % (src, got))

    n = len(CASES) + len(MUST_NOT_MATCH)
    if errors:
        print("HIBA — %d/%d eset bukott:" % (len(errors), n))
        for e in errors:
            print("  ✗ " + e)
        return 1
    print("OK — %d eset rendben (%d egyeztetes, %d nem-talalat)."
          % (n, len(CASES), len(MUST_NOT_MATCH)))
    return 0


if __name__ == "__main__":
    sys.exit(run())
