"""
app.py
------
UK Top 50 Playlist - Market Structure, Artist Diversity & Content Analysis
Streamlit dashboard (run with:  streamlit run app.py)

Layout
  Sidebar  : the four user controls (date range, artist, solo/collab, album type)
  Top      : the six KPIs from the project brief
  Tabs     : the five core modules
               1. Artist dominance leaderboard
               2. Collaboration network
               3. Explicit vs clean content
               4. Album type distribution
               5. Track duration insights
"""

import itertools
import sys
from pathlib import Path

import networkx as nx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from data_prep import (DURATION_LABELS, KPI_FORMATS, compute_kpis,
                       explode_artists, load_clean_data, load_country_map)

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "Atlantic_United_Kingdom.csv"
COUNTRY_PATH = Path(__file__).resolve().parents[1] / "data" / "artist_countries.csv"

# One colour palette for the whole app (works on a dark background)
COLORS = {
    "Solo": "#1DB954", "Collaboration": "#F59E0B",
    "Explicit": "#EF4444", "Clean": "#38BDF8",
    "Single": "#A78BFA", "Album": "#1DB954",
}
px.defaults.template = "plotly_dark"

st.set_page_config(page_title="UK Top 50 Market Structure",
                   page_icon="🎧", layout="wide")


# ---------------------------------------------------------------------------
# Data loading (cached so the CSV is cleaned only once per session)
# ---------------------------------------------------------------------------
@st.cache_data
def get_data():
    return load_clean_data(DATA_PATH)


entries = get_data()


def percent_bar(data, x, color, order, title, x_label):
    """100% stacked bar: share of each `color` group within each `x` group."""
    counts = data.groupby([x, color], observed=True).size().reset_index(name="n")
    counts["pct"] = counts["n"] / counts.groupby(x, observed=True)["n"].transform("sum") * 100
    fig = px.bar(counts, x=x, y="pct", color=color, color_discrete_map=COLORS,
                 category_orders={x: order}, text_auto=".0f",
                 labels={x: x_label, "pct": "% of entries", color: ""},
                 title=title)
    fig.update_layout(yaxis_range=[0, 100])
    return fig



# ---------------------------------------------------------------------------
# Sidebar: the four user controls
# ---------------------------------------------------------------------------
st.sidebar.title("Filters")

min_day, max_day = entries["date"].min().date(), entries["date"].max().date()
date_range = st.sidebar.date_input("Date range", value=(min_day, max_day),
                                   min_value=min_day, max_value=max_day)
# while the user is still picking, date_input returns a single date
start, end = (date_range if len(date_range) == 2 else (date_range[0], max_day))

all_artists = sorted(explode_artists(entries)["artist_name"].unique(),
                     key=str.lower)
chosen_artists = st.sidebar.multiselect(
    "Artist", all_artists, placeholder="All artists",
    help="Keeps every chart entry that credits at least one chosen artist.")

track_type = st.sidebar.radio("Solo vs collaboration",
                              ["All", "Solo", "Collaboration"],
                              horizontal=True)

album_types = st.sidebar.multiselect("Album type", ["Album", "Single"],
                                     default=["Album", "Single"])

st.sidebar.caption("Album type: the 78 'compilation' rows are counted as "
                   "Album. Collaborations are split on '&'.")


# ---------------------------------------------------------------------------
# Apply the filters
# ---------------------------------------------------------------------------
mask = entries["date"].dt.date.between(start, end)
mask &= entries["album_type"].isin(album_types)
if track_type != "All":
    mask &= entries["track_type"].eq(track_type)
if chosen_artists:
    chosen = set(chosen_artists)
    mask &= entries["artists_list"].apply(lambda names: bool(chosen & set(names)))

df = entries[mask]
credits = explode_artists(df)

st.title("UK Top 50 Playlist: Market Structure & Artist Diversity")
st.caption(f"Daily Top 50 snapshots · {start:%d %b %Y} to {end:%d %b %Y} · "
           f"{df['date'].nunique()} days · {len(df):,} chart entries")

if df.empty:
    st.warning("No chart entries match these filters. Try widening them.")
    st.stop()


