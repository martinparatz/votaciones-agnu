"""Descarga de la UN Digital Library las resoluciones de la AG adoptadas SIN votación.

El resto del pipeline solo tiene votaciones registradas; sin estas resoluciones no se puede medir cuánto de lo que
aprueba la Asamblea sale por consenso.  La Biblioteca Digital tiene un registro "Voting Data" por resolución, con el
campo 591 = "ADOPTED WITHOUT VOTE" para las que se aprobaron sin votar.

Búsqueda: 989__a:"Voting Data" 591__a:"ADOPTED WITHOUT VOTE" 992__a:<año>* (MARCXML, 100 registros por página con
jrec=1, 101, ...). Se consulta año por año porque la paginación de la Biblioteca no pasa de ~600 registros.
La Biblioteca Digital limita a 40 consultas por minuto: el script espera entre páginas.
Los MARCXML se guardan en data/raw/undl_sin_votacion/ (no versionado); con --offline se reprocesan sin descargar.

Salida: data/undl_registros/resolutions_without_vote.csv (versionado): una fila por resolución, con
undl_id, date, year, session, resolution, draft, committee_report, meeting, title, title_es (MARC 767 spa, solo en
registros recientes), agenda_title, subjects, undl_link.
Campos MARC: 001 id, 992 fecha, 791 símbolo y sesión, 993 proyecto (ind1=2) e informe de comisión, 952 acta,
245 título, 991 tema de agenda (c) y materia (d), 767 título en otros idiomas.
"""
import csv, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/undl_sin_votacion"
OUT = ROOT / "data/undl_registros/resolutions_without_vote.csv"
NS = {"m": "http://www.loc.gov/MARC21/slim"}
QUERY = '989__a:"Voting Data" 591__a:"ADOPTED WITHOUT VOTE"'
TAGS = "001,245,591,767,791,952,991,992,993"
COLS = ["undl_id", "date", "year", "session", "resolution", "draft", "committee_report", "meeting", "title",
        "title_es", "agenda_title", "subjects", "undl_link"]


def get(params):
    url = "https://digitallibrary.un.org/search?" + urllib.parse.urlencode(params)
    for intento in range(5):
        data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "votaciones-agnu"}),
                                      timeout=120).read()
        if b"slow down" not in data[:200]: return data
        time.sleep(65)
    sys.exit("La Biblioteca Digital sigue limitando las consultas")


def download():
    """Año por año (campo 992): la paginación de la Biblioteca Digital deja de avanzar después de ~600 registros."""
    RAW.mkdir(parents=True, exist_ok=True)
    for old in RAW.glob("*.xml"): old.unlink()
    for year in range(1946, time.localtime().tm_year + 1):
        jrec, seen = 1, set()
        while True:
            data = get({"p": f"{QUERY} 992__a:{year}*", "of": "xm", "rg": 100, "jrec": jrec, "ot": TAGS})
            ids = set(re.findall(rb'tag="001">(\d+)<', data))
            if ids and ids <= seen: sys.exit(f"{year}: la Biblioteca Digital repite páginas")
            seen |= ids
            (RAW / f"y{year}_{jrec:05d}.xml").write_bytes(data)
            time.sleep(1.6)
            if len(ids) < 100: break
            jrec += 100
        print(year, len(seen), flush=True)


def fields(rec, tag): return rec.findall(f"m:datafield[@tag='{tag}']", NS)
def sub(df, code): return [s.text or "" for s in df.findall(f"m:subfield[@code='{code}']", NS)]
def first(rec, tag, code):
    for df in fields(rec, tag):
        v = sub(df, code)
        if v: return v[0].strip()
    return ""


def parse():
    rows = {}
    for f in sorted(RAW.glob("*.xml")):
        for rec in ET.parse(f).getroot().findall("m:record", NS):
            rid = rec.find("m:controlfield[@tag='001']", NS).text.strip()
            if not any("WITHOUT VOTE" in x.upper() for df in fields(rec, "591") for x in sub(df, "a")): continue
            t = fields(rec, "245")
            title = " ".join(x.strip() for c in "abc" for x in sub(t[0], c)).strip() if t else ""
            agenda = fields(rec, "991")
            date = first(rec, "992", "a")
            es = [sub(df, "t")[0].strip() for df in fields(rec, "767") if sub(df, "9") == ["spa"] and sub(df, "t")]
            rows[rid] = {"undl_id": rid, "date": date, "year": date[:4], "session": first(rec, "791", "c"),
                         "resolution": first(rec, "791", "a"),
                         "draft": "|".join(sub(df, "a")[0] for df in fields(rec, "993") if df.get("ind1") == "2" and sub(df, "a")),
                         "committee_report": "|".join(sub(df, "a")[0] for df in fields(rec, "993") if df.get("ind1") != "2" and sub(df, "a")),
                         "meeting": first(rec, "952", "a"), "title": title, "title_es": es[0] if es else "",
                         "agenda_title": "|".join(x for df in agenda for x in sub(df, "c")),
                         "subjects": "|".join(x for df in agenda for x in sub(df, "d")),
                         "undl_link": f"https://digitallibrary.un.org/record/{rid}"}
    if not rows: sys.exit(f"No hay registros en {RAW}")
    rows = sorted(rows.values(), key=lambda r: (r["date"], r["resolution"]))
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    by_year = {}
    for r in rows: by_year[r["year"]] = by_year.get(r["year"], 0) + 1
    print("resoluciones sin votación:", len(rows), "| sin fecha:", by_year.get("", 0))
    print(dict(sorted(by_year.items())))


if __name__ == "__main__":
    if "--offline" not in sys.argv: download()
    parse()
