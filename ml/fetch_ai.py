"""Sift v0.6 — fetch a clean AI-image class.

Streams images straight out of two public Hugging Face datasets and writes
only a 384px JPEG copy, so nothing large ever lands on disk. Resumable:
existing files are skipped, so a killed run can simply be restarted.

  Midjourney   ideepankarsharma2003/MidJourney-generated-images
  DALL-E 3     ehristoforu/dalle-3-images
"""
import io
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from huggingface_hub import HfApi, HfFileSystem
from PIL import Image

RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "raw")
MAX_SIDE = 384
QUALITY = 88

SOURCES = [
    {
        "name": "ai_mj",
        "repo": "ideepankarsharma2003/MidJourney-generated-images",
        "prefix": "ai_gen_images/train/ai_gen/",
        "limit": 3000,
        "tag": "mj",
    },
    {
        "name": "ai_dalle",
        "repo": "ehristoforu/dalle-3-images",
        "prefix": "images/",
        "limit": 1654,
        "tag": "dalle",
    },
]

fs = HfFileSystem()
api = HfApi()


def save_one(repo, path, tag, outdir, index):
    dst = os.path.join(outdir, f"{tag}_{index:05d}.jpg")
    if os.path.exists(dst) and os.path.getsize(dst) > 2000:
        return "skip"
    with fs.open(f"datasets/{repo}/{path}", "rb") as fh:
        raw = fh.read()
    with Image.open(io.BytesIO(raw)) as im:
        im = im.convert("RGB")
        if max(im.size) > MAX_SIDE:
            scale = MAX_SIDE / max(im.size)
            im = im.resize(
                (max(1, int(im.width * scale)), max(1, int(im.height * scale))),
                Image.LANCZOS,
            )
        im.save(dst, format="JPEG", quality=QUALITY, optimize=True)
    return "ok"


def fetch(source):
    repo = source["repo"]
    outdir = os.path.join(RAW, source["name"])
    os.makedirs(outdir, exist_ok=True)

    info = api.dataset_info(repo, files_metadata=True)
    paths = [
        f.rfilename
        for f in (info.siblings or [])
        if (f.rfilename or "").startswith(source["prefix"])
        and (f.rfilename or "").lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
        and "_thumb" not in (f.rfilename or "")
    ]
    paths.sort()
    paths = paths[: source["limit"]]
    print(f"{source['name']}: {len(paths)} candidates from {repo}", flush=True)

    done = skipped = failed = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {
            pool.submit(save_one, repo, p, source["tag"], outdir, i): p
            for i, p in enumerate(paths)
        }
        for fut in as_completed(futures):
            try:
                if fut.result() == "ok":
                    done += 1
                else:
                    skipped += 1
            except Exception as exc:  # noqa: BLE001 - one bad file must not stop the run
                failed += 1
                if failed <= 5:
                    print(f"  fail {futures[fut]}: {type(exc).__name__}", flush=True)
            total = done + skipped + failed
            if total % 250 == 0:
                print(f"  {total}/{len(paths)} written={done} skipped={skipped} failed={failed}", flush=True)

    print(f"{source['name']}: written={done} skipped={skipped} failed={failed}", flush=True)


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    for source in SOURCES:
        if only and source["name"] != only:
            continue
        fetch(source)

    total = 0
    size = 0
    for source in SOURCES:
        outdir = os.path.join(RAW, source["name"])
        files = os.listdir(outdir) if os.path.isdir(outdir) else []
        total += len(files)
        size += sum(os.path.getsize(os.path.join(outdir, f)) for f in files)
    print(f"AI class: {total} files, {size/1e6:.0f} MB", flush=True)


if __name__ == "__main__":
    main()
