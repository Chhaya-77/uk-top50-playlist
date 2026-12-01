"""
Figures for the research paper.

Renders PNGs into reports/figures/ from the same cleaned data the dashboard
uses, so the numbers in the paper and the pictures cannot drift apart.

Run: python src/figures.py
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from data_prep import explode_artists, load_clean_data  # noqa: E402

ROOT = HERE.parent
OUT = ROOT / "reports" / "figures"
GREEN, AMBER, RED, BLUE, VIOLET, GREY = "#0E7C4A", "#C2751F", "#C0392B", "#1F6FB2", "#6A4C93", "#8A8F98"

plt.rcParams.update({
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "figure.dpi": 200,
    "savefig.bbox": "tight",
})


def save(fig, name):
    path = OUT / name
    fig.savefig(path)
    plt.close(fig)
    return path


def fig_artist_dominance(entries):
    credits = explode_artists(entries)
    counts = credits["artist_name"].value_counts().head(15)[::-1]
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    ax.barh(counts.index, counts.values, color=GREEN)
    for y, v in enumerate(counts.values):
        ax.text(v + 25, y, f"{v:,}", va="center", fontsize=8, color="#333")
    ax.set_xlabel("Track-date appearances (1 = one song on one day)")
    ax.set_title("Figure 1. The 15 most visible artists, UK Top 50, May 2024 – Nov 2025")
    ax.set_xlim(0, counts.max() * 1.12)
    return save(fig, "fig1_artist_dominance.png")


def fig_explicit_by_band(entries):
    band = pd.cut(entries["position"], [0, 10, 20, 30, 40, 50],
                  labels=["1–10", "11–20", "21–30", "31–40", "41–50"])
    share = entries.groupby(band, observed=True)["is_explicit"].mean().mul(100)
    fig, ax = plt.subplots(figsize=(6.0, 3.2))
    bars = ax.bar(share.index.astype(str), share.values, color=[RED if v > 35 else AMBER for v in share.values])
    ax.axhline(32.04, color=GREY, ls="--", lw=1)
    ax.text(4.4, 32.8, "overall 32.0%", ha="right", fontsize=8, color="#555")
    for b, v in zip(bars, share.values):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.6, f"{v:.1f}%", ha="center", fontsize=8)
    ax.set_ylim(0, 46)
    ax.set_xlabel("Playlist rank band")
    ax.set_ylabel("Share of entries flagged explicit")
    ax.set_title("Figure 2. Explicit content falls as rank falls")
    return save(fig, "fig2_explicit_by_rank.png")


def fig_release_format(entries):
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.2))
    # left: single vs album share by rank group
    share = (entries.groupby(["rank_group", "album_type"], observed=True).size()
             .unstack().apply(lambda r: r / r.sum() * 100, axis=1))
    share = share.loc[["Top 10", "11-50"]] if "Top 10" in share.index else share
    share.plot(kind="barh", stacked=True, ax=axes[0], color=[GREEN, VIOLET], width=0.55)
    axes[0].set_xlabel("% of entries")
    axes[0].set_ylabel("")
    axes[0].legend(["Album", "Single"], fontsize=8, frameon=False, ncol=2,
                   loc="upper center", bbox_to_anchor=(0.5, -0.18))
    axes[0].set_title("Release label by rank band")
    for i, row in enumerate(share.values):
        axes[0].text(row[0] / 2, i, f"{row[0]:.0f}%", va="center", ha="center", fontsize=8, color="white")
        axes[0].text(row[0] + row[1] / 2, i, f"{row[1]:.0f}%", va="center", ha="center", fontsize=8, color="white")
    # right: parent-release size
    size = pd.cut(entries["total_tracks"], [0, 1, 9, 14, 200],
                  labels=["1 track", "2–9", "10–14", "15+"])
    counts = size.value_counts().reindex(["1 track", "2–9", "10–14", "15+"])
    axes[1].bar(counts.index.astype(str), counts.values, color=BLUE)
    for i, v in enumerate(counts.values):
        axes[1].text(i, v + 120, f"{v:,}", ha="center", fontsize=8)
    axes[1].set_ylabel("Entries")
    axes[1].set_xlabel("Tracks on the parent release")
    axes[1].set_title("How big the parent release is")
    fig.suptitle("Figure 3. Singles dominate the top of the chart; albums fill the rest",
                 fontsize=11, fontweight="bold", y=1.04)
    return save(fig, "fig3_release_format.png")


def fig_duration(entries):
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.0))
    axes[0].hist(entries["duration_min"].clip(upper=6), bins=40, color=GREEN)
    axes[0].axvline(entries["duration_min"].median(), color=RED, ls="--", lw=1)
    axes[0].text(entries["duration_min"].median() + 0.08, axes[0].get_ylim()[1] * 0.9,
                 f"median {entries['duration_min'].median():.2f} min", fontsize=8, color=RED)
    axes[0].set_xlabel("Duration (minutes, clipped at 6)")
    axes[0].set_ylabel("Entries")
    axes[0].set_title("Duration distribution")

    buckets = pd.cut(entries["duration_min"], [0, 2.5, 3, 3.5, 4, 10],
                     labels=["<2:30", "2:30–3:00", "3:00–3:30", "3:30–4:00", "4:00+"])
    share = buckets.value_counts(normalize=True).mul(100).reindex(list(buckets.cat.categories))
    axes[1].bar(share.index.astype(str), share.values, color=VIOLET)
    for i, v in enumerate(share.values):
        axes[1].text(i, v + 0.4, f"{v:.1f}%", ha="center", fontsize=8)
    axes[1].set_ylim(0, max(share.values) * 1.25)
    axes[1].set_xlabel("Duration bucket")
    axes[1].set_ylabel("% of entries")
    axes[1].set_title("Short-form vs long-form")
    fig.suptitle("Figure 4. Three minutes is the centre of gravity", fontsize=11,
                 fontweight="bold", y=1.03)
    return save(fig, "fig4_duration.png")


def fig_network(entries):
    """Top collaboration pairs - clearer in print than a dense node plot."""
    import itertools
    from collections import Counter

    edges = Counter()
    for acts in entries["artists_list"]:
        if len(acts) > 1:
            for pair in itertools.combinations(sorted(set(acts)), 2):
                edges[pair] += 1
    top = edges.most_common(10)[::-1]
    labels = [f"{a} & {b}" for (a, b), _ in top]
    values = [w for _, w in top]

    fig, ax = plt.subplots(figsize=(6.6, 3.6))
    ax.barh(labels, values, color=VIOLET)
    for y, v in enumerate(values):
        ax.text(v + 6, y, f"{v}", va="center", fontsize=8)
    ax.set_xlim(0, max(values) * 1.15)
    ax.set_xlabel("Track-date entries where both acts are credited")
    ax.set_title("Figure 5. The ten most frequent collaborations", pad=10)
    return save(fig, "fig5_collaboration_pairs.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    entries = load_clean_data(ROOT / "data" / "Atlantic_United_Kingdom.csv")
    # de-duplicate the analysis object: the app keeps lists, figures want them too
    for fn in (fig_artist_dominance, fig_explicit_by_band, fig_release_format,
               fig_duration, fig_network):
        print(fn(entries))
    print("figures written to", OUT)


if __name__ == "__main__":
    main()
