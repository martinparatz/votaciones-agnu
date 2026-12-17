"""Título oficial en español y comisión de origen de cada resolución de la AG desde 2013, tomados del texto oficial.

Para cada resolución (votadas: data/processed/resolutions_2013_2026.csv; sin votación:
data/undl_registros/resolutions_without_vote.csv) baja la primera página del PDF oficial en español desde
documents.un.org (el mismo archivo que muestra docs.un.org/es/<símbolo>) y extrae:
  - el título oficial en español ("70/229. Las personas con albinismo"),
  - la comisión de origen: "[sobre la base del informe de la Tercera Comisión (A/70/481)]" o
    "[sin remisión previa a una Comisión Principal (A/70/L.xx)]" = Plenario,
  - la fecha de adopción ("Resolución aprobada por la Asamblea General el 23 de diciembre de 2015").

Es incremental: lo ya extraído queda en data/undl_registros/resolutions_es.csv (versionado) y solo se bajan las
resoluciones nuevas o las que fallaron (--reintentar).  Los PDF no se guardan; solo el texto de la primera página
en data/raw/undl_pdf_es/ (no versionado) para poder revisar los casos raros.
Requiere pdftotext (poppler-utils).
"""
import csv, re, subprocess, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/undl_registros/resolutions_es.csv"
RAW = ROOT / "data/raw/undl_pdf_es"
COLS = ["symbol", "title_es", "committee", "committee_report", "adopted_es", "status"]
COMISIONES = [("Primera Comisión", "Primera Comisión"), ("Segunda Comisión", "Segunda Comisión"),
              ("Tercera Comisión", "Tercera Comisión"), ("Cuarta Comisión", "Cuarta Comisión"),
              ("Descolonización", "Cuarta Comisión"), ("Quinta Comisión", "Quinta Comisión"),
              ("Sexta Comisión", "Sexta Comisión"), ("Comisión Principal", "Plenario"),
              ("Comité Plenario", "Plenario")]
MESES = {m: i for i, m in enumerate(["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                                      "septiembre", "octubre", "noviembre", "diciembre"], 1)}


def base_symbol(s):
    """A/RES/80/84 A -> A/RES/80/84 (el PDF reúne las partes A, B, ...)."""
    s = re.sub(r"\s+", " ", str(s).strip())
    s = re.sub(r"\[([A-Z])\]$", r" \1", s)
    return re.sub(r"\s*[A-Z](-[A-Z])?$", "", s) if re.search(r"/\d+\s*[A-Z](-[A-Z])?$", s) else s


def symbols():
    v = pd.read_csv(ROOT / "data/processed/resolutions_2013_2026.csv", usecols=["unres"])["unres"]
    wp = ROOT / "data/undl_registros/resolutions_without_vote.csv"
    w = pd.read_csv(wp, usecols=["resolution", "year"]) if wp.exists() else pd.DataFrame(columns=["resolution", "year"])
    w = w[pd.to_numeric(w["year"], errors="coerce") >= 2013]["resolution"]
    return sorted({re.sub(r"\s+", " ", str(s).strip()) for s in pd.concat([v, w]).dropna() if str(s).startswith("A/RES/")})


def parse(sym, text):
    t = text.replace(" ", " ")
    num = base_symbol(sym).split("A/RES/")[1]
    num_rx = re.escape(num).replace("/", "[/.]")        # a veces el PDF dice "79.29." en vez de "79/29."
    title = ""
    lines = [l.strip() for l in t.splitlines()]
    for i, l in enumerate(lines):
        m = re.match(rf"^{num_rx}\s*(?:[A-Z](?:\s*(?:y|a|-)\s*[A-Z])?)?\.(?:\s+(.*))?$", l)
        if m:
            parts = [m.group(1) or ""]
            for nxt in lines[i + 1:i + 8]:
                if not nxt and not "".join(parts): continue      # el título puede empezar en la línea siguiente
                if not nxt or nxt.startswith("La Asamblea General") or re.match(r"^[A-Z]\d*$", nxt): break
                parts.append(nxt)
            title = " ".join(parts).strip()
            break
    committee, report = "", ""
    m = re.search(r"\[(sobre la base del informe|sin remisión previa)(.*?)(\]|\n\s*\n)", t, re.S)
    if m:
        txt = " ".join(m.group(0).split())
        committee = next((lab for key, lab in COMISIONES if key in txt), "")
        r = re.search(r"\((A/[^)]+)\)", txt)
        report = re.sub(r",.*$", "", r.group(1)) if r and m.group(1).startswith("sobre") else ""
    adopted = ""
    m = re.search(r"aprobadas?\s+por\s+la\s+Asamblea\s+General\s+el\s+(\d{1,2})\s+de\s+(\w+)\s+de\s+(\d{4})", t)
    if m and m.group(2).lower() in MESES:
        adopted = f"{m.group(3)}-{MESES[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
    ok = "ok" if title and committee else ("sin_titulo" if not title else "sin_comision")
    return {"symbol": sym, "title_es": title, "committee": committee, "committee_report": report,
            "adopted_es": adopted, "status": ok}


def candidates(sym):
    """Variantes del símbolo que acepta documents.un.org (A/RES/79/245 B, A/RES/80/84A-B, ...)."""
    sym2 = re.sub(r"\[([A-Z])\]$", r" \1", sym)          # A/RES/75/254[A] -> A/RES/75/254 A
    b = base_symbol(sym2)
    c = [sym, sym2, sym2.replace(" ", ""), b, b + "A-B", b + "A-C", b + "A-D"]
    return list(dict.fromkeys(c))


def get_pdf(sym):
    for c in candidates(sym):
        url = "https://documents.un.org/api/symbol/access?" + urllib.parse.urlencode({"s": c, "l": "es", "t": "pdf"})
        pdf = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "votaciones-agnu"}),
                                     timeout=90).read()
        if pdf.startswith(b"%PDF"): return pdf
    return None


