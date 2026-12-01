"""
data_prep.py
------------
Cleaning, normalisation and KPI helpers for the UK Top 50 playlist dataset.

Everything the dashboard needs from the raw CSV lives here, so the same
steps can be reused in a notebook or a report:

    from data_prep import load_clean_data, explode_artists, compute_kpis
    entries = load_clean_data("data/Atlantic_United_Kingdom.csv")
    credits = explode_artists(entries)
    kpis    = compute_kpis(entries, credits)

Two tables come out of the cleaning step:

* entries  - one row per chart entry (one song on one day), 50 per day
* credits  - one row per artist per entry (collaborations split on "&")
"""

import re
import unicodedata

import pandas as pd


# Artist spellings that appear in more than one form in the raw data.
# Keys are the raw spelling, values the name we keep.
ARTIST_ALIASES = {
    "Charli XCX": "Charli xcx",
    "The Lightning Seeds": "Lightning Seeds",
}

# Acts whose own name contains "&". Splitting them on "&" would invent a
# collaboration that does not exist, so they are kept whole.
PROTECTED_ACTS = [
    "Chase & Status",
    "Earth, Wind & Fire",
    "Richy Mitch & The Coal Miners",
    "Baddiel, Skinner & Lightning Seeds",
    'Bobby "Boris" Pickett & The Crypt-Kickers',
]

# Credits that are not artists (a remix tag that slipped into the artist field)
NON_ARTIST_CREDITS = {"sped up + slowed"}

# Rank groups used in the brief ("Top 10" vs the rest of the Top 50).
RANK_GROUPS = [(1, 10, "Top 10"), (11, 50, "11-50")]

# Duration buckets in minutes (short-form vs long-form tracks).
DURATION_BINS = [0, 2.5, 3.5, 4.5, float("inf")]
DURATION_LABELS = ["Short (<2:30)", "Standard (2:30-3:30)",
                   "Long (3:30-4:30)", "Very long (>4:30)"]


# ---------------------------------------------------------------------------
# 1. Cleaning
# ---------------------------------------------------------------------------

def normalize_artist(name: str) -> str:
    """Tidy one artist name: unicode form, whitespace, known aliases."""
    name = unicodedata.normalize("NFC", str(name))
    name = re.sub(r"\s+", " ", name).strip()
    return ARTIST_ALIASES.get(name, name)


def split_artists(artist_field: str) -> list:
    """Split a credit like 'Chase & Status & Stormzy' into individual artists.

    Collaborations are split on "&", while compound band names listed in
    PROTECTED_ACTS (e.g. "Chase & Status", "Earth, Wind & Fire") remain whole.
    """
    text = str(artist_field)
    protected = {}
    for i, act in enumerate(PROTECTED_ACTS):
        token = f"@@{i}@@"
        if act.lower() in text.lower():
            protected[token] = act
            text = re.sub(re.escape(act), token, text, flags=re.IGNORECASE)

    parts = [normalize_artist(p) for p in text.split("&")]
    # drop empties and keep the first occurrence of each name
    seen, result = set(), []
    for p in parts:
        p = protected.get(p, p).strip(" ,")
        if not p or p.lower() in NON_ARTIST_CREDITS:
            continue
        if p not in seen:
            seen.add(p)
            result.append(p)
    return result


def load_clean_data(csv_path: str) -> pd.DataFrame:
    """Load the raw CSV and return the cleaned table of chart entries."""
    df = pd.read_csv(csv_path)

    # --- dates: the file uses day-month-year (e.g. 18-05-2024)
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y")

    # --- duplicate snapshot: 01-03-2025 holds two full Top 50 captures
    # (100 rows). We keep the first capture: the first 50 rows of that day
    # in file order, i.e. the first occurrence of each position.
    df = df.drop_duplicates(subset=["date", "position"], keep="first")

    # --- text columns
    df["song"] = df["song"].astype(str).str.strip()
    df["artist"] = df["artist"].apply(
        lambda a: " & ".join(split_artists(a)))

    # --- album type: 'album' / 'single' plus 78 stray 'compilation' rows.
    # A compilation is a multi-track release, so we group it with albums
    # and keep a flag in case anyone wants to look at it separately.
    df["album_type"] = df["album_type"].str.strip().str.lower()
    df["is_compilation"] = df["album_type"].eq("compilation")
    df["album_type"] = df["album_type"].replace({"compilation": "album"})
    df["album_type"] = df["album_type"].str.title()          # Album / Single

    # --- explicit flag arrives as TRUE/FALSE; make sure it is boolean
    df["is_explicit"] = df["is_explicit"].astype(str).str.upper().eq("TRUE")

    # --- popularity of 0 is an API glitch (136 rows), treat as missing
    df["popularity"] = df["popularity"].where(df["popularity"] > 0)

    # --- derived columns used throughout the app
    df["artists_list"] = df["artist"].apply(split_artists)
    df["n_artists"] = df["artists_list"].str.len()
    df["is_collab"] = df["n_artists"] > 1
    df["track_type"] = df["is_collab"].map({True: "Collaboration",
                                            False: "Solo"})
    df["duration_min"] = df["duration_ms"] / 60_000
    df["duration_bucket"] = pd.cut(df["duration_min"], bins=DURATION_BINS,
                                   labels=DURATION_LABELS, right=False)
    df["rank_group"] = df["position"].apply(rank_group)

    return df.sort_values(["date", "position"]).reset_index(drop=True)


