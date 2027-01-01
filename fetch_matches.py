import re, time, random, json
from bs4 import BeautifulSoup
from datetime import datetime, timezone, timedelta
from pathlib import Path

OUTPUT_PATH = Path(__file__).parent / "data" / "todays_matches.json"

# ══════════════════════════════════════════════════════════════════════════
# FORRAS: BetExplorer  (2027-01-01 ota)
#
# A TennisExplorer 2026 vegen MEGSZUNT: minden URL-je a Flashscore-ra
# iranyit at, ami JS-bol renderel, tehat a HTML-ben NULLA <tr> van. A regi
# scraper emiatt hetekig "0 meccs"-et jelentett hibauzenet nelkul.
#
# A BetExplorer ugyanannak a Livesportnak az oldala, szerveroldalon
# renderel, es HARMOM dologban JOBB a reginel:
#   1. a TURA es a TORNA az URL-ben van: /tennis/<tura>/<slug>/<jatekosok>/<id>/
#      -> csak az "atp-singles" es "wta-singles" utat olvassuk, igy az ITF,
#         a challenger, a paros es a csapatverseny MAGATOL kiesik;
#      -> a torna azonositasa stabil SLUG-on megy, nem megjelenitett
#         nevekben valo talalgatason ("Masters Cup" vs "Nitto ATP Finals").
#   2. a datum es az idopont pontosan ott van: data-dt="nap,ho,ev,ora,perc"
#      -> nem kell a "TOMORROW, 01:00" formatumot ertelmezni;
#      -> a data-dt-now a szerver sajat ideje, amivel az idozona ellenorizheto
#         (a BetExplorer kozep-europai idot ad = magyar helyi ido).
#   3. az odds attributumban van: <button data-odd="2.33" data-odd-max="2.40">
#
# AMI VALTOZOTT, ES AMIT TUDNI KELL A MERESROL:
#   - Odds-alap: a regi forras EGY bukmeker arat adta. A BetExplorer ketfele
#     erteket ad: data-odd (atlagos/alap ar) es data-odd-max (a legjobb
#     elerheto ar). A badge MEGSZOLALASAHOZ a KONZERVATIV data-odd-ot
#     hasznaljuk, de MINDKETTOT elmentjuk, hogy a valtas hatasa kesobb
#     visszameheto legyen. A 2027-01-01 ELOTTI es UTANI minta tehat nem
#     teljesen azonos alapon all — ezt a kiertekelesnel figyelembe kell venni.
#   - Kiemelesek (seed) nincsenek a listaoldalon -> seed1/seed2 = None.
#     Ez csak megjelenites, a modellbe nem megy.
# ══════════════════════════════════════════════════════════════════════════

BASE_NEXT_URL    = "https://www.betexplorer.com/tennis/next/"
BASE_RESULTS_URL = "https://www.betexplorer.com/tennis/results/"

# Csak ezt a ket turat olvassuk. Minden mas ut (itf-*, *-doubles, teams-mix,
# challenger) eleve kiesik — ez valtotta ki az EXCLUDE lista nagy reszet.
TOUR_PATHS = {"atp-singles": "ATP", "wta-singles": "WTA"}

# Holnapi meccsek eddig az orain szamitanak "hajnalinak" (helyi ido, TE megjelenites)
EARLY_CUTOFF_HOUR = 6

# ══════════════════════════════════════════════════════════════════════════
# TORNA-TERKEP — felulvizsgalva a 2027-es naptarra: 2027-01-01.
#
# Forras: ATP es WTA hivatalos 2027-es naptara, KET fuggetlen forrasbol
# egyeztetve (ATP: atptour.com kozlemeny + tennistourcalendar.com;
# WTA: Wikipedia "2027 WTA Tour" + tennismajors.com osszesito).
#
# MIT JELENT A KET MEZO:
#   boritas  -> EZ MEGY A MODELLBE.  A surf_elo (cElo/gElo/hElo) valasztasat
#               dönti el, tehat rossz boritas = csendben rossz valoszinuseg,
#               rossz fair odds es rossz badge.  Ez a veszelyes mezo.
#   kategoria-> csak azt dönti el, hogy ELES vagy TESZT medencebe kerul a
#               meccs; a valoszinuseget nem befolyasolja.
#
# TENNISEXPLORER NEVKONVENCIO (sajat scrape-bol igazolva, 2026):
#   - PUSZTA VAROSNEV: "Paris", "Vienna", "Basel", "Almaty", "Lyon"
#   - neha zarojeles tolda: "Tokyo (Japan Open)"
#   - noi esemeny: " WTA" utotag, olykor sorszammal: "Chennai WTA",
#     "Guadalajara 2 WTA", "Masters Cup WTA"
#   - ev vegi ATP torna: "Masters Cup"  (NEM "Nitto ATP Finals"!)
#   Ezert minden kulcsszo a VAROSNEVRE (vagy a TE altal hasznalt cimre) megy,
#   nem a hivatalos szponzori tornacimre.
#
# A KOVETKEZO FELULVIZSGALAT: 2028 januar, szezonkezdes elott.
# ══════════════════════════════════════════════════════════════════════════

