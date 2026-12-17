# -*- coding: utf-8 -*-
"""Crea il sito statico «Terremoti Oggi» dai dati INGV (licenza CC BY 4.0).

Uso:  python -I strumenti/genera.py            (scarica gli ultimi 90 giorni)
      python -I strumenti/genera.py --locale   (usa l'ultimo file già scaricato in dati/)

Solo libreria standard. Scrive la cartella sito/ (le pagine generate) e
salva i dati scaricati in dati/ con data e ora (non sovrascrive i vecchi).
"""
import html
import json
import math
import os
import re
import shutil
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITO = os.path.join(BASE, "sito")
DATI = os.path.join(BASE, "dati")
STATICI = os.path.join(BASE, "strumenti", "statici")

NOME_SITO = "Terremoti Oggi"
# Per la pubblicazione (GitHub Actions) si passano da fuori; in locale restano vuoti.
#   SITO_URL  = indirizzo completo, es. https://apiccia.github.io/terremoti-oggi
#   PREFISSO  = parte dopo il dominio, es. /terremoti-oggi (i link "/..." diventano "/terremoti-oggi/...")
#   REPO_URL  = pagina del progetto su GitHub (contatto senza email)
SITO_URL = os.environ.get("SITO_URL", "").rstrip("/")
PREFISSO = os.environ.get("PREFISSO", "").rstrip("/")
REPO_URL = os.environ.get("REPO_URL", "").rstrip("/")
PAGINE = []
GIORNI = 90
MAG_PAGINA_EVENTO = 2.5
URL_INGV = ("https://webservices.ingv.it/fdsnws/event/1/query?starttime={inizio}"
            "&endtime={fine}&minlat=35.0&maxlat=47.6&minlon=5.5&maxlon=19.5"
            "&format=text&orderby=time")

# Sigla -> (nome provincia, regione). 107 province (elenco ISTAT classico).
PROVINCE = {
    "AQ": ("L'Aquila", "Abruzzo"), "CH": ("Chieti", "Abruzzo"), "PE": ("Pescara", "Abruzzo"), "TE": ("Teramo", "Abruzzo"),
    "MT": ("Matera", "Basilicata"), "PZ": ("Potenza", "Basilicata"),
    "CZ": ("Catanzaro", "Calabria"), "CS": ("Cosenza", "Calabria"), "KR": ("Crotone", "Calabria"),
    "RC": ("Reggio Calabria", "Calabria"), "VV": ("Vibo Valentia", "Calabria"),
    "AV": ("Avellino", "Campania"), "BN": ("Benevento", "Campania"), "CE": ("Caserta", "Campania"),
    "NA": ("Napoli", "Campania"), "SA": ("Salerno", "Campania"),
    "BO": ("Bologna", "Emilia-Romagna"), "FE": ("Ferrara", "Emilia-Romagna"), "FC": ("Forlì-Cesena", "Emilia-Romagna"),
    "MO": ("Modena", "Emilia-Romagna"), "PR": ("Parma", "Emilia-Romagna"), "PC": ("Piacenza", "Emilia-Romagna"),
    "RA": ("Ravenna", "Emilia-Romagna"), "RE": ("Reggio Emilia", "Emilia-Romagna"), "RN": ("Rimini", "Emilia-Romagna"),
    "GO": ("Gorizia", "Friuli-Venezia Giulia"), "PN": ("Pordenone", "Friuli-Venezia Giulia"),
    "TS": ("Trieste", "Friuli-Venezia Giulia"), "UD": ("Udine", "Friuli-Venezia Giulia"),
    "FR": ("Frosinone", "Lazio"), "LT": ("Latina", "Lazio"), "RI": ("Rieti", "Lazio"), "RM": ("Roma", "Lazio"), "VT": ("Viterbo", "Lazio"),
    "GE": ("Genova", "Liguria"), "IM": ("Imperia", "Liguria"), "SP": ("La Spezia", "Liguria"), "SV": ("Savona", "Liguria"),
    "BG": ("Bergamo", "Lombardia"), "BS": ("Brescia", "Lombardia"), "CO": ("Como", "Lombardia"), "CR": ("Cremona", "Lombardia"),
    "LC": ("Lecco", "Lombardia"), "LO": ("Lodi", "Lombardia"), "MN": ("Mantova", "Lombardia"), "MI": ("Milano", "Lombardia"),
    "MB": ("Monza e Brianza", "Lombardia"), "PV": ("Pavia", "Lombardia"), "SO": ("Sondrio", "Lombardia"), "VA": ("Varese", "Lombardia"),
    "AN": ("Ancona", "Marche"), "AP": ("Ascoli Piceno", "Marche"), "FM": ("Fermo", "Marche"), "MC": ("Macerata", "Marche"),
    "PU": ("Pesaro e Urbino", "Marche"),
    "CB": ("Campobasso", "Molise"), "IS": ("Isernia", "Molise"),
    "AL": ("Alessandria", "Piemonte"), "AT": ("Asti", "Piemonte"), "BI": ("Biella", "Piemonte"), "CN": ("Cuneo", "Piemonte"),
    "NO": ("Novara", "Piemonte"), "TO": ("Torino", "Piemonte"), "VB": ("Verbano-Cusio-Ossola", "Piemonte"), "VC": ("Vercelli", "Piemonte"),
    "BA": ("Bari", "Puglia"), "BT": ("Barletta-Andria-Trani", "Puglia"), "BR": ("Brindisi", "Puglia"), "FG": ("Foggia", "Puglia"),
    "LE": ("Lecce", "Puglia"), "TA": ("Taranto", "Puglia"),
    "CA": ("Cagliari", "Sardegna"), "NU": ("Nuoro", "Sardegna"), "OR": ("Oristano", "Sardegna"), "SS": ("Sassari", "Sardegna"),
    "SU": ("Sud Sardegna", "Sardegna"),
    "AG": ("Agrigento", "Sicilia"), "CL": ("Caltanissetta", "Sicilia"), "CT": ("Catania", "Sicilia"), "EN": ("Enna", "Sicilia"),
    "ME": ("Messina", "Sicilia"), "PA": ("Palermo", "Sicilia"), "RG": ("Ragusa", "Sicilia"), "SR": ("Siracusa", "Sicilia"),
    "TP": ("Trapani", "Sicilia"),
    "AR": ("Arezzo", "Toscana"), "FI": ("Firenze", "Toscana"), "GR": ("Grosseto", "Toscana"), "LI": ("Livorno", "Toscana"),
    "LU": ("Lucca", "Toscana"), "MS": ("Massa-Carrara", "Toscana"), "PI": ("Pisa", "Toscana"), "PT": ("Pistoia", "Toscana"),
    "PO": ("Prato", "Toscana"), "SI": ("Siena", "Toscana"),
    "BZ": ("Bolzano", "Trentino-Alto Adige"), "TN": ("Trento", "Trentino-Alto Adige"),
    "PG": ("Perugia", "Umbria"), "TR": ("Terni", "Umbria"),
    "AO": ("Aosta", "Valle d'Aosta"),
    "BL": ("Belluno", "Veneto"), "PD": ("Padova", "Veneto"), "RO": ("Rovigo", "Veneto"), "TV": ("Treviso", "Veneto"),
    "VE": ("Venezia", "Veneto"), "VR": ("Verona", "Veneto"), "VI": ("Vicenza", "Veneto"),
}
REGIONI = sorted({r for _, r in PROVINCE.values()})


