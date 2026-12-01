"""
UK Top 50 Playlist - data validation, standardisation and KPI computation.

Canonical numbers for the paper, the dashboard and the executive summary.
Run: python src/analysis.py
Outputs: data/clean_entries.csv, data/artist_level.csv, reports/metrics.json
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "Atlantic_United_Kingdom.csv"

# Acts whose own name contains "&": must not be split as collaborations.
PROTECTED_ACTS = [
    "Chase & Status",
    "Earth, Wind & Fire",
    "Richy Mitch & The Coal Miners",
]
# Spelling variants of the same act
ALIASES = {
    "The Lightning Seeds": "Lightning Seeds",
    "Charli XCX": "Charli xcx",
    "¥$": "¥$ (Kanye West & Ty Dolla $ign)",
}
# Credits that are not artists
NON_ARTIST_TOKENS = {"sped up + slowed"}


def standardise_artist(value: str) -> list[str]:
    """Return the list of acts credited on one row."""
    s = re.sub(r"\s+", " ", str(value)).strip()
    placeholders: dict[str, str] = {}
    for i, act in enumerate(PROTECTED_ACTS):
        if act.lower() in s.lower():
            ph = f"@@{i}@@"
            placeholders[ph] = act
            s = re.sub(re.escape(act), ph, s, flags=re.IGNORECASE)
    parts = [p.strip() for p in s.split("&")]
    acts = []
    for p in parts:
        p = placeholders.get(p, p).strip(" ,")
        if not p or p.lower() in NON_ARTIST_TOKENS:
            continue
        acts.append(ALIASES.get(p, p))
    # de-duplicate while keeping order ("Lightning Seeds & The Lightning Seeds")
    seen, out = set(), []
    for a in acts:
        if a.lower() not in seen:
            seen.add(a.lower())
            out.append(a)
    return out

# ---------------------------------------------------------------- validation
def load_and_validate() -> tuple[pd.DataFrame, dict]:
    df = pd.read_csv(RAW)
    log: dict = {"raw_rows": int(len(df))}

    # dates arrive as dd-mm-yyyy
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
    log["bad_dates"] = int(df["date"].isna().sum())
    df = df.dropna(subset=["date"])

    # one snapshot per day is expected; a handful of days carry 100 rows
    log["duplicate_snapshot_rows"] = int(df.duplicated(subset=["date", "position"]).sum())
    df = df.drop_duplicates(subset=["date", "position"], keep="first")

    # keep positions 1-50 only
    log["outside_top50_rows"] = int((~df["position"].between(1, 50)).sum())
    df = df[df["position"].between(1, 50)]

    df["song"] = df["song"].str.strip()
    df["album_type"] = df["album_type"].str.strip().str.lower()
    # 78 compilation rows: multi-track releases, folded into "album" for the
    # single-vs-album ratio and disclosed in the paper
    df["album_type"] = df["album_type"].replace({"compilation": "album"})
    log["compilation_rows_folded"] = int(
        df["album_type"].eq("album").sum() - df["album_type"].eq("album").sum()
    )

    # artist standardisation: split collaborations on "&", protected acts kept whole
    raw_artists = df["artist"]
    df["artist_credit"] = df["artist"].map(standardise_artist)
    df["artist"] = df["artist_credit"].map(lambda a: " & ".join(a))
    df["n_artists"] = df["artist_credit"].map(len)
    df["is_collab"] = df["n_artists"] > 1
    log["artist_strings_standardised"] = int(raw_artists.ne(df["artist"]).sum())

    df["duration_min"] = df["duration_ms"] / 60000.0
    df["rank_group"] = np.where(df["position"] <= 10, "Top 10", "Top 11-50")

    log["clean_rows"] = int(len(df))
    log["dates"] = int(df["date"].nunique())
    log["date_min"] = df["date"].min().strftime("%Y-%m-%d")
    log["date_max"] = df["date"].max().strftime("%Y-%m-%d")
    log["missing_values"] = int(df.drop(columns=["album_cover_url"]).isna().sum().sum())
    log["songs"] = int(df["song"].nunique())
    df = df.sort_values(["date", "position"]).reset_index(drop=True)
    return df, log


def explode_artists(df: pd.DataFrame) -> pd.DataFrame:
    """One row per (chart entry, credited act)."""
    ex = df.explode("artist_credit").rename(columns={"artist_credit": "artist_name"})
    return ex[ex["artist_name"].notna()]


# ---------------------------------------------------------------- KPI set
def compute_kpis(df: pd.DataFrame) -> dict:
    ex = explode_artists(df)
    total_entries = len(df)
    appearances = ex.groupby("artist_name").size().sort_values(ascending=False)
    unique_artists = int(appearances.size)

    # Artist Concentration Index: Herfindahl-Hirschman over artist appearance
    # shares (0-10000; higher = more concentrated)
    shares = appearances / appearances.sum()
    aci = float((shares ** 2).sum() * 10000)
    top5_share = float(appearances.head(5).sum() / appearances.sum() * 100)
    top10_share = float(appearances.head(10).sum() / appearances.sum() * 100)

    per_day_unique = ex.groupby("date")["artist_name"].nunique()
    diversity_score = float((per_day_unique / 50).mean())  # unique artists per day / slots

    collab_ratio = float(df["is_collab"].mean() * 100)
    avg_collaborators = float(df["n_artists"].mean())
    explicit_share = float(df["is_explicit"].mean() * 100)
    album_rows = df["album_type"].eq("album")
    single_rows = df["album_type"].eq("single")
    single_ratio = float(single_rows.sum() / total_entries * 100)
    album_ratio = float(album_rows.sum() / total_entries * 100)

    # Content Variety Index: distinct songs / playlist slots (turnover)
    cvi = float(df["song"].nunique() / total_entries)
    # how many distinct tracks occupy the average daily chart
    avg_daily_unique_songs = float(df.groupby("date")["song"].nunique().mean())

    return {
        "total_entries": total_entries,
        "snapshots": int(df["date"].nunique()),
        "unique_songs": int(df["song"].nunique()),
        "unique_artists": unique_artists,
        "artist_concentration_index_hhi": round(aci, 1),
        "top5_artist_share_pct": round(top5_share, 2),
        "top10_artist_share_pct": round(top10_share, 2),
        "diversity_score_unique_artists_per_slot": round(diversity_score, 3),
        "avg_unique_artists_per_day": round(float(per_day_unique.mean()), 1),
        "collaboration_ratio_pct": round(collab_ratio, 2),
        "avg_collaborators_per_track": round(avg_collaborators, 3),
        "explicit_share_pct": round(explicit_share, 2),
        "single_share_pct": round(single_ratio, 2),
        "album_share_pct": round(album_ratio, 2),
        "single_vs_album_ratio": round(single_rows.sum() / max(album_rows.sum(), 1), 3),
        "content_variety_index": round(cvi, 3),
        "avg_daily_unique_songs": round(avg_daily_unique_songs, 1),
    }


def rank_groups(df: pd.DataFrame) -> dict:
    out = {}
    for grp, sub in df.groupby("rank_group"):
        out[grp] = {
            "entries": int(len(sub)),
            "explicit_share_pct": round(float(sub["is_explicit"].mean() * 100), 2),
            "collab_share_pct": round(float(sub["is_collab"].mean() * 100), 2),
            "single_share_pct": round(float(sub["album_type"].eq("single").mean() * 100), 2),
            "avg_duration_min": round(float(sub["duration_min"].mean()), 2),
            "avg_popularity": round(float(sub["popularity"].mean()), 1),
            "avg_album_size": round(float(sub["total_tracks"].mean()), 1),
        }
    return out


def load_clean() -> pd.DataFrame:
    """Read the standardised entries back, restoring the artist list column."""
    df = pd.read_csv(ROOT / "data" / "clean_entries.csv", parse_dates=["date"])
    df["artist_credit"] = df["artist_credit"].str.split(" \\| ")
    return df


def album_size_profile(df: pd.DataFrame) -> dict:
    size = pd.cut(df["total_tracks"], [0, 1, 9, 14, 200],
                  labels=["1 track (single)", "2-9 tracks", "10-14 tracks", "15+ tracks"])
    g = df.groupby(size, observed=True).agg(
        entries=("song", "size"),
        share_pct=("song", lambda s: len(s) / len(df) * 100),
        avg_position=("position", "mean"),
        avg_popularity=("popularity", "mean"),
        explicit_share_pct=("is_explicit", lambda s: s.mean() * 100),
    ).round(2)
    return g.reset_index().rename(columns={"total_tracks": "album_size"}).to_dict("records")


def duration_vs_popularity(df: pd.DataFrame) -> dict:
    pop = pd.cut(df["popularity"], [0, 80, 85, 90, 95, 100],
                 labels=["<80", "80-84", "85-89", "90-94", "95-100"])
    g = df.groupby(pop, observed=True)["duration_min"].agg(["mean", "median", "size"]).round(2)
    return g.reset_index().rename(columns={"popularity": "popularity_bucket"}).to_dict("records")


def collaboration_network(df: pd.DataFrame) -> dict:
    import collections
    import itertools
    edges: collections.Counter = collections.Counter()
    for acts in df["artist_credit"]:
        if isinstance(acts, list) and len(acts) > 1:
            # network is built on pairs, so a 3-act track contributes 3 edges
            for pair in itertools.combinations(sorted(set(acts)), 2):
                edges[pair] += 1
    degree: collections.Counter = collections.Counter()
    for (u, v), w in edges.items():
        degree[u] += w
        degree[v] += w
    top_pairs = [
        {"artist_a": u, "artist_b": v, "track_days": w}
        for (u, v), w in edges.most_common(12)
    ]
    return {
        "acts_with_a_collaboration": len(degree),
        "distinct_pairs": len(edges),
        "avg_collaboration_degree": round(sum(degree.values()) / max(len(degree), 1), 2),
        "most_connected_acts": degree.most_common(10),
        "top_pairs": top_pairs,
    }


def main() -> None:
    df, log = load_and_validate()
    export = df.copy()
    export["artist_credit"] = export["artist_credit"].map(lambda a: " | ".join(a))
    export.to_csv(ROOT / "data" / "clean_entries.csv", index=False)

    ex = explode_artists(df)
    artist_level = (
        ex.groupby("artist_name")
        .agg(
            appearances=("song", "size"),
            unique_songs=("song", "nunique"),
            best_position=("position", "min"),
            days_on_chart=("date", "nunique"),
            avg_popularity=("popularity", "mean"),
            explicit_share=("is_explicit", "mean"),
            collab_share=("is_collab", "mean"),
            single_share=("album_type", lambda s: (s == "single").mean()),
        )
        .sort_values("appearances", ascending=False)
        .reset_index()
    )
    artist_level["appearance_share_pct"] = (
        artist_level["appearances"] / artist_level["appearances"].sum() * 100
    ).round(3)
    for c in ["avg_popularity", "explicit_share", "collab_share", "single_share"]:
        artist_level[c] = artist_level[c].round(3)
    artist_level.to_csv(ROOT / "data" / "artist_level.csv", index=False)

    metrics = {
        "validation": log,
        "kpis": compute_kpis(df),
        "rank_groups": rank_groups(df),
        "top_artists": artist_level.head(15).to_dict("records"),
        "album_size_profile": album_size_profile(df),
        "duration_vs_popularity": duration_vs_popularity(df),
        "collaboration_network": collaboration_network(df),
        "duration_buckets": (
            pd.cut(df["duration_min"], [0, 2.5, 3, 3.5, 4, 10],
                   labels=["<2:30", "2:30-3:00", "3:00-3:30", "3:30-4:00", "4:00+"])
            .value_counts(normalize=True).mul(100).round(2).to_dict()
        ),
    }
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "metrics.json").write_text(json.dumps(metrics, indent=2, default=str))
    print(json.dumps(metrics["kpis"], indent=2))
    print(json.dumps(metrics["validation"], indent=2))
    print(json.dumps(metrics["rank_groups"], indent=2))
    print(json.dumps(metrics["duration_buckets"], indent=2))
    print(artist_level.head(15).to_string(index=False))


if __name__ == "__main__":
    main()