# ---------------------------------------------------------------------------
# The six KPIs from the brief
# ---------------------------------------------------------------------------
kpis = compute_kpis(df, credits)
kpi_help = {
    "Artist Concentration Index": "Herfindahl index over artist appearance shares, 0–10,000. Very low here: the top five acts hold only 15.3% of credits.",
    "Unique Artist Count": "Distinct artists; collaborations split on '&', duo names kept whole",
    "Collaboration Ratio": "Share of entries with two or more artists",
    "Explicit Content Share": "Share of entries flagged explicit",
    "Single vs Album Ratio": "Single entries ÷ album entries",
    "Content Variety Index": "Distinct songs ÷ chart entries (chart freshness)",
}
for col, (name, value) in zip(st.columns(6), kpis.items()):
    shown = "n/a" if value is None else KPI_FORMATS[name].format(value)
    col.metric(name, shown, help=kpi_help[name])

st.divider()

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Artist Dominance", "Collaboration Network", "Explicit vs Clean",
    "Album Type", "Track Duration"])


# ---------------------------------------------------------------------------
# Module 1: Artist dominance leaderboard
# ---------------------------------------------------------------------------
with tab1:
    st.subheader("Artist dominance leaderboard")
    top_n = 15
    board = (credits.groupby("artist_name")
             .agg(appearances=("song", "size"),
                  songs=("song", "nunique"),
                  best_position=("position", "min"),
                  days_on_chart=("date", "nunique"))
             .sort_values("appearances", ascending=False)
             .head(top_n).reset_index())

    left, right = st.columns([3, 2])
    fig = px.bar(board.iloc[::-1], x="appearances", y="artist_name",
                 orientation="h",
                 color_discrete_sequence=[COLORS["Solo"]],
                 labels={"artist_name": "", "appearances": "Chart appearances"},
                 title=f"Top {top_n} artists by total Top 50 appearances")
    fig.update_layout(height=520)
    left.plotly_chart(fig, width="stretch")

    right.dataframe(
        board.rename(columns={"artist_name": "Artist",
                              "appearances": "Appearances",
                              "songs": "Songs", "best_position": "Best rank",
                              "days_on_chart": "Days on chart"}),
        hide_index=True, width="stretch", height=520)

    # Unique artists per day - how diverse is each daily chart?
    daily = credits.groupby("date")["artist_name"].nunique().reset_index(
        name="unique_artists")
    fig = px.line(daily, x="date", y="unique_artists",
                  labels={"date": "", "unique_artists": "Unique artists"},
                  title="Unique artists in the Top 50, per day")
    fig.update_traces(line_color=COLORS["Solo"])
    st.plotly_chart(fig, width="stretch")

    # --- domestic vs international share -----------------------------------
    # The playlist feed has no country field: this uses a separate researched
    # artist-origin mapping and disappears if that file is not present.
    origin_map = load_country_map(COUNTRY_PATH)
    if not origin_map.empty:
        st.divider()
        st.subheader("UK-domestic vs international artists")
        st.caption(
            "Artist origin is not a field in the playlist data. This split uses "
            "`data/artist_countries.csv`, a researched mapping of every credited "
            "act to its country, so treat it as derived evidence, not as a chart field."
        )
        tagged = credits.merge(origin_map, left_on="artist_name",
                               right_on="artist", how="left")
        tagged["origin"] = tagged["origin"].fillna("Unknown")
        shares = (tagged["origin"].value_counts(normalize=True).mul(100)
                  .rename("share_pct").reset_index()
                  .rename(columns={"index": "origin"}))
        left, right = st.columns([2, 3])
        fig = px.pie(shares, names="origin", values="share_pct", hole=0.55,
                     color="origin",
                     color_discrete_map={"UK": COLORS["Explicit"] if False else "#1DB954",
                                         "International": "#A78BFA",
                                         "Unknown": "#6B7280"},
                     title="Share of artist appearances")
        left.plotly_chart(fig, width="stretch")

        daily_origin = (tagged.assign(is_uk=tagged["origin"].eq("UK"))
                        .groupby("date")["is_uk"].mean().mul(100)
                        .reset_index(name="uk_share_pct"))
        fig = px.line(daily_origin, x="date", y="uk_share_pct",
                      labels={"date": "", "uk_share_pct": "UK share of appearances (%)"},
                      title="UK share of artist appearances, per day")
        fig.update_traces(line_color=COLORS["Solo"])
        right.plotly_chart(fig, width="stretch")

        uk_top = (tagged[tagged["origin"].eq("UK")].groupby("artist_name").size()
                  .sort_values(ascending=False).head(10).reset_index(name="appearances"))
        intl_top = (tagged[tagged["origin"].eq("International")].groupby("artist_name").size()
                    .sort_values(ascending=False).head(10).reset_index(name="appearances"))
        c1, c2 = st.columns(2)
        c1.markdown("**Most visible UK acts**")
        c1.dataframe(uk_top.rename(columns={"artist_name": "Artist",
                                            "appearances": "Appearances"}),
                     hide_index=True, width="stretch")
        c2.markdown("**Most visible international acts**")
        c2.dataframe(intl_top.rename(columns={"artist_name": "Artist",
                                              "appearances": "Appearances"}),
                     hide_index=True, width="stretch")


