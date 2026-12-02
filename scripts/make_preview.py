"""
Builds reports/UK Top 50 Dashboard - Preview.pdf from screenshots of the
running app (one per tab). Screenshots come from a 1500px-wide browser at
2x scale; pass their paths in the order of the tabs.

Usage:
    python scripts/make_preview.py dominance.png collab.png explicit.png album.png duration.png
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "UK Top 50 Dashboard - Preview.pdf"

MARGIN = 60

TITLES = [
    ("1. Artist Dominance",
     "Lollipop leaderboard, treemap of chart territory, daily artist count, "
     "and UK vs international split with clear origin breakdown cards."),
    ("2. Collaboration Network",
     "Solo vs collaboration donut, rank-band breakout bar, 2D collaboration ring, "
     "and adjacency heatmap behind it."),
    ("3. Explicit vs Clean",
     "Monthly share with overall reference line, entry dot strip by rank band, and "
     "explicit penetration per band."),
    ("4. Album Type",
     "Ordered grouped horizontal bars by release size, singles vs albums by rank band, "
     "and release-size rank heatmap."),
    ("5. Track Duration",
     "Violin per rank band, duration against popularity scatter, and short-form vs "
     "long-form split."),
    ("6. Data Quality & Methodology",
     "Validation audit cards, documented rules (VR-01–VR-06), origin coverage chart, "
     "and exact calculation formulas."),
]

def font(size, bold=False):
    candidates = (
        ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "C:/Windows/Fonts/segoeuib.ttf",
         "C:/Windows/Fonts/arialbd.ttf"]
        if bold else
        ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "C:/Windows/Fonts/segoeui.ttf",
         "C:/Windows/Fonts/arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def wrap(draw, text, f, width):
    lines, line = [], ""
    for word in text.split():
        trial = (line + " " + word).strip()
        if draw.textlength(trial, font=f) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    return lines


def cover(width):
    page = Image.new("RGB", (width, 1300), "white")
    d = ImageDraw.Draw(page)
    d.rectangle([0, 0, width, 300], fill="#6D4AFF")
    d.text((MARGIN, 80), "UK Top 50 Playlist", font=font(62, True), fill="white")
    d.text((MARGIN, 168), "Streamlit dashboard — preview", font=font(34), fill="#E9E3FF")
    y = 390
    for line in [
        "Market Structure, Artist Diversity & Content Localization",
        "Atlantic Recording Corporation · 18 May 2024 – 27 November 2025", "",
        "Midnight purple theme, six ring KPI cards, six modules and four filters.",
        "Every screenshot is the running app, captured tab by tab.", "",
        "To run it yourself:",
        "     python -m pip install -r requirements.txt",
        "     streamlit run app/streamlit_app.py", "",
        "then open http://localhost:8501",
    ]:
        d.text((MARGIN, y), line, font=font(23), fill="#222")
        y += 50
    return page


def trim_blank(img: Image.Image) -> Image.Image:
    """Drop the empty background below the last piece of content."""
    arr = np.asarray(img.convert("RGB")).astype(int)
    rows = np.where(arr.std(axis=(1, 2)) > 3)[0]
    if len(rows) == 0:
        return img
    bottom = min(img.height, rows[-1] + 40)
    return img.crop((0, 0, img.width, bottom))


def tab_page(image_path, index, width):
    img = trim_blank(Image.open(image_path))
    band = 132
    page = Image.new("RGB", (width, img.height + band), "white")
    d = ImageDraw.Draw(page)
    title, caption = TITLES[index]
    d.text((MARGIN, 34), title, font=font(40, True), fill="#111")
    d.text((MARGIN, 84), caption, font=font(19), fill="#555")
    page.paste(img, (0, band))
    return page


def main():
    shots = sys.argv[1:]
    if len(shots) != len(TITLES):
        raise SystemExit(f"need {len(TITLES)} screenshots, got {len(shots)}")
    first = trim_blank(Image.open(shots[0]))
    width = max(first.width, 1200)
    pages = [cover(width)] + [tab_page(p, i, width) for i, p in enumerate(shots)]
    OUT.parent.mkdir(exist_ok=True)
    pages[0].save(OUT, save_all=True, append_images=pages[1:], resolution=150)
    print(f"wrote {OUT} ({len(pages)} pages)")


if __name__ == "__main__":
    main()