def norm(x):
    x = x.strip().lower()
    for a, b in (("ì", "i"), ("à", "a"), ("è", "e"), ("ò", "o"), ("ù", "u"), (" di ", " "), (" e ", " "), ("-", " "), ("'", " ")):
        x = x.replace(a, b)
    return re.sub(r"\s+", " ", x)


NOMI_PROV = {norm(n): s for s, (n, _) in PROVINCE.items()}
NOMI_PROV.update({norm("Pesaro-Urbino"): "PU", norm("Monza Brianza"): "MB", norm("Bolzano-Bozen"): "BZ",
                  norm("Verbano Cusio Ossola"): "VB", norm("Barletta Andria Trani"): "BT", norm("Barletta"): "BT"})
NOMI_IGNOTI = set()
# Zona dei Campi Flegrei (riquadro largo intorno alla caldera) per la pagina dedicata.
CF_LAT = (40.76, 40.90)
CF_LON = (14.00, 14.25)

MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]
GIORNI_SETT = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]


# ---------------------------------------------------------------- utilità
def e(s):
    return html.escape(str(s), quote=True)


def slug(s):
    s = s.lower()
    for a, b in (("à", "a"), ("è", "e"), ("é", "e"), ("ì", "i"), ("ò", "o"), ("ù", "u"), ("'", "-")):
        s = s.replace(a, b)
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def ultima_domenica(anno, mese):
    d = datetime(anno, mese + 1, 1) - timedelta(days=1) if mese < 12 else datetime(anno, 12, 31)
    while d.weekday() != 6:
        d -= timedelta(days=1)
    return d


def ora_italiana(utc):
    """Ora legale UE: dall'ultima domenica di marzo all'ultima di ottobre, cambio alle 01:00 UTC."""
    inizio = ultima_domenica(utc.year, 3).replace(hour=1, tzinfo=timezone.utc)
    fine = ultima_domenica(utc.year, 10).replace(hour=1, tzinfo=timezone.utc)
    legale = inizio <= utc < fine
    return utc + timedelta(hours=2 if legale else 1), ("ora legale" if legale else "ora solare")


def data_lunga(dt):
    return f"{GIORNI_SETT[dt.weekday()]} {dt.day} {MESI[dt.month - 1]} {dt.year}"


def data_breve(dt):
    return f"{dt.day:02d}/{dt.month:02d} {dt.hour:02d}:{dt.minute:02d}"


def mag_txt(m):
    return f"{m:.1f}".replace(".", ",")


