"""Extract high-res AI images from the HF parquet shards.

The dataset mixes high-res AI art with 32x32 CIFAKE thumbnails; only the
high-res ones are useful for detecting web-sized slop. Saves resized JPEGs
to ml/data/raw/ai/.
"""
import io
import os
import sys
import time
import pyarrow.parquet as pq
from PIL import Image

HF = r"C:\Users\krish\projects\sift\ml\data\raw\hf"
AI_DIR = r"C:\Users\krish\projects\sift\ml\data\raw\ai"
REAL_DIR = r"C:\Users\krish\projects\sift\ml\data\raw\real_hf"
MAX_SIDE = 768
MIN_SIDE = 256
TARGET = int(sys.argv[1]) if len(sys.argv) > 1 else 6000

os.makedirs(AI_DIR, exist_ok=True)
os.makedirs(REAL_DIR, exist_ok=True)

shards = sorted(f for f in os.listdir(HF) if f.endswith(".parquet"))
counts = {0: 0, 1: 0}
scanned = 0
t0 = time.time()

for shard in shards:
    path = os.path.join(HF, shard)
    t = pq.read_table(path)
    imgs = t.column("image").to_pylist()
    labels = t.column("label").to_pylist()
    print(f"{shard}: {len(imgs)} rows", flush=True)

    for img, label in zip(imgs, labels):
        scanned += 1
        if counts[0] >= TARGET and counts[1] >= TARGET:
            break
        if counts[label] >= TARGET:
            continue
        try:
            im = Image.open(io.BytesIO(img["bytes"])).convert("RGB")
        except Exception:
            continue
        if min(im.size) < MIN_SIDE:
            continue

        if max(im.size) > MAX_SIDE:
            scale = MAX_SIDE / max(im.size)
            im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)

        counts[label] += 1
        out_dir = AI_DIR if label == 0 else REAL_DIR
        prefix = "hf_ai" if label == 0 else "hf_real"
        im.save(os.path.join(out_dir, f"{prefix}_{counts[label]:06d}.jpg"), quality=90)

        if counts[0] % 500 == 0 and label == 0:
            print(f"  ai={counts[0]} real={counts[1]} scanned={scanned} ({time.time()-t0:.0f}s)", flush=True)

    if counts[0] >= TARGET and counts[1] >= TARGET:
        break

print(f"DONE ai={counts[0]} real={counts[1]} scanned={scanned} in {time.time()-t0:.0f}s", flush=True)
