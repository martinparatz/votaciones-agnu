# Votaciones en la Asamblea General de la ONU

Análisis temático, cronológico y político de las votaciones nominales de la AGNU,
con foco en la posición de la República Argentina (1946 en adelante) y un pipeline
replicable para el resto de los miembros.

## Cómo usarlo
- **RStudio:** abrir `votaciones-agnu.Rproj` y ejecutar `R/01_figuras_argentina.R` (paquetes: readr, dplyr, tidyr, ggplot2, scales; todos vienen con tidyverse). Genera las figuras en `figures/`.
- **Web:** el sitio interactivo está en `docs/` (HTML + Plotly). Para publicarlo: *Settings → Pages → Deploy from a branch → `main` / `/docs`*. Para verlo en local: `python3 -m http.server -d docs`.
- **Regenerar datos:** `python3 scripts/01…09` en este orden: 01–04, 06a, 06c, 06d, 06b, 07, 08, 09 y por último 05 (06c y 06d descargan de la Biblioteca Digital y de documents.un.org; 06d es incremental; 08 genera `docs/data/world.json`; 09, la pestaña *Consenso*) (los scripts 01 y 02 necesitan los archivos de `data/raw/`, ver Fuentes).

## Licencias
Código: MIT (`LICENSE`). Análisis, textos y figuras propios: CC BY 4.0. Los datos de origen conservan las condiciones de sus fuentes (ver `LICENSE-CONTENT.md` y la pestaña *Metodología y fuentes* de la web). Proyecto independiente, no avalado por la ONU.

## Estructura
- `scripts/` — recolección, limpieza y análisis (Python).
- `R/` — figuras y análisis en R/RStudio.
- `figures/` — gráficos estáticos generados con R.
- `docs/` — sitio web interactivo (GitHub Pages).
- `data/raw/` — descargas originales (no versionadas, ver `.gitignore`).
- `data/processed/` — bases limpias que consumen R y la web.

## Fuentes
- Voeten, E. *United Nations General Assembly Voting Data* (Harvard Dataverse, doi:10.7910/DVN/LEJUQZ, versión 7, 2015): votos por país y resolución, sesiones 1–67 (1946–2012).
- Voeten, E. *United Nations General Assembly Ideal Points* (misma doi, versión vigente): ideal points anuales 1946–2025.
- Biblioteca Dag Hammarskjöld de la ONU, *United Nations General Assembly Voting Data* (versión 6, 15/10/2026, resoluciones 1 a 81/1; https://digitallibrary.un.org/record/4060887): votos 2013 – 17/9/2026. El archivo CSV (unos 370 MB) se descarga a mano y se guarda en `data/raw/undl_oficial/` (no versionado); `scripts/06b` lo procesa. Uso no comercial con atribución.
- Votaciones posteriores al dataset oficial (sesión 81: 149 votaciones, de 81/4 al 17/12/2026; 19 del 17/12 aún sin número de resolución (`A/RES/81/s.n. (…)`, identificadas por proyecto de resolución, proyecto de la comisión o registro), 12/10 – 17/12/2026): registros individuales de la Biblioteca Digital (colección *Voting Data*), exportados en MARCXML desde la búsqueda `989__a:"Voting Data" 791__a:A/RES/81/*` de la Biblioteca Digital (21/12/2026; la búsqueda devuelve hasta 100 registros por página, se pagina con `jrec=101`) a `data/raw/undl_registros/` (no versionado) y convertidos por `scripts/06a` a `data/undl_registros/votes_ga_registros.csv` (versionado, mismo formato que el CSV oficial). `06b` los suma solo si son posteriores a la última fecha del dataset oficial, así que al bajar una versión nueva del dataset quedan reemplazados. Los temas de este tramo se asignan por palabras clave sobre el título, no por la codificación de Voeten.

- Resoluciones adoptadas **sin votación** (1946 en adelante): registros *Voting Data* de la Biblioteca Digital con el campo 591 = "ADOPTED WITHOUT VOTE", descargados año por año por `scripts/06c` (la paginación de la Biblioteca no pasa de ~600 registros) a `data/undl_registros/resolutions_without_vote.csv`. `scripts/09` calcula el porcentaje adoptado sin votación por año, comisión y tema, y cuánto acompañó Argentina (a favor o sin votación) sobre el total.
- **Título oficial en español y comisión de origen** (2013 en adelante): `scripts/06d` lee la primera página del texto oficial en español de cada resolución (documents.un.org, el mismo archivo que muestra docs.un.org/es/<símbolo>) y guarda título, comisión ("sobre la base del informe de la Tercera Comisión…" o Plenario) y fecha en `data/undl_registros/resolutions_es.csv`.

## Estado
- [x] Votos 1946–2012 (`scripts/01_build_votes_1946_2012.py`)
- [x] Épocas por gobierno (`data/governments_argentina.csv`, `scripts/04_argentina_by_government.py`)
- [x] Votos 2013–2026 desde el dataset oficial de la Biblioteca Dag Hammarskjöld (`scripts/06b`, `07`)
- [x] Ideal points 1946–2025 y borrador de épocas de Argentina (`scripts/02_build_ideal_points.py`)
- [x] Análisis temático y coincidencias de Argentina por época (borrador, 1946–2012: `scripts/03_argentina_thematic.py`) y por gobierno hasta 2025 (`scripts/04_argentina_by_government.py`)
- [x] Figuras en R (`R/01_figuras_argentina.R`) y prototipo web (`docs/`)
- [x] Web con sección **Mundo** (mapa planisferio de alineamientos por país de referencia y período, o de ideal points por año; explorador de países; línea de tiempo comparable) y sección **Argentina** (por gobierno, votos, coincidencias, tabla de votaciones). Datos de todos los países en `docs/data/world.json` (`scripts/08_export_world_data.py`).
- [x] Títulos de resoluciones en español: 189 oficiales de la ONU y el resto traducidos (`data/i18n/`); nombres de países en `scripts/country_names_es.py`.
- Limitaciones: la geometría del mapa (110m) omite los Estados pequeños; los Estados desaparecidos figuran con su nombre histórico; los temas desde 2013 son aproximados.
- [x] Resoluciones sin votación y pestaña *Consenso* (`scripts/06c`, `09`); comisión de origen y títulos oficiales en español desde 2013 (`scripts/06d`).
- [ ] Textos contextuales por gobierno (para revisión)
