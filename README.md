# UK Top 50 Playlist — Market Structure, Artist Diversity & Content Localization

Analysis of 555 daily snapshots of the United Kingdom Top 50 playlist
(18 May 2024 – 27 November 2025) for Atlantic Recording Corporation,
focused on market structure rather than popularity trends: who holds the
chart, how collaborations work, how explicit content is distributed, which
release formats win, how long tracks run, and how much of the chart is
British.

## Deliverables

| File | What it is |
| --- | --- |
| `reports/UK Top 50 Playlist - Research Paper.docx` | Research paper: validation, six analytical sections, five figures, UK–US context, recommendations |
| `reports/UK Top 50 Playlist - Executive Summary.docx` | One-page summary for government stakeholders |
| `app/streamlit_app.py` | Streamlit dashboard — midnight purple/indigo theme, ring KPI cards, five modules built from different chart families |
| `reports/figures/` | The paper's figures as PNG |

## Contents

| Path | What it is |
| --- | --- |
| `data/Atlantic_United_Kingdom.csv` | Raw daily playlist snapshots (27,800 rows) |
| `data/clean_entries.csv` | Validated, standardised chart entries (27,750 rows) |
| `data/artist_level.csv` | One row per credited act: appearances, tenure, best rank, explicit/collab/single share |
| `data/artist_countries.csv` | Artist → country of origin mapping (researched; the feed has no country field) |
| `src/data_prep.py` | Cleaning + the six KPI calculations, shared by the app and the reports |
| `src/analysis.py` | Reporting pipeline → `reports/metrics.json` |
| `src/domestic.py` | UK-domestic vs international split → `reports/domestic.json` |
| `src/figures.py` | Renders the paper's figures |

## Dataset

| Column | Description |
| --- | --- |
| date | Snapshot date (`dd-mm-yyyy`) |
| position | Playlist rank, 1–50 |
| song | Track title |
| artist | Credited artists, collaborations delimited by `&` |
| popularity | Atlantic API popularity score (0–100) |
| duration_ms | Track duration in milliseconds |
| album_type | single / album (78 `compilation` rows folded into album) |
| total_tracks | Tracks on the parent release |
| is_explicit | Explicit content flag |
| album_cover_url | Artwork URL |

## The six KPIs (exactly those in the brief)

| KPI | Definition | Full period |
| --- | --- | --- |
| Artist Concentration Index | Herfindahl index over artist appearance shares, 0–10,000 (top five acts hold 15.31% of the 34,409 credits) | 116.4 |
| Unique Artist Count | Distinct acts after splitting collaborations | 356 |
| Collaboration Ratio | Share of entries crediting 2+ acts (1.24 acts per track) | 17.73% |
| Explicit Content Share | Share of entries flagged explicit (40.4% in the Top 10) | 32.04% |
| Single vs Album Ratio | Single entries ÷ album + compilation entries | 0.66 : 1 |
| Content Variety Index | Distinct songs ÷ playlist entries (803 songs over 27,750 slots) | 0.029 |

No other KPI is computed. The origin split, rank bands, duration buckets and
network statistics are supporting breakdowns inside those six areas.

## Data cleaning decisions

- **Duplicate snapshot** — 1 March 2025 holds two full Top 50 captures (100 rows).
  They share 49 of 50 songs; the first capture is kept, giving 27,750 rows and
  exactly 50 entries on each of the 555 dates.
- **Artist names** — Unicode/whitespace tidy, `Charli XCX → Charli xcx`,
  `The Lightning Seeds → Lightning Seeds`, duplicate names counted once.
- **Collaborations** — split on `&` as the brief asks, while compound band names
  (`Chase & Status`, `Earth, Wind & Fire`, `Richy Mitch & The Coal Miners`,
  `Baddiel, Skinner & Lightning Seeds`, `Bobby "Boris" Pickett & The Crypt-Kickers`)
  are kept whole instead of being split into invented collaborators.
- **Album type** — 78 `compilation` rows count as albums (flag kept as
  `is_compilation`).
- **Popularity** — 136 rows with score 0 are treated as missing.

## Running it

```bash
python -m pip install -r requirements.txt
python src/analysis.py        # rebuild clean entries, artist table, metrics.json
python src/domestic.py        # rebuild the origin split
python src/figures.py         # rebuild the paper's figures
streamlit run app/streamlit_app.py
```

The dashboard opens at http://localhost:8501 and reads
`data/Atlantic_United_Kingdom.csv` directly; the origin panel appears when
`data/artist_countries.csv` is present.

## Dashboard design

Midnight-amethyst theme: deep purple gradient background, glass cards, a left
control rail and six ring KPI cards. Each module uses a different chart family so
no two tabs read the same way:

| Module | Charts |
| --- | --- |
| Artist Dominance | lollipop, treemap, gradient area, donut + diverging bars (origin) |
| Collaboration Network | donut, circular collaboration map, adjacency heatmap |
| Explicit vs Clean | gradient area, dot strip plot, gradient bars |
| Album Type | ordered grouped horizontal bars, inline-labelled 100% bars, heatmap |
| Track Duration | violin, scatter, grouped bars |
| Data Quality & Methodology | validation rules table, origin attribution audit bar, entity & KPI definitions |

Version control: this directory is a git repository (`git log` shows the
analysis, dashboard, figures and document commits).
