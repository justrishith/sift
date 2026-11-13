"""Build the flat training sets from the downloaded web-image slice.

ml/data/raw/lc/{ai,real}/0000/*  ->  ml/data/raw/ai_web/*.jpg
                                     ml/data/raw/real_web/*.jpg

Images are capped at 768px on the long side (training runs at 224, so this
keeps every high-frequency tell while using a fraction of the disk).
"""
import os
import random
import sys
import time
from PIL import Image

RAW = r"C:\Users\krish\projects\sift\ml\data\raw"
LC = os.path.join(RAW, "lc")
OUT = {"ai": os.path.join(RAW, "ai_web"), "real": os.path.join(RAW, "real_web")}
MAX_SIDE = 768
MIN_SIDE = 300
TARGET = int(sys.argv[1]) if len(sys.argv) > 1 else 6000

random.seed(0)
t0 = time.time()

for kind in ("ai", "real"):
    src_root = os.path.join(LC, kind)
    dst = OUT[kind]
    os.makedirs(dst, exist_ok=True)

    files = []
    for base, _d, names in os.walk(src_root):
        for n in names:
            if n.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                files.append(os.path.join(base, n))
    random.shuffle(files)

    kept = skipped = 0
    for path in files:
        if kept >= TARGET:
            break
        try:
            with Image.open(path) as im:
                im = im.convert("RGB")
                im.load()
        except Exception:
            skipped += 1
            continue
        if min(im.size) < MIN_SIDE:
            skipped += 1
            continue
        if max(im.size) > MAX_SIDE:
            scale = MAX_SIDE / max(im.size)
            im = im.resize(
                (max(1, int(im.width * scale)), max(1, int(im.height * scale))),
                Image.LANCZOS,
            )
        kept += 1
        im.save(os.path.join(dst, f"{kind}_web_{kept:06d}.jpg"), quality=90)

    print(f"{kind}: kept={kept} skipped={skipped} of {len(files)}", flush=True)

print(f"done in {time.time()-t0:.0f}s", flush=True)
