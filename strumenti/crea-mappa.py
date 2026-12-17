"""Crea strumenti/statici/mappa-base.svg (sagoma dell'Italia e paesi vicini) dal file
Natural Earth ne_10m_admin_0_countries.zip (pubblico dominio).
Uso: python -I strumenti/crea-mappa.py <percorso dello zip>
Si lancia una volta sola: la mappa non cambia con i terremoti."""
import io
import math
import os
import struct
import sys
import zipfile

# stessa proiezione usata da genera.py (MAPPA)
LON0, LAT1, K = 5.5, 47.4, 100.0
LON1, LAT0 = 19.5, 35.2
CL = math.cos(math.radians(42))
W = round((LON1 - LON0) * CL * K)
H = round((LAT1 - LAT0) * K)


def xy(lon, lat):
    return ((lon - LON0) * CL * K, (LAT1 - lat) * K)


def leggi_dbf(b):
    n = struct.unpack("<I", b[4:8])[0]
    hl, rl = struct.unpack("<HH", b[8:12])
    campi, pos = [], 32
    while b[pos] != 0x0D:
        nome = b[pos:pos + 11].split(b"\0")[0].decode("latin-1")
        campi.append((nome, b[pos + 16]))
        pos += 32
    righe = []
    for i in range(n):
        r = b[hl + i * rl + 1: hl + (i + 1) * rl]
        d, p = {}, 0
        for nome, lung in campi:
            d[nome] = r[p:p + lung].decode("utf-8", "ignore").strip()
            p += lung
        righe.append(d)
    return righe


def leggi_shp(b):
    pos, forme = 100, []
    while pos < len(b):
        _, lung = struct.unpack(">ii", b[pos:pos + 8])
        rec = b[pos + 8: pos + 8 + lung * 2]
        pos += 8 + lung * 2
        tipo = struct.unpack("<i", rec[:4])[0]
        if tipo != 5:
            forme.append([])
            continue
        np_, npt = struct.unpack("<ii", rec[36:44])
        parti = list(struct.unpack(f"<{np_}i", rec[44:44 + 4 * np_]))
        o = 44 + 4 * np_
        pts = [struct.unpack("<dd", rec[o + 16 * i: o + 16 * i + 16]) for i in range(npt)]
        parti.append(npt)
        forme.append([pts[parti[i]:parti[i + 1]] for i in range(np_)])
    return forme


def dp(punti, tol):
    if len(punti) < 3:
        return punti
    (x1, y1), (x2, y2) = punti[0], punti[-1]
    dx, dy = x2 - x1, y2 - y1
    lung = math.hypot(dx, dy) or 1e-9
    dmax, imax = 0, 0
    for i in range(1, len(punti) - 1):
        x, y = punti[i]
        d = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / lung
        if d > dmax:
            dmax, imax = d, i
    if dmax <= tol:
        return [punti[0], punti[-1]]
    return dp(punti[:imax + 1], tol)[:-1] + dp(punti[imax:], tol)


def area(p):
    return abs(sum(p[i][0] * p[i - 1][1] - p[i - 1][0] * p[i][1] for i in range(len(p)))) / 2


def path(anelli):
    out = []
    for a in anelli:
        out.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in a) + "Z")
    return "".join(out)


ANELLI = []


def main():
    z = zipfile.ZipFile(sys.argv[1])
    righe = leggi_dbf(z.read("ne_10m_admin_0_countries.dbf"))
    forme = leggi_shp(z.read("ne_10m_admin_0_countries.shp"))
    italia, altri, nomi = [], [], []
    for d, f in zip(righe, forme):
        iso = d.get("ADM0_A3", "")
        for anello in f:
            lons = [p[0] for p in anello]
            lats = [p[1] for p in anello]
            if max(lons) < LON0 - 1 or min(lons) > LON1 + 1 or max(lats) < LAT0 - 1 or min(lats) > LAT1 + 1:
                continue
            pts = [xy(lo, la) for lo, la in anello]
            # taglio grezzo ai bordi (fuori dalla vista non serve dettaglio)
            pts = [(min(max(x, -60), W + 60), min(max(y, -60), H + 60)) for x, y in pts]
            meta = len(pts) // 2
            s = dp(pts[:meta + 1], 0.45)[:-1] + dp(pts[meta:], 0.45)
            if len(s) < 4 or area(s) < 1.5:
                continue
            (italia if iso == "ITA" else altri).append(s)
            fine = dp(pts[:meta + 1], 0.12)[:-1] + dp(pts[meta:], 0.12)
            ANELLI.append({"it": iso == "ITA", "p": [[round(x, 2), round(y, 2)] for x, y in fine]})
            if iso not in nomi:
                nomi.append(iso)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
           f'<rect width="{W}" height="{H}" fill="#dfe9ee"/>'
           f'<path d="{path(altri)}" fill="#ece8df" stroke="#c9c2b4" stroke-width="0.8"/>'
           f'<path d="{path(italia)}" fill="#fbfaf6" stroke="#8d8676" stroke-width="1"/></svg>')
    dest = os.path.join(os.path.dirname(os.path.abspath(__file__)), "statici", "mappa-base.svg")
    with open(dest, "w", encoding="utf-8") as f:
        f.write(svg)
    import json
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mappa-anelli.json"), "w", encoding="utf-8") as f:
        json.dump(ANELLI, f, separators=(",", ":"))
    print("Paesi:", " ".join(nomi), "| anelli Italia:", len(italia), "| altri:", len(altri),
          "| byte:", len(svg), "| misura:", W, "x", H)


if __name__ == "__main__":
    main()