def rank_group(position: int) -> str:
    for low, high, label in RANK_GROUPS:
        if low <= position <= high:
            return label
    return "Other"


def explode_artists(entries: pd.DataFrame) -> pd.DataFrame:
    """One row per (entry, artist) - used for artist-level counts."""
    credits = entries.explode("artists_list").rename(
        columns={"artists_list": "artist_name"})
    return credits.drop(columns=["artist"])


def load_country_map(csv_path) -> pd.DataFrame:
    """Artist -> country of origin, normalised to UK / International.

    The playlist feed carries no country field, so this mapping is a separate
    researched artefact (data/artist_countries.csv); it is optional and the
    app degrades gracefully when the file is absent.
    """
    try:
        m = pd.read_csv(csv_path)
    except FileNotFoundError:
        return pd.DataFrame(columns=["artist", "country", "origin"])
    m.columns = [c.strip().lower() for c in m.columns]
    m["artist"] = m["artist"].astype(str).str.strip()
    raw = m["classification"].astype(str).str.strip().str.lower()
    m["origin"] = raw.map(lambda v: "UK"
                          if v in {"uk", "uk-domestic", "domestic", "united kingdom"}
                          else ("International" if v.startswith("int") or v in {"non-uk", "row"}
                                else "Unknown"))
    return m[["artist", "country", "origin"]].drop_duplicates(subset=["artist"])


def validation_report(csv_path: str, entries: pd.DataFrame) -> dict:
    """Small summary of what the cleaning step changed (shown in the app)."""
    raw = pd.read_csv(csv_path)
    per_day = entries.groupby("date").size()
    return {
        "raw_rows": len(raw),
        "clean_rows": len(entries),
        "days": entries["date"].nunique(),
        "first_day": entries["date"].min().date(),
        "last_day": entries["date"].max().date(),
        "days_with_50_entries": int((per_day == 50).sum()),
        "compilation_rows": int(entries["is_compilation"].sum()),
        "missing_popularity": int(entries["popularity"].isna().sum()),
    }


# ---------------------------------------------------------------------------
# 2. The six KPIs from the brief
# ---------------------------------------------------------------------------

def compute_kpis(entries: pd.DataFrame, credits: pd.DataFrame) -> dict:
    """Return the six brief KPIs for whatever slice of data is passed in.

    Artist Concentration Index - Herfindahl index over artist appearance shares
                                 (0-10,000, higher = more concentrated); the
                                 brief's "Top 5 artists share" is shown alongside
                                 it in the dashboard tooltip
    Unique Artist Count        - number of distinct individual artists
    Collaboration Ratio        - share of entries with 2+ credited artists
    Explicit Content Share     - share of entries flagged explicit
    Single vs Album Ratio      - single entries divided by album entries
    Content Variety Index      - distinct songs / playlist entries
                                 (how much of the chart is fresh vs recurring)
    """
    n_entries = len(entries)
    if n_entries == 0:
        return {k: None for k in KPI_FORMATS}

    artist_counts = credits["artist_name"].value_counts()
    singles = (entries["album_type"] == "Single").sum()
    albums = (entries["album_type"] == "Album").sum()

    return {
        "Artist Concentration Index":
            float(((artist_counts / artist_counts.sum()) ** 2).sum() * 10000),
        "Unique Artist Count": artist_counts.size,
        "Collaboration Ratio": entries["is_collab"].mean(),
        "Explicit Content Share": entries["is_explicit"].mean(),
        "Single vs Album Ratio": singles / albums if albums else None,
        "Content Variety Index": entries["song"].nunique() / n_entries,
    }


def concentration_hhi(credits: pd.DataFrame) -> float:
    """Herfindahl-Hirschman index over artist appearance shares (0-10000)."""
    counts = credits["artist_name"].value_counts()
    if counts.empty:
        return float("nan")
    shares = counts / counts.sum()
    return float((shares ** 2).sum() * 10000)


# How each KPI is displayed in the app
KPI_FORMATS = {
    "Artist Concentration Index": "{:,.1f}",
    "Unique Artist Count": "{:,.0f}",
    "Collaboration Ratio": "{:.1%}",
    "Explicit Content Share": "{:.1%}",
    "Single vs Album Ratio": "{:.2f}",
    "Content Variety Index": "{:.3f}",
}


if __name__ == "__main__":
    # Quick check: python data_prep.py
    path = "data/Atlantic_United_Kingdom.csv"
    e = load_clean_data(path)
    c = explode_artists(e)
    print(validation_report(path, e))
    for name, value in compute_kpis(e, c).items():
        print(f"{name:28s} {KPI_FORMATS[name].format(value)}")