ATP_MAP = [
    # ══ ATP Finals — TESZT MEDENCE, es a lista LEGELEJEN ═════════════════
    # A BetExplorer slugja "finals-turin" (nem "nitto-atp-finals"). A puszta
    # "finals" szo azert jo kulcs, mert a Next Gen Finals mar az EXCLUDE-ban
    # kiesik, es mert igy a torna varosvaltasa nem tori el a felismerest.
    # ELOL kell allnia: a "finals-indian-wells" kulonben az "indian wells"
    # sorra esne, es M1000-kent kerulne az ELES medencebe.
    # Teszt-medence, a WTA Finals-szal AZONOS elbiralas alatt: 8 fos
    # kormerkozes tet nelkuli meccsekkel — mas populacio, mint a kieseses
    # tornak, es a badge ranking-logikaja a top-10-en belul ertelmezhetetlen
    # (a piac elhajlasat #200-ig terjedo mezonyon mertuk).
    (["finals"],                               "hard",  "AFINALS", "ATP"),

    # ── Grand Slam ───────────────────────────────────────────────────────
    (["australian open"],                      "hard",  "GS",    "ATP"),
    (["roland garros","french open"],          "clay",  "GS",    "ATP"),
    (["wimbledon"],                            "grass", "GS",    "ATP"),
    (["us open"],                              "hard",  "GS",    "ATP"),

    # ── Masters 1000 (9) ─────────────────────────────────────────────────
    (["indian wells"],                         "hard",  "M1000", "ATP"),
    (["miami"],                                "hard",  "M1000", "ATP"),
    (["monte carlo"],                          "clay",  "M1000", "ATP"),
    (["madrid"],                               "clay",  "M1000", "ATP"),
    (["rome","italian open","internazionali"], "clay",  "M1000", "ATP"),
    (["canada","toronto","montreal"],          "hard",  "M1000", "ATP"),
    (["cincinnati"],                           "hard",  "M1000", "ATP"),
    (["shanghai"],                             "hard",  "M1000", "ATP"),
    # A TE "Paris"-t ir, nem "Paris Masters"-t — emiatt esett ki a torna egy
    # teljes hetre 2026 novembereben. A puszta "paris" biztonsagos, mert a
    # Roland Garros ELOBB all a listaban, es a classify() az elso talalatot
    # adja vissza, tehat a salakos GS nem eshet ide.
    (["paris"],                                "hard",  "M1000", "ATP"),   # fedett

    # ── ATP 500 (16) ─────────────────────────────────────────────────────
    (["rotterdam"],                            "hard",  "A500",  "ATP"),   # fedett
    (["dallas"],                               "hard",  "A500",  "ATP"),   # fedett
    (["qatar open","doha"],                    "hard",  "A500",  "ATP"),
    (["rio de janeiro"],                       "clay",  "A500",  "ATP"),
    (["acapulco","abierto mexicano"],          "hard",  "A500",  "ATP"),
    (["dubai"],                                "hard",  "A500",  "ATP"),
    (["barcelona"],                            "clay",  "A500",  "ATP"),
    (["munich","bmw open"],                    "clay",  "A500",  "ATP"),
    (["hamburg"],                              "clay",  "A500",  "ATP"),
    (["halle","terra wortmann"],               "grass", "A500",  "ATP"),
    # Queen's: a TE varosnevet hasznal, tehat valoszinuleg "London". A
    # "london" kulcsszo a WIMBLEDON UTAN all, igy a GS nem eshet ide; es ha
    # megis elcsusznank, mindketto FU es mindketto eles medence, tehat a
    # modell szamat nem rontja el — csak a kategoriat.
    (["london","hsbc"],                        "grass", "A500",  "ATP"),
    (["washington","citi open"],               "hard",  "A500",  "ATP"),
    (["tokyo","rakuten"],                      "hard",  "A500",  "ATP"),
    (["beijing","china open"],                 "hard",  "A500",  "ATP"),
    (["vienna","erste bank"],                  "hard",  "A500",  "ATP"),   # fedett
    (["basel"],                                "hard",  "A500",  "ATP"),   # fedett

    # ══ ATP 250 — TESZT MEDENCE (teljes 2027-es naptar) ══════════════════
    # Ezek NEM reszei annak a populacionak, amin a szabalyt mertuk
    # (az GS / M1000 / 500 volt). Azert gyujtjuk oket, hogy legyen sajat
    # mintajuk; a badge rajtuk "TESZT" jelolest kap es KULON merjuk.
    # Amig nincs eleg adatuk, NEM fogadando.
    # (jan) ausztral szezonkezdes — mind szabadteri kemeny
    (["brisbane"],                             "hard",  "A250",  "ATP"),
    (["hong kong"],                            "hard",  "A250",  "ATP"),
    (["adelaide"],                             "hard",  "A250",  "ATP"),
    (["auckland","asb classic"],               "hard",  "A250",  "ATP"),
    # (feb)
    (["montpellier","occitanie"],              "hard",  "A250",  "ATP"),   # fedett
    (["buenos aires","argentina open"],        "clay",  "A250",  "ATP"),
    (["delray beach"],                         "hard",  "A250",  "ATP"),
    (["santiago","chile open"],                "clay",  "A250",  "ATP"),
    # (marc)
    (["bucharest","tiriac"],                   "clay",  "A250",  "ATP"),
    (["houston"],                              "clay",  "A250",  "ATP"),
    (["marrakech","hassan"],                   "clay",  "A250",  "ATP"),
    # (maj)
    (["geneva"],                               "clay",  "A250",  "ATP"),
    # (jun) fuves elokeszuletek
    (["hertogenbosch","libema"],               "grass", "A250",  "ATP"),
    (["stuttgart","boss open"],                "grass", "A250",  "ATP"),
    (["mallorca"],                             "grass", "A250",  "ATP"),
    (["eastbourne"],                           "grass", "A250",  "ATP"),
    # (jul) salakos nyar
    (["bastad","nordea"],                      "clay",  "A250",  "ATP"),
    (["gstaad"],                               "clay",  "A250",  "ATP"),
    (["umag"],                                 "clay",  "A250",  "ATP"),
    (["kitzbuhel"],                            "clay",  "A250",  "ATP"),
    (["estoril"],                              "clay",  "A250",  "ATP"),
    (["los cabos"],                            "hard",  "A250",  "ATP"),
    # (aug)
    (["winston"],                              "hard",  "A250",  "ATP"),
    # (szept) azsiai swing
    (["chengdu"],                              "hard",  "A250",  "ATP"),
    (["hangzhou"],                             "hard",  "A250",  "ATP"),
    # (okt-nov) fedett europai szezon
    (["almaty"],                               "hard",  "A250",  "ATP"),   # fedett
    (["stockholm"],                            "hard",  "A250",  "ATP"),   # fedett
    # Lyon: 2024-ig SALAK, 2026-tol FEDETT KEMENY es oktoberbe kerult.
    # A 2026-os hiba iskolapeldaja — a terkep meg salakot mondott, a modell
    # cElo-val szamolt hElo helyett.
    (["lyon","auvergne"],                      "hard",  "A250",  "ATP"),   # fedett
    (["brussels","european open"],             "hard",  "A250",  "ATP"),   # fedett

]

