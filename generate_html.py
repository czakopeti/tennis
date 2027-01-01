import json
from datetime import datetime, timezone
from pathlib import Path

OUTPUT_HTML  = Path(__file__).parent / "index.html"
RESULTS_PATH = Path(__file__).parent / "data" / "results.json"
CPI_PATH     = Path(__file__).parent / "data" / "court_cpi.json"

SURFACE_META = {
    "clay":  {"icon": "🧱", "label": "Salak",  "col": "#fb923c", "bg": "#ea580c1a", "bd": "#ea580c40"},
    "hard":  {"icon": "💙", "label": "Kemeny", "col": "#60a5fa", "bg": "#3b82f61a", "bd": "#3b82f640"},
    "grass": {"icon": "🌿", "label": "Fu",     "col": "#4ade80", "bg": "#22c55e1a", "bd": "#22c55e40"},
}
TOUR_META = {
    "ATP": {"col": "#3b82f6", "bg": "#3b82f618", "bd": "#3b82f640"},
    "WTA": {"col": "#ec4899", "bg": "#ec489918", "bd": "#ec489940"},
}
SS9 = {
    1: {"icon": "🧱🧱🧱", "col": "#c2410c"}, 2: {"icon": "🧱🧱", "col": "#ea580c"},
    3: {"icon": "🧱",     "col": "#f97316"}, 4: {"icon": "🔸",   "col": "#fbbf24"},
    5: {"icon": "⚖",      "col": "#94a3b8"}, 6: {"icon": "🔹",   "col": "#60a5fa"},
    7: {"icon": "💙",     "col": "#3b82f6"}, 8: {"icon": "💙💙", "col": "#2563eb"},
    9: {"icon": "💙💙💙", "col": "#1d4ed8"},
}
SS9_LABEL = {
    1: "Extrem salak", 2: "Eros salakos", 3: "Salak-hajlam", 4: "Enyhe salak",
    5: "All-rounder", 6: "Enyhe gyors", 7: "Gyors-hajlam", 8: "Eros gyors",
    9: "Extrem gyors",
}


def load_cpi():
    if CPI_PATH.exists():
        try:
            return json.loads(CPI_PATH.read_text())
        except Exception:
            return {}
    return {}


def load_results():
    if RESULTS_PATH.exists():
        try:
            return json.loads(RESULTS_PATH.read_text())
        except Exception:
            return []
    return []


def compute_stats(results):
    bets = [r for r in results if r.get("settled")]
    if not bets:
        return {"total": 0, "roi": 0.0, "profit": 0.0}
    staked = sum(b.get("stake", 0) for b in bets)
    profit = sum(b.get("profit", 0) for b in bets)
    return {"total": len(bets),
            "roi": round(profit / staked * 100, 1) if staked else 0,
            "profit": round(profit, 2)}


def ss9_display(ss):
    return '<span style="font-size:11px;font-weight:700;color:%s">%s</span>' % (
        SS9.get(ss, SS9[5])["col"], SS9.get(ss, SS9[5])["icon"])


def cpi_badge(cpi):
    if not cpi:
        return ""
    if cpi < 30:   col, lbl = "#f97316", "Lassu"
    elif cpi < 35: col, lbl = "#fbbf24", "Koz-lassu"
    elif cpi < 40: col, lbl = "#94a3b8", "Kozepes"
    elif cpi < 45: col, lbl = "#60a5fa", "Koz-gyors"
    else:          col, lbl = "#818cf8", "Gyors"
    return ('<span style="font-size:9px;font-weight:700;padding:1px 5px;'
            'border-radius:3px;background:%s18;border:1px solid %s40;color:%s">'
            'CPI %d · %s</span>') % (col, col, col, cpi, lbl)


def edge_badge(edge):
    if edge is None:
        return ""
    col = "#22c55e" if edge >= 0.04 else ("#94a3b8" if edge >= 0 else "#ef4444")
    bg  = "#22c55e18" if edge >= 0.04 else "#1e3050"
    bd  = "#22c55e40" if edge >= 0.04 else "#1e3050"
    lbl = " VALUE" if edge >= 0.04 else ""
    return ('<span style="font-size:9px;font-weight:700;padding:2px 5px;'
            'border-radius:4px;background:%s;border:1px solid %s;color:%s">'
            '%+.1f%%%s</span>') % (bg, bd, col, edge * 100, lbl)


