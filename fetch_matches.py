import re, time, random, json
from bs4 import BeautifulSoup
from datetime import datetime, timezone, timedelta
from pathlib import Path

OUTPUT_PATH = Path(__file__).parent / "data" / "todays_matches.json"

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
    # ── Grand Slam ───────────────────────────────────────────────────────
    (["australian open","melbourne"],          "hard",  "GS",    "ATP"),
    (["roland garros","french open"],          "clay",  "GS",    "ATP"),
    (["wimbledon"],                            "grass", "GS",    "ATP"),
    (["us open","flushing"],                   "hard",  "GS",    "ATP"),

    # ── Masters 1000 (9) ─────────────────────────────────────────────────
    (["indian wells"],                         "hard",  "M1000", "ATP"),
    (["miami"],                                "hard",  "M1000", "ATP"),
    (["monte carlo","monte-carlo"],            "clay",  "M1000", "ATP"),
    (["madrid"],                               "clay",  "M1000", "ATP"),
    (["rome","italian open","internazionali"], "clay",  "M1000", "ATP"),
    (["canada","toronto","montreal"],          "hard",  "M1000", "ATP"),
    (["cincinnati"],                           "hard",  "M1000", "ATP"),
    (["shanghai"],                             "hard",  "M1000", "ATP"),
    # A TE "Paris"-t ir, nem "Paris Masters"-t — emiatt esett ki a torna egy
    # teljes hetre 2026 novembereben. A puszta "paris" biztonsagos, mert a
    # Roland Garros ELOBB all a listaban, es a classify() az elso talalatot
    # adja vissza, tehat a salakos GS nem eshet ide.
    (["paris","paris-bercy"],                  "hard",  "M1000", "ATP"),   # fedett

    # ── ATP 500 (16) ─────────────────────────────────────────────────────
    (["rotterdam"],                            "hard",  "A500",  "ATP"),   # fedett
    (["dallas"],                               "hard",  "A500",  "ATP"),   # fedett
    (["qatar open","doha"],                    "hard",  "A500",  "ATP"),
    (["rio open","rio de janeiro"],            "clay",  "A500",  "ATP"),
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
    (["queens","queen's","london","hsbc"],     "grass", "A500",  "ATP"),
    (["washington","citi open"],               "hard",  "A500",  "ATP"),
    (["tokyo","rakuten","japan open"],         "hard",  "A500",  "ATP"),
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
    (["geneva","geneve"],                      "clay",  "A250",  "ATP"),
    # (jun) fuves elokeszuletek
    (["s-hertogenbosch","hertogenbosch","libema"], "grass", "A250", "ATP"),
    (["stuttgart","boss open"],                "grass", "A250",  "ATP"),
    (["mallorca"],                             "grass", "A250",  "ATP"),
    (["eastbourne"],                           "grass", "A250",  "ATP"),
    # (jul) salakos nyar
    (["bastad","bastad","nordea"],             "clay",  "A250",  "ATP"),
    (["gstaad"],                               "clay",  "A250",  "ATP"),
    (["umag"],                                 "clay",  "A250",  "ATP"),
    (["kitzb"],                                "clay",  "A250",  "ATP"),   # Kitzbuhel/Kitzbühel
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

    # ══ ATP Finals (Torino) — TESZT MEDENCE ══════════════════════════════
    # A TE neve "Masters Cup" (a "Nitto ATP Finals" / "Turin" kulcsszo SOHA
    # nem illeszkedett, ezert a 2026-os ATP Finals teljes hete kimaradt).
    # Teszt-medenceben, a WTA Finals-szal AZONOS elbiralas alatt: 8 fos
    # kormerkozes, tet nelkuli meccsekkel — mas populacio, mint a kieseses
    # tornak, es a badge ranking-logikaja a top-10-en belul ertelmezhetetlen
    # (a piac elhajlasat #200-ig terjedo mezonyon mertuk, nem top-10-en).
    (["masters cup"],                          "hard",  "AFINALS", "ATP"),
]