def distanza_km(a, b):
    r = 6371.0
    la1, la2 = math.radians(a["lat"]), math.radians(b["lat"])
    dla = la2 - la1
    dlo = math.radians(b["lon"] - a["lon"])
    h = math.sin(dla / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin(dlo / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def classe(m):
    if m >= 5:
        return "m-molto"
    if m >= 4:
        return "m-forte"
    if m >= 3:
        return "m-media"
    if m >= 2:
        return "m-lieve"
    return "m-micro"


def cosa_vuol_dire(m):
    if m < 2:
        return "In genere non viene avvertita dalle persone: la registrano solo gli strumenti."
    if m < 3:
        return "Di solito la avverte solo qualcuno vicino all'epicentro, soprattutto ai piani alti e da fermo."
    if m < 4:
        return "Spesso viene avvertita dalla popolazione della zona; danni rari."
    if m < 5:
        return "Avvertita da molte persone anche lontano; sono possibili danni leggeri, specie a edifici fragili."
    if m < 6:
        return "Scossa forte: sono possibili danni, soprattutto a edifici vecchi o non antisismici."
    return "Scossa molto forte: può causare danni gravi."


# ---------------------------------------------------------------- dati
def scarica(adesso):
    inizio = (adesso - timedelta(days=GIORNI)).strftime("%Y-%m-%dT%H:%M:%S")
    fine = (adesso + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S")
    url = URL_INGV.format(inizio=inizio, fine=fine)
    req = urllib.request.Request(url, headers={"User-Agent": "terremoti-oggi-sito-statico/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        testo = r.read().decode("utf-8")
    os.makedirs(DATI, exist_ok=True)
    nome = os.path.join(DATI, "ingv-" + adesso.strftime("%Y-%m-%d-%H%M") + ".txt")
    with open(nome, "w", encoding="utf-8") as f:
        f.write(testo)
    return testo, nome


def ultimo_locale():
    files = sorted(f for f in os.listdir(DATI) if f.startswith("ingv-"))
    if not files:
        sys.exit("Nessun file in dati/: lancia senza --locale.")
    nome = os.path.join(DATI, files[-1])
    with open(nome, encoding="utf-8") as f:
        return f.read(), nome


def leggi(testo):
    eventi = []
    for riga in testo.splitlines():
        if not riga or riga.startswith("#"):
            continue
        p = riga.split("|")
        if len(p) < 14 or p[13] != "earthquake":
            continue
        try:
            t = datetime.fromisoformat(p[1][:19]).replace(tzinfo=timezone.utc)
            ev = {"id": p[0], "utc": t, "lat": float(p[2]), "lon": float(p[3]),
                  "prof": float(p[4]), "tipo_mag": p[9], "mag": float(p[10]), "luogo": p[12].strip()}
        except ValueError:
            continue
        ev["ora"], ev["regime"] = ora_italiana(t)
        m = re.search(r"\(([A-Z]{2})\)\s*$", ev["luogo"])
        sig = m.group(1) if m else None
        sigle = []
        if sig in PROVINCE:
            sigle = [sig]
        elif sig:
            ev["sigla_ignota"] = sig
        else:
            basso = ev["luogo"].lower()
            if "campi flegrei" in basso or "vesuvio" in basso:
                sigle = ["NA"]
            else:
                par = re.search(r"\(([^()]*)\)\s*$", ev["luogo"])
                if par:
                    for nome in par.group(1).split(","):
                        s2 = NOMI_PROV.get(norm(nome))
                        if s2 and s2 not in sigle:
                            sigle.append(s2)
                        elif not s2 and nome.strip() and not nome.strip().isupper():
                            NOMI_IGNOTI.add(nome.strip())
        ev["sigle"] = sigle
        ev["regioni"] = sorted({PROVINCE[x][1] for x in sigle})
        ev["sigla"] = sigle[0] if sigle else None
        ev["provincia"], ev["regione"] = PROVINCE[sigle[0]] if sigle else (None, None)
        ev["cf"] = ("campi flegrei" in ev["luogo"].lower()) or (
            CF_LAT[0] <= ev["lat"] <= CF_LAT[1] and CF_LON[0] <= ev["lon"] <= CF_LON[1])
        eventi.append(ev)
    eventi.sort(key=lambda x: x["utc"], reverse=True)
    return eventi


# ---------------------------------------------------------------- html
def pagina(percorso, titolo, descrizione, corpo, aggiornato, briciole=None, script=None):
    nav = ('<a href="/">Ultimi terremoti</a><a href="/regioni.html">Regioni</a>'
           '<a href="/campi-flegrei.html">Campi Flegrei</a><a href="/magnitudo.html">Magnitudo</a>'
           '<a href="/cosa-fare.html">Cosa fare</a>')
    bric = ""
    if briciole:
        parti = ['<a href="/">Home</a>'] + [f'<a href="{u}">{e(t)}</a>' if u else e(t) for t, u in briciole]
        bric = f'<p class="briciole">{" › ".join(parti)}</p>'
    js = f"<script>{script}</script>" if script else ""
    indirizzo = "/" if percorso == "/index.html" else percorso
    canonical = f'<link rel="canonical" href="{SITO_URL}{indirizzo}">\n' if SITO_URL else ""
    if percorso != "/404.html":
        PAGINE.append(indirizzo)
    doc = f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titolo)}</title>
<meta name="description" content="{e(descrizione)}">
{canonical}<link rel="stylesheet" href="/stile.css">
</head>
<body>
{"" if SITO_URL else '<div class="bozza">Bozza in locale, non pubblicata.</div>'}
<header class="testata">
  <div class="sismo" aria-hidden="true"></div>
  <div class="contenitore">
    <a class="marchio" href="/"><span class="marchio-segno" aria-hidden="true"><svg viewBox="0 0 24 24" width="22" height="22"><polyline points="1,12 6,12 8,7 10,17 12,3 14,21 16,9 18,14 20,12 23,12" fill="none" stroke="#fff" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg></span>{NOME_SITO}</a>
    <nav class="menu" aria-label="Menu principale">{nav}</nav>
  </div>
</header>
<main>
  <div class="contenitore">
    <p class="agg" id="agg" data-utc="{AGG['utc']}">Dati aggiornati: {e(aggiornato)}</p>
    {bric}
{corpo}
  </div>
</main>
<footer class="piede">
  <div class="contenitore">
    <nav aria-label="Pagine del sito">
      <a href="/fonti.html">Fonti e licenza</a><a href="/chi-siamo.html">Chi siamo</a>
      <a href="/privacy.html">Privacy</a><a href="/cookie.html">Cookie</a>
    </nav>
    <p>Dati: <a href="https://terremoti.ingv.it/" rel="noopener">INGV – Istituto Nazionale di Geofisica e Vulcanologia</a>,
    licenza <a href="https://creativecommons.org/licenses/by/4.0/deed.it" rel="noopener">CC BY 4.0</a>, rielaborati da noi
    (ora italiana, province, conteggi). {NOME_SITO} è un sito non ufficiale e non è collegato all'INGV.
    In caso di emergenza chiama il <strong>112</strong>.</p>
    <p class="piccolo">Pagine aggiornate {e(aggiornato)}.</p>
  </div>
</footer>
<script>{AVVISO_JS}</script>
{js}
</body>
</html>
"""
    doc = doc.replace("{{REPO_URL}}", REPO_URL or "#")
    if PREFISSO:
        doc = re.sub(r'(href|src)="/(?!/)', lambda m: f'{m.group(1)}="{PREFISSO}/', doc)
    dest = os.path.join(SITO, percorso.lstrip("/").replace("/", os.sep))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        f.write(doc)


AGG = {"utc": ""}

AVVISO_JS = ("(function(){var a=document.getElementById('agg');if(!a)return;var t=Date.parse(a.dataset.utc);"
             "var h=(Date.now()-t)/36e5;if(h>3){a.className='agg vecchio';a.textContent='Attenzione: questi dati sono di '+"
             "Math.floor(h)+' ore fa. Le scosse più recenti sono sul sito INGV.';}})();")


def blocco_grande(ev, link=True):
    luogo = link_luogo(ev) if link else e(ev["luogo"])
    return f"""      <div class="big">
        <div class="big-mag {classe(ev['mag'])}"><span>Magnitudo</span><strong>{mag_txt(ev['mag'])}</strong></div>
        <div class="big-testo">
          <p class="big-luogo">{luogo}</p>
          <p>{e(data_lunga(ev['ora']))}<br>ore <strong>{ev['ora']:%H:%M}</strong> ({ev['regime']})</p>
          <p>Profondità {round(ev['prof'])} km</p>
        </div>
      </div>"""


def riassunto(lista, dove, adesso):
    if not lista:
        return f'    <p class="riassunto">Nessun terremoto registrato dall\'INGV {e(dove)} negli ultimi {GIORNI} giorni.</p>'
    m30 = [x for x in lista if x["utc"] >= adesso - timedelta(days=30)]
    ult = lista[0]
    righe = [f"Ultima scossa: magnitudo {mag_txt(ult['mag'])}, {data_breve(ult['ora'])}."]
    if m30:
        f = max(m30, key=lambda x: x["mag"])
        righe.append(f"In 30 giorni: {len(m30)} {'scossa' if len(m30) == 1 else 'scosse'}, la più forte {mag_txt(f['mag'])} il {f['ora']:%d/%m}.")
    else:
        righe.append("Nessuna scossa negli ultimi 30 giorni.")
    return '    <ul class="riassunto">' + "".join("<li>" + e(x) + "</li>" for x in righe) + "</ul>"


# --- mappa (stessa proiezione di crea-mappa.py)
M_LON0, M_LAT1, M_K = 5.5, 47.4, 100.0
M_CL = math.cos(math.radians(42))
M_W, M_H = 1040, 1220
COLORI = {"m-micro": "#2f9e6e", "m-lieve": "#e0a91f", "m-media": "#ec7a2c", "m-forte": "#d23a30", "m-molto": "#7a2c78"}


ANELLI = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mappa-anelli.json"), encoding="utf-8"))


def ritaglia(punti, x0, y0, x1, y1):
    """Sutherland-Hodgman: taglia un poligono al rettangolo."""
    def taglio(pts, dentro, incrocio):
        out = []
        for i in range(len(pts)):
            a, b = pts[i - 1], pts[i]
            if dentro(b):
                if not dentro(a):
                    out.append(incrocio(a, b))
                out.append(b)
            elif dentro(a):
                out.append(incrocio(a, b))
        return out
    def ix(x):
        return lambda a, b: (x, a[1] + (b[1] - a[1]) * (x - a[0]) / ((b[0] - a[0]) or 1e-9))
    def iy(y):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (y - a[1]) / ((b[1] - a[1]) or 1e-9), y)
    p = punti
    for dentro, inc in ((lambda q: q[0] >= x0, ix(x0)), (lambda q: q[0] <= x1, ix(x1)),
                        (lambda q: q[1] >= y0, iy(y0)), (lambda q: q[1] <= y1, iy(y1))):
        if not p:
            break
        p = taglio(p, dentro, inc)
    return p


def terra(vx, vy, vw, vh):
    m = vw * 0.05
    x0, y0, x1, y1 = vx - m, vy - m, vx + vw + m, vy + vh + m
    it, altri = [], []
    for a in ANELLI:
        pts = ritaglia([tuple(q) for q in a["p"]], x0, y0, x1, y1)
        if len(pts) >= 3:
            (it if a["it"] else altri).append("M" + "L".join(f"{x:.2f},{y:.2f}" for x, y in pts) + "Z")
    return (f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" fill="#dfe9ee"/>'
            f'<path d="{"".join(altri)}" fill="#ece8df" stroke="#c9c2b4" stroke-width="1" vector-effect="non-scaling-stroke"/>'
            f'<path d="{"".join(it)}" fill="#fbfaf6" stroke="#8d8676" stroke-width="1.2" vector-effect="non-scaling-stroke"/>')


def proietta(lat, lon):
    return ((lon - M_LON0) * M_CL * M_K, (M_LAT1 - lat) * M_K)


def mappa(punti, titolo, centro=None, km=None, evidenza=None, zoom=False):
    """punti: eventi da disegnare. centro/km: zoom su una zona; altrimenti zoom sui punti."""
    if centro:
        cx, cy = proietta(*centro)
        lato = km / 111 * M_K * 2
        vx, vy, vw, vh = cx - lato / 2, cy - lato / 2, lato, lato
    elif zoom and punti:
        xs = [proietta(x["lat"], x["lon"])[0] for x in punti]
        ys = [proietta(x["lat"], x["lon"])[1] for x in punti]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        lato = max(max(xs) - min(xs), max(ys) - min(ys), 110) * 1.3
        vx, vy, vw, vh = cx - lato / 2, cy - lato / 2, lato, lato
    else:
        vx, vy, vw, vh = 0, 0, M_W, M_H
    scala = vw / M_W
    cerchi = []
    for x in sorted(punti, key=lambda x: x["mag"]):
        px, py = proietta(x["lat"], x["lon"])
        r = (2.2 + max(x["mag"], 0) * 2.2) * scala * (1.6 if vw < M_W else 1)
        cerchi.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r:.2f}" fill="{COLORI[classe(x["mag"])]}" '
                      f'fill-opacity=".75" stroke="#fff" stroke-width="{0.6 * scala:.2f}"/>')
    if evidenza:
        px, py = proietta(evidenza["lat"], evidenza["lon"])
        r = (4 + evidenza["mag"] * 3.2) * scala * 1.6
        cerchi.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r:.2f}" fill="{COLORI[classe(evidenza["mag"])]}" '
                      f'stroke="#1c2124" stroke-width="{2 * scala:.2f}"/>'
                      f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r * 1.9:.2f}" fill="none" stroke="#1c2124" '
                      f'stroke-width="{1.2 * scala:.2f}" stroke-dasharray="{3 * scala:.2f}"/>')
    fondo = (f'<image href="/mappa-base.svg" x="0" y="0" width="{M_W}" height="{M_H}"/>' if vw >= M_W
             else terra(vx, vy, vw, vh))
    legenda = "".join(f'<span><i style="background:{COLORI[c]}"></i>{t}</span>' for c, t in
                      (("m-micro", "sotto 2"), ("m-lieve", "2"), ("m-media", "3"), ("m-forte", "4"), ("m-molto", "5 e più")))
    return f"""    <figure class="mappa">
      <svg viewBox="{vx:.1f} {vy:.1f} {vw:.1f} {vh:.1f}" style="aspect-ratio:{vw:.0f}/{vh:.0f}" role="img" aria-label="{e(titolo)}" preserveAspectRatio="xMidYMid slice">
        {fondo}{"".join(cerchi)}
      </svg>
      <figcaption>{e(titolo)}<span class="legenda">{legenda}</span></figcaption>
    </figure>"""


def grafico_giorni(lista, adesso, titolo):
    giorni = []
    for i in range(29, -1, -1):
        g = ora_italiana(adesso - timedelta(days=i))[0].date()
        giorni.append((g, sum(1 for x in lista if x["ora"].date() == g)))
    mx = max([n for _, n in giorni] + [1])
    gmax = max(giorni, key=lambda t: t[1])
    barre = "".join(
        f'<div class="barra" title="{g.day}/{g.month}: {n} scosse"><span style="height:{max(2, round(n / mx * 100)) if n else 0}%"></span>'
        f'{"<em>" + str(g.day) + "/" + str(g.month) + "</em>" if i % 7 == 1 else ""}</div>' for i, (g, n) in enumerate(giorni))
    nota = (f"Il giorno con più scosse: {gmax[0].day}/{gmax[0].month}, con {gmax[1]}." if gmax[1] else "Nessuna scossa in questi 30 giorni.")
    return f"""    <h2>{e(titolo)}</h2>
    <div class="grafico" role="img" aria-label="{e(titolo)}"><span class="g-max">{mx}</span>{barre}</div>
    <p class="piccolo nota-grafico">{nota}</p>"""


def url_evento(ev):
    return f"/evento/{ev['id']}.html"


def link_luogo(ev):
    if ev["sigla"]:
        return f'<a href="/provincia/{slug(ev["provincia"])}.html">{e(ev["luogo"])}</a>'
    return e(ev["luogo"])


def tabella(eventi, con_link_evento=True, attr_dati=False):
    if not eventi:
        return '<p class="vuoto">Nessun terremoto registrato in questo periodo.</p>'
    righe = []
    for ev in eventi:
        m = mag_txt(ev["mag"])
        mcella = (f'<a href="{url_evento(ev)}">{m}</a>'
                  if con_link_evento and ev["mag"] >= MAG_PAGINA_EVENTO else m)
        dati = f' data-m="{ev["mag"]}"' if attr_dati else ""
        righe.append(
            f'<tr{dati}><td class="col-mag"><span class="mag {classe(ev["mag"])}">{mcella}</span></td>'
            f'<td>{link_luogo(ev)}<span class="sotto">{data_breve(ev["ora"])} · {ev["prof"]:.0f} km di profondità</span></td></tr>')
    return ('<div class="tab-scorre"><table class="eventi"><thead><tr><th scope="col">Magnitudo</th>'
            '<th scope="col">Dove e quando (ora italiana)</th></tr></thead><tbody>'
            + "".join(righe) + "</tbody></table></div>")


def conteggi(eventi, adesso):
    def n(giorni):
        lim = adesso - timedelta(days=giorni)
        return sum(1 for x in eventi if x["utc"] >= lim)
    return n(1), n(7), n(30), len(eventi)


def riquadro_numeri(eventi, adesso, etichetta):
    g1, g7, g30, g90 = conteggi(eventi, adesso)
    forte = max(eventi, key=lambda x: x["mag"]) if eventi else None
    forte_txt = (f'<a href="{url_evento(forte)}">{mag_txt(forte["mag"])}</a>' if forte and forte["mag"] >= MAG_PAGINA_EVENTO
                 else (mag_txt(forte["mag"]) if forte else "–"))
    return f"""    <div class="numeri" aria-label="Numeri {e(etichetta)}">
      <div><strong>{g1}</strong><span>ultime 24 ore</span></div>
      <div><strong>{g7}</strong><span>ultimi 7 giorni</span></div>
      <div><strong>{g30}</strong><span>ultimi 30 giorni</span></div>
      <div><strong>{forte_txt}</strong><span>magnitudo più alta in 90 giorni</span></div>
    </div>"""


# ---------------------------------------------------------------- pagine
def crea(eventi, adesso, aggiornato):
    italia = [x for x in eventi if x["sigla"]]
    sett = [x for x in eventi if x["utc"] >= adesso - timedelta(days=7)]
    ultimo = eventi[0] if eventi else None
    ultimo_forte = next((x for x in eventi if x["mag"] >= 2.5), None)

    # --- home
    def scheda(ev, titolo):
        if not ev:
            return ""
        return f"""    <section class="scheda-evento">
      <h2>{titolo}</h2>
{blocco_grande(ev)}
      <p>{e(cosa_vuol_dire(ev['mag']))} {'<a href="' + url_evento(ev) + '">Dettagli della scossa</a>' if ev['mag'] >= MAG_PAGINA_EVENTO else ''}</p>
    </section>"""

    corpo = f"""    <h1>Terremoti oggi in Italia</h1>
    <p class="intro">Le ultime scosse in Italia, in ora italiana. Dati INGV.</p>
    <p class="vivo" id="vivo" hidden></p>
{scheda(ultimo_forte, "Ultimo terremoto di magnitudo 2,5 o più")}
{riquadro_numeri(eventi, adesso, "Italia")}
    <h2>Mappa delle scosse, ultimi 7 giorni</h2>
{mappa(sett, "Scosse degli ultimi 7 giorni")}
{grafico_giorni(eventi, adesso, "Scosse al giorno in Italia, ultimi 30 giorni")}
    <h2>Ultimi 7 giorni</h2>
    <p class="filtri"><label><input type="checkbox" id="piccole"> Mostra anche le scosse sotto magnitudo 2</label></p>
{tabella(sett, attr_dati=True)}
    <h2>Terremoti per regione</h2>
    <ul class="griglia">{"".join(f'<li><a href="/regione/{slug(r)}.html">{e(r)}</a></li>' for r in REGIONI)}</ul>
    <p>Per sapere come leggere i numeri: <a href="/magnitudo.html">cos'è la magnitudo</a>. Per prepararsi: <a href="/cosa-fare.html">cosa fare in caso di terremoto</a>.</p>"""
    script = HOME_JS.replace("__ULTIMO__", json.dumps(ultimo["utc"].strftime("%Y-%m-%dT%H:%M:%S") if ultimo else ""))
    pagina("/index.html", "Terremoti oggi in Italia: ultime scosse in tempo reale | " + NOME_SITO,
           "Terremoti di oggi in Italia: le ultime scosse registrate dall'INGV, in ora italiana, con provincia, magnitudo e profondità.",
           corpo, aggiornato, script=script)

    # --- elenco regioni
    righe = []
    for r in REGIONI:
        ev_r = [x for x in italia if r in x["regioni"]]
        g1, g7, g30, g90 = conteggi(ev_r, adesso)
        righe.append(f'<tr><td><a href="/regione/{slug(r)}.html">{e(r)}</a></td><td>{g7}</td><td>{g30}</td></tr>')
    corpo = f"""    <h1>Terremoti per regione</h1>
    <p class="intro">Le scosse di ogni regione. Dati INGV.</p>
    <div class="tab-scorre"><table class="conta"><thead><tr><th scope="col">Regione</th><th scope="col">7 giorni</th><th scope="col">30 giorni</th></tr></thead>
    <tbody>{"".join(righe)}</tbody></table></div>"""
    pagina("/regioni.html", "Terremoti per regione in Italia | " + NOME_SITO,
           "Numero di terremoti registrati dall'INGV in ogni regione italiana negli ultimi 7 e 30 giorni.",
           corpo, aggiornato, briciole=[("Regioni", None)])

    # --- regioni
    for r in REGIONI:
        ev_r = [x for x in italia if r in x["regioni"]]
        prov = sorted({x[0] for x in PROVINCE.values() if x[1] == r})
        corpo = f"""    <h1>Terremoto oggi in {e(r)}: ultime scosse</h1>
    <p class="intro">Le ultime scosse in {e(r)}. Dati INGV.</p>
{riassunto(ev_r, "in " + r, adesso)}
{riquadro_numeri(ev_r, adesso, r)}
    <h2>Mappa, ultimi 30 giorni</h2>
{mappa([x for x in ev_r if x["utc"] >= adesso - timedelta(days=30)] or ev_r, "Scosse in " + r, zoom=True)}
{grafico_giorni(ev_r, adesso, "Scosse al giorno, ultimi 30 giorni")}
    <h2>Province</h2>
    <ul class="griglia">{"".join(f'<li><a href="/provincia/{slug(p)}.html">{e(p)}</a></li>' for p in prov)}</ul>
    <h2>Ultime scosse</h2>
{tabella(ev_r[:60])}
    {'<p class="piccolo">Mostrate le 60 più recenti su ' + str(len(ev_r)) + '.</p>' if len(ev_r) > 60 else ''}"""
        pagina(f"/regione/{slug(r)}.html", f"Terremoto oggi in {r}: ultime scosse | {NOME_SITO}",
               f"Terremoti di oggi e degli ultimi giorni in {r}: elenco delle scosse INGV con magnitudo, ora italiana e provincia.",
               corpo, aggiornato, briciole=[("Regioni", "/regioni.html"), (r, None)])

    # --- province
    for sig, (p, r) in PROVINCE.items():
        ev_p = [x for x in italia if sig in x["sigle"]]
        corpo = f"""    <h1>Terremoto oggi a {e(p)} e provincia</h1>
    <p class="intro">Le ultime scosse in provincia di {e(p)}. Dati INGV.</p>
{riassunto(ev_p, "in provincia di " + p, adesso)}
{riquadro_numeri(ev_p, adesso, p)}
    <h2>Mappa, ultimi 90 giorni</h2>
{mappa(ev_p, "Scosse in provincia di " + p, zoom=True) if ev_p else ""}
{grafico_giorni(ev_p, adesso, "Scosse al giorno, ultimi 30 giorni")}
    <h2>Ultime scosse</h2>
{tabella(ev_p[:60])}
    <p>Tutta la regione: <a href="/regione/{slug(r)}.html">terremoti in {e(r)}</a>.</p>"""
        pagina(f"/provincia/{slug(p)}.html", f"Terremoto oggi a {p}: ultime scosse in provincia | {NOME_SITO}",
               f"Terremoti di oggi a {p} e provincia: ultime scosse registrate dall'INGV con magnitudo, profondità e ora italiana.",
               corpo, aggiornato, briciole=[("Regioni", "/regioni.html"), (r, f"/regione/{slug(r)}.html"), (p, None)])

    # --- Campi Flegrei
    cf = [x for x in eventi if x["cf"]]
    corpo = f"""    <h1>Terremoto Campi Flegrei oggi: ultime scosse</h1>
    <p class="intro">Le ultime scosse a Pozzuoli, Bacoli e Napoli ovest. Dati INGV.</p>
{riassunto(cf, "ai Campi Flegrei", adesso)}
{riquadro_numeri(cf, adesso, "Campi Flegrei")}
    <h2>Mappa, ultimi 30 giorni</h2>
{mappa([x for x in cf if x["utc"] >= adesso - timedelta(days=30)], "Scosse ai Campi Flegrei", centro=(40.83, 14.14), km=20)}
{grafico_giorni(cf, adesso, "Scosse al giorno, ultimi 30 giorni")}
    <h2>Ultime scosse</h2>
{tabella(cf[:80])}
    <div class="riquadro"><p>Per lo stato ufficiale del vulcano e le comunicazioni sul bradisismo vale solo quello che pubblicano
    l'<a href="https://www.ov.ingv.it/" rel="noopener">Osservatorio Vesuviano – INGV</a> e la Protezione Civile.</p></div>"""
    pagina("/campi-flegrei.html", f"Terremoto Campi Flegrei oggi: ultime scosse | {NOME_SITO}",
           "Terremoti ai Campi Flegrei oggi: ultime scosse a Pozzuoli e dintorni registrate dall'INGV, scosse al giorno e magnitudo.",
           corpo, aggiornato, briciole=[("Campi Flegrei", None)])

    # --- pagine evento
    n_eventi = 0
    for ev in eventi:
        if ev["mag"] < MAG_PAGINA_EVENTO:
            continue
        vicini = sorted((x for x in eventi if x is not ev and distanza_km(ev, x) <= 30),
                        key=lambda x: x["utc"], reverse=True)
        vic_dopo = [x for x in vicini if x["utc"] > ev["utc"]]
        vic_prima = [x for x in vicini if x["utc"] < ev["utc"]]
        dove = (f'in provincia di <a href="/provincia/{slug(ev["provincia"])}.html">{e(ev["provincia"])}</a> '
                f'(<a href="/regione/{slug(ev["regione"])}.html">{e(ev["regione"])}</a>)' if ev["sigla"] else "in mare aperto o fuori dall'Italia")
        corpo = f"""    <h1>Terremoto di magnitudo {mag_txt(ev['mag'])} – {e(ev['luogo'])}</h1>
{blocco_grande(ev, link=False)}
    <p class="intro">Zona: {dove}.</p>
{mappa(vicini, "Epicentro (cerchio grande) e scosse entro 30 km", centro=(ev["lat"], ev["lon"]), km=45, evidenza=ev)}
    <dl class="dettagli">
      <div><dt>Tipo di magnitudo</dt><dd>{e(ev['tipo_mag'])}</dd></div>
      <div><dt>Epicentro</dt><dd>{ev['lat']:.3f} N, {ev['lon']:.3f} E</dd></div>
      <div><dt>Ora UTC</dt><dd>{ev['utc']:%d/%m/%Y %H:%M:%S}</dd></div>
    </dl>
    <h2>Cosa sappiamo di questa scossa</h2>
    <ul class="fatti">{"".join("<li>" + x + "</li>" for x in fatti(ev, eventi, adesso))}</ul>
    <p class="piccolo">«Qui vicino» = entro 30 km. Calcoli nostri su dati INGV.</p>
    <h2>Cosa vuol dire la magnitudo {mag_txt(ev['mag'])}</h2>
    <p>{e(cosa_vuol_dire(ev['mag']))} Quanto si sente dipende anche dalla profondità, dalla distanza e dal terreno. <a href="/magnitudo.html">Come si legge la magnitudo</a>.</p>
    <h2>Altre scosse entro 30 km</h2>
    <p>Dopo questa scossa: <strong>{len(vic_dopo)}</strong>. Nei {GIORNI} giorni prima: <strong>{len(vic_prima)}</strong>.</p>
{tabella(vicini[:30])}
    <p class="piccolo">Scheda ufficiale dell'evento: <a href="https://terremoti.ingv.it/event/{ev['id']}" rel="noopener">INGV, evento {ev['id']}</a>.
    I dati automatici possono essere rivisti dall'INGV nelle ore successive.</p>"""
        bric = ([("Regioni", "/regioni.html"), (ev["regione"], f"/regione/{slug(ev['regione'])}.html")] if ev["sigla"] else []) + [("Scossa " + mag_txt(ev["mag"]), None)]
        pagina(url_evento(ev), f"Terremoto {mag_txt(ev['mag'])} {ev['luogo']} {ev['ora'].day} {MESI[ev['ora'].month-1]} {ev['ora'].year} | {NOME_SITO}",
               f"Scossa di magnitudo {mag_txt(ev['mag'])} {ev['luogo']} del {ev['ora']:%d/%m/%Y} alle {ev['ora']:%H:%M}: profondità, epicentro e scosse vicine.",
               corpo, aggiornato, briciole=bric)
        n_eventi += 1
    return n_eventi


DIREZIONI = {"N": "a nord", "S": "a sud", "E": "a est", "W": "a ovest", "NE": "a nord-est", "NW": "a nord-ovest",
             "SE": "a sud-est", "SW": "a sud-ovest"}
ORDINALI = {2: "seconda", 3: "terza", 4: "quarta", 5: "quinta"}


def fatti(ev, eventi, adesso):
    """Frasi vere ricavate solo dai dati INGV scaricati (ultimi GIORNI giorni)."""
    f = []
    m = re.match(r"^(\d+) km ([NSEW]{1,2}) (.+?)(?: \([A-Z]{2}\))?$", ev["luogo"])
    if m:
        f.append(f"Epicentro: {m.group(1)} km {DIREZIONI.get(m.group(2), m.group(2))} di {e(m.group(3))}.")
    # posizione per forza nella provincia e in tutta l'area coperta
    if ev["sigla"]:
        stessa = [x for x in eventi if ev["sigla"] in x["sigle"]]
        piu_forti = sum(1 for x in stessa if x["mag"] > ev["mag"])
        pari = sum(1 for x in stessa if x["mag"] == ev["mag"] and x is not ev)
        luogo = f"in provincia di {e(ev['provincia'])}"
        if piu_forti == 0 and pari == 0:
            f.append(f"La più forte {luogo} in {GIORNI} giorni.")
        elif piu_forti == 0:
            f.append(f"Tra le più forti {luogo} in {GIORNI} giorni.")
        elif piu_forti + 1 in ORDINALI and pari == 0:
            f.append(f"La {ORDINALI[piu_forti + 1]} più forte {luogo} in {GIORNI} giorni.")
        else:
            f.append(f"{piu_forti} scosse più forti {luogo} in {GIORNI} giorni.")
    vicini = [x for x in eventi if x is not ev and distanza_km(ev, x) <= 30]
    # scossa più forte prima, nella stessa zona
    prima_forte = [x for x in vicini if x["utc"] < ev["utc"] and x["mag"] >= ev["mag"]]
    if prima_forte:
        u = max(prima_forte, key=lambda x: x["utc"])
        giorni = (ev["utc"] - u["utc"]).days
        quando = "lo stesso giorno" if giorni == 0 else ("il giorno prima" if giorni == 1 else f"{giorni} giorni prima")
        mtxt = (f'<a href="{url_evento(u)}">magnitudo {mag_txt(u["mag"])}</a>' if u["mag"] >= MAG_PAGINA_EVENTO
                else f"magnitudo {mag_txt(u['mag'])}")
        f.append(f"Una scossa uguale o più forte qui vicino (30 km): {mtxt}, il {u['ora']:%d/%m}.")
    else:
        inizio = min(x["ora"] for x in eventi)
        f.append(f"Dal {inizio:%d/%m} nessuna scossa così forte qui vicino (30 km).")
    # scosse nelle 24 ore prima e dopo
    p24 = [x for x in vicini if timedelta(0) < ev["utc"] - x["utc"] <= timedelta(hours=24)]
    d24 = [x for x in vicini if timedelta(0) < x["utc"] - ev["utc"] <= timedelta(hours=24)]
    if adesso - ev["utc"] >= timedelta(hours=24):
        if d24:
            mx = max(d24, key=lambda x: x["mag"])
            f.append(f"Nelle 24 ore dopo: {len(d24)} {'scossa' if len(d24) == 1 else 'scosse'} qui vicino, "
                     f"la più forte {mag_txt(mx['mag'])}.")
        else:
            f.append("Nelle 24 ore dopo: nessuna scossa qui vicino.")
    else:
        f.append(f"Dopo, finora: {len(d24)} {'scossa' if len(d24) == 1 else 'scosse'} qui vicino.")
    if p24:
        f.append(f"Nelle 24 ore prima: {len(p24)} {'scossa' if len(p24) == 1 else 'scosse'} qui vicino.")
    # profondità rispetto alla zona
    prof_zona = [x["prof"] for x in vicini]
    if len(prof_zona) >= 5:
        piu_profonde = sum(1 for d in prof_zona if d > ev["prof"])
        quota = round(piu_profonde / len(prof_zona) * 100)
        f.append(f"Più vicina alla superficie del {quota}% delle scosse qui vicino." if quota >= 50
                 else f"Più profonda del {round(sum(1 for d in prof_zona if d < ev['prof']) / len(prof_zona) * 100)}% delle scosse qui vicino.")
    return f


HOME_JS = r"""
(function(){
  var box=document.getElementById('piccole');
  function filtra(){document.querySelectorAll('tr[data-m]').forEach(function(r){r.hidden=!box.checked&&parseFloat(r.dataset.m)<2;});}
  if(box){box.addEventListener('change',filtra);filtra();}
  var ultimo=__ULTIMO__, vivo=document.getElementById('vivo');
  if(!ultimo||!window.fetch)return;
  var u='https://webservices.ingv.it/fdsnws/event/1/query?starttime='+ultimo+'&minlat=35.0&maxlat=47.6&minlon=5.5&maxlon=19.5&format=text&orderby=time';
  fetch(u).then(function(r){return r.ok?r.text():'';}).then(function(t){
    var nuove=t.split('\n').filter(function(l){return l&&l[0]!=='#'&&l.split('|')[1]>ultimo+'.9';});
    vivo.hidden=false;
    if(!nuove.length){vivo.textContent='Controllato adesso: nessuna scossa nuova.';return;}
    var p=nuove[0].split('|');
    vivo.textContent='Adesso ci sono '+nuove.length+' scosse nuove. Ultima: magnitudo '+p[10].replace('.',',')+' – '+p[12]+'.';
  }).catch(function(){});
})();
"""


def statiche(aggiornato):
    for nome in os.listdir(STATICI):
        sorg = os.path.join(STATICI, nome)
        if nome.endswith(".html"):
            with open(sorg, encoding="utf-8") as f:
                testo = f.read()
            titolo, descr, corpo = testo.split("\n---\n", 2)
            pagina("/" + nome, titolo.strip(), descr.strip(), corpo, aggiornato,
                   briciole=[(titolo.split("|")[0].strip(), None)])
        else:
            shutil.copy(sorg, os.path.join(SITO, nome))


def mappa_sito(adesso):
    """sitemap.xml e robots.txt: solo se c'è l'indirizzo vero (SITO_URL)."""
    if not SITO_URL:
        return
    oggi = adesso.strftime("%Y-%m-%d")
    righe = "".join(f"<url><loc>{e(SITO_URL + u)}</loc><lastmod>{oggi}</lastmod></url>\n" for u in sorted(set(PAGINE)))
    with open(os.path.join(SITO, "sitemap.xml"), "w", encoding="utf-8", newline="\n") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + righe + "</urlset>\n")
    with open(os.path.join(SITO, "robots.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"User-agent: *\nAllow: /\n\nSitemap: {SITO_URL}/sitemap.xml\n")


def main():
    adesso = datetime.now(timezone.utc).replace(microsecond=0)
    if "--locale" in sys.argv:
        testo, file_dati = ultimo_locale()
    else:
        testo, file_dati = scarica(adesso)
    eventi = leggi(testo)
    if not eventi:
        sys.exit("Nessun evento letto: controlla il file " + file_dati)
    ora_it, regime = ora_italiana(adesso)
    aggiornato = f"{data_lunga(ora_it)} alle {ora_it:%H:%M}"
    AGG["utc"] = adesso.strftime("%Y-%m-%dT%H:%M:%SZ")
    if os.path.isdir(SITO):
        shutil.rmtree(SITO)
    os.makedirs(SITO)
    n_ev = crea(eventi, adesso, aggiornato)
    statiche(aggiornato)
    pagina("/404.html", "Pagina non trovata | " + NOME_SITO, "Pagina non trovata.",
           '    <h1>Pagina non trovata</h1>\n    <p>Questa pagina non c\'è (forse una scossa uscita dagli ultimi '
           f'{GIORNI} giorni).</p>\n    <p><a href="/">Vai agli ultimi terremoti</a> oppure <a href="/regioni.html">cerca la tua regione</a>.</p>',
           aggiornato)
    mappa_sito(adesso)
    ignote = sorted({x["sigla_ignota"] for x in eventi if x.get("sigla_ignota")})
    n_html = sum(len([f for f in fs if f.endswith(".html")]) for _, _, fs in os.walk(SITO))
    print(f"Dati: {os.path.basename(file_dati)} · eventi letti: {len(eventi)} · in province italiane: "
          f"{sum(1 for x in eventi if x['sigla'])} · pagine evento: {n_ev} · pagine html totali: {n_html}")
    if ignote:
        print("Sigle non riconosciute (da controllare):", ", ".join(ignote))
    if NOMI_IGNOTI:
        print("Nomi di provincia non riconosciuti (da controllare):", ", ".join(sorted(NOMI_IGNOTI)))


if __name__ == "__main__":
    main()