WTA_MAP = [
    # ══ WTA Finals — TESZT MEDENCE, es a lista LEGELEJEN ═════════════════
    # A BetExplorer slugja "finals-<varos>" (finals-indian-wells, es 2027-re
    # varhatoan finals-charlotte). A noi dontonek EVENTE valtozik a varosa,
    # ezert kulonosen fontos, hogy a varosfuggetlen "finals" szora menjen —
    # es hogy ELOL alljon, kulonben a "finals-indian-wells" a W1000-es
    # Indian Wells sorra esne.
    (["finals"],                               "hard",  "WFINALS", "WTA"),

    # ── Grand Slam ───────────────────────────────────────────────────────
    (["australian open"],                      "hard",  "GS",    "WTA"),
    (["roland garros","french open"],          "clay",  "GS",    "WTA"),
    (["wimbledon"],                            "grass", "GS",    "WTA"),
    (["us open"],                              "hard",  "GS",    "WTA"),

    # ── WTA 1000 (10) ────────────────────────────────────────────────────
    (["qatar open","doha"],                    "hard",  "W1000", "WTA"),
    (["dubai"],                                "hard",  "W1000", "WTA"),
    (["indian wells"],                         "hard",  "W1000", "WTA"),
    (["miami"],                                "hard",  "W1000", "WTA"),
    (["madrid"],                               "clay",  "W1000", "WTA"),
    (["rome","italian open","internazionali"], "clay",  "W1000", "WTA"),
    (["canada","toronto","montreal"],          "hard",  "W1000", "WTA"),
    (["cincinnati"],                           "hard",  "W1000", "WTA"),
    (["china open","beijing"],                 "hard",  "W1000", "WTA"),
    (["wuhan"],                                "hard",  "W1000", "WTA"),

    # ── WTA 500 (17) ─────────────────────────────────────────────────────
    (["brisbane"],                             "hard",  "W500",  "WTA"),
    (["adelaide"],                             "hard",  "W500",  "WTA"),
    (["abu dhabi"],                            "hard",  "W500",  "WTA"),
    (["merida"],                               "hard",  "W500",  "WTA"),
    (["charleston"],                           "clay",  "W500",  "WTA"),   # zold salak
    # LINZ: 2026-tol FEDETT SALAK (korabban fedett kemeny) es aprilisba
    # kerult. A terkep 2026 egesz evben "hard"-ot mondott — pont a Lyon-fele
    # csendes hiba, csak a noi oldalon es ELES medenceben.
    (["linz"],                                 "clay",  "W500",  "WTA"),   # fedett salak
    (["stuttgart"],                            "clay",  "W500",  "WTA"),   # fedett salak
    (["strasbourg"],                           "clay",  "W500",  "WTA"),
    # Queen's (2025 ota noi 500-as is). A "london" kulcsszo a WIMBLEDON
    # UTAN all, igy a GS nem eshet ide.
    (["london"],                               "grass", "W500",  "WTA"),
    (["berlin"],                               "grass", "W500",  "WTA"),
    (["bad homburg"],                          "grass", "W500",  "WTA"),
    (["washington"],                           "hard",  "W500",  "WTA"),
    (["monterrey"],                            "hard",  "W500",  "WTA"),
    (["guadalajara"],                          "hard",  "W500",  "WTA"),
    (["singapore"],                            "hard",  "W500",  "WTA"),   # fedett
    (["ningbo"],                               "hard",  "W500",  "WTA"),
    (["tokyo","toray","pan pacific"],          "hard",  "W500",  "WTA"),

    # ══ WTA 250 — TESZT MEDENCE (teljes 2027-es naptar) ══════════════════
    # Ugyanaz a logika, mint az ATP 250-eseknel: NEM reszei annak a
    # populacionak, amin a szabaly szuletett, ezert "TESZT" jelolest kapnak
    # es kulon merjuk oket. Amig nincs sajat mintajuk, NEM fogadando.
    # (jan)
    (["auckland"],                             "hard",  "W250",  "WTA"),
    (["hobart"],                               "hard",  "W250",  "WTA"),
    # (feb)
    (["ostrava"],                              "hard",  "W250",  "WTA"),   # fedett
    (["cluj"],                                 "hard",  "W250",  "WTA"),   # fedett
    (["austin","atx"],                         "hard",  "W250",  "WTA"),
    # (marc-apr)
    (["bogota","colsanitas"],                  "clay",  "W250",  "WTA"),
    (["rouen"],                                "clay",  "W250",  "WTA"),   # fedett salak
    (["rabat","morocco"],                      "clay",  "W250",  "WTA"),
    # (jun) fu
    (["hertogenbosch","libema"],               "grass", "W250",  "WTA"),
    (["nottingham"],                           "grass", "W250",  "WTA"),
    (["eastbourne"],                           "grass", "W250",  "WTA"),
    # (jul) — a HAMBURG 2027-tol 250-es (korabban 500), ezert atkerult a
    # teszt-medencebe. A boritas valtozatlanul salak.
    (["hamburg"],                              "clay",  "W250",  "WTA"),
    (["athens"],                               "hard",  "W250",  "WTA"),
    (["prague"],                               "hard",  "W250",  "WTA"),
    (["iasi"],                                 "clay",  "W250",  "WTA"),
    (["memphis"],                              "hard",  "W250",  "WTA"),
    # (szept) — a SZEUL (Korea Open) 2027-tol 250-es (korabban 500).
    (["sao paulo","sp open"],                  "hard",  "W250",  "WTA"),
    (["seoul","korea open"],                   "hard",  "W250",  "WTA"),
    # (okt)
    (["osaka"],                                "hard",  "W250",  "WTA"),
    (["guangzhou"],                            "hard",  "W250",  "WTA"),
    # (nov)
    (["hong kong"],                            "hard",  "W250",  "WTA"),
    (["manila","philippine"],                  "hard",  "W250",  "WTA"),

]

