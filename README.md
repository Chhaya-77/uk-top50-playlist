# UK Top 50 Playlist — Market Structure, Artist Diversity & Content Localization

Analysis of 555 daily snapshots of the United Kingdom Top 50 playlist
(18 May 2024 – 27 November 2025) for Atlantic Recording Corporation,
focused on market structure rather than popularity trends: artist
dominance, collaboration dynamics, explicit content, release format
(single vs album) and track duration.

## Contents

| Path | What it is |
| --- | --- |
| `data/Atlantic_United_Kingdom.csv` | Raw daily playlist snapshots (27,800 rows) |
| `data/clean_entries.csv` | Validated, standardised chart entries (27,750 rows) |
| `data/artist_level.csv` | One row per act: appearances, tenure, best position, explicit/collab/single share |
| `src/analysis.py` | Validation, artist standardisation and the six KPI computations |
| `app/` | Streamlit dashboard (dark theme: dominance, collaboration, explicitness, album type, duration) |
| `reports/metrics.json` | Canonical numbers used by the paper, dashboard and executive summary |
| `reports/` | Research paper and executive summary |

## Dataset

| Column | Description |
| --- | --- |
| date | Snapshot date (dd-mm-yyyy) |
| position | Playlist rank, 1–50 |
| song | Track title |
| artist | Credited artists, collaborations delimited by `&` |
| popularity | Atlantic API popularity score (0–100) |
| duration_ms | Track duration in milliseconds |
| album_type | single / album (78 `compilation` rows folded into album) |
| total_tracks | Tracks on the parent release |
| is_explicit | Explicit content flag |
| album_cover_url | Artwork URL |

## KPIs (exactly the six in the brief)

| KPI | Definition used here | Result |
| --- | --- | --- |
| Artist Concentration Index | Herfindahl–Hirschman index over artist appearance shares, 0–10000 | 116.3 |
| Unique Artist Count | Distinct acts appearing in the period | 357 |
| Collaboration Ratio | Share of entries credited to 2+ acts | 17.75% |
| Explicit Content Share | Share of entries flagged explicit | 32.04% |
| Single vs Album Ratio | Share of entries released as singles vs albums | 39.75 : 60.25 |
| Content Variety Index | Distinct songs ÷ playlist slots | 0.029 |

## Running it

```bash
python -m pip install -r requirements.txt
python src/analysis.py          # rebuilds data/clean_entries.csv, data/artist_level.csv, reports/metrics.json
streamlit run app/streamlit_app.py
```

The dashboard opens at http://localhost:8501.