def fetch(sym):
    err = ""
    for intento in range(3):
        try:
            pdf = get_pdf(sym)
            if pdf is None: return {"symbol": sym, "status": "sin_pdf"}
            text = subprocess.run(["pdftotext", "-l", "2", "-", "-"], input=pdf, capture_output=True).stdout.decode("utf-8", "replace")
            (RAW / (sym.replace("/", "_") + ".txt")).write_text(text[:6000], encoding="utf-8")
            return parse(sym, text)
        except Exception as e:
            err = str(e); time.sleep(5 * (intento + 1))
    return {"symbol": sym, "status": "error: " + err[:60]}


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    done = pd.read_csv(OUT, dtype=str).fillna("") if OUT.exists() else pd.DataFrame(columns=COLS)
    if "--reparse" in sys.argv:   # re-extrae desde los textos guardados, sin descargar
        rows = pd.DataFrame([parse(f.stem.replace("_", "/"), f.read_text(encoding="utf-8")) for f in sorted(RAW.glob("*.txt"))], columns=COLS)
        done = pd.concat([rows, done[~done["symbol"].isin(rows["symbol"])]]).fillna("")
    keep = done[done["status"].isin(["ok", "sin_comision", "sin_titulo"])] if "--reintentar" in sys.argv else done
    todo = [s for s in symbols() if s not in set(keep["symbol"])]
    if "--limite" in sys.argv: todo = todo[:int(sys.argv[sys.argv.index("--limite") + 1])]
    print("a descargar:", len(todo), flush=True)
    new = []
    with ThreadPoolExecutor(6) as ex:
        for i, r in enumerate(ex.map(fetch, todo), 1):
            new.append(r)
            if i % 100 == 0: print(i, flush=True)
    allr = pd.concat([keep, pd.DataFrame(new, columns=COLS)]).drop_duplicates("symbol", keep="last").fillna("")
    allr = allr.sort_values("symbol", key=lambda s: s.str.replace(r"(\d+)", lambda m: m.group(1).zfill(5), regex=True))
    allr[COLS].to_csv(OUT, index=False, quoting=csv.QUOTE_MINIMAL)
    print(allr["status"].value_counts().to_dict())
    print(allr["committee"].value_counts().to_dict())