# ── Kategoria-halmazok ────────────────────────────────────────────────────
ATP_VALID = {"GS", "M1000", "A500", "A250", "AFINALS"}
WTA_VALID = {"GS", "W1000", "W500", "W250", "WFINALS"}

# Teszt-medence: ezekre a kategoriakra kulon jeloles kerul, es KULON merjuk.
# A validalt szabaly NEM ezen a populacion szuletett.
# EGY forrasbol jon (value_calc), hogy a ket helyen tarolt lista ne tudjon
# csendben szetcsuszni — korabban itt is es ott is kezzel volt karbantartva.
from value_calc import TEST_CATEGORIES   # noqa: E402

EXCLUDE   = ["challenger","futures","utr","itf","satellite","125","doubles",
             "h2h","main tournaments","lower level","motuwethfr","wta elite",
             # Csapatversenyek: mas dinamika (nincs ranglista-tet, kapitany
             # valogat, idonkent erdektelen meccsek) — a modell ezekre nem all.
             "davis cup","united cup","laver cup","billie jean king cup",
             "hopman cup","atp cup",
             # Next Gen ATP Finals: 21 ev alattiak, RÖVIDITETT pontozas
             # (4 nyert jatek = szett, no-ad) — az Elo-bol szamolt
             # valoszinuseg itt strukturalisan rossz. 2026 decembereben 17
             # meccse CSENDBEN az ELES M1000 medencebe esett, mert az
             # "atp finals" kulcsszo beleillett a nevebe.
             "next gen"]




