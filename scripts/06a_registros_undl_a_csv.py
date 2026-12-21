"""Convierte registros de votación de la UN Digital Library (MARCXML) al formato del CSV oficial de votos.

Sirve para sumar votaciones posteriores a la última versión del dataset oficial (record 4060887) mientras la
Biblioteca Dag Hammarskjöld no publique una nueva.  No descarga nada: los MARCXML se exportan a mano desde la
Biblioteca Digital (búsqueda `989__a:"Voting Data" 791__a:A/RES/81/*`, Exportar > MARCXML, o `of=xm&rg=100&jrec=1, 101...` en la URL; la búsqueda trae hasta 100 registros por página) y se guardan en
data/raw/undl_registros/*.xml (no versionado).

Salida: data/undl_registros/votes_ga_registros.csv (versionado; mismas columnas que 2026_10_15_votes_ga.csv),
        data/undl_registros/titles_es_registros.json (título oficial en español de cada registro, campo MARC 767 spa).
Solo se conservan los registros con voto por país (campo 967).  Correspondencia de campos MARC:
001 id, 992 fecha, 791 símbolo y sesión, 993 proyecto, 952 acta, 245 título, 991 tema de agenda y materia,
996 totales (b sí, c no, d abstenciones, e no votantes, f miembros), 967 voto por país (c ISO, e nombre, d voto;
sin d = no votó = X).

Registros provisionales: la Biblioteca Digital carga a veces el voto por país antes de que la resolución tenga número
(símbolo `A/RES/81/xxx`, título con el prefijo "Item 70 (b) - A/81/502 DR 26", acta `A/xx/PV`, título en español "x").
Esas votaciones se identifican por fecha y registro: el símbolo pasa a `A/RES/81/s.n. (A/81/502 DR 26)` (informe y
número de proyecto de la comisión), `A/RES/81/s.n. (A/C.2/81/L.20/Rev.1)` (proyecto de resolución, campo 993) si el
título no los trae, o `A/RES/81/s.n. (registro 4136231)` si tampoco hay proyecto, y se quita el prefijo
del título.  Al volver a exportar los MARCXML cuando la ONU asigne los números, este script toma el símbolo definitivo
sin tocar nada más (el undl_id es el mismo).
"""
import csv, json, re, sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/raw/undl_registros"
OUT = ROOT / "data/undl_registros"
NS = {"m": "http://www.loc.gov/MARC21/slim"}
COLS = ["undl_id", "ms_code", "ms_name", "ms_vote", "date", "session", "resolution", "draft", "committee_report",
        "meeting", "title", "agenda_title", "subjects", "vote_note", "total_yes", "total_no", "total_abstentions",
        "total_non_voting", "total_ms", "undl_link"]


def fields(rec, tag):
    return rec.findall(f"m:datafield[@tag='{tag}']", NS)


def sub(df, code):
    return [s.text or "" for s in df.findall(f"m:subfield[@code='{code}']", NS)]


def first(rec, tag, code, default=""):
    for df in fields(rec, tag):
        v = sub(df, code)
        if v: return v[0].strip()
    return default


PREFIX = re.compile(r"^Item\s+[\w ()]+?-\s*(A/[\d/.A-Z]+)\s+DR\s+(\d+)(?:\s+as a whole)?\s*", re.I)
rows, titles_es, seen = [], {}, set()
for f in sorted(SRC.glob("*.xml")):
    for rec in ET.parse(f).getroot().findall("m:record", NS):
        rid = rec.find("m:controlfield[@tag='001']", NS).text.strip()
        votes = fields(rec, "967")
        if rid in seen or not votes: continue
        seen.add(rid)
        t = fields(rec, "245")[0]
        title = " ".join(x.strip() for c in "abc" for x in sub(t, c)).strip()
        m = PREFIX.match(title)
        if m: title = title[m.end():]
        agenda = fields(rec, "991")
        tot = fields(rec, "996")[0]
        drafts = [sub(df, "a")[0] for df in fields(rec, "993") if df.get("ind1") == "2" and sub(df, "a")]
        reports = [sub(df, "a")[0] for df in fields(rec, "993") if df.get("ind1") != "2" and sub(df, "a")]
        base = {"undl_id": rid, "date": first(rec, "992", "a"), "session": first(rec, "791", "c"),
                "resolution": first(rec, "791", "a"), "draft": "|".join(drafts), "committee_report": "|".join(reports),
                "meeting": first(rec, "952", "a"), "title": title,
                "agenda_title": "|".join(x for df in agenda for x in sub(df, "c")),
                "subjects": "|".join(x for df in agenda for x in sub(df, "d")), "vote_note": first(rec, "996", "a"),
                "total_yes": first(rec, "996", "b"), "total_no": first(rec, "996", "c"),
                "total_abstentions": first(rec, "996", "d"), "total_non_voting": first(rec, "996", "e"),
                "total_ms": first(rec, "996", "f"), "undl_link": f"https://digitallibrary.un.org/record/{rid}"}
        if not re.fullmatch(r"A/RES/\d+/\d+.*", base["resolution"]):   # resolución aún sin número
            ref = f"{m.group(1)} DR {m.group(2)}" if m else (drafts[0] if drafts else f"registro {rid}")
            base["resolution"] = f"A/RES/{base['session']}/s.n. ({ref})"
        for df in votes:
            rows.append({**base, "ms_code": (sub(df, "c") or [""])[0],
                         "ms_name": (sub(df, "e") or [""])[0], "ms_vote": (sub(df, "d") or ["X"])[0] or "X"})
        for df in fields(rec, "767"):
            if sub(df, "9") == ["spa"] and sub(df, "t") and sub(df, "t")[0].strip().lower() != "x":
                titles_es[base["resolution"]] = sub(df, "t")[0].strip()

if not rows:
    sys.exit(f"No hay registros con voto por país en {SRC}")
OUT.mkdir(exist_ok=True)
with open(OUT / "votes_ga_registros.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=COLS)
    w.writeheader()
    w.writerows(sorted(rows, key=lambda r: (r["date"], r["undl_id"], r["ms_code"])))
(OUT / "titles_es_registros.json").write_text(json.dumps(titles_es, ensure_ascii=False, indent=1), encoding="utf-8")
by_res = {}
for r in rows: by_res.setdefault((r["date"], r["resolution"]), set()).add(r["ms_code"])
for k in sorted(by_res): print(*k, len(by_res[k]), "países")
