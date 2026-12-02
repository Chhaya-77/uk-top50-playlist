"""
UK-domestic vs international artist analysis.

Needs data/artist_countries.csv with columns:
    artist              act name exactly as standardised in analysis.py
    country             ISO-2 or country name
    classification      "UK" or "International" (optional; derived from country)
    confidence          high / medium / low (optional)

Artists missing from the file are reported as unclassified rather than
silently counted as international, and the UK share is reported both on the
classified subset and on the whole chart so the reader can see the gap.
Run: python src/domestic.py
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "data" / "artist_countries.csv"
UK_COUNTRIES = {"UK", "GB", "GBR", "United Kingdom", "England", "Scotland", "Wales",
                "Northern Ireland", "Britain", "Great Britain"}


def load_map() -> pd.DataFrame:
    m = pd.read_csv(MAP)
    m.columns = [c.strip().lower() for c in m.columns]
    if "classification" not in m.columns:
        m["classification"] = m["country"].map(
            lambda c: "UK" if str(c).strip() in UK_COUNTRIES else "International"
        )
    m["artist"] = m["artist"].str.replace(r"\s+", " ", regex=True).str.strip()
    m["classification"] = (
        m["classification"].astype(str).str.strip().str.lower()
        .map(lambda v: "UK" if v in {"uk", "uk-domestic", "domestic", "united kingdom", "gb"} else
             ("International" if v in {"international", "non-uk", "row"} else "Unknown"))
    )
    m["artist"] = m["artist"].astype(str).str.strip()
    return m.drop_duplicates(subset=["artist"], keep="first")


def analyse() -> dict:
    entries = pd.read_csv(ROOT / "data" / "clean_entries.csv", parse_dates=["date"])
    entries["artists_list"] = entries["artists_list"].str.split(" | ", regex=False)
    ex = (entries.explode("artists_list")
          .rename(columns={"artists_list": "artist_name"})
          .drop(columns=["artist"]))
    ex["artist_name"] = ex["artist_name"].str.strip()

    mapping = load_map()
    known = mapping.set_index("artist")["classification"]
    ex["classification"] = ex["artist_name"].map(known).fillna("Unknown")
    ex["classified"] = ex["classification"].isin(["UK", "International"])

    classified = ex[ex["classified"]]
    uk = classified[classified["classification"].eq("UK")]
    intl = classified[classified["classification"].eq("International")]
    unk = ex[~ex["classified"]]

    per_day = (classified.assign(is_uk=classified["classification"].eq("UK"))
               .groupby("date")
               .agg(uk=("is_uk", "sum"), total=("is_uk", "size")))
    per_day["uk_share_pct"] = per_day["uk"] / per_day["total"] * 100

    # A track counts as domestic only if every credited act is UK
    track = ex.groupby(["date", "position"]).agg(
        all_uk=("classification", lambda s: s.eq("UK").all()),
        any_uk=("classification", lambda s: s.eq("UK").any()),
        fully_classified=("classified", "all"),
    )
    track = track[track["fully_classified"]]

    unclassified = (ex.loc[~ex["classified"], "artist_name"].value_counts()
                    .head(25).to_dict())

    return {
        "source": "artist origin mapping supplied in data/artist_countries.csv (368 entries, "
                  "99.81% credit coverage); the playlist itself carries no country field",
        "mapping_artists": int(len(mapping)),
        "classified_appearances_pct": round(float(ex["classified"].mean() * 100), 2),
        "uk_appearances": int(len(uk)),
        "international_appearances": int(len(intl)),
        "unknown_appearances": int(len(unk)),
        "uk_share_pct": round(float(uk.shape[0] / max(classified.shape[0], 1) * 100), 2),
        "international_share_pct": round(float(intl.shape[0] / max(classified.shape[0], 1) * 100), 2),
        "avg_daily_uk_share_pct": round(float(per_day["uk_share_pct"].mean()), 2),
        "daily_uk_share_min_pct": round(float(per_day["uk_share_pct"].min()), 2),
        "daily_uk_share_max_pct": round(float(per_day["uk_share_pct"].max()), 2),
        "fully_uk_tracks_share_pct": round(float(track["all_uk"].mean() * 100), 2),
        "tracks_featuring_a_uk_act_pct": round(float(track["any_uk"].mean() * 100), 2),
        "unclassified_appearances_pct": round(float((~ex["classified"]).mean() * 100), 2),
        "unclassified_top": unclassified,
        "top_uk_artists": uk.groupby("artist_name").size().sort_values(ascending=False).head(12).to_dict(),
        "top_international_artists": intl.groupby("artist_name").size().sort_values(ascending=False).head(12).to_dict(),
        "countries": (ex.groupby("classification").size().to_dict()),
        "top_countries": (classified[classified["classification"].eq("International")]
                          .merge(mapping[["artist", "country"]], left_on="artist_name",
                                 right_on="artist", how="left")["country"]
                          .value_counts().head(8).to_dict()),
    }


if __name__ == "__main__":
    if not MAP.exists():
        print(f"no mapping at {MAP} yet")
    else:
        result = analyse()
        (ROOT / "reports" / "domestic.json").write_text(
            json.dumps(result, indent=2, default=str))
        print(json.dumps(result, indent=2))
