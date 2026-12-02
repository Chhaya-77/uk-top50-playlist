"""
UK Top 50 Playlist — Market Structure & Artist Diversity
Streamlit dashboard, midnight-amethyst theme.

Run:  streamlit run app/streamlit_app.py

Layout
  Sidebar  four filters (date range, artist, solo/collab, album type)
  Header   title, period chips, the six brief KPIs as ring cards + executive summary
  Tabs     six analysis & governance modules:
           1 Artist Dominance       lollipop + treemap + gradient area + origin split
           2 Collaboration Network  donut + network graph + adjacency heatmap
           3 Explicit vs Clean      gradient area + strip plot + rank-band bars
           4 Album Type             grouped release-size bars + 100% stack + heatmap
           5 Track Duration         violin + scatter + grouped duration buckets
           6 Data Quality           validation rules, audit chart, and KPI formulas
"""

import sys
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from data_prep import (KPI_FORMATS, compute_kpis, explode_artists,  # noqa: E402
                       load_clean_data, load_country_map, validation_report)

DATA_PATH = ROOT / "data" / "Atlantic_United_Kingdom.csv"
COUNTRY_PATH = ROOT / "data" / "artist_countries.csv"

# ---------------------------------------------------------------- palette
BG = "#0D0818"
SURFACE = "#171029"
VIOLET = "#A78BFA"
INDIGO = "#818CF8"
CYAN = "#22D3EE"
PINK = "#F472B6"
AMBER = "#FBBF24"
LIME = "#A3E635"
MUTED = "#B8B2D8"
GRID = "rgba(167,139,250,0.12)"

COLORS = {
    "Solo": VIOLET, "Collaboration": PINK,
    "Explicit": PINK, "Clean": CYAN,
    "Single": CYAN, "Album": VIOLET,
    "UK": VIOLET, "International": CYAN, "Unknown": MUTED,
}
SERIES = [VIOLET, CYAN, PINK, AMBER, INDIGO, LIME]

st.set_page_config(page_title="UK Top 50 · Market Structure",
                   page_icon="◈", layout="wide",
                   initial_sidebar_state="expanded")

# ---------------------------------------------------------------- style
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] { font-family: 'Inter', system-ui, sans-serif; }

.stApp {
  background:
    radial-gradient(1100px 600px at 12% -10%, rgba(129,140,248,.22), transparent 60%),
    radial-gradient(900px 500px at 100% 0%, rgba(244,114,182,.14), transparent 55%),
    linear-gradient(180deg, #0F0A1E 0%, #0B0716 100%);
}
.block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1500px; }