BADGE_STYLE = {
    "szuper": {"icon": "🏆", "name": "SZUPER",
               "col": "#fbbf24", "bg": "#fbbf2420", "bd": "#fbbf2470"},
    "alap":   {"icon": "🎯", "name": "ALAP",
               "col": "#38bdf8", "bg": "#38bdf81c", "bd": "#38bdf855"},
}
BADGE_ORDER = ["szuper", "alap"]   # legerosebb elol


def badge_of(sigs):
    """A legerosebb ervenyes badge (SZUPER ⊂ ALAP, ezert csak egy latszik)."""
    sset = set(sigs or [])
    for b in BADGE_ORDER:
        if b in sset:
            return b
    return None


TEST_STYLE = {"col": "#a78bfa", "bg": "#8b5cf618", "bd": "#8b5cf650"}


def badge_html(sigs, entry_odds=None, live=True, test=False):
    """
    Badge csik a jatekos ala.
    entry_odds: a bukmekeri odds a badge MEGSZOLALASAKOR (sticky, a historybol).
    live=False: a badge mar nem all fenn a mostani oddson — megmarad, de jelzi.
    test=True:  ATP 250 — a szabaly NEM ezen a populacion szuletett, kulon
                merjuk, nem fogadando.  Mas szin + 🧪 jeloles.
    """
    b = badge_of(sigs)
    if not b:
        return ""
    # Az ALAP badge (arany < 1.5x) NEM jelenik meg a lapon: 386 jeloleses
    # merese szerint nincs mogotte edge (-5.1% a teljes mintan, a friss
    # adaton -29.2%), es badge-kent fogadasi jelzesnek nezett ki.
    # A historyban TOVABBRA IS rogzul, hogy a meres ne szakadjon meg.
    if b != "szuper":
        return ""
    st = dict(BADGE_STYLE[b])
    if test:
        st.update(TEST_STYLE)
        st["name"] = "TESZT · " + st["name"]
        st["icon"] = "🧪"
    note = ""
    if entry_odds:
        note = (' <span style="font-weight:600;opacity:.85">· %s-nel</span>'
                % ("%.2f" % float(entry_odds)).replace(".", ","))
    if not live:
        note += (' <span style="font-weight:600;color:#94a3b8" '
                 'title="A badge megszolalt, de a mostani oddson mar nem allna fenn">'
                 '· ⚓</span>')
    return ('<div style="margin-top:4px;padding:3px 7px;border-radius:5px;'
            'display:inline-block;white-space:nowrap;'
            'background:%s;border:1px solid %s;font-size:10px;font-weight:800;'
            'color:%s;letter-spacing:.3px">%s %s%s</div>') % (
        st["bg"], st["bd"], st["col"], st["icon"], st["name"], note)


