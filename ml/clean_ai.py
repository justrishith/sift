"""Sift v0.6 — drop grid previews from the AI class.

Midjourney images scraped from public channels are often 4-up grid
previews: four pictures in one file. Training on those teaches the model
"a grid is AI", which is worthless on the open web and wrecks recall on
ordinary single pictures. A grid has a hard seam down the middle in both
directions, so a midline-vs-average edge ratio finds them.

Run it any time; it is idempotent.
"""
import os
import sys

import numpy as np
from PIL import Image

RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "raw")
TARGETS = ["ai_mj", "ai_dalle"]
SEAM_SPAN = 0.75   # an edge spanning this share of the picture is a seam
MIN_SIDE = 200     # anything smaller is a thumbnail, not a picture


def seam_ratio(path):
    """Return (vertical, horizontal) seam strength.

    A grid preview has a straight edge that spans almost the whole picture,
    usually two of them crossing near the middle. Looking only at the exact
    midline misses grids with a white gutter, so this counts, for every
    column and row, how much of it is a hard edge.
    """
    with Image.open(path) as im:
        im = im.convert("L")
        w, h = im.size
        if w < 16 or h < 16:
            return 0.0, 0.0
        a = np.asarray(im, dtype=np.float32)

    col_edge = np.abs(np.diff(a, axis=1)) > 26.0   # (h, w-1)
    row_edge = np.abs(np.diff(a, axis=0)) > 26.0   # (h-1, w)

    col_span = col_edge.mean(axis=0)   # per column: share of rows that are edges
    row_span = row_edge.mean(axis=1)   # per row: share of columns that are edges

    # Only the middle half can be a seam between cells.
    c0, c1 = int(w * 0.30), int(w * 0.70)
    r0, r1 = int(h * 0.30), int(h * 0.70)
    v = float(col_span[c0:c1].max()) if c1 > c0 else 0.0
    r = float(row_span[r0:r1].max()) if r1 > r0 else 0.0
    return v, r


def clean(name, dry=False):
    d = os.path.join(RAW, name)
    if not os.path.isdir(d):
        print(f"{name}: missing")
        return 0, 0

    files = sorted(f for f in os.listdir(d) if f.lower().endswith(".jpg"))
    dropped = 0
    for f in files:
        p = os.path.join(d, f)
        try:
            with Image.open(p) as im:
                w, h = im.size
        except Exception:
            os.remove(p)
            dropped += 1
            continue

        if min(w, h) < MIN_SIDE:
            if not dry:
                os.remove(p)
            dropped += 1
            continue

        v, r = seam_ratio(p)
        if v > SEAM_SPAN and r > SEAM_SPAN:
            if not dry:
                os.remove(p)
            dropped += 1

    kept = len(files) - dropped
    print(f"{name}: {len(files)} files, dropped {dropped}, kept {kept}", flush=True)
    return dropped, kept


def main():
    dry = "--dry" in sys.argv
    total_kept = 0
    for name in TARGETS:
        _d, kept = clean(name, dry)
        total_kept += kept
    print(f"AI class kept: {total_kept}", flush=True)


if __name__ == "__main__":
    main()