# ---------------------------------------------------------------------------
# Module 2: Collaboration network (solo vs collab)
# ---------------------------------------------------------------------------
with tab2:
    st.subheader("Collaboration structure")

    left, right = st.columns(2)
    split = df["track_type"].value_counts().reset_index()
    fig = px.pie(split, names="track_type", values="count", hole=0.5,
                 color="track_type", color_discrete_map=COLORS,
                 title="Solo vs collaboration entries")
    left.plotly_chart(fig, width="stretch")

    fig = percent_bar(df, "rank_group", "track_type", ["Top 10", "11-50"],
                      "Solo vs collaboration by rank group", "Rank group")
    right.plotly_chart(fig, width="stretch")

    # Build the network: one node per artist, one edge per pair of artists
    # credited on the same song. Edge weight = number of chart entries.
    collab_rows = df[df["is_collab"]]
    graph = nx.Graph()
    for names in collab_rows["artists_list"]:
        for a, b in itertools.combinations(names, 2):
            w = graph.get_edge_data(a, b, {"weight": 0})["weight"]
            graph.add_edge(a, b, weight=w + 1)

    if graph.number_of_nodes() == 0:
        st.info("No collaborations in the current selection.")
    else:
        appearances = credits["artist_name"].value_counts()
        pos = nx.spring_layout(graph, k=0.6, seed=42)   # fixed seed = stable layout

        edge_x, edge_y = [], []
        for a, b in graph.edges():
            edge_x += [pos[a][0], pos[b][0], None]
            edge_y += [pos[a][1], pos[b][1], None]

        nodes = list(graph.nodes())
        sizes = [appearances.get(n, 1) for n in nodes]
        max_size = max(sizes)
        # label only the 25 biggest nodes so the graph stays readable;
        # every node still shows its name on hover
        label_cut = sorted(sizes, reverse=True)[min(24, len(sizes) - 1)]
        labels = [n if s >= label_cut else "" for n, s in zip(nodes, sizes)]
        fig = go.Figure([
            go.Scatter(x=edge_x, y=edge_y, mode="lines", hoverinfo="none",
                       line=dict(width=0.8, color="#64748B")),
            go.Scatter(
                x=[pos[n][0] for n in nodes], y=[pos[n][1] for n in nodes],
                mode="markers+text", text=labels, textposition="top center",
                textfont=dict(size=9),
                marker=dict(size=[8 + 32 * s / max_size for s in sizes],
                            color=COLORS["Collaboration"],
                            line=dict(width=1, color="#0E1117")),
                hovertext=[f"{n}<br>{appearances.get(n, 0)} appearances<br>"
                           f"{graph.degree(n)} collaborators" for n in nodes],
                hoverinfo="text"),
        ])
        fig.update_layout(title="Artist collaboration network "
                                "(node size = chart appearances)",
                          showlegend=False, height=650,
                          xaxis=dict(visible=False), yaxis=dict(visible=False))
        st.plotly_chart(fig, width="stretch")
        st.caption(f"Average collaborators per song: "
                   f"{df['n_artists'].mean():.2f} artists per chart entry.")