def render_card(m):
    surf  = m.get("surface", "hard")
    sm_s  = SURFACE_META.get(surf, SURFACE_META["hard"])
    tour  = m.get("tour", "ATP")
    tm    = TOUR_META.get(tour, TOUR_META["ATP"])
    cat   = m.get("category", "")
    tourn = m.get("tournament", "")
    cpi   = m.get("court_cpi", 0)

    if m.get("status") == "live":
        pill = ('<span style="font-size:10px;font-weight:700;padding:2px 8px;'
                'border-radius:4px;background:#eab30818;border:1px solid #eab30840;'
                'color:#eab308;animation:pulse 2s infinite">● LIVE</span>')
    elif m.get("is_tomorrow"):
        lbl = "⏳ Holnap" if m.get("time_unknown") else "🌙 Hajnal"
        pill = ('<span style="font-size:10px;font-weight:700;padding:2px 8px;'
                'border-radius:4px;background:#8b5cf618;border:1px solid #8b5cf640;'
                'color:#a78bfa">%s</span>') % lbl
    else:
        pill = ('<span style="font-size:10px;font-weight:700;padding:2px 8px;'
                'border-radius:4px;background:#3b82f618;border:1px solid #3b82f640;'
                'color:#3b82f6">Upcoming</span>')

    meta_row = ('<div style="padding:2px .75rem 4px;display:flex;align-items:center;'
                'gap:6px;flex-wrap:wrap"><span style="font-size:10px;color:#64748b">'
                '%s</span>%s</div>') % (tourn, cpi_badge(cpi))

    if not m.get("elo_found"):
        return ('<div class="card" style="opacity:.5"><div class="ctop">'
                '<div class="tags"><span class="surf-tag" style="background:%s;'
                'border-color:%s;color:%s">%s %s</span>'
                '<span class="cat-tag" style="color:%s;border-color:%s">%s %s</span>'
                '<span class="t-tag">%s</span></div>%s</div>%s'
                '<div class="cbody"><div style="font-weight:600">%s '
                '<span style="color:#64748b">vs</span> %s</div>'
                '<div style="font-size:11px;color:#ef4444;margin-top:.3rem">⚠ %s</div>'
                '</div></div>') % (
            sm_s["bg"], sm_s["bd"], sm_s["col"], sm_s["icon"], sm_s["label"],
            tm["col"], tm["bd"], tour, cat, m.get("time", ""), pill, meta_row,
            m["player1"], m["player2"], m.get("error", "Elo N/A"))

    p1, p2   = m["name1"], m["name2"]
    r1, r2   = m["r1"], m["r2"]
    c1, h1   = m["c_elo1"], m["h_elo1"]
    c2, h2   = m["c_elo2"], m["h_elo2"]
    ss1, ss2 = m["ss1"], m["ss2"]
    rk1      = m.get("rank1") or "?"
    rk2      = m.get("rank2") or "?"
    prob1    = m["prob1"]
    prob2    = 1 - prob1
    o1, o2   = m["odds1"], m["odds2"]
    bo1, bo2 = m.get("book_odds_home"), m.get("book_odds_away")
    e1, e2   = m.get("edge1"), m.get("edge2")
    sg1      = set(m.get("sigs1") or [])
    sg2      = set(m.get("sigs2") or [])
    be1      = m.get("badge1_odds")          # badge-kori bukmekeri odds (sticky)
    be2      = m.get("badge2_odds")
    bl1      = m.get("badge1_live", True)    # most is fennall-e a feltetel
    bl2      = m.get("badge2_live", True)
    btest    = bool(m.get("test_pool"))      # ATP 250 — csak teszt, nem fogadando
    delta    = m.get("surf_delta", 0)
    # Ranking-arany: folytonos szamkent kiirva, NEM jelzeskent. Igy latszik,
    # hogy egy meccs mennyire van kozel az 1,50x-es SZUPER kuszobhoz, anelkul
    # hogy barmilyen savot fogadasi ajanlasnak lehetne olvasni.
    _rkr     = m.get("rank_ratio")
    if _rkr:
        rkr_txt = ("%.2f×" % _rkr).replace(".", ",")
        rkr_col = "#fbbf24" if _rkr >= 1.5 else ("#94a3b8" if _rkr >= 1.25 else "#475569")
    else:
        rkr_txt, rkr_col = "", "#475569"

    oc1 = "#22c55e" if prob1 >= prob2 else "#e2e8f0"
    oc2 = "#22c55e" if prob1 < prob2  else "#e2e8f0"
    bw  = round(prob1 * 100, 1)
    if prob1 > 0.65:
        bcol = "linear-gradient(90deg,#15803d,#22c55e)"
    elif prob1 < 0.40:
        bcol = "linear-gradient(90deg,#92400e,#d97706)"
    else:
        bcol = "linear-gradient(90deg,#1d4ed8,#38bdf8)"

    def short(n):
        pts = n.split()
        return "%s. %s" % (pts[0][0], " ".join(pts[1:])) if len(pts) > 2 and len(n) > 20 else n

    p1s, p2s = short(p1), short(p2)
    s1 = "[%s] " % m["seed1"] if m.get("seed1") else ""
    s2 = " [%s]" % m["seed2"] if m.get("seed2") else ""

    book_row = ""
    if bo1 or bo2:
        book_row = (
            '<div style="display:flex;align-items:center;justify-content:space-between;'
            'background:#0d1e35;border:1px solid #1e3050;border-radius:7px;'
            'padding:.35rem .6rem;margin-top:.35rem;gap:.3rem">'
            '<div style="display:flex;align-items:center;gap:.35rem">'
            '<span style="font-size:9px;color:#64748b">Bukmeker</span>'
            '<span style="font-size:1.1rem;font-weight:800;color:#e2e8f0">%s</span>%s</div>'
            '<span style="font-size:9px;color:#64748b">TE odds</span>'
            '<div style="display:flex;align-items:center;gap:.35rem">%s'
            '<span style="font-size:1.1rem;font-weight:800;color:#e2e8f0">%s</span>'
            '</div></div>') % (bo1 or "—", edge_badge(e1), edge_badge(e2), bo2 or "—")

    coin = ('<div style="font-size:10px;color:#eab308;text-align:center;margin-top:.3rem;'
            'padding:2px .5rem;background:#eab30810;border-radius:4px">'
            '⚠ Nyilt meccs — ΔElo &lt; 10</div>') if abs(delta) < 10 else ""

    return """<div class="card">
  <div class="ctop">
    <div class="tags">
      <span class="surf-tag" style="background:%s;border-color:%s;color:%s">%s %s</span>
      <span class="cat-tag" style="color:%s;border-color:%s">%s %s</span>
      <span class="t-tag">%s</span>
    </div>%s
  </div>%s
  <div class="cbody">
    <div class="prow">
      <div class="pinfo">
        <div class="pname">%s%s</div>
        <div class="pmeta"><span class="prank">#%s</span> · c%.0f · h%.0f</div>
        <div style="margin-top:3px">%s <span style="font-size:9px;color:%s">%d · %s</span></div>
        %s
      </div>
      <div class="vs">VS</div>
      <div class="pinfo" style="text-align:right">
        <div class="pname">%s%s</div>
        <div class="pmeta"><span class="prank">#%s</span> · c%.0f · h%.0f</div>
        <div style="margin-top:3px"><span style="font-size:9px;color:%s">%s · %d</span> %s</div>
        %s
      </div>
    </div>
    <div class="odds-row">
      <div class="obox"><div class="odec" style="color:%s">%s</div>
        <div class="oinfo"><span style="font-size:9px;color:#64748b">Fair</span><br>%s<br>
        <span style="color:#64748b">%.1f%%</span></div></div>
      <div class="odelta">Δ %+.0f<br><span style="font-size:9px;font-weight:600;color:%s"
        title="A ket ranglistahely aranya (rosszabb / jobb). A SZUPER badge-hez >=1,50x kell.">%s</span></div>
      <div class="obox" style="flex-direction:row-reverse;text-align:right">
        <div class="odec" style="color:%s">%s</div>
        <div class="oinfo"><span style="font-size:9px;color:#64748b">Fair</span><br>%s<br>
        <span style="color:#64748b">%.1f%%</span></div></div>
    </div>
    %s%s
    <div class="bar-row">
      <span class="bar-pct">%.1f%%</span>
      <div class="bar-out"><div class="bar-in" style="width:%s%%;background:%s"></div></div>
      <span class="bar-pct" style="text-align:right">%.1f%%</span>
    </div>
  </div>
</div>""" % (
        sm_s["bg"], sm_s["bd"], sm_s["col"], sm_s["icon"], sm_s["label"],
        tm["col"], tm["bd"], tour, cat, m.get("time", ""), pill, meta_row,
        s1, p1s, rk1, c1, h1,
        ss9_display(ss1), SS9[ss1]["col"], ss1, SS9_LABEL[ss1],
        badge_html(sg1, be1, bl1, btest),
        p2s, s2, rk2, c2, h2,
        SS9[ss2]["col"], SS9_LABEL[ss2], ss2, ss9_display(ss2),
        badge_html(sg2, be2, bl2, btest),
        oc1, o1, p1s.split()[-1], prob1 * 100,
        delta, rkr_col, rkr_txt,
        oc2, o2, p2s.split()[-1], prob2 * 100,
        book_row, coin,
        prob1 * 100, bw, bcol, prob2 * 100)