def hungarian_now():
    """Magyar helyi ido (UTC+2 nyar / UTC+1 tel — kozelites nyari idore)."""
    return datetime.now(timezone.utc) + timedelta(hours=2)


def slug_words(slug):
    """
    A BetExplorer slugjabol ("monte-carlo", "finals-turin") szokozos,
    szohataros alak: " monte carlo ".  A kezdo/zaro szokoz teszi lehetove,
    hogy a kulcsszot SZAVANKENT keressuk.
    """
    return " " + re.sub(r"[^a-z0-9]+", " ", (slug or "").lower()).strip() + " "


def classify(slug, tour_map, valid_cats):
    """
    Torna-slug -> (boritas, kategoria, tura).

    SZOHATAROS illeszkedes, NEM puszta substring. Ez nem szorszalhasogatas:
    a regi substring-keresessel a "halle" kulcsszo raillett a
    "verizon-tennis-challenge" slugra, mert a "c-HALLE-nge" szo tartalmazza
    — vagyis egy idegen torna fuves ATP 500-kent kerult volna be.
    """
    sw = slug_words(slug)
    if any((" %s " % x) in sw for x in EXCLUDE):
        return None, None, None
    for kws, surf, cat, tour in tour_map:
        if any((" %s " % k) in sw for k in kws):
            return surf, cat, tour
    return None, None, None


# Szezonalis esszerusegi ellenorzes.
# A boritas a TOURNAMENT_MAP-bol jon, ami kezzel karbantartott — ha egy torna
# boritast valt (pl. Lyon 2026: salak -> fedett kemeny), a terkep csendben
# elavul, es a modell rossz Elo-val szamol. Ez a figyelmezetes elkapja:
# salakos torna oktober-januarban, vagy fuves torna junius-julius kivul
# szinte biztosan hibas bejegyzes.
# Azok a tornanevek, amiket a scrape latott, de a TOURNAMENT_MAP nem ismer
# es nem is az EXCLUDE miatt estek ki. Ezeket a dashboard kiirja, hogy egy
# uj/atnevezett torna ne tudjon csendben kimaradni.
SKIPPED_UNKNOWN = set()


PLAUSIBLE_MONTHS = {
    "clay":  {2, 3, 4, 5, 6, 7},        # del-amerikai + europai salakszezon
    "grass": {6, 7},                    # rovid fuves szezon
    "hard":  set(range(1, 13)),         # egesz evben lehet
}


def surface_sanity_warning(name, surf, month):
    ok = PLAUSIBLE_MONTHS.get(surf)
    if ok is None or month in ok:
        return None
    return ("⚠ GYANUS BORITAS: '%s' -> '%s' a(z) %d. honapban. "
            "Valtott boritast a torna? Ellenorizd a TOURNAMENT_MAP sorat — "
            "rossz boritas = rossz Elo = rossz fair odds es badge!"
            % (name, surf, month))


# A letoltes es a feldolgozas diagnosztikai uzenetei. A dashboard pirossal
# kiirja oket, hogy egy NEMA letoltesi hiba ne tudjon elbujni a "ma nincs
# meccs" uzenet mogott.  (2027-01-01: 581 ezer karakteres oldalak jottek le
# NULLA torna-fejleccel, mikozben kvalifikacios meccsek voltak — a regi kod
# errol semmit nem mondott.)
SCRAPE_WARNINGS = []


def _page_title(html):
    """Az oldal <title>-je — ebbol latszik, ha nem meccslistat kaptunk
    (pl. Cloudflare ellenorzes, hibaoldal, beleegyezo kepernyo)."""
    m = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.I | re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip()[:120] if m else "(nincs title)"


