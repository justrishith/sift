"""Download a balanced slice of LuckyCow/Ai_vs_real_web_images.

Real web photos (2010-2019) vs AI web images (Midjourney/DALL-E 3/SD,
2023-2025), min 400x400. Four of the 13 source folders are plenty.
"""
import os
import sys
from huggingface_hub import snapshot_download

DEST = r"C:\Users\krish\projects\sift\ml\data\raw\lc"
FOLDERS = sys.argv[1:] or ["0000", "0001", "0002"]

patterns = []
for f in FOLDERS:
    patterns.append(f"ai/{f}/*")
    patterns.append(f"real/{f}/*")

print("patterns:", patterns, flush=True)
path = snapshot_download(
    repo_id="LuckyCow/Ai_vs_real_web_images",
    repo_type="dataset",
    allow_patterns=patterns,
    local_dir=DEST,
    max_workers=8,
)
print("DONE", path, flush=True)

for sub in ("ai", "real"):
    n = 0
    for base, _d, files in os.walk(os.path.join(DEST, sub)):
        n += len(files)
    print(f"{sub}: {n} files", flush=True)