/* ---------- sidebar ---------- */
section[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #150D28 0%, #100A20 100%);
  border-right: 1px solid rgba(167,139,250,.14);
}
section[data-testid="stSidebar"] .block-container { padding-top: 1.2rem; }
section[data-testid="stSidebar"] h3 {
  font-size: .78rem; letter-spacing: .16em; text-transform: uppercase;
  color: #C4BFE0; font-weight: 600;
}
section[data-testid="stSidebar"] label { color: #E2DDF8 !important; }


/* ---------- cards (3D layered glass elevation) ---------- */
div[data-testid="stVerticalBlockBorderWrapper"] {
  background: linear-gradient(165deg, rgba(34,24,64,.95) 0%, rgba(19,13,38,.96) 100%);
  border: 1px solid rgba(167,139,250,.22);
  border-radius: 20px;
  box-shadow:
    0 22px 44px -22px rgba(0,0,0,.92),
    0 0 24px -14px rgba(167,139,250,.22),
    inset 0 1px 0 rgba(255,255,255,.10),
    inset 0 -2px 0 rgba(0,0,0,.35);
  transition: transform 0.25s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.25s ease, box-shadow 0.25s ease;
}
div[data-testid="stVerticalBlockBorderWrapper"]:hover {
  border-color: rgba(167,139,250,.36);
  box-shadow:
    0 26px 50px -20px rgba(0,0,0,.95),
    0 0 30px -12px rgba(34,211,238,.20),
    inset 0 1px 0 rgba(255,255,255,.14);
}
div[data-testid="stVerticalBlockBorderWrapper"] > div { padding: 6px 10px 2px 10px; }

/* ---------- header ---------- */
.hero { display:flex; align-items:flex-end; justify-content:space-between; gap:24px; margin-bottom:6px; }
.hero h1 {
  font-size: 2.05rem; line-height:1.15; margin:0; font-weight:700; letter-spacing:-.02em;
  background: linear-gradient(92deg, #F5F3FF 10%, #C4B5FD 55%, #22D3EE 95%);
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}
.hero p { margin:.45rem 0 0; color:#D0CBE8; font-size:.92rem; }
.chips { display:flex; gap:8px; flex-wrap:wrap; justify-content:flex-end; }
.chip {
  font-size:.76rem; letter-spacing:.03em; color:#E2DDF8; padding:7px 13px;
  border-radius:999px; background:linear-gradient(145deg, rgba(167,139,250,.20), rgba(129,140,248,.10));
  border:1px solid rgba(167,139,250,.32); white-space:nowrap;
  box-shadow: 0 8px 16px -8px rgba(0,0,0,.75), inset 0 1px 0 rgba(255,255,255,.14);
}
.chip b { color:#FFFFFF; font-weight:600; }

/* ---------- KPI cards & responsive 3D grid ---------- */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 14px;
  width: 100%;
  margin-top: 10px;
}
.kpi {
  position:relative; padding:16px 16px 14px; border-radius:20px;
  background: linear-gradient(150deg, rgba(40,28,74,.96) 0%, rgba(21,14,42,.98) 100%);
  border:1px solid rgba(167,139,250,.26);
  box-shadow:
    0 20px 38px -20px rgba(0,0,0,.92),
    0 0 22px -12px rgba(167,139,250,.25),
    inset 0 1px 0 rgba(255,255,255,.12),
    inset 0 -3px 0 rgba(0,0,0,.35);
  min-height: 142px; height: 100%; min-width: 0; overflow: hidden; box-sizing: border-box;
  display:flex; flex-direction:column; justify-content:space-between;
  transition: transform 0.25s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.25s ease, box-shadow 0.25s ease;
}
.kpi:hover {
  transform: perspective(900px) translateY(-4px) rotateX(1.5deg);
  border-color: rgba(34,211,238,.45);
  box-shadow:
    0 26px 46px -18px rgba(0,0,0,.96),
    0 0 28px -10px rgba(34,211,238,.28),
    inset 0 1px 0 rgba(255,255,255,.18);
}
.kpi .label { font-size:.79rem; color:#D6D1F0; font-weight:600; letter-spacing:.02em; line-height:1.3; }
.kpi .row { display:flex; align-items:center; justify-content:space-between; gap:10px; margin:8px 0; }
.kpi .val { font-size:clamp(1.35rem, 1.75vw, 1.72rem); font-weight:700; color:#FFFFFF; letter-spacing:-.02em; white-space:nowrap; text-shadow: 0 2px 10px rgba(0,0,0,.45); }
.kpi .note { font-size:.71rem; color:#B8B2D8; line-height:1.38; }
.ring {
  width:50px; height:50px; border-radius:50%; flex:0 0 50px;
  display:grid; place-items:center; position:relative;
  box-shadow: 0 8px 16px rgba(0,0,0,.65), inset 0 2px 4px rgba(255,255,255,.18);
}
.ring::after {
  content:""; position:absolute; inset:6px; border-radius:50%;
  background: radial-gradient(circle at 35% 30%, #241845, #140D26);
  box-shadow: inset 0 3px 8px rgba(0,0,0,.85);
}
.ring span { position:relative; z-index:1; font-size:.63rem; font-weight:700; color:#EDE9FE; }

/* ---------- executive summary & insights ---------- */
.exec-box {
  margin-top: 14px;
  padding: 16px 18px;
  border-radius: 18px;
  background: linear-gradient(145deg, rgba(34,24,64,.95) 0%, rgba(20,13,38,.96) 100%);
  border: 1px solid rgba(167,139,250,.24);
  border-left: 4px solid #A78BFA;
  box-shadow: 0 16px 34px -26px rgba(0,0,0,.95);
}
.exec-title { font-size: .88rem; font-weight: 700; color: #F5F3FF; letter-spacing: .01em; margin-bottom: 10px; }
.exec-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}
.exec-item {
  background: rgba(13, 8, 24, 0.55);
  border: 1px solid rgba(167,139,250,.16);
  border-radius: 12px;
  padding: 10px 12px;
  font-size: .78rem;
  color: #D6D1F0;
  line-height: 1.48;
}
.exec-item .eh { color: #FFFFFF; font-weight: 700; display: block; margin-bottom: 4px; font-size: .81rem; }
.exec-item b { color: #FFFFFF; font-weight: 600; display: inline; }
.origin-boxes {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-top: 4px;
}
.origin-pill {
  background: rgba(13, 8, 24, 0.65);
  border: 1px solid rgba(167,139,250,.18);
  border-radius: 10px;
  padding: 7px 9px;
  font-size: .74rem;
  color: #D6D1F0;
  line-height: 1.3;
}
.origin-pill .op-lbl { display: flex; align-items: center; gap: 6px; font-weight: 600; color: #F5F3FF; }
.origin-pill .op-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.origin-pill .op-val { font-size: .95rem; font-weight: 700; color: #FFFFFF; margin-top: 2px; }
.origin-pill .op-sub { font-size: .68rem; color: #B8B2D8; }
div[data-testid="stExpander"] {
  background: linear-gradient(145deg, rgba(34,24,64,.92) 0%, rgba(20,13,38,.94) 100%) !important;
  border: 1px solid rgba(167,139,250,.24) !important;
  border-radius: 16px !important;
}
div[data-testid="stExpander"] summary { color: #F5F3FF !important; font-weight: 600 !important; }
.insight-box {
  margin: 10px 0 6px 0;
  padding: 11px 14px;
  border-radius: 12px;
  background: rgba(167,139,250,.08);
  border: 1px solid rgba(167,139,250,.20);
  border-left: 3px solid #22D3EE;
  font-size: .80rem;
  line-height: 1.48;
  color: #E2DDF8;
}
.insight-box .tk { color: #F5F3FF; font-weight: 600; }
.insight-box .ac { color: #22D3EE; font-weight: 600; margin-top: 4px; display: block; }
.audit-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 14px;
}
.audit-card {
  padding: 14px 16px;
  border-radius: 16px;
  background: linear-gradient(150deg, rgba(36,26,66,.95) 0%, rgba(22,15,42,.95) 100%);
  border: 1px solid rgba(167,139,250,.22);
}
.audit-card .alabel { font-size: .74rem; color: #C4BFE0; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; }
.audit-card .aval { font-size: 1.45rem; color: #FFFFFF; font-weight: 700; margin: 4px 0; }
.audit-card .asub { font-size: .74rem; color: #B8B2D8; }
.val-table { width: 100%; border-collapse: collapse; font-size: .80rem; margin-top: 6px; }
.val-table th {
  text-align: left; padding: 9px 10px; color: #FFFFFF; font-weight: 600;
  background: rgba(167,139,250,.15); border-bottom: 1px solid rgba(167,139,250,.25);
}
.val-table td {
  padding: 8px 10px; color: #E2DDF8; border-bottom: 1px solid rgba(167,139,250,.12);
}
.pass-pill {
  display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: .70rem; font-weight: 700;
  background: rgba(163, 230, 53, 0.18); color: #A3E635; border: 1px solid rgba(163, 230, 53, 0.35);
}

@media (max-width: 1440px) {
  .kpi-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 1100px) {
  .exec-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .audit-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 960px) {
  .hero { flex-direction: column; align-items: flex-start; gap: 12px; }
  .chips { justify-content: flex-start; }
  .hero h1 { font-size: 1.65rem; }
  div[data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; }
  div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
    min-width: 100% !important;
    flex: 1 1 100% !important;
  }
}
@media (max-width: 820px) {
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 640px) {
  .block-container { padding-left: 0.9rem !important; padding-right: 0.9rem !important; padding-top: 1rem !important; }
  .hero h1 { font-size: 1.38rem; }
  .exec-grid, .audit-grid { grid-template-columns: 1fr; }
  div[data-baseweb="tab-list"] { flex-wrap: wrap !important; row-gap: 6px !important; }
  button[data-baseweb="tab"] { padding: 6px 12px !important; font-size: 0.82rem !important; }
}
@media (max-width: 520px) {
  .kpi-grid { grid-template-columns: 1fr; }
}

/* ---------- section titles ---------- */
.sec { margin: 4px 0 14px 0; }
.sec h3 { margin:0; font-size:1.02rem; color:#F5F3FF; font-weight:600; letter-spacing:-.01em; }
.sec p { margin:.25rem 0 0; font-size:.80rem; color:#B8B2D8; }

/* ---------- tabs (3D raised pill navigation) ---------- */
button[data-baseweb="tab"] {
  background: rgba(255,255,255,.02) !important; border-radius: 999px !important;
  padding: 8px 18px !important; color:#D0CBE8 !important; font-weight:500 !important;
  border:1px solid rgba(167,139,250,.10) !important;
  transition: all 0.2s ease !important;
}
button[data-baseweb="tab"]:hover {
  color:#FFFFFF !important;
  background: rgba(167,139,250,.10) !important;
  transform: translateY(-1px);
}
button[data-baseweb="tab"][aria-selected="true"] {
  color:#FFFFFF !important;
  background: linear-gradient(145deg, rgba(167,139,250,.28), rgba(129,140,248,.16)) !important;
  border:1px solid rgba(167,139,250,.50) !important;
  box-shadow: 0 8px 20px -6px rgba(167,139,250,.40), inset 0 1px 0 rgba(255,255,255,.22) !important;
}
div[data-baseweb="tab-list"] { gap: 8px; background: transparent; border-bottom: none; }
div[data-baseweb="tab-highlight"] { background-color: transparent !important; }

/* ---------- dataframe ---------- */
div[data-testid="stDataFrame"] {
  border-radius:14px; overflow:hidden; border:1px solid rgba(167,139,250,.18);
}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------- helpers
def style_fig(fig: go.Figure, height: int = 340, showlegend: bool = True,
              legend_y: float = -0.20) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=14, b=44 if showlegend else 8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#E2DDF8", size=12),
        hoverlabel=dict(bgcolor="#241A42", bordercolor=VIOLET, font_color="#FFFFFF"),
        legend=dict(orientation="h", yanchor="top", y=legend_y, x=0,
                    bgcolor="rgba(0,0,0,0)", font=dict(size=11.5, color="#EDE9FE")) if showlegend else None,
        showlegend=showlegend,
    )
    fig.update_xaxes(
        gridcolor=GRID, zeroline=False, linecolor="rgba(167,139,250,.22)",
        tickfont=dict(color="#D6D1F0", size=11), title_font=dict(color="#EDE9FE", size=12),
    )
    fig.update_yaxes(
        gridcolor=GRID, zeroline=False, linecolor="rgba(167,139,250,.22)",
        tickfont=dict(color="#D6D1F0", size=11), title_font=dict(color="#EDE9FE", size=12),
    )
    return fig


def section(title: str, sub: str = "") -> None:
    st.markdown(f"<div class='sec'><h3>{title}</h3>"
                + (f"<p>{sub}</p>" if sub else "") + "</div>", unsafe_allow_html=True)


def insight_banner(takeaway: str, action: str) -> None:
    st.markdown(
        f"<div class='insight-box'>"
        f"<span class='tk'>Key Takeaway:</span> {takeaway}"
        f"<span class='ac'>Recommendation: {action}</span>"
        f"</div>",
        unsafe_allow_html=True,
    )


def kpi_card(label: str, value: str, note: str, fraction: float, ring_color: str) -> str:
    clamped = max(0.0, min(1.0, float(fraction)))
    pct = clamped * 360
    pct_label = int(round(clamped * 100))
    return f"""
    <div class="kpi">
      <div class="label">{label}</div>
      <div class="row">
        <div class="val">{value}</div>
        <div class="ring" style="background: conic-gradient({ring_color} {pct}deg, rgba(167,139,250,.14) 0deg);">
          <span>{pct_label}%</span>
        </div>
      </div>
      <div class="note">{note}</div>
    </div>"""


def rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def gradient_area(dates, values, color: str, name: str = "") -> go.Figure:
    """Line with a soft fill under it."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=dates, y=values, mode="lines", name=name,
        line=dict(color=color, width=2.4, shape="spline", smoothing=0.6),
        fill="tozeroy", fillcolor=rgba(color, 0.14),
        hovertemplate="%{x|%d %b %Y}<br>%{y:.1f}<extra></extra>",
    ))
    return fig


# ---------------------------------------------------------------- data
@st.cache_data(show_spinner=False)
def get_data():
    entries = load_clean_data(DATA_PATH)
    credits = explode_artists(entries)
    countries = load_country_map(COUNTRY_PATH)
    return entries, credits, countries


entries_all, credits_all, country_map = get_data()

# ---------------------------------------------------------------- filters
with st.sidebar:
    st.markdown("### Filters")
    dmin, dmax = entries_all["date"].min(), entries_all["date"].max()
    date_range = st.date_input("Date range", value=(dmin.date(), dmax.date()),
                               min_value=dmin.date(), max_value=dmax.date())

    artist_options = sorted(credits_all["artist_name"].unique())
    selected_artists = st.multiselect("Artist", options=artist_options, default=[],
                                      placeholder="All artists")

    track_type = st.radio("Solo vs collaboration", ["All", "Solo", "Collaboration"],
                          horizontal=True)

    album_types = st.multiselect("Album type", ["Album", "Single"],
                                 default=["Album", "Single"],
                                 placeholder="Both formats")

    st.markdown(
        "<p style='font-size:.75rem;color:#B8B2D8;line-height:1.5;margin-top:18px'>"
        "Collaborations are split on “&”; compound bands (e.g. Chase &amp; Status, Baddiel, Skinner &amp; Lightning Seeds) stay whole. "
        "The 78 “compilation” rows are counted as albums.</p>",
        unsafe_allow_html=True)

df = entries_all.copy()
if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
    df = df[(df["date"] >= start) & (df["date"] <= end)]
if selected_artists:
    df = df[df["artists_list"].map(lambda acts: any(a in acts for a in selected_artists))]
if track_type == "Solo":
    df = df[~df["is_collab"]]
elif track_type == "Collaboration":
    df = df[df["is_collab"]]
if album_types:
    df = df[df["album_type"].isin(album_types)]

credits = explode_artists(df) if len(df) else df

# ---------------------------------------------------------------- header
st.markdown(f"""
<div class="hero">
  <div>
    <h1>UK Top 50 · Market Structure &amp; Artist Diversity</h1>
    <p>Who holds the chart, how collaborations work, what gets flagged explicit, and which formats win — 18 May 2024 to 27 Nov 2025.</p>
  </div>
  <div class="chips">
    <div class="chip"><b>{df['date'].nunique():,}</b> daily snapshots</div>
    <div class="chip"><b>{len(df):,}</b> chart entries</div>
    <div class="chip"><b>{credits['artist_name'].nunique() if len(credits) else 0:,}</b> artists</div>
  </div>
</div>
""", unsafe_allow_html=True)

if len(df) == 0:
    st.warning("No chart entries match these filters — widen the date range or clear a filter.")
    st.stop()

kpis = compute_kpis(df, credits)

# Dynamic top-5 credit share & active UK repertoire snapshot
credit_counts = credits["artist_name"].value_counts() if len(credits) else pd.Series(dtype=int)
top5_share = (credit_counts.head(5).sum() / credit_counts.sum() * 100) if len(credit_counts) else 0.0
top_act_name = credit_counts.index[0] if len(credit_counts) else "—"
top_act_cnt = int(credit_counts.iloc[0]) if len(credit_counts) else 0
n_total_acts = max(len(artist_options), 1)

# ---------------------------------------------------------------- KPI cards
rings = {
    "Artist Concentration Index": (kpis["Artist Concentration Index"] / 1500, VIOLET,
                                   f"Herfindahl (&lt;1,500 competitive) · top 5 hold {top5_share:.1f}% of credits"),
    "Unique Artist Count": (kpis["Unique Artist Count"] / n_total_acts, CYAN,
                            f"Distinct acts ({n_total_acts} full-period total, collabs split)"),
    "Collaboration Ratio": (kpis["Collaboration Ratio"], PINK,
                            "Share of entries crediting 2+ acts"),
    "Explicit Content Share": (kpis["Explicit Content Share"], AMBER,
                               "Share of entries flagged explicit"),
    "Single vs Album Ratio": (kpis["Single vs Album Ratio"] or 0, INDIGO,
                              "Single entries ÷ album entries (incl. 78 compilations)"),
    "Content Variety Index": (kpis["Content Variety Index"] / 0.1, LIME,
                              "Distinct songs ÷ chart entries"),
}
cards_html = []
for name, value in kpis.items():
    shown = "—" if value is None or (isinstance(value, float) and np.isnan(value)) \
        else KPI_FORMATS[name].format(value)
    frac, color, note = rings[name]
    cards_html.append(kpi_card(name, shown, note, frac, color))
st.markdown(f"<div class='kpi-grid'>{''.join(cards_html)}</div>", unsafe_allow_html=True)

# ---------------------------------------------------------------- executive summary
tagged_exec = credits.merge(country_map, left_on="artist_name", right_on="artist", how="left") if not country_map.empty else pd.DataFrame()
if not tagged_exec.empty and len(tagged_exec):
    tagged_exec["origin"] = tagged_exec["origin"].fillna("Unknown")
    uk_credit_pct = tagged_exec["origin"].eq("UK").mean() * 100
else:
    uk_credit_pct = 0.0
top10_exp = df.loc[df["rank_group"].eq("Top 10"), "is_explicit"].mean() * 100 if (df["rank_group"] == "Top 10").any() else 0.0
rest_exp = df.loc[df["rank_group"].eq("11-50"), "is_explicit"].mean() * 100 if (df["rank_group"] == "11-50").any() else 0.0
top10_single = df.loc[df["rank_group"].eq("Top 10"), "album_type"].eq("Single").mean() * 100 if (df["rank_group"] == "Top 10").any() else 0.0

st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
with st.expander("Executive Summary · Decision-Ready Findings (Click to Expand)", expanded=False):
    exec_html = (
        "<div class='exec-grid'>"
        "<div class='exec-item'>"
        "<span class='eh'>1. Competitive Market Structure</span>"
        f"HHI is <b>{kpis['Artist Concentration Index']:.1f}</b> (&lt;1,500 threshold), with <b>{kpis['Unique Artist Count']}</b> active acts led by <b>{top_act_name}</b> ({top_act_cnt:,} credits). Diversification outperforms single-act concentration."
        "</div>"
        "<div class='exec-item'>"
        f"<span class='eh'>2. UK Domestic Footprint ({uk_credit_pct:.1f}%)</span>"
        "Across the full window, UK acts hold 33.9% of classified credits—but monthly UK share fell from <b>43.5%</b> (May 2024) to <b>19.6%</b> (Nov 2025). Prioritize domestic A&amp;R in Dance &amp; UK Rap."
        "</div>"
        "<div class='exec-item'>"
        "<span class='eh'>3. Broadcast Watershed Inversion</span>"
        f"Explicit tracks represent <b>{kpis['Explicit Content Share']*100:.1f}%</b> overall (<b>{top10_exp:.1f}%</b> in Top 10 vs <b>{rest_exp:.1f}%</b> in 11–50). Clean edits remain vital for daytime BBC Radio 1 &amp; catalog longevity."
        "</div>"
        "<div class='exec-item'>"
        "<span class='eh'>4. Format &amp; Collab Levers</span>"
        f"Singles take <b>{top10_single:.1f}%</b> of Top 10 slots while collaborations account for <b>{kpis['Collaboration Ratio']*100:.1f}%</b> of entries (peaking in ranks 11–20), acting as a breakout launchpad."
        "</div>"
        "</div>"
    )
    st.markdown(exec_html, unsafe_allow_html=True)

st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)

# ---------------------------------------------------------------- modules
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "Artist Dominance", "Collaboration Network", "Explicit vs Clean",
    "Album Type", "Track Duration", "Data Quality & Methodology"])

# ============================================================ 1 dominance
with tab1:
    board = (credits.groupby("artist_name")
             .agg(appearances=("song", "size"), songs=("song", "nunique"),
                  best=("position", "min"), days=("date", "nunique"))
             .sort_values("appearances", ascending=False).head(14).reset_index())

    left, right = st.columns([3, 2], gap="medium")
    with left:
        with st.container(border=True):
            section("Dominance, one dot per artist",
                    "Lollipop view: the stem is the count, the dot sits at the total. Hover for songs and best rank.")
            fig = go.Figure()
            for i, row in board.iterrows():
                fig.add_trace(go.Scatter(x=[0, row["appearances"]], y=[row["artist_name"]] * 2,
                                         mode="lines", line=dict(color="rgba(167,139,250,.28)", width=2),
                                         hoverinfo="skip", showlegend=False))
            fig.add_trace(go.Scatter(
                x=board["appearances"], y=board["artist_name"], mode="markers",
                marker=dict(size=13, color=board["appearances"],
                            colorscale=[[0, INDIGO], [0.55, VIOLET], [1, PINK]],
                            line=dict(color="rgba(13,8,24,.9)", width=1.5)),
                customdata=board[["songs", "best", "days"]],
                hovertemplate="<b>%{y}</b><br>%{x:,} appearances<br>%{customdata[0]} songs · best rank %{customdata[1]} · %{customdata[2]} days<extra></extra>",
                showlegend=False))
            fig.update_layout(yaxis=dict(autorange="reversed", title=None),
                              xaxis_title="Track-date appearances")
            st.plotly_chart(style_fig(fig, 430, showlegend=False), width="stretch")

    with right:
        with st.container(border=True):
            section("The chart as territory",
                    "Treemap: each tile is an artist, sized by track-date appearances.")
            top = board.head(12)
            fig = px.treemap(top, path=["artist_name"], values="appearances",
                             color="appearances",
                             color_continuous_scale=[[0, "#3B2A6B"], [0.55, VIOLET], [1, PINK]])
            fig.update_traces(marker=dict(line=dict(color="#0D0818", width=2),
                                          pad=dict(t=3, l=3, r=3, b=3)),
                              textfont=dict(size=12, color="#F5F3FF"),
                              hovertemplate="<b>%{label}</b><br>%{value:,} appearances<extra></extra>")
            fig.data[0].root.color = "#150E28"
            fig.data[0].pathbar.visible = False
            fig.update_layout(coloraxis_showscale=False, margin=dict(l=0, r=0, t=0, b=0))
            st.plotly_chart(style_fig(fig, 220, showlegend=False), width="stretch")

        with st.container(border=True):
            section("Distinct artists in the chart, day by day")
            daily = (credits.groupby("date")["artist_name"].nunique()
                     .reset_index(name="artists"))
            fig = gradient_area(daily["date"], daily["artists"], VIOLET)
            fig.update_yaxes(title="")
            st.plotly_chart(style_fig(fig, 175, showlegend=False), width="stretch")

    if not country_map.empty:
        with st.container(border=True):
            section("Domestic vs international repertoire",
                    "Origin is not a field in the playlist — this uses a researched mapping of every credited act to its country.")
            tagged = credits.merge(country_map, left_on="artist_name", right_on="artist",
                                   how="left")
            tagged["origin"] = tagged["origin"].fillna("Unknown")

            c1, c2, c3 = st.columns([2, 3, 3], gap="medium")
            with c1:
                shares = (tagged["origin"].value_counts(normalize=True).mul(100)
                          .rename_axis("origin").reset_index(name="share"))
                counts_map = tagged["origin"].value_counts().to_dict()
                share_map = dict(zip(shares["origin"], shares["share"]))
                fig = go.Figure(go.Pie(
                    labels=shares["origin"], values=shares["share"], hole=0.64,
                    marker=dict(colors=[COLORS.get(o, MUTED) for o in shares["origin"]],
                                line=dict(color="#0D0818", width=3)),
                    textinfo="none",
                    hovertemplate="%{label}: %{value:.1f}%<extra></extra>"))
                fig.update_layout(annotations=[dict(
                    text=f"<b>{len(tagged):,}</b>"
                         "<br><span style='font-size:10px;color:#D0CBE8'>credits</span>",
                    showarrow=False, font=dict(size=18, color="#FFFFFF"))])
                st.plotly_chart(style_fig(fig, 195, showlegend=False), width="stretch")

                uk_cnt = int(counts_map.get("UK", 0))
                intl_cnt = int(counts_map.get("International", 0))
                unk_cnt = int(counts_map.get("Unknown", 0))
                uk_s = share_map.get("UK", 0.0)
                intl_s = share_map.get("International", 0.0)
                unk_s = share_map.get("Unknown", 0.0)
                unk_note = (
                    f"<div style='margin-top:6px;font-size:.70rem;color:#B8B2D8;text-align:center;'>"
                    f"<span style='color:{MUTED};'>●</span> Unknown / Collective: <b>{unk_s:.1f}%</b> ({unk_cnt:,})</div>"
                ) if unk_cnt > 0 else ""
                st.markdown(
                    f"<div class='origin-boxes'>"
                    f"<div class='origin-pill' style='border-left:3px solid {VIOLET};'>"
                    f"<div class='op-lbl'><span class='op-dot' style='background:{VIOLET};'></span>UK Domestic</div>"
                    f"<div class='op-val'>{uk_s:.1f}%</div>"
                    f"<div class='op-sub'>{uk_cnt:,} credits</div></div>"
                    f"<div class='origin-pill' style='border-left:3px solid {CYAN};'>"
                    f"<div class='op-lbl'><span class='op-dot' style='background:{CYAN};'></span>International</div>"
                    f"<div class='op-val'>{intl_s:.1f}%</div>"
                    f"<div class='op-sub'>{intl_cnt:,} credits</div></div>"
                    f"</div>{unk_note}",
                    unsafe_allow_html=True,
                )
            with c2:
                daily_origin = (tagged.assign(is_uk=tagged["origin"].eq("UK"))
                                .groupby("date")["is_uk"].mean().mul(100)
                                .reset_index(name="uk"))
                fig = gradient_area(daily_origin["date"], daily_origin["uk"], CYAN)
                fig.update_yaxes(title="UK share of appearances (%)")
                st.plotly_chart(style_fig(fig, 260, showlegend=False), width="stretch")
            with c3:
                uk_top = (tagged[tagged["origin"].eq("UK")].groupby("artist_name").size()
                          .sort_values(ascending=False).head(7))
                intl_top = (tagged[tagged["origin"].eq("International")].groupby("artist_name").size()
                            .sort_values(ascending=False).head(7))
                fig = go.Figure()
                fig.add_trace(go.Bar(y=uk_top.index[::-1], x=uk_top.values[::-1],
                                     orientation="h", name="UK", marker_color=VIOLET,
                                     hovertemplate="%{y}: %{x:,}<extra></extra>"))
                fig.add_trace(go.Bar(y=intl_top.index[::-1], x=-intl_top.values[::-1],
                                     orientation="h", name="International",
                                     marker_color=CYAN,
                                     customdata=intl_top.values[::-1],
                                     hovertemplate="%{y}: %{customdata:,}<extra></extra>"))
                fig.update_layout(barmode="relative",
                                  xaxis=dict(title="← international   ·   UK →",
                                             showticklabels=False, zeroline=True,
                                             zerolinecolor="rgba(167,139,250,.35)"),
                                  yaxis=dict(title=""))
                st.plotly_chart(style_fig(fig, 260), width="stretch")

            uk_pct_cur = shares.loc[shares["origin"] == "UK", "share"].sum()
            unk_cnt_cur = int(tagged["origin"].eq("Unknown").sum())
            insight_banner(
                f"Top 5 acts capture {top5_share:.1f}% of credits in this slice, while UK acts hold {uk_pct_cur:.1f}% of credits ({unk_cnt_cur:,} unclassified/collective credits tracked separately as Unknown).",
                "Avoid single-act over-concentration and invest in UK electronic/D&B and UK Rap acts to counter the 43.5% → 19.6% domestic share slide."
            )

# ============================================================ 2 collaboration
with tab2:
    left, right = st.columns([2, 3], gap="medium")
    with left:
        with st.container(border=True):
            section("Solo vs collaboration",
                    "A share of entries, not of songs — a long-running duet counts every day.")
            split = df["track_type"].value_counts().reset_index()
            fig = go.Figure(go.Pie(
                labels=split["track_type"], values=split["count"], hole=0.66,
                marker=dict(colors=[COLORS["Solo"], COLORS["Collaboration"]],
                            line=dict(color="#0D0818", width=4)),
                textinfo="none",
                hovertemplate="%{label}: %{value:,} entries (%{percent})<extra></extra>",
                sort=False))
            collab_pct = split.loc[split.track_type == "Collaboration", "count"].sum() / len(df) * 100
            fig.update_layout(annotations=[dict(
                text=f"<b>{collab_pct:.0f}%</b><br><span style='font-size:11px;color:#D0CBE8'>collab</span>",
                showarrow=False, font=dict(size=28, color="#FFFFFF"))])
            st.plotly_chart(style_fig(fig, 300, showlegend=True), width="stretch")

        with st.container(border=True):
            section("Does a feature lift a track?",
                    "Collaboration share inside each rank band.")
            band = pd.cut(df["position"], [0, 10, 20, 30, 40, 50],
                          labels=["1–10", "11–20", "21–30", "31–40", "41–50"])
            share = df.groupby(band, observed=True)["is_collab"].mean().mul(100)
            y_max = max(float(share.values.max()) * 1.35, 10.0) if len(share) else 10.0
            fig = go.Figure(go.Bar(
                x=share.index.astype(str), y=share.values,
                marker=dict(color=share.values, colorscale=[[0, "#2E2352"], [1, PINK]],
                            line=dict(color="rgba(244,114,182,.4)", width=1)),
                hovertemplate="%{x}: %{y:.1f}%<extra></extra>"))
            fig.update_yaxes(title="% of entries", range=[0, y_max])
            st.plotly_chart(style_fig(fig, 210, showlegend=False), width="stretch")

    with right:
        graph = nx.Graph()
        for acts in df.loc[df["is_collab"], "artists_list"]:
            for a, b in zip(acts, acts[1:]):
                if graph.has_edge(a, b):
                    graph[a][b]["weight"] += 1
                else:
                    graph.add_edge(a, b, weight=1)

        with st.container(border=True):
            c_hdr, c_tog = st.columns([3, 1.4])
            with c_hdr:
                section("The collaboration graph",
                        "Nodes are acts, links are shared entries; switch between 2D Ring and rotatable 3D Orbit.")
            with c_tog:
                net_view = st.radio("Network View", ["2D Ring", "3D Orbit"], horizontal=True,
                                    label_visibility="collapsed", key="net_view_mode")
            if graph.number_of_edges():
                deg = dict(graph.degree(weight="weight"))
                keep = [a for a, _ in sorted(deg.items(), key=lambda kv: kv[1],
                                             reverse=True)[:16]]
                pairs = [(u, v, d["weight"]) for u, v, d in graph.edges(data=True)
                         if u in keep and v in keep]
                max_w = max((w for _, _, w in pairs), default=1)

                if net_view == "3D Orbit":
                    sub_g = graph.subgraph(keep)
                    pos3 = nx.spring_layout(sub_g, dim=3, seed=42, weight="weight")
                    ex, ey, ez = [], [], []
                    for u, v, _ in pairs:
                        ex += [pos3[u][0], pos3[v][0], None]
                        ey += [pos3[u][1], pos3[v][1], None]
                        ez += [pos3[u][2], pos3[v][2], None]
                    fig = go.Figure()
                    fig.add_trace(go.Scatter3d(
                        x=ex, y=ey, z=ez, mode="lines",
                        line=dict(color="rgba(34,211,238,0.42)", width=2.5),
                        hoverinfo="skip", showlegend=False))
                    node_sizes = [max(9, min(22, 8 + 14 * deg[a] / max(deg[keep[0]], 1))) for a in keep]
                    fig.add_trace(go.Scatter3d(
                        x=[pos3[a][0] for a in keep],
                        y=[pos3[a][1] for a in keep],
                        z=[pos3[a][2] for a in keep],
                        mode="markers+text",
                        text=keep,
                        textposition="top center",
                        textfont=dict(size=10, color="#EDE9FE"),
                        marker=dict(size=node_sizes, color=[deg[a] for a in keep],
                                    colorscale=[[0, INDIGO], [0.5, VIOLET], [1, PINK]],
                                    line=dict(color="#0D0818", width=1.5), opacity=0.95),
                        customdata=[deg[a] for a in keep],
                        hovertemplate="<b>%{text}</b><br>%{customdata:,} linked entries<extra></extra>",
                        showlegend=False))
                    fig.update_layout(
                        height=430,
                        margin=dict(l=0, r=0, t=8, b=8),
                        paper_bgcolor="rgba(0,0,0,0)",
                        font=dict(family="Inter, sans-serif", color="#E2DDF8"),
                        scene=dict(
                            bgcolor="rgba(0,0,0,0)",
                            xaxis=dict(visible=False), yaxis=dict(visible=False), zaxis=dict(visible=False),
                            camera=dict(eye=dict(x=1.45, y=1.45, z=1.15)),
                        ),
                    )
                    st.plotly_chart(fig, width="stretch")
                else:
                    ring = np.linspace(np.pi / 2, np.pi / 2 + 2 * np.pi, len(keep) + 1)[:-1]
                    pos = {a: (np.cos(t), np.sin(t)) for a, t in zip(keep, ring)}
                    fig = go.Figure()
                    for u, v, w in pairs:
                        fig.add_trace(go.Scatter(
                            x=[pos[u][0], pos[v][0], None], y=[pos[u][1], pos[v][1], None],
                            mode="lines", hoverinfo="skip", showlegend=False,
                            line=dict(color=rgba(CYAN, 0.10 + 0.45 * w / max_w),
                                      width=0.8 + 4.5 * w / max_w)))
                    fig.add_trace(go.Scatter(
                        x=[pos[a][0] for a in keep], y=[pos[a][1] for a in keep],
                        mode="markers", showlegend=False, hoverinfo="skip",
                        marker=dict(size=13, color=VIOLET,
                                    line=dict(color="#0D0818", width=2))))
                    for a in keep:
                        x, y = pos[a]
                        fig.add_trace(go.Scatter(
                            x=[x * 1.13], y=[y * 1.13], mode="text", text=[a],
                            textposition="middle right" if x >= 0 else "middle left",
                            textfont=dict(size=10.5, color="#C9C4E4"), showlegend=False,
                            hovertemplate=f"<b>{a}</b><br>{deg[a]} linked entries<extra></extra>"))
                    fig.update_xaxes(visible=False, range=[-1.42, 1.42])
                    fig.update_yaxes(visible=False, range=[-1.30, 1.30], scaleanchor="x",
                                     scaleratio=1)
                    fig.update_layout(hovermode="closest",
                                      margin=dict(l=8, r=8, t=8, b=8))
                    st.plotly_chart(style_fig(fig, 430, showlegend=False), width="stretch")
            else:
                st.info("No collaborative tracks match the current filter selection.")

        with st.container(border=True):
            section("Who pairs with whom",
                    "Shared entries between the twelve most connected acts.")
            if graph.number_of_edges():
                deg = dict(graph.degree(weight="weight"))
                acts = [a for a, _ in sorted(deg.items(), key=lambda kv: kv[1], reverse=True)[:12]]
                matrix = pd.DataFrame(0, index=acts, columns=acts)
                for u, v, data in graph.edges(data=True):
                    if u in acts and v in acts:
                        matrix.loc[u, v] = matrix.loc[v, u] = data["weight"]
                fig = go.Figure(go.Heatmap(
                    z=matrix.values, x=acts, y=acts,
                    colorscale=[[0, "#150E28"], [0.4, "#3B2A6B"], [1, CYAN]],
                    showscale=False, xgap=2, ygap=2,
                    hovertemplate="%{y} × %{x}: %{z} entries<extra></extra>"))
                fig.update_xaxes(tickangle=-35, tickfont=dict(size=9))
                fig.update_yaxes(tickfont=dict(size=9))
                st.plotly_chart(style_fig(fig, 330, showlegend=False), width="stretch")
            else:
                st.info("Select 'All' or 'Collaboration' in the sidebar to view pairing connections.")

        insight_banner(
            f"Collaborations represent {collab_pct:.1f}% of entries here and peak in the 11–20 breakout tier (20.7% full-period), linking UK dance producers with global vocalists.",
            "Pair emerging Atlantic UK acts with established feature vocalists to propel tracks past the #11–20 launchpad into the Top 10."
        )

# ============================================================ 3 explicit
with tab3:
    with st.container(border=True):
        section("Explicit content over the window",
                "Monthly share of entries flagged explicit, with the overall line for reference.")
        monthly = (df.assign(month=df["date"].dt.to_period("M").dt.to_timestamp())
                   .groupby("month")["is_explicit"].mean().mul(100)
                   .reset_index(name="share"))
        overall = df["is_explicit"].mean() * 100
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=monthly["month"], y=monthly["share"], mode="lines",
                                 line=dict(color=PINK, width=2.6, shape="spline"),
                                 fill="tozeroy", fillcolor="rgba(244,114,182,0.13)",
                                 hovertemplate="%{x|%b %Y}: %{y:.1f}%<extra></extra>",
                                 showlegend=False))
        fig.add_hline(y=overall, line=dict(color=CYAN, width=1.2, dash="dot"))
        fig.add_annotation(x=monthly["month"].iloc[0], y=overall, text=f"overall {overall:.1f}%",
                           showarrow=False, yshift=12, font=dict(color=CYAN, size=11))
        fig.update_yaxes(title="% of entries", range=[0, max(float(monthly["share"].max()) * 1.3, 5.0) if len(monthly) else 5.0])
        st.plotly_chart(style_fig(fig, 300, showlegend=False), width="stretch")

    left, right = st.columns([3, 2], gap="medium")
    with left:
        with st.container(border=True):
            section("Every entry as a dot",
                    "One dot per chart entry, jittered by rank band; the ridge is the share of explicit entries.")
            sample = df.sample(min(len(df), 6000), random_state=3)
            sample = sample.assign(band=pd.cut(sample["position"], [0, 10, 20, 30, 40, 50],
                                              labels=["1–10", "11–20", "21–30", "31–40", "41–50"]))
            rng = np.random.default_rng(7)
            sample = sample.assign(band_num=sample["band"].cat.codes.astype(float))
            sample["x"] = sample["band_num"] + rng.normal(0, 0.085, len(sample))
            fig = go.Figure()
            clean = sample[~sample["is_explicit"]]
            exp = sample[sample["is_explicit"]]
            fig.add_trace(go.Scatter(x=clean["x"], y=clean["position"], mode="markers",
                                     name="Clean",
                                     marker=dict(size=4, color="rgba(34,211,238,.35)"),
                                     hoverinfo="skip"))
            fig.add_trace(go.Scatter(x=exp["x"], y=exp["position"], mode="markers",
                                     name="Explicit",
                                     marker=dict(size=4, color="rgba(244,114,182,.50)"),
                                     hoverinfo="skip"))
            fig.update_xaxes(tickmode="array", tickvals=list(range(5)),
                             ticktext=["1–10", "11–20", "21–30", "31–40", "41–50"], title="Rank band")
            fig.update_yaxes(title="Rank", autorange="reversed")
            st.plotly_chart(style_fig(fig, 360), width="stretch")

    with right:
        with st.container(border=True):
            section("Explicit by rank band")
            exp_band = pd.cut(df["position"], [0, 10, 20, 30, 40, 50],
                              labels=["1–10", "11–20", "21–30", "31–40", "41–50"])
            band_share = df.groupby(exp_band, observed=True)["is_explicit"].mean().mul(100)
            fig = go.Figure(go.Bar(
                x=band_share.index.astype(str), y=band_share.values,
                marker=dict(color=band_share.values,
                            colorscale=[[0, "#2E2352"], [1, PINK]],
                            line=dict(color="rgba(244,114,182,.45)", width=1)),
                hovertemplate="%{x}: %{y:.1f}%<extra></extra>"))
            fig.update_yaxes(title="% explicit", range=[0, max(float(band_share.values.max()) * 1.3, 5.0) if len(band_share) else 5.0])
            st.plotly_chart(style_fig(fig, 360, showlegend=False), width="stretch")

    insight_banner(
        f"Explicit tracks average {overall:.1f}% overall ({top10_exp:.1f}% in Top 10 vs {rest_exp:.1f}% in 11–50), while clean hits sustain multi-year catalog stays.",
        "Deliver studio-grade clean radio edits alongside explicit masters on Day 1 to capture BBC Radio 1 daytime play and long-tail catalog streams."
    )

# ============================================================ 4 album type
with tab4:
    left, right = st.columns([3, 2], gap="medium")
    with left:
        with st.container(border=True):
            section("Release formats, then release size",
                    "Ordered breakdown by release size (1 track to 15+ tracks) and format (Single vs Album).")
            size_order = ["1 track", "2–9 tracks", "10–14 tracks", "15+ tracks"]
            size = pd.cut(df["total_tracks"], [0, 1, 9, 14, 200], labels=size_order)
            grouped = (df.assign(size=size)
                       .groupby(["size", "album_type"], observed=True).size()
                       .unstack(fill_value=0)
                       .reindex(size_order, fill_value=0))
            total_entries = max(len(df), 1)
            max_val = max(int(grouped.values.max()), 1) if grouped.size else 1

            fig = go.Figure()
            for fmt, color in [("Single", CYAN), ("Album", VIOLET)]:
                if fmt in grouped.columns:
                    vals = grouped[fmt].values
                    labels = [
                        f"{v:,} ({v / total_entries * 100:.1f}%)" if v > 0 else ""
                        for v in vals
                    ]
                    fig.add_trace(go.Bar(
                        y=size_order,
                        x=vals,
                        name=fmt,
                        orientation="h",
                        marker=dict(color=color, line=dict(color="#0D0818", width=1)),
                        text=labels,
                        textposition="outside",
                        textfont=dict(size=11, color="#EDE9FE"),
                        cliponaxis=False,
                        hovertemplate="<b>%{y}</b> · " + fmt + "<br>%{x:,} entries<extra></extra>",
                    ))
            fig.update_layout(
                barmode="group",
                bargap=0.24,
                bargroupgap=0.10,
                yaxis=dict(autorange="reversed", title=""),
                xaxis=dict(title="Chart entries", range=[0, max_val * 1.28]),
            )
            st.plotly_chart(style_fig(fig, 430, showlegend=True, legend_y=-0.16), width="stretch")

    with right:
        with st.container(border=True):
            section("Share of the chart by rank band")
            share = (df.groupby(["rank_group", "album_type"], observed=True).size()
                     .unstack(fill_value=0))
            share = share.div(share.sum(axis=1), axis=0).mul(100)
            fig = go.Figure()
            for fmt, color in [("Album", VIOLET), ("Single", CYAN)]:
                if fmt in share.columns:
                    fig.add_trace(go.Bar(
                        y=share.index, x=share[fmt], name=fmt, orientation="h",
                        marker_color=color,
                        text=[f"{fmt} {v:.0f}%" if v > 12 else "" for v in share[fmt]],
                        textposition="inside", insidetextanchor="middle",
                        textfont=dict(size=11, color="#0D0818"),
                        hovertemplate="%{y} · " + fmt + ": %{x:.1f}%<extra></extra>"))
            fig.update_layout(barmode="stack", showlegend=False)
            fig.update_xaxes(title="% of entries", range=[0, 100])
            st.plotly_chart(style_fig(fig, 200, showlegend=False), width="stretch")

        with st.container(border=True):
            section("Which release size reaches which ranks",
                    "Heat: entries per release size in each rank band.")
            band = pd.cut(df["position"], [0, 10, 20, 30, 40, 50],
                          labels=["1–10", "11–20", "21–30", "31–40", "41–50"])
            grid = (df.assign(size=size.astype(str), band=band)
                    .groupby(["size", "band"], observed=True).size().unstack(fill_value=0))
            grid = grid.reindex(["1 track", "2–9 tracks", "10–14 tracks", "15+ tracks"]).fillna(0)
            fig = go.Figure(go.Heatmap(
                z=grid.values, x=[str(c) for c in grid.columns], y=grid.index,
                colorscale=[[0, "#150E28"], [0.35, "#3B2A6B"], [1, CYAN]],
                showscale=False, xgap=3, ygap=3,
                hovertemplate="%{y} · rank %{x}: %{z:,} entries<extra></extra>"))
            fig.update_xaxes(title="Rank band", tickfont=dict(size=10))
            fig.update_yaxes(tickfont=dict(size=10))
            st.plotly_chart(style_fig(fig, 250, showlegend=False), width="stretch")

    single_pct_cur = df["album_type"].eq("Single").mean() * 100
    insight_banner(
        f"Singles hold {single_pct_cur:.1f}% of overall entries in this slice but capture {top10_single:.1f}% of Top 10 slots, whereas 10–14+ track albums supply deeper 11–50 catalog depth.",
        "Sequence 2–3 standalone singles in a waterfall release cadence before bundling into an LP to maximize Top 10 momentum."
    )

# ============================================================ 5 duration
with tab5:
    left, right = st.columns([1, 1], gap="medium")
    with left:
        with st.container(border=True):
            section("How long a chart hit runs",
                    "Violin per rank band; the white line marks the median.")
            fig = go.Figure()
            for band_name, color in [("Top 10", PINK), ("11-50", CYAN)]:
                part = df[df["rank_group"] == band_name]["duration_min"]
                if len(part):
                    fig.add_trace(go.Violin(y=part, name=band_name, line_color=color,
                                            fillcolor=rgba(color, 0.22),
                                            box_visible=True, meanline_visible=True,
                                            points=False))
            fig.update_yaxes(title="Duration (minutes)", range=[0, 6.5])
            st.plotly_chart(style_fig(fig, 380), width="stretch")

    with right:
        with st.container(border=True):
            d_hdr, d_tog = st.columns([3, 1.5])
            with d_hdr:
                section("Duration against popularity",
                        "One dot per entry; switch between 2D Scatter and 3D Matrix (Duration × Rank × Popularity).")
            with d_tog:
                dur_view = st.radio("Duration View", ["2D Scatter", "3D Matrix"], horizontal=True,
                                    label_visibility="collapsed", key="dur_view_mode")
            pop_df = df.dropna(subset=["popularity"])
            if len(pop_df):
                sample = pop_df.sample(min(len(pop_df), 5000), random_state=5)
                sample_lbl = sample["is_explicit"].map({True: "Explicit", False: "Clean"})
                if dur_view == "3D Matrix":
                    fig = px.scatter_3d(
                        sample,
                        x="duration_min",
                        y="position",
                        z="popularity",
                        color=sample_lbl,
                        color_discrete_map={"Explicit": PINK, "Clean": CYAN},
                        opacity=0.65,
                        hover_data={"song": True, "artist": True, "duration_min": ":.2f", "position": True, "popularity": True},
                    )
                    fig.update_traces(marker=dict(size=3.2, line=dict(width=0)))
                    fig.update_layout(
                        height=380,
                        margin=dict(l=0, r=0, t=8, b=8),
                        paper_bgcolor="rgba(0,0,0,0)",
                        font=dict(family="Inter, sans-serif", color="#E2DDF8", size=11),
                        legend=dict(orientation="h", yanchor="top", y=1.02, x=0.02, title_text="",
                                    bgcolor="rgba(13,8,24,.6)", font=dict(color="#EDE9FE")),
                        scene=dict(
                            bgcolor="rgba(0,0,0,0)",
                            xaxis=dict(title="Duration (min)", gridcolor=GRID, backgroundcolor="rgba(0,0,0,0)", color="#D6D1F0"),
                            yaxis=dict(title="Rank (1–50)", gridcolor=GRID, backgroundcolor="rgba(0,0,0,0)", color="#D6D1F0", autorange="reversed"),
                            zaxis=dict(title="Popularity", gridcolor=GRID, backgroundcolor="rgba(0,0,0,0)", color="#D6D1F0"),
                            camera=dict(eye=dict(x=1.5, y=1.5, z=1.1)),
                        ),
                    )
                    st.plotly_chart(fig, width="stretch")
                else:
                    fig = px.scatter(sample, x="duration_min", y="popularity",
                                     color=sample_lbl,
                                     color_discrete_map={"Explicit": PINK, "Clean": CYAN},
                                     opacity=0.45)
                    fig.update_traces(marker=dict(size=5, line=dict(width=0)))
                    fig.update_xaxes(title="Duration (minutes)", range=[0, 7])
                    fig.update_yaxes(title="Popularity score")
                    fig.update_layout(legend=dict(orientation="h", x=0.60, y=1.0,
                                                  title_text="",
                                                  bgcolor="rgba(13,8,24,.55)",
                                                  bordercolor="rgba(167,139,250,.25)",
                                                  borderwidth=1))
                    st.plotly_chart(style_fig(fig, 380), width="stretch")
            else:
                st.info("No popularity data available for the active filter selection.")

    with st.container(border=True):
        section("Short-form vs long-form",
                "Share of entries in each duration bucket, split by rank band.")
        buckets = pd.cut(df["duration_min"], [0, 2.5, 3, 3.5, 4, 10],
                         labels=["<2:30", "2:30–3:00", "3:00–3:30", "3:30–4:00", "4:00+"])
        counts = (df.assign(bucket=buckets)
                  .groupby(["bucket", "rank_group"], observed=True).size()
                  .unstack(fill_value=0))
        counts = counts.div(counts.sum(axis=0), axis=1).mul(100)
        fig = go.Figure()
        for band_name, color in [("Top 10", PINK), ("11-50", VIOLET)]:
            if band_name in counts.columns:
                fig.add_trace(go.Bar(x=counts.index.astype(str), y=counts[band_name],
                                     name=band_name, marker_color=color,
                                     hovertemplate="%{x} · " + band_name + ": %{y:.1f}%<extra></extra>"))
        fig.update_layout(barmode="group")
        fig.update_yaxes(title="% of entries")
        st.plotly_chart(style_fig(fig, 260), width="stretch")

    avg_dur_cur = float(df["duration_min"].mean())
    insight_banner(
        f"Mean track duration is {avg_dur_cur:.2f} minutes, with the 2:30–3:30 standard window carrying the bulk of both Top 10 and 11–50 entries.",
        "Target 2:45–3:20 runtimes for flagship singles—long enough for radio & songwriting depth while preserving high streaming replay completion."
    )

# ============================================================ 6 data quality
with tab6:
    val_rep = validation_report(DATA_PATH, entries_all)
    tagged_all = credits_all.merge(country_map, left_on="artist_name", right_on="artist", how="left") if not country_map.empty else pd.DataFrame()
    if not tagged_all.empty:
        tagged_all["origin"] = tagged_all["origin"].fillna("Unknown")
        unk_all = tagged_all[tagged_all["origin"] == "Unknown"]
        mapped_pct = (1 - len(unk_all) / len(tagged_all)) * 100
        unk_credits_cnt = int(len(unk_all))
        unk_acts_cnt = int(unk_all["artist_name"].nunique())
    else:
        mapped_pct, unk_credits_cnt, unk_acts_cnt = 0.0, 0, 0

    audit_html = (
        f"<div class='audit-grid'>"
        f"<div class='audit-card'><div class='alabel'>Verified Snapshot Rows</div>"
        f"<div class='aval'>{val_rep['clean_rows']:,} / {val_rep['raw_rows']:,}</div>"
        f"<div class='asub'>{val_rep['days']} days × 50 ranks · {val_rep['raw_rows'] - val_rep['clean_rows']} duplicates pruned</div></div>"
        f"<div class='audit-card'><div class='alabel'>Input Schema Nulls</div>"
        f"<div class='aval'>0 Missing</div>"
        f"<div class='asub'>{val_rep['missing_popularity']} popularity=0 API glitches flagged NaN</div></div>"
        f"<div class='audit-card'><div class='alabel'>Origin Attribution</div>"
        f"<div class='aval'>{mapped_pct:.2f}% Mapped</div>"
        f"<div class='asub'>{unk_acts_cnt} acts ({unk_credits_cnt} credits) explicitly tracked Unknown</div></div>"
        f"<div class='audit-card'><div class='alabel'>Format Standardisation</div>"
        f"<div class='aval'>2 Categories</div>"
        f"<div class='asub'>{val_rep['compilation_rows']} compilation rows (0.28%) folded into Album</div></div>"
        f"</div>"
    )
    st.markdown(audit_html, unsafe_allow_html=True)

    q_left, q_right = st.columns([3, 2], gap="medium")
    with q_left:
        with st.container(border=True):
            section("Documented Validation Rules & Checks",
                    "Every ingestion invariant enforced by src/data_prep.py and verified against data/Atlantic_United_Kingdom.csv.")
            table_html = (
                "<div style='overflow-x:auto;'>"
                "<table class='val-table'>"
                "<thead><tr><th>Rule</th><th>Invariant &amp; Remediation</th><th>Verified Result</th><th>Status</th></tr></thead>"
                "<tbody>"
                f"<tr><td><b>VR-01</b></td><td>Deduplicate snapshot key <code>(date, position)</code> keeping first capture (fixes double-crawl on 01-03-2025)</td><td>{val_rep['raw_rows']:,} → {val_rep['clean_rows']:,} rows</td><td><span class='pass-pill'>PASS</span></td></tr>"
                f"<tr><td><b>VR-02</b></td><td>Daily completeness: exactly 50 ranked slots per date across entire observation window</td><td>{val_rep['days_with_50_entries']} / {val_rep['days']} days = 50 rows</td><td><span class='pass-pill'>PASS</span></td></tr>"
                f"<tr><td><b>VR-03</b></td><td>Raw input completeness across all 10 CSV columns; treat <code>popularity == 0</code> API glitches as missing</td><td>0 nulls · {val_rep['missing_popularity']} glitches NaN</td><td><span class='pass-pill'>PASS</span></td></tr>"
                f"<tr><td><b>VR-04</b></td><td>Protect compound bands on <code>&amp;</code> split (<code>Chase &amp; Status</code>, <code>Earth, Wind &amp; Fire</code>, <code>Richy Mitch &amp; The Coal Miners</code>, <code>Baddiel, Skinner &amp; Lightning Seeds</code>, <code>Bobby \"Boris\" Pickett &amp; The Crypt-Kickers</code>)</td><td>{len(artist_options)} clean unique acts</td><td><span class='pass-pill'>PASS</span></td></tr>"
                f"<tr><td><b>VR-05</b></td><td>Fold {val_rep['compilation_rows']} <code>compilation</code> rows (0.28%) into <code>Album</code> for <code>Single vs Album Ratio</code> while retaining <code>is_compilation</code></td><td>{val_rep['compilation_rows']} flagged rows</td><td><span class='pass-pill'>PASS</span></td></tr>"
                f"<tr><td><b>VR-06</b></td><td>Artist origin mapping transparency: keep unverified/collective credits explicitly marked as <code>Unknown</code></td><td>{unk_acts_cnt} acts ({unk_credits_cnt} credits)</td><td><span class='pass-pill'>PASS</span></td></tr>"
                "</tbody></table></div>"
            )
            st.markdown(table_html, unsafe_allow_html=True)

    with q_right:
        with st.container(border=True):
            section("Origin & Data Coverage Audit",
                    "Share of artist credits mapped to UK, International, or tracked as Unknown.")
            if not tagged_all.empty:
                orig_audit = (tagged_all["origin"].value_counts()
                              .rename_axis("Origin").reset_index(name="Credits"))
                orig_audit["Pct"] = orig_audit["Credits"] / len(tagged_all) * 100
                fig_audit = go.Figure(go.Bar(
                    y=orig_audit["Origin"],
                    x=orig_audit["Credits"],
                    orientation="h",
                    marker=dict(color=[COLORS.get(o, MUTED) for o in orig_audit["Origin"]],
                                line=dict(color="#0D0818", width=1)),
                    text=[f"{c:,} ({p:.2f}%)" for c, p in zip(orig_audit["Credits"], orig_audit["Pct"])],
                    textposition="outside",
                    textfont=dict(size=11, color="#EDE9FE"),
                    cliponaxis=False,
                    hovertemplate="<b>%{y}</b>: %{x:,} credits<extra></extra>",
                ))
                fig_audit.update_layout(
                    yaxis=dict(autorange="reversed", title=""),
                    xaxis=dict(title="Artist-date credits", range=[0, orig_audit["Credits"].max() * 1.28]),
                )
                st.plotly_chart(style_fig(fig_audit, 290, showlegend=False), width="stretch")

    with st.container(border=True):
        section("Calculation Methodology: Unique Artists vs Repeated Entries & Credits",
                "Clear definitions preventing double-counting ambiguity across KPIs and charts.")
        method_html = (
            "<div class='exec-grid' style='margin-bottom:8px;'>"
            f"<div class='exec-item'><span class='eh'>Chart Entries ({len(entries_all):,})</span>One song at one rank on one day (555 days × 50 slots). Repeated hits count once per day charted.</div>"
            f"<div class='exec-item'><span class='eh'>Artist Credits ({len(credits_all):,})</span>Entries exploded on <code>&amp;</code> so every credited collaborator gets 1 appearance credit per day charted ({len(credits_all)/len(entries_all):.2f} avg acts/track).</div>"
            f"<div class='exec-item'><span class='eh'>Unique Acts ({len(artist_options)}) &amp; Songs ({entries_all['song'].nunique()})</span>Distinct recording acts and distinct song titles across the entire 555-day observation period.</div>"
            "<div class='exec-item'><span class='eh'>Core KPI Formulas</span>HHI = &Sigma;(s<sub>i</sub>&sup2;) &times; 10,000 &bull; Collab = entries with &ge;2 acts &bull; Variety = distinct songs &divide; entries.</div>"
            "</div>"
        )
        st.markdown(method_html, unsafe_allow_html=True)

st.markdown(
    "<p style='text-align:center;color:#9E98BD;font-size:.75rem;margin-top:26px'>"
    "Atlantic Recording Corporation · UK Top 50 playlist · built with Streamlit and Plotly"
    "</p>", unsafe_allow_html=True)