def get_html(url):
    """
    FONTOS: minden ag kiir valamit. A korabbi valtozat NEMAN esett vissza a
    requests-re, ha a cloudscraper nem-200-at kapott — igy egy Cloudflare-fal
    ugy nezett ki, mint egy ures nap.
    """
    try:
        import cloudscraper
        s = cloudscraper.create_scraper(
            browser={"browser":"chrome","platform":"windows","mobile":False})
        time.sleep(random.uniform(2.0, 4.0))
        r = s.get(url, timeout=30)
        if r.status_code == 200 and len(r.text) > 2000:
            print("[fetch] cloudscraper OK (HTTP %d, %d kar) title=%r"
                  % (r.status_code, len(r.text), _page_title(r.text)))
            return r.text
        msg = ("cloudscraper elutasitva: HTTP %d, %d kar, title=%r -> requests fallback"
               % (r.status_code, len(r.text), _page_title(r.text)))
        print("[fetch] " + msg)
        SCRAPE_WARNINGS.append(msg)
    except Exception as e:
        print("[fetch] cloudscraper kivetel: %s -> requests fallback" % e)
        SCRAPE_WARNINGS.append("cloudscraper kivetel: %s" % e)
    import requests
    h = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        "Referer": "https://www.google.com/",
    }
    r = requests.get(url, headers=h, timeout=30)
    print("[fetch] requests (HTTP %d, %d kar) title=%r"
          % (r.status_code, len(r.text), _page_title(r.text)))
    r.raise_for_status()
    return r.text


def _row_datetime(tr):
    """
    data-dt="nap,ho,ev,ora,perc" -> datetime (a BetExplorer kozep-europai
    idoben ad, ami a magyar helyi idovel egyezik).
    Visszaad None-t, ha hianyzik vagy ertelmezhetetlen.
    """
    raw = tr.get("data-dt") or ""
    parts = raw.split(",")
    if len(parts) != 5:
        return None
    try:
        d, mo, y, h, mi = (int(x) for x in parts)
        return datetime(y, mo, d, h, mi)
    except ValueError:
        return None


def _row_link(tr):
    """
    A meccs linkje: /tennis/<tura>/<slug>/<jatekosok>/<id>/
    Visszaad: (tura_ut, torna_slug) vagy (None, None).
    """
    for a in tr.find_all("a"):
        href = a.get("href") or ""
        m = re.match(r"^/tennis/([a-z0-9-]+)/([a-z0-9-]+)/", href)
        if m:
            return m.group(1), m.group(2)
    return None, None


def _row_players(tr):
    """
    Jatekosnevek. Ket formatum fordul elo:
      1. <span class="...teamLine--home">Friedsam A-L.</span> + --away
      2. egyetlen <a>Chwalinska M. - Bencic B.</a>  (egyszerusitett lista)
    Visszaad: (p1, p2, winner) — winner 1/2/None a <strong> kiemeles alapjan.
    """
    home = tr.find("span", class_=re.compile(r"teamLine--home"))
    away = tr.find("span", class_=re.compile(r"teamLine--away"))
    if home is not None and away is not None:
        p1 = re.sub(r"\s+", " ", home.get_text(strip=True))
        p2 = re.sub(r"\s+", " ", away.get_text(strip=True))
        w  = None
        if home.find("strong") is not None:
            w = 1
        elif away.find("strong") is not None:
            w = 2
        return p1, p2, w
    for a in tr.find_all("a"):
        if "/tennis/" not in (a.get("href") or ""):
            continue
        txt = re.sub(r"\s+", " ", a.get_text(strip=True))
        if " - " in txt:
            p1, p2 = txt.split(" - ", 1)
            return p1.strip(), p2.strip(), None
    return None, None, None


def _row_odds(tr):
    """
    Az odds attributumban van: <button data-odd="2.33" data-odd-max="2.40">
    Ket table-main__odds cella = hazai / vendeg.
    Visszaad: (odd1, odd2, max1, max2) — a hianyzo ("–") ertek None.

    A badge a KONZERVATIV data-odd-ot hasznalja; a data-odd-max (legjobb
    elerheto ar) csak rogzitesre megy, hogy a forrasvaltas hatasa kesobb
    visszameheto legyen.
    """
    base, best = [], []
    for td in tr.find_all("td", class_=re.compile(r"table-main__odds")):
        btn = td.find("button")
        def _f(v):
            try:
                v = float(v)
                return v if 1.01 <= v <= 99.0 else None
            except (TypeError, ValueError):
                return None
        base.append(_f(btn.get("data-odd") if btn else None))
        best.append(_f(btn.get("data-odd-max") if btn else None))
    while len(base) < 2:
        base.append(None)
        best.append(None)
    return base[0], base[1], best[0], best[1]


