"""Peek at HF parquet samples so we can eyeball the data before training."""
import os
import sys
import io
import pyarrow.parquet as pq
from PIL import Image

SRC = r"C:\Users\krish\projects\sift\ml\data\raw\hf\train-00001.parquet"
OUT = r"C:\Users\krish\AppData\Local\Temp\opencode\sift-samples"
os.makedirs(OUT, exist_ok=True)

t = pq.read_table(SRC)
imgs = t.column("image").to_pylist()
n = int(sys.argv[1]) if len(sys.argv) > 1 else 12
step = max(1, len(imgs) // n)

for i in range(0, min(len(imgs), step * n), step):
    raw = imgs[i]["bytes"]
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    name = os.path.join(OUT, f"ai_{i:05d}.jpg")
    im.save(name, quality=92)
    print(f"{name} {im.size} {len(raw)//1024}KB")