def analyze_matches(matches, elo_players):
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    from value_calc import (find_player_in_elo_db, elo_win_prob, get_surface_elo,
                            prob_to_decimal_odds, compute_edge, player_ss9,
                            get_court_cpi, bet_signals, get_player_rank,
                            rank_ratio, is_test_pool)
    cpi_db  = load_cpi()
    results = []
    for m in matches:
        surf  = m.get("surface", "hard")
        tourn = m.get("tournament", "")
        n1, r1 = find_player_in_elo_db(m["player1"], elo_players)
        n2, r2 = find_player_in_elo_db(m["player2"], elo_players)
        if not (r1 and r2):
            miss = m["player1"] if not r1 else m["player2"]
            results.append({**m, "elo_found": False, "error": "N/A: %s" % miss,
                            "status": m.get("status", "upcoming")})
            continue

        c1 = get_surface_elo(r1, "clay") or 1500
        h1 = r1.get("hElo") or c1
        c2 = get_surface_elo(r2, "clay") or 1500
        h2 = r2.get("hElo") or c2
        se1 = get_surface_elo(r1, surf) or 1500
        se2 = get_surface_elo(r2, surf) or 1500
        p1  = elo_win_prob(se1, se2)

        bo1 = m.get("book_odds_home")
        bo2 = m.get("book_odds_away")
        edge1 = compute_edge(p1, bo1) if bo1 else None
        edge2 = compute_edge(1 - p1, bo2) if bo2 else None

        fair1 = prob_to_decimal_odds(p1)
        fair2 = prob_to_decimal_odds(1 - p1)
        rank1 = get_player_rank(r1)
        rank2 = get_player_rank(r2)
        rkr   = rank_ratio(rank1, rank2)
        sigs1, sigs2 = bet_signals(r1, r2, edge1, edge2, bo1, bo2,
                                   prob1=p1, fair1=fair1, fair2=fair2,
                                   rank1=rank1, rank2=rank2)

        cpi_val = None
        if cpi_db:
            tl = tourn.lower()
            for k, v in cpi_db.items():
                if not k.startswith("default_") and (k in tl or tl in k):
                    cpi_val = v
                    break
        if cpi_val is None:
            cpi_val = get_court_cpi(tourn, surf)

        results.append({**m,
            "name1": n1, "name2": n2, "r1": r1, "r2": r2,
            "rank1": rank1, "rank2": rank2,
            "rank_ratio": round(rkr, 3) if rkr is not None else None,
            "test_pool": is_test_pool(m.get("category")),
            "c_elo1": c1, "h_elo1": h1, "c_elo2": c2, "h_elo2": h2,
            "surf_elo1": se1, "surf_elo2": se2, "surf_delta": se1 - se2,
            "ss1": player_ss9(r1, surf), "ss2": player_ss9(r2, surf),
            "prob1": p1,
            "odds1": prob_to_decimal_odds(p1),
            "odds2": prob_to_decimal_odds(1 - p1),
            "book_odds_home": bo1, "book_odds_away": bo2,
            "edge1": edge1, "edge2": edge2,
            "sigs1": sorted(sigs1), "sigs2": sorted(sigs2),
            "court_cpi": cpi_val, "tournament": tourn,
            "elo_found": True, "error": None,
            "status": m.get("status", "upcoming")})
    return results