def _row_result(tr):
    """Lezart meccs: szettarany ("2:1") es reszeredmeny ("(3:6, 6:4, 7:10)")."""
    sets_td = tr.find("td", class_=re.compile(r"table-main__result"))
    part_td = tr.find("td", class_=re.compile(r"table-main__partial"))
    sets_txt = re.sub(r"\s+", " ", sets_td.get_text(strip=True)) if sets_td else ""
    part_txt = re.sub(r"\s+", " ", part_td.get_text(strip=True)) if part_td else ""
    sets = None
    m = re.match(r"^(\d):(\d)$", sets_txt)
    if m:
        sets = [int(m.group(1)), int(m.group(2))]
    score = part_txt.strip("()").replace(":", "-") if part_txt else None
    return sets, score


def parse_rows(html, label):
    """
    Egy BetExplorer listaoldal feldolgozasa.
    Visszaad: nyers sorok listaja (meg szures nelkul).
    """
    soup = BeautifulSoup(html, "lxml")
    trs  = soup.find_all("tr", attrs={"data-dt": True})
    now_attr = None
    for tr in trs:
        if tr.get("data-dt-now"):
            now_attr = tr.get("data-dt-now")
            break
    server_now = None
    print("[parse_%s] %d meccssor (data-dt), szerverido=%s"
          % (label, len(trs), now_attr or "?"))
    if now_attr:
        # Idozona-ellenorzes: a BetExplorer kozep-europai idot ad. Ha ez
        # elcsuszna, minden idopont es ezzel a "holnap hajnali" szures is
        # elcsuszna — ezert kiirjuk, hogy a logban latszodjon.
        try:
            d, mo, y, h, mi = (int(x) for x in now_attr.split(","))
            server_now = datetime(y, mo, d, h, mi)
            delta = (server_now
                     - datetime.now(timezone.utc).replace(tzinfo=None))
            off = round(delta.total_seconds() / 3600.0)
            print("[parse_%s] forras-idozona: UTC%+d (magyar helyi idore varunk "
                  "+1 telen / +2 nyaron)" % (label, off))
        except (ValueError, TypeError):
            pass

    rows = []
    for tr in trs:
        dt = _row_datetime(tr)
        tour_path, slug = _row_link(tr)
        if not dt or not tour_path or not slug:
            continue
        p1, p2, winner = _row_players(tr)
        if not p1 or not p2:
            continue
        o1, o2, m1, m2 = _row_odds(tr)
        sets, score = _row_result(tr)
        time_span = tr.find("span", class_=re.compile(r"table-main__time"))
        time_txt  = re.sub(r"\s+", " ", time_span.get_text(strip=True)) if time_span else ""
        rows.append({
            "tour_path":       tour_path,
            "slug":            slug,
            "dt":              dt,
            "player1":         p1,
            "player2":         p2,
            "book_odds_home":  o1,
            "book_odds_away":  o2,
            "book_odds_home_max": m1,
            "book_odds_away_max": m2,
            "winner":          winner,
            "sets":            sets,
            "score":           score,
            "finished":        time_txt.upper() == "FIN" or sets is not None,
            "seed1":           None,   # a listaoldal nem hoz kiemelest
            "seed2":           None,
        })
    return rows, server_now


def _match_key(m):
    """Egyedi meccs-kulcs duplikatum-szureshez."""
    return (m.get("player1"), m.get("player2"), m.get("time"))