# ---------------------------------------------------------------------------
# Module 3: Explicit vs clean content
# ---------------------------------------------------------------------------
with tab3:
    st.subheader("Explicit vs clean content")
    df_e = df.assign(content=df["is_explicit"].map({True: "Explicit",
                                                    False: "Clean"}))

    left, right = st.columns(2)
    share = df_e["content"].value_counts().reset_index()
    fig = px.pie(share, names="content", values="count", hole=0.5,
                 color="content", color_discrete_map=COLORS,
                 title="Share of chart entries")
    left.plotly_chart(fig, width="stretch")

    # explicit share in bands of 10 positions
    df_e["position_band"] = ((df_e["position"] - 1) // 10 * 10 + 1).astype(str) \
        + "-" + ((df_e["position"] - 1) // 10 * 10 + 10).astype(str)
    fig = percent_bar(df_e, "position_band", "content",
                      ["1-10", "11-20", "21-30", "31-40", "41-50"],
                      "Explicit content by chart position", "Chart position")
    right.plotly_chart(fig, width="stretch")

    monthly = (df_e.set_index("date").resample("MS")["is_explicit"].mean()
               .mul(100).reset_index(name="explicit_pct"))
    fig = px.line(monthly, x="date", y="explicit_pct", markers=True,
                  labels={"date": "", "explicit_pct": "% explicit"},
                  title="Explicit share by month")
    fig.update_traces(line_color=COLORS["Explicit"])
    st.plotly_chart(fig, width="stretch")


# ---------------------------------------------------------------------------
# Module 4: Album type distribution
# ---------------------------------------------------------------------------
with tab4:
    st.subheader("Album type distribution")

    left, right = st.columns(2)
    types = df["album_type"].value_counts().reset_index()
    fig = px.pie(types, names="album_type", values="count", hole=0.5,
                 color="album_type", color_discrete_map=COLORS,
                 title="Single vs album entries")
    left.plotly_chart(fig, width="stretch")

    fig = percent_bar(df, "rank_group", "album_type", ["Top 10", "11-50"],
                      "Release format by rank group", "Rank group")
    right.plotly_chart(fig, width="stretch")

    # album size (total_tracks) vs playlist inclusion
    sizes = pd.cut(df["total_tracks"], bins=[0, 1, 5, 12, 20, 200],
                   labels=["1 (single)", "2-5 (EP)", "6-12", "13-20", "21+"])
    size_counts = sizes.value_counts().sort_index().reset_index()
    size_counts.columns = ["release_size", "entries"]
    fig = px.bar(size_counts, x="release_size", y="entries",
                 color_discrete_sequence=[COLORS["Single"]],
                 labels={"release_size": "Tracks on the release",
                         "entries": "Chart entries"},
                 title="Album size (total tracks) vs playlist inclusion")
    st.plotly_chart(fig, width="stretch")


# ---------------------------------------------------------------------------
# Module 5: Track duration insights
# ---------------------------------------------------------------------------
with tab5:
    st.subheader("Track duration insights")

    left, right = st.columns(2)
    fig = px.histogram(df, x="duration_min", nbins=40,
                       color_discrete_sequence=[COLORS["Clean"]],
                       labels={"duration_min": "Duration (minutes)"},
                       title="Duration distribution of chart entries")
    fig.update_layout(yaxis_title="Chart entries")
    left.plotly_chart(fig, width="stretch")

    bucket = (df["duration_bucket"].value_counts()
              .reindex(DURATION_LABELS).reset_index())
    bucket.columns = ["bucket", "entries"]
    fig = px.bar(bucket, x="bucket", y="entries",
                 color_discrete_sequence=[COLORS["Clean"]],
                 labels={"bucket": "", "entries": "Chart entries"},
                 title="Short-form vs long-form tracks")
    right.plotly_chart(fig, width="stretch")

    # duration vs popularity: popularity score by duration bucket
    fig = px.box(df.dropna(subset=["popularity"]), x="duration_bucket",
                 y="popularity", color="track_type",
                 color_discrete_map=COLORS,
                 category_orders={"duration_bucket": DURATION_LABELS},
                 labels={"duration_bucket": "", "popularity": "Popularity score",
                         "track_type": ""},
                 title="Popularity score by duration bucket")
    st.plotly_chart(fig, width="stretch")


st.caption("Data: Atlantic Recording Corporation, UK Top 50 playlist, daily "
           "snapshots 18 May 2024 to 27 Nov 2025. Cleaning steps in data_prep.py.")