def generate_html(atp_analyses, wta_analyses=None, elo_meta=None, bankroll=1000.0):
    wta_analyses = wta_analyses or []
    stats   = compute_stats(load_results())
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    scraped = (elo_meta or {}).get("scraped_at", "?")[:10]

    allm     = atp_analyses + wta_analyses
    all_live = [m for m in allm if m.get("status") == "live"]
    rest_atp = [m for m in atp_analyses if m.get("status") != "live"]
    rest_wta = [m for m in wta_analyses if m.get("status") != "live"]

    def _cnt(level, test=False):
        """Jelolesek szama (oldalankent, nem meccsenkent — egy meccsen ketto is lehet)."""
        n = 0
        for m in allm:
            if bool(m.get("test_pool")) != test:
                continue
            for k in ("sigs1", "sigs2"):
                if badge_of(m.get(k)) == level:
                    n += 1
        return n
    n_szuper, n_alap = _cnt("szuper"), _cnt("alap")
    n_osszes = n_szuper + n_alap          # SZUPER ⊂ ALAP, igy az osszes jeloles
    # A teszt-medencet is CSAK a SZUPER szintre merjuk es mutatjuk — ugyanaz
    # a szabaly, mint az eles oldalon. Az ALAP a historyban tovabbra is
    # rogzul, de sem a lapon, sem a szamlaloban nem jelenik meg.
    n_teszt  = _cnt("szuper", True)
    n_v = sum(1 for m in allm
              if (m.get("edge1") or 0) >= 0.04 or (m.get("edge2") or 0) >= 0.04)

    # ── Figyelmeztetes: ismeretlen torna / ures nap ──────────────────
    # Egy uj vagy atnevezett torna eddig CSENDBEN kiesett a listabol
    # (a Paris Masters igy maradt ki egy teljes hetre). Ezert ha a scrape
    # olyan tornat latott, amit a TOURNAMENT_MAP nem ismer, azt kiirjuk.
    notice = ""
    try:
        from fetch_matches import SKIPPED_UNKNOWN
        unknown = sorted(SKIPPED_UNKNOWN)
    except Exception:
        unknown = []
    try:
        from fetch_matches import SCRAPE_WARNINGS
        scrape_warn = list(SCRAPE_WARNINGS)
    except Exception:
        scrape_warn = []
    # A letoltes maga romlott el. Ez FONTOSABB, mint az ures lista: ilyenkor
    # a "ma nincs meccs" uzenet hazudna.  Ezert legfelulre kerul.
    if scrape_warn:
        notice += ('<div style="background:#7f1d1d55;border:1px solid #ef4444;'
                   'border-radius:9px;padding:.6rem .75rem;font-size:12px;'
                   'color:#fca5a5;margin-bottom:.4rem"><strong>⛔ LETOLTESI HIBA — '
                   'a lista NEM megbizhato.</strong><br><span style="font-size:11px">'
                   '%s</span></div>'
                   % "<br>".join(w.replace("<", "&lt;") for w in scrape_warn[:6]))
    if not allm:
        notice += ('<div style="background:#7f1d1d33;border:1px solid #ef444480;'
                   'border-radius:9px;padding:.6rem .75rem;font-size:12px;'
                   'color:#fca5a5;margin-bottom:.4rem"><strong>⚠ Ma egyetlen meccs '
                   'sincs a listan.</strong> Ez lehet valodi szunet, de lehet az is, '
                   'hogy egy torna neve nem szerepel a TOURNAMENT_MAP-ben.</div>')
    if unknown:
        notice += ('<div style="background:#78350f33;border:1px solid #f59e0b80;'
                   'border-radius:9px;padding:.6rem .75rem;font-size:11px;'
                   'color:#fcd34d;margin-bottom:.4rem">⚠ <strong>Ismeretlen torna '
                   '(kihagyva):</strong> %s<br><span style="color:#a16207">Ha ez '
                   'tour-szintu esemeny, fel kell venni a TOURNAMENT_MAP-be — '
                   'boritassal es kategoriaval egyutt.</span></div>'
                   % ", ".join(unknown[:12]))

    def cards(lst):
        if not lst:
            return '<p style="color:#64748b;padding:.5rem 0;font-size:12px">Nincs meccs.</p>'
        return "".join(render_card(m) for m in lst)

    def section(title, lst, color="#94a3b8"):
        if not lst:
            return ""
        return ('<div class="sec" style="color:%s">%s</div>'
                '<div class="cards">%s</div>') % (color, title, cards(lst))

    HTML = """<!DOCTYPE html>
<html lang="hu">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1.0,maximum-scale=1.0">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="theme-color" content="#0b1525">
  <title>ATP WTA Value Bet</title>
  <style>
    :root{--bg:#0b1525;--bg2:#111d30;--bg3:#162038;--bd:#1e3050;--tx:#e2e8f0;--mu:#64748b;--ac:#3b82f6;--cy:#38bdf8;--gr:#22c55e;--rd:#ef4444;--ye:#eab308;--pink:#ec4899}
    *{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}
    body{background:var(--bg);color:var(--tx);font-family:-apple-system,system-ui,sans-serif;font-size:14px;line-height:1.5;min-height:100vh}
    header{background:linear-gradient(135deg,#091220,#162038);border-bottom:1px solid var(--bd);padding:.75rem 1rem;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:.4rem;position:sticky;top:0;z-index:100;backdrop-filter:blur(12px)}
    .logo{font-size:1.1rem;font-weight:700}.logo .atp{color:var(--ac)}.logo .wta{color:var(--pink)}
    .hmeta{display:flex;gap:.3rem;flex-wrap:wrap}
    .hb{font-size:9px;font-weight:700;letter-spacing:.5px;text-transform:uppercase;padding:2px 7px;border-radius:4px;background:#1e3050;border:1px solid var(--bd);color:var(--mu)}
    main{max-width:600px;margin:0 auto;padding:.75rem .75rem 5rem}
    .sec{font-size:9px;font-weight:700;letter-spacing:2px;text-transform:uppercase;border-bottom:1px solid var(--bd);padding-bottom:.35rem;margin:.75rem 0 .5rem}
    .statbar{display:flex;gap:.4rem;overflow-x:auto;padding-bottom:.25rem;margin-bottom:.25rem;scrollbar-width:none}
    .statbar::-webkit-scrollbar{display:none}
    .stat{background:var(--bg2);border:1px solid var(--bd);border-radius:8px;padding:.5rem .75rem;flex-shrink:0;min-width:78px}
    .sl{font-size:9px;color:var(--mu);text-transform:uppercase;letter-spacing:.8px}
    .sv{font-size:1.1rem;font-weight:700;margin-top:1px}
    .legend{background:var(--bg2);border:1px solid var(--bd);border-radius:9px;padding:.6rem .75rem;font-size:11px;color:var(--mu);line-height:1.7;margin-bottom:.25rem}
    .cards{display:flex;flex-direction:column;gap:.5rem}
    .card{background:var(--bg2);border:1px solid var(--bd);border-radius:12px;overflow:hidden}
    .ctop{display:flex;justify-content:space-between;align-items:center;padding:.45rem .75rem .2rem;flex-wrap:wrap;gap:.25rem}
    .tags{display:flex;gap:.3rem;align-items:center;flex-wrap:wrap}
    .surf-tag{font-size:9px;font-weight:700;padding:2px 7px;border-radius:4px;text-transform:uppercase;letter-spacing:.8px;border:1px solid}
    .cat-tag{font-size:9px;padding:2px 6px;border:1px solid var(--bd);border-radius:4px;font-weight:600}
    .t-tag{font-size:10px;color:var(--mu)}
    .cbody{padding:.5rem .75rem .7rem}
    .prow{display:grid;grid-template-columns:1fr auto 1fr;gap:.3rem;align-items:start;margin-bottom:.5rem}
    .pinfo{min-width:0}
    .pname{font-weight:600;font-size:.88rem;line-height:1.25;word-break:break-word}
    .pmeta{font-size:10px;color:var(--cy);margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .prank{font-size:13px;font-weight:800;color:#f1f5f9;letter-spacing:.2px}
    .vs{font-size:9px;font-weight:700;color:var(--mu);padding:.3rem .1rem 0;white-space:nowrap}
    .odds-row{display:grid;grid-template-columns:1fr auto 1fr;gap:.3rem;align-items:center;margin-bottom:.3rem}
    .obox{background:var(--bg3);border:1px solid var(--bd);border-radius:7px;padding:.4rem .5rem;display:flex;align-items:center;gap:.35rem}
    .odec{font-size:1.3rem;font-weight:800;line-height:1}
    .oinfo{font-size:10px;line-height:1.4}
    .odelta{font-size:9px;color:var(--mu);text-align:center;white-space:nowrap}
    .bar-row{display:flex;align-items:center;gap:.35rem;margin-top:.4rem}
    .bar-pct{font-size:10px;font-weight:700;min-width:36px}
    .bar-out{flex:1;height:5px;background:#1e3050;border-radius:4px;overflow:hidden}
    .bar-in{height:100%%;border-radius:4px}
    footer{border-top:1px solid var(--bd);padding:.75rem 1rem;color:var(--mu);font-size:10px;text-align:center}
    @keyframes pulse{0%%,100%%{opacity:1}50%%{opacity:.5}}
    @supports(padding:max(0px)){main{padding-bottom:max(5rem,calc(5rem + env(safe-area-inset-bottom)))}}
  </style>
</head>
<body>
<header>
  <div class="logo"><span class="atp">ATP</span> · <span class="wta">WTA</span> Value Bet</div>
  <div class="hmeta">
    <span class="hb">🔄 %s</span>
    <span class="hb">Elo: %s</span>
  </div>
</header>
<main>
<div class="sec" style="margin-top:.1rem;color:#94a3b8">Osszesito</div>
<div class="statbar">
  <div class="stat"><div class="sl">ATP</div><div class="sv" style="color:var(--ac)">%d</div></div>
  <div class="stat"><div class="sl">WTA</div><div class="sv" style="color:var(--pink)">%d</div></div>
  <div class="stat"><div class="sl">Elo</div><div class="sv" style="color:var(--ye)">%d</div></div>
  <div class="stat"><div class="sl">🏆 Szuper</div><div class="sv" style="color:#fbbf24">%d</div></div>
  <div class="stat"><div class="sl">🧪 Teszt</div><div class="sv" style="color:#a78bfa">%d</div></div>
  <div class="stat"><div class="sl">Value</div><div class="sv" style="color:var(--gr)">%d</div></div>
  <div class="stat"><div class="sl">ROI</div><div class="sv" style="color:%s">%+.1f%%</div></div>
</div>
<div class="legend">
  <strong style="color:#fbbf24">🏆 SZUPER</strong> — negy feltetel egyszerre: a jatekos
  ranglistas helyezese <u>rosszabb</u>, a kapott odds &ge; a sajat fair oddsunk,
  a bukmekeri odds &le; 3,25, es a ket helyezes <u>aranya &ge; 1,50&times;</u>
  (40. vs 60. igen, 28. vs 30. nem).<br>
  A badge <u>nem tunik el</u>, ha az odds kesobb elmozdul — a mellette allo szam a
  megszolalaskori bukmekeri odds, ⚓ = mar nem all fenn a mostani aron.<br>
  A <strong>ranking-arany</strong> minden meccsnel ki van irva a Δ alatt, hogy lasd,
  mennyire van kozel az 1,50&times;-hez. Ez <u>szam, nem jelzes</u>: 386 jelolesen
  mérve a kuszob alatti savnak nincs edge-e (az 1,25–1,50&times; sav kifejezetten
  rossz volt), ezert a korabbi 🎯 ALAP badge megszunt.<br>
  🧱🧱🧱(1) 🧱🧱(2) 🧱(3) 🔸(4) ⚖(5) 🔹(6) 💙(7) 💙💙(8) 💙💙💙(9) — boritas preferencia<br>
  <strong style="color:#a78bfa">🧪 TESZT</strong> = ATP 250-es torna. A szabaly NEM ezen
  a populacion szuletett (GS / M1000 / 500), ott gyengebb a mezony es zajosabb az Elo.
  Kulon merjuk — <u>amig nincs sajat mintaja, nem fogadando</u>.<br>
  CPI = Court Pace Index · &lt;30 lassu · 35-39 kozepes · &gt;44 gyors · 🌙 = holnap hajnali meccs<br>
  <span style="color:#475569">Realis varhato ROI: +3..+6%%. A mert +18/+27%% visszamert
  szam, nem elvarhato hozam.</span>
</div>
%s%s%s%s
</main>
<footer>tennisabstract.com Elo · TennisExplorer odds · CPI: courtspeed.com · Nem befektetesi tanacs.</footer>
</body>
</html>""" % (
        updated, scraped,
        len(atp_analyses), len(wta_analyses), len(all_live),
        n_szuper, n_teszt, n_v,
        "var(--gr)" if stats["roi"] >= 0 else "var(--rd)", stats["roi"],
        notice,
        ('<div class="sec" style="color:var(--ye)">● Elo</div><div class="cards">%s</div>'
         % cards(all_live)) if all_live else "",
        section("ATP — Mai meccsek", rest_atp, "var(--ac)"),
        section("WTA — Mai meccsek", rest_wta, "var(--pink)"),
    )

    OUTPUT_HTML.write_text(HTML, encoding="utf-8")
    print("[generate_html] -> %s" % OUTPUT_HTML)


if __name__ == "__main__":
    generate_html([], [], bankroll=1000)