def scrape_matches(include_tomorrow_early=True):
    """
    Napi meccslista a BetExplorerrol.

    EGYETLEN oldal eleg (/tennis/next/): minden turat es tobb napot hoz, es
    soronkent ott a pontos datum (data-dt), igy a szurest mi vegezzuk.
    A regi forrasnal ehhez NEGY letoltes kellett (ATP/WTA x ma/holnap).
    """
    print("\n[fetch] %s" % BASE_NEXT_URL)
    try:
        html = get_html(BASE_NEXT_URL)
    except Exception as e:
        msg = "a meccslista nem jott le: %s" % e
        print("[fetch] HIBA: %s" % msg)
        SCRAPE_WARNINGS.append(msg)
        return []

    rows, server_now = parse_rows(html, "next")
    if not rows:
        msg = ("a BetExplorer oldala lejott (%d kar), de EGYETLEN meccssort sem "
               "lehetett feldolgozni. Valoszinuleg megvaltozott a HTML "
               "szerkezete — a TOURNAMENT_MAP itt artatlan." % len(html))
        print("[fetch] ⚠ %s" % msg)
        SCRAPE_WARNINGS.append(msg)
        return []

    # A "ma" a FORRAS sajat orajabol jon, nem becslesbol. A regi kod fixen
    # UTC+2-t hasznalt (nyari ido), ami telen egy orat tevedett — es a
    # "holnap hajnali" szures igy at tudott csuszni egy napot.
    now   = server_now or hungarian_now().replace(tzinfo=None)
    today = now.date()
    tomor = today + timedelta(days=1)
    print("[fetch] ma=%s  holnap=%s  (forras-ora: %s)"
          % (today, tomor, now.strftime("%Y-%m-%d %H:%M")))

    out  = []
    seen = set()
    stat = {"mas tura": 0, "mas nap": 0, "kesoi holnapi": 0,
            "ismeretlen torna": 0, "duplikatum": 0}

    for r in rows:
        tour = TOUR_PATHS.get(r["tour_path"])
        if not tour:
            stat["mas tura"] += 1          # itf / paros / csapat / challenger
            continue

        d = r["dt"].date()
        if d == today:
            is_tomorrow = False
        elif d == tomor and include_tomorrow_early:
            if r["dt"].hour >= EARLY_CUTOFF_HOUR:
                stat["kesoi holnapi"] += 1
                continue
            is_tomorrow = True
        else:
            stat["mas nap"] += 1
            continue

        tour_map, valid = ((ATP_MAP, ATP_VALID) if tour == "ATP"
                           else (WTA_MAP, WTA_VALID))
        surf, cat, _ = classify(r["slug"], tour_map, valid)
        if cat not in valid:
            sw = slug_words(r["slug"])
            if not any((" %s " % x) in sw for x in EXCLUDE):
                SKIPPED_UNKNOWN.add("%s/%s" % (r["tour_path"], r["slug"]))
                stat["ismeretlen torna"] += 1
            continue

        # Megjelenitheto tornanev a slugbol ("monte-carlo" -> "Monte Carlo").
        # A court_cpi kereses is erre az alakra illeszkedik.
        tourn = r["slug"].replace("-", " ").title()

        warn = surface_sanity_warning(tourn, surf, d.month)
        if warn:
            print("     " + warn)

        m = {
            "time":            r["dt"].strftime("%H:%M"),
            "player1":         r["player1"],
            "player2":         r["player2"],
            "seed1":           r["seed1"],
            "seed2":           r["seed2"],
            "book_odds_home":  r["book_odds_home"],
            "book_odds_away":  r["book_odds_away"],
            "book_odds_home_max": r["book_odds_home_max"],
            "book_odds_away_max": r["book_odds_away_max"],
            "tournament":      tourn,
            "tournament_slug": r["slug"],
            "surface":         surf,
            "category":        cat,
            "tour":            tour,
            "match_date":      d.strftime("%Y-%m-%d"),
            "is_tomorrow":     is_tomorrow,
            "time_unknown":    False,      # a forras mindig ad pontos idot
            "status":          "finished" if r["finished"] else "upcoming",
        }
        k = _match_key(m)
        if k in seen:
            stat["duplikatum"] += 1
            continue
        seen.add(k)
        out.append(m)

    print("[fetch] %d meccs a listara (%s)"
          % (len(out), ", ".join("%s: %d" % kv for kv in stat.items() if kv[1])))
    by_t = {}
    for m in out:
        by_t.setdefault((m["tour"], m["category"], m["surface"], m["tournament"]), 0)
        by_t[(m["tour"], m["category"], m["surface"], m["tournament"])] += 1
    for k in sorted(by_t):
        print("  OK [%s|%s|%s] %s: %d meccs" % (k[0], k[1], k[2], k[3], by_t[k]))
    for m in out:
        o = (" %s/%s" % (m["book_odds_home"], m["book_odds_away"])
             if m["book_odds_home"] else "")
        tag = " [holnap]" if m["is_tomorrow"] else ""
        print("    %s %s vs %s%s%s" % (m["time"], m["player1"], m["player2"], o, tag))
    if SKIPPED_UNKNOWN:
        print("[fetch] ismeretlen torna: %s" % ", ".join(sorted(SKIPPED_UNKNOWN)))
    return out


def save_matches(matches):
    OUTPUT_PATH.parent.mkdir(exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(matches, indent=2))
    print("\n[fetch_matches] Saved -> %s (%d matches)" % (OUTPUT_PATH, len(matches)))


if __name__ == "__main__":
    import sys as _sys
    _matches = scrape_matches()
    if "--dry-run" in _sys.argv:
        print("\n[dry-run] %d meccs — NEM mentettem fajlba." % len(_matches))
    else:
        save_matches(_matches)
