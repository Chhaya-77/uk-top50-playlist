"""
Reporting pipeline for the UK Top 50 project.

Uses the same cleaning module the dashboard uses (src/data_prep.py), so the
paper, the dashboard and the executive summary always quote identical figures.

Run: python src/analysis.py
Writes:
    data/clean_entries.csv    validated chart entries (27,750)
    data/artist_level.csv     one row per credited act
    reports/metrics.json      every number quoted in the paper
"""
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from data_prep import (compute_kpis, concentration_hhi, explode_artists,  # noqa: E402
                       load_clean_data, validation_report)

ROOT = HERE.parent
RAW = ROOT / "data" / "Atlantic_United_Kingdom.csv"
OUT = ROOT / "reports"


def rank_group_profile(entries: pd.DataFrame) -> dict:
    out = {}
    for group, sub in entries.groupby("rank_group"):
        out[group] = {
            "entries": int(len(sub)),
            "explicit_share_pct": round(float(sub["is_explicit"].mean() * 100), 2),
            "collaboration_share_pct": round(float(sub["is_collab"].mean() * 100), 2),
            "single_share_pct": round(float(sub["album_type"].eq("Single").mean() * 100), 2),
            "avg_duration_min": round(float(sub["duration_min"].mean()), 2),
            "avg_popularity": round(float(sub["popularity"].mean()), 1),
            "avg_album_size": round(float(sub["total_tracks"].mean()), 1),
        }
    return out


def explicit_by_position_band(entries: pd.DataFrame) -> list:
    band = pd.cut(entries["position"], [0, 10, 20, 30, 40, 50],
                  labels=["1-10", "11-20", "21-30", "31-40", "41-50"])
    g = entries.groupby(band, observed=True).agg(
        entries=("song", "size"),
        explicit_share_pct=("is_explicit", lambda s: s.mean() * 100),
        collaboration_share_pct=("is_collab", lambda s: s.mean() * 100),
    ).round(2)
    return g.reset_index().rename(columns={"position": "position_band"}).to_dict("records")


def monthly_series(entries: pd.DataFrame) -> list:
    g = entries.assign(month=entries["date"].dt.to_period("M").astype(str)).groupby("month").agg(
        entries=("song", "size"),
        explicit_share_pct=("is_explicit", lambda s: s.mean() * 100),
        collaboration_share_pct=("is_collab", lambda s: s.mean() * 100),
        unique_artists=("artists_list", lambda s: len({a for l in s for a in l})),
    ).round(2)
    return g.reset_index().to_dict("records")


def album_size_profile(entries: pd.DataFrame) -> list:
    size = pd.cut(entries["total_tracks"], [0, 1, 9, 14, 200],
                  labels=["1 track (single)", "2-9 tracks", "10-14 tracks", "15+ tracks"])
    g = entries.groupby(size, observed=True).agg(
        entries=("song", "size"),
        share_pct=("song", lambda s: len(s) / len(entries) * 100),
        avg_position=("position", "mean"),
        avg_popularity=("popularity", "mean"),
        explicit_share_pct=("is_explicit", lambda s: s.mean() * 100),
    ).round(2)
    return g.reset_index().rename(columns={"total_tracks": "album_size"}).to_dict("records")


def duration_vs_popularity(entries: pd.DataFrame) -> list:
    pop = pd.cut(entries["popularity"], [0, 80, 85, 90, 95, 100],
                 labels=["<80", "80-84", "85-89", "90-94", "95-100"])
    g = entries.dropna(subset=["popularity"]).groupby(pop, observed=True)["duration_min"].agg(
        ["mean", "median", "size"]).round(2)
    return g.reset_index().rename(columns={"popularity": "popularity_bucket"}).to_dict("records")


def duration_buckets(entries: pd.DataFrame) -> dict:
    buckets = pd.cut(entries["duration_min"], [0, 2.5, 3, 3.5, 4, 10],
                     labels=["<2:30", "2:30-3:00", "3:00-3:30", "3:30-4:00", "4:00+"])
    return (buckets.value_counts(normalize=True).mul(100).round(2)
            .reindex(["<2:30", "2:30-3:00", "3:00-3:30", "3:30-4:00", "4:00+"]).to_dict())