WTA_MAP = [
    # ── Grand Slam ───────────────────────────────────────────────────────
    (["australian open","melbourne"],          "hard",  "GS",    "WTA"),
    (["roland garros","french open"],          "clay",  "GS",    "WTA"),
    (["wimbledon"],                            "grass", "GS",    "WTA"),
    (["us open","flushing"],                   "hard",  "GS",    "WTA"),

    # ── WTA 1000 (10) ────────────────────────────────────────────────────
    (["qatar open","doha"],                    "hard",  "W1000", "WTA"),
    (["dubai tennis"],                         "hard",  "W1000", "WTA"),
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
    (["merida","mérida"],                      "hard",  "W500",  "WTA"),
    (["charleston"],                           "clay",  "W500",  "WTA"),   # zold salak
    # LINZ: 2026-tol FEDETT SALAK (korabban fedett kemeny) es aprilisba
    # kerult. A terkep 2026 egesz evben "hard"-ot mondott — pont a Lyon-fele
    # csendes hiba, csak a noi oldalon es ELES medenceben.
    (["linz"],                                 "clay",  "W500",  "WTA"),   # fedett salak
    (["stuttgart"],                            "clay",  "W500",  "WTA"),   # fedett salak
    (["strasbourg"],                           "clay",  "W500",  "WTA"),
    # Queen's (2025 ota noi 500-as is). A "london" kulcsszo a WIMBLEDON
    # UTAN all, igy a GS nem eshet ide.
    (["queens","queen's","london"],            "grass", "W500",  "WTA"),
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
    (["cluj","transylvania"],                  "hard",  "W250",  "WTA"),   # fedett
    (["austin","atx"],                         "hard",  "W250",  "WTA"),
    # (marc-apr)
    (["bogota","bogotá","colsanitas"],         "clay",  "W250",  "WTA"),
    (["rouen"],                                "clay",  "W250",  "WTA"),   # fedett salak
    (["rabat","morocco"],                      "clay",  "W250",  "WTA"),
    # (jun) fu
    (["s-hertogenbosch","hertogenbosch","libema"], "grass", "W250", "WTA"),
    (["nottingham"],                           "grass", "W250",  "WTA"),
    (["eastbourne"],                           "grass", "W250",  "WTA"),
    # (jul) — a HAMBURG 2027-tol 250-es (korabban 500), ezert atkerult a
    # teszt-medencebe. A boritas valtozatlanul salak.
    (["hamburg"],                              "clay",  "W250",  "WTA"),
    (["athens"],                               "hard",  "W250",  "WTA"),
    (["prague"],                               "hard",  "W250",  "WTA"),
    (["iasi","iași"],                          "clay",  "W250",  "WTA"),
    (["memphis"],                              "hard",  "W250",  "WTA"),
    # (szept) — a SZEUL (Korea Open) 2027-tol 250-es (korabban 500).
    (["sao paulo","são paulo","sp open"],      "hard",  "W250",  "WTA"),
    (["seoul","korea open"],                   "hard",  "W250",  "WTA"),
    # (okt)
    (["osaka","japan open"],                   "hard",  "W250",  "WTA"),
    (["guangzhou"],                            "hard",  "W250",  "WTA"),
    # (nov)
    (["hong kong"],                            "hard",  "W250",  "WTA"),
    (["manila","philippine"],                  "hard",  "W250",  "WTA"),

    # ══ WTA Finals — TESZT MEDENCE ═══════════════════════════════════════
    # 2027: Charlotte (USA), nov 8. heten, FEDETT kemeny. A TE "Masters Cup
    # WTA" neven hozza, tehat a varos valtozasa a kulcsszot nem erinti.
    # Ugyanaz az elbiralas, mint az ATP Finals-nal (8 fos kormerkozes).
    (["masters cup"],                          "hard",  "WFINALS", "WTA"),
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


# A /matches/ vegpont a jovobeli datumot FIGYELMEN KIVUL hagyja (mai napra iranyit at).
# Jovobeli napokra a TennisExplorer sajat navigacioja a /next/ vegpontot hasznalja.
BASE      = "https://www.tennisexplorer.com/matches/"
BASE_NEXT = "https://www.tennisexplorer.com/next/"


def hungarian_now():
    """Magyar helyi ido (UTC+2 nyar / UTC+1 tel — kozelites nyari idore)."""
    return datetime.now(timezone.utc) + timedelta(hours=2)


def classify(name, tour_map, valid_cats):
    nl = name.lower()
    if any(x in nl for x in EXCLUDE):
        return None, None, None
    for kws, surf, cat, tour in tour_map:
        if any(k in nl for k in kws):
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


def get_player_link(row):
    bad = ["live stream","bet365","unibet","1xbet","bwin","sky sports","bein","eurosport"]
    for a in row.find_all("a"):
        if "/player/" in a.get("href", ""):
            n = re.sub(r'\s+', ' ', a.get_text(strip=True)).strip()
            if n and len(n) > 3 and not any(b in n.lower() for b in bad):
                return n
    return None


def get_time(row):
    """
    Idopont kinyerese. A TE tobbfele formatumot hasznal:
      "17:00"            — napi listaoldal, mai meccs
      "TOMORROW, 01:00"  — /next/ oldal, holnapi meccs
      "TODAY, 23:00"     — /next/ oldal, mai kesoi meccs
    Ezert a cellan BELUL keressuk a HH:MM mintat, nem teljes egyezeskent.
    (Az odds cellak nem tartalmaznak kettospontot, igy nincs utkozes.)
    """
    for cell in row.find_all("td"):
        txt = cell.get_text(" ", strip=True)
        if not txt or "." in txt:          # odds cella kihagyasa
            continue
        m = re.search(r'\b(\d{1,2}:\d{2})\b', txt)
        if m:
            hh, mm = m.group(1).split(":")
            if 0 <= int(hh) <= 23 and 0 <= int(mm) <= 59:
                return "%02d:%s" % (int(hh), mm)
    return None


def get_seed(row):
    m = re.search(r'\((\d+)\)', row.get_text())
    return int(m.group(1)) if m else None


def extract_odds(row):
    odds = []
    for td in row.find_all("td"):
        txt = td.get_text(strip=True)
        if re.match(r'^\d{1,2}\.\d{2}$', txt):
            v = float(txt)
            if 1.01 <= v <= 99.0:
                odds.append(v)
    if len(odds) >= 2: return odds[-2], odds[-1]
    if len(odds) == 1: return odds[0], None
    return None, None


def parse_match_rows(rows):
    matches = []
    i = 0
    while i < len(rows):
        row = rows[i]
        classes = set(row.get("class", []))
        if classes & {"head", "month", "flags"}:
            i += 1
            continue
        if "bott" in classes:
            p1 = get_player_link(row)
            if not p1:
                i += 1
                continue
            match_time = get_time(row) or ""
            h_o, a_o   = extract_odds(row)
            seed1      = get_seed(row)
            p2, seed2  = None, None
            j = i + 1
            while j < min(i + 5, len(rows)):
                cj = set(rows[j].get("class", []))
                if cj & {"head", "month", "flags"}:
                    break
                p2c = get_player_link(rows[j])
                if p2c:
                    p2    = p2c
                    seed2 = get_seed(rows[j])
                    i     = j + 1
                    break
                j += 1
            else:
                i += 1
                continue
            if p2:
                matches.append({
                    "time":           match_time,
                    "player1":        p1,
                    "player2":        p2,
                    "seed1":          seed1,
                    "seed2":          seed2,
                    "book_odds_home": h_o,
                    "book_odds_away": a_o,
                })
        else:
            i += 1
    return matches


def scrape_tour(url, tour_map, valid_cats, label):
    print("\n[fetch_%s] %s" % (label, url))
    try:
        html = get_html(url)
    except Exception as e:
        print("[fetch_%s] ERROR: %s" % (label, e))
        return []

    soup     = BeautifulSoup(html, "lxml")
    all_rows = soup.find_all("tr")
    n_head   = sum(1 for r in all_rows
                   if "head" in (r.get("class") or []) and "flags" in (r.get("class") or []))
    print("[fetch_%s] oldal: %d kar, %d <tr>, %d torna-fejlec, title=%r"
          % (label, len(html), len(all_rows), n_head, _page_title(html)))
    # Ez a kulonbseg, amit eddig nem lehetett latni: letoltott oldal VAN,
    # de nincs benne EGYETLEN torna sem. Valodi szunetnapon a TE akkor is
    # hoz challenger/ITF fejleceket, tehat a 0 szinte biztosan hibas oldal.
    if n_head == 0 and len(html) > 50000:
        msg = ("%s: %d karakteres oldal jott le, de NULLA torna-fejlec van benne "
               "(title=%r). Ez nem ures nap, hanem valoszinuleg blokkolt vagy "
               "atszabott oldal — a TOURNAMENT_MAP itt artatlan."
               % (label, len(html), _page_title(html)))
        print("     ⚠ " + msg)
        SCRAPE_WARNINGS.append(msg)
    all_matches = []
    cur_t = cur_s = cur_c = cur_tour = None
    cur_rows = []

    def flush():
        nonlocal cur_rows
        if cur_t and cur_c in valid_cats and cur_rows:
            parsed = parse_match_rows(cur_rows)
            for m in parsed:
                m.update({"tournament":cur_t,"surface":cur_s,
                          "category":cur_c,"tour":cur_tour})
                all_matches.append(m)
            print("  OK [%s|%s] %s: %d match" % (cur_c, cur_s, cur_t, len(parsed)))
            for m in parsed:
                o = " %s/%s" % (m['book_odds_home'], m['book_odds_away']) if m.get('book_odds_home') else ""
                t = m['time'] or "live"
                print("    %s %s vs %s%s" % (t, m['player1'], m['player2'], o))
        cur_rows = []

    for row in soup.find_all("tr"):
        classes = row.get("class", [])
        if "head" in classes and "flags" in classes:
            flush()
            lnk  = row.find("a")
            name = re.sub(r'\s+', ' ',
                         (lnk.get_text(strip=True) if lnk
                          else row.get_text(strip=True))).strip()
            name = re.split(r'\s+S\s+\d', name)[0].strip()
            surf, cat, tour = classify(name, tour_map, valid_cats)
            cur_t, cur_s, cur_c, cur_tour = name, surf, cat, tour
            cur_rows = []
            status = "OK" if cat in valid_cats else "skip"
            print("  %s [%s|%s] %s" % (status, cat, surf, name))
            if cat in valid_cats:
                warn = surface_sanity_warning(name, surf, hungarian_now().month)
                if warn:
                    print("     " + warn)
            elif not any(x in name.lower() for x in EXCLUDE):
                # Ismeretlen torna, amit NEM szandekosan zartunk ki.
                # Lehet uj vagy atnevezett esemeny, amit a TOURNAMENT_MAP nem
                # ismer — igy esett ki a Paris Masters egy teljes hetre (a
                # TennisExplorer "Paris"-nak hivja, a terkep meg a hosszu
                # "paris masters" cimet kereste).
                SKIPPED_UNKNOWN.add(name)
        elif "month" in classes:
            continue
        else:
            cur_rows.append(row)

    flush()
    print("[fetch_%s] %d matches total" % (label, len(all_matches)))
    return all_matches


def _match_key(m):
    """Egyedi meccs-kulcs duplikatum-szureshez."""
    return (m.get("player1"), m.get("player2"), m.get("time"))


def _early_status(time_str):
    """
    Holnapi meccs besorolasa idopont alapjan.
      "early"   -> hajnali (00:00 - EARLY_CUTOFF_HOUR:00)  -> bekerul
      "unknown" -> a TE meg nem adott ki idopontot          -> bekerul
      "late"    -> reggeli/napkozbeni                       -> kimarad

    Az "unknown" azert kerul be, mert a TennisExplorer az order of play-t
    altalaban csak a meccs napjan teszi ki. Amint megjelenik az idopont,
    a kovetkezo futas mar helyesen szurni fogja.
    """
    if not time_str or not re.match(r'^\d{1,2}:\d{2}$', time_str):
        return "unknown"
    return "early" if int(time_str.split(":")[0]) < EARLY_CUTOFF_HOUR else "late"


def scrape_matches(include_tomorrow_early=True):
    atp = scrape_tour(BASE + "?type=atp-single", ATP_MAP, ATP_VALID, "ATP")
    wta = scrape_tour(BASE + "?type=wta-single", WTA_MAP, WTA_VALID, "WTA")
    out = atp + wta

    if include_tomorrow_early:
        tm  = hungarian_now() + timedelta(days=1)
        qs  = "year=%d&month=%02d&day=%02d" % (tm.year, tm.month, tm.day)
        print("\n=== Holnap hajnali meccsek (%s, <%02d:00) ===" %
              (tm.strftime("%Y-%m-%d"), EARLY_CUTOFF_HOUR))

        t_atp = scrape_tour(BASE_NEXT + "?type=atp-single&" + qs,
                            ATP_MAP, ATP_VALID, "ATP-holnap")
        t_wta = scrape_tour(BASE_NEXT + "?type=wta-single&" + qs,
                            WTA_MAP, WTA_VALID, "WTA-holnap")

        # Vedelem: ha a vegpont megis a mai napot adja vissza, ne duplikaljunk.
        seen = {_match_key(m) for m in out}
        added = dup = late = 0
        n_unknown = 0
        for m in t_atp + t_wta:
            st = _early_status(m.get("time"))
            if st == "late":
                late += 1
                continue
            if _match_key(m) in seen:
                dup += 1
                continue
            seen.add(_match_key(m))
            m["is_tomorrow"]   = True
            m["time_unknown"]  = (st == "unknown")
            m["match_date"]    = tm.strftime("%Y-%m-%d")
            out.append(m)
            added += 1
            if st == "unknown":
                n_unknown += 1
        print("[holnap] %d meccs hozzaadva (%d hajnali, %d idopont nelkul)"
              % (added, added - n_unknown, n_unknown))
        if late:
            print("[holnap] %d kesobbi meccs kihagyva" % late)
        if dup:
            print("[holnap] %d duplikatum kiszurve" % dup)
        if added == 0 and dup > 0:
            print("[holnap] FIGYELEM: a vegpont a mai napot adta vissza.")

    today = hungarian_now().strftime("%Y-%m-%d")
    for m in out:
        m.setdefault("match_date", today)
        m.setdefault("is_tomorrow", False)
    return out


def save_matches(matches):
    OUTPUT_PATH.parent.mkdir(exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(matches, indent=2))
    print("\n[fetch_matches] Saved -> %s (%d matches)" % (OUTPUT_PATH, len(matches)))


if __name__ == "__main__":
    save_matches(scrape_matches())
