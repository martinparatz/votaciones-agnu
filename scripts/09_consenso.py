"""Consenso en la Asamblea General: resoluciones adoptadas con votación registrada y sin votación.

Entradas: data/raw/undl_oficial/2026_10_15_votes_ga.csv (votaciones registradas, dataset oficial; ver 06b),
          data/undl_registros/votes_ga_registros.csv (votaciones posteriores, ver 06a),
          data/undl_registros/resolutions_without_vote.csv (resoluciones sin votación, ver 06c),
          data/undl_registros/resolutions_es.csv (comisión de origen desde 2013, ver 06d).
Las dos primeras usan la misma unidad (un registro por resolución de la Biblioteca Digital), así que los conteos son
comparables en toda la serie.  No se usan los datos de Voeten para esto porque incluyen votaciones por párrafo y
enmiendas, que no son resoluciones.

Salidas (data/processed/):
  consensus_by_year.csv                 año, con votación, sin votación, % sin votación
  consensus_by_committee_2013_2026.csv  comisión de origen
  consensus_by_topic_2013_2026.csv      tema por palabras clave (mismas reglas que 06b)
  argentina_consensus_by_year.csv       votos de Argentina sobre el total de resoluciones (sí + sin votación)
"""
import re, sys
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from temas import topics_of_text  # noqa: E402

P = ROOT / "data/processed"
COLS = ["undl_id", "date", "resolution", "title", "agenda_title", "subjects"]

d = pd.read_csv(ROOT / "data/raw/undl_oficial/2026_10_15_votes_ga.csv", low_memory=False,
                usecols=COLS + ["ms_code", "ms_vote"])
sup = ROOT / "data/undl_registros/votes_ga_registros.csv"
if sup.exists():
    s = pd.read_csv(sup, low_memory=False, usecols=COLS + ["ms_code", "ms_vote"])
    d = pd.concat([d, s[~s["undl_id"].isin(d["undl_id"])]], ignore_index=True)
arg = d[d["ms_code"] == "ARG"].drop_duplicates("undl_id").set_index("undl_id")["ms_vote"]
rec = d.drop_duplicates("undl_id")[COLS].copy()
rec["arg"] = rec["undl_id"].map(arg).fillna("X")
rec["kind"] = "con votación"

w = pd.read_csv(ROOT / "data/undl_registros/resolutions_without_vote.csv", dtype=str).fillna("")
w = w[~w["undl_id"].astype(int).isin(rec["undl_id"])]   # por las dudas: un registro no puede estar en las dos listas
w = w[COLS].assign(undl_id=lambda x: x["undl_id"].astype(int), arg="consenso", kind="sin votación")

r = pd.concat([rec, w], ignore_index=True)
r["year"] = pd.to_numeric(r["date"].astype(str).str[:4], errors="coerce")
r = r.dropna(subset=["year"])
r["year"] = r["year"].astype(int)
r["resolution"] = r["resolution"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
r = r[r["resolution"].str.startswith("A/RES/")]   # solo resoluciones (no decisiones)

def table(g):
    t = g.groupby(["key", "kind"]).size().unstack(fill_value=0).reindex(columns=["con votación", "sin votación"], fill_value=0)
    t.columns = ["recorded", "without_vote"]
    t["total"] = t.sum(axis=1)
    t["pct_without_vote"] = (100 * t["without_vote"] / t["total"]).round(1)
    return t.reset_index()

by_year = table(r.assign(key=r["year"])).rename(columns={"key": "year"})
by_year.to_csv(P / "consensus_by_year.csv", index=False)

recent = r[r["year"] >= 2013].copy()
es_path = ROOT / "data/undl_registros/resolutions_es.csv"
if es_path.exists():
    es = pd.read_csv(es_path, dtype=str).fillna("").drop_duplicates("symbol").set_index("symbol")["committee"]
    recent["committee"] = recent["resolution"].map(es).fillna("")
    recent.loc[recent["committee"] == "", "committee"] = "Sin dato"
    table(recent.assign(key=recent["committee"])).rename(columns={"key": "committee"}) \
        .sort_values("total", ascending=False).to_csv(P / "consensus_by_committee_2013_2026.csv", index=False)
recent["topic"] = (recent["title"].fillna("") + " " + recent["agenda_title"].fillna("") + " " +
                   recent["subjects"].fillna("")).map(topics_of_text).replace("", "Otros").str.split(";")
tt = recent.explode("topic")
table(tt.assign(key=tt["topic"])).rename(columns={"key": "topic"}).sort_values("total", ascending=False) \
    .to_csv(P / "consensus_by_topic_2013_2026.csv", index=False)

# Argentina: sobre el total de resoluciones adoptadas, cuántas acompañó (sí o consenso)
a = r.assign(v=r["arg"].map({"Y": "yes", "N": "no", "A": "abstain", "X": "absent", "consenso": "consensus"}))
at = a.groupby(["year", "v"]).size().unstack(fill_value=0).reindex(columns=["consensus", "yes", "abstain", "no", "absent"], fill_value=0)
at["total"] = at.sum(axis=1)
at["pct_supports"] = (100 * (at["consensus"] + at["yes"]) / at["total"]).round(1)
at["pct_yes_recorded"] = (100 * at["yes"] / (at["total"] - at["consensus"]).where(lambda x: x > 0)).round(1)
at.reset_index().to_csv(P / "argentina_consensus_by_year.csv", index=False)

print("resoluciones:", len(r), "| con votación:", (r["kind"] == "con votación").sum(),
      "| sin votación:", (r["kind"] == "sin votación").sum())
print(by_year.tail(15).to_string(index=False))
if es_path.exists(): print(pd.read_csv(P / "consensus_by_committee_2013_2026.csv").to_string(index=False))