def collaboration_network(entries: pd.DataFrame) -> dict:
    import collections
    import itertools

    edges: collections.Counter = collections.Counter()
    for acts in entries["artists_list"]:
        if len(acts) > 1:                      # a 3-act track adds 3 edges
            for pair in itertools.combinations(sorted(set(acts)), 2):
                edges[pair] += 1

    degree: collections.Counter = collections.Counter()
    for (u, v), w in edges.items():
        degree[u] += w
        degree[v] += w

    return {
        "acts_with_a_collaboration": len(degree),
        "distinct_collaborating_pairs": len(edges),
        "avg_weighted_degree": round(sum(degree.values()) / max(len(degree), 1), 1),
        "most_connected_acts": [{"artist": a, "chart_days": w}
                                for a, w in degree.most_common(10)],
        "top_pairs": [{"artist_a": u, "artist_b": v, "chart_days": w}
                      for (u, v), w in edges.most_common(10)],
    }


def artist_table(entries: pd.DataFrame) -> pd.DataFrame:
    credits = explode_artists(entries)
    table = (credits.groupby("artist_name")
             .agg(appearances=("song", "size"),
                  unique_songs=("song", "nunique"),
                  best_position=("position", "min"),
                  days_on_chart=("date", "nunique"),
                  avg_popularity=("popularity", "mean"),
                  explicit_share=("is_explicit", "mean"),
                  collaboration_share=("is_collab", "mean"),
                  single_share=("album_type", lambda s: (s == "Single").mean()))
             .sort_values("appearances", ascending=False)
             .reset_index())
    table["appearance_share_pct"] = (table["appearances"] / table["appearances"].sum() * 100).round(3)
    for col in ["avg_popularity", "explicit_share", "collaboration_share", "single_share"]:
        table[col] = table[col].round(3)
    return table


def main() -> None:
    OUT.mkdir(exist_ok=True)
    entries = load_clean_data(RAW)
    credits = explode_artists(entries)

    export = entries.copy()
    export["artists_list"] = export["artists_list"].map(lambda a: " | ".join(a))
    export = export.drop(columns=["duration_bucket"])
    export.to_csv(ROOT / "data" / "clean_entries.csv", index=False)

    table = artist_table(entries)
    table.to_csv(ROOT / "data" / "artist_level.csv", index=False)

    kpis = compute_kpis(entries, credits)
    metrics = {
        "validation": validation_report(RAW, entries),
        "kpis": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in kpis.items()},
        "kpi_notes": {
            "Artist Concentration Index": "top-5 artists' share of artist appearances; "
                                          f"Herfindahl on the same shares = {concentration_hhi(credits):.1f}",
            "Content Variety Index": "distinct songs / chart entries",
        },
        "avg_unique_artists_per_day": round(
            float(entries.groupby("date")["artists_list"].apply(
                lambda s: len({a for l in s for a in l})).mean()), 1),
        "avg_artists_per_track": round(float(entries["n_artists"].mean()), 2),
        "avg_chart_tenure_snapshots": round(len(entries) / entries["song"].nunique(), 1),
        "rank_group_profile": rank_group_profile(entries),
        "explicit_by_position_band": explicit_by_position_band(entries),
        "monthly_series": monthly_series(entries),
        "album_size_profile": album_size_profile(entries),
        "duration_vs_popularity": duration_vs_popularity(entries),
        "duration_buckets": duration_buckets(entries),
        "collaboration_network": collaboration_network(entries),
        "top_artists": table.head(15).to_dict("records"),
    }
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2, default=str))

    # UK vs international, once the origin mapping exists
    try:
        from domestic import analyse as domestic_analysis
        metrics["domestic"] = domestic_analysis()
        (OUT / "domestic.json").write_text(json.dumps(metrics["domestic"], indent=2, default=str))
    except Exception as exc:                     # mapping not delivered yet
        print(f"domestic split skipped: {exc}")

    print(json.dumps(metrics["kpis"], indent=2))
    print(json.dumps(metrics["validation"], indent=2, default=str))
    print(f"{len(table)} artists -> data/artist_level.csv")


if __name__ == "__main__":
    main()
