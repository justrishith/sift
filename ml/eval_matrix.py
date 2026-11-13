"""Sift v0.6 — accuracy matrix on the held-out split.

Scores every picture in ml/out/val_items.json twice:
  - with the on-device fp32 model (onnxruntime, CPU)
  - with the deployed Gemini second opinion, on the borderline band only

Then reports precision/recall for the local model alone and for the
ensemble the extension actually runs, plus per-image latency.
"""
import base64
import io
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request

import numpy as np
import onnxruntime as ort
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
VAL = os.path.join(ROOT, "out", "val_items.json")
MODEL = os.path.join(os.path.dirname(ROOT), "extension", "model", "sift-local.onnx")
OUT = os.path.join(ROOT, "out", "matrix.json")
API = "https://sift-steel.vercel.app/api/score-image"

IMG = 224
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

LOCAL_BLOCK_AT = 0.85
LOCAL_ASK_AT = 0.35

random.seed(0)


def tensor_for(path):
    with Image.open(path) as im:
        im = im.convert("RGB").resize((IMG, IMG), Image.BILINEAR)
        arr = np.array(im, dtype=np.float32) / 255.0
    arr = (arr - MEAN) / STD
    return np.transpose(arr, (2, 0, 1))[None, ...].astype(np.float32)


def b64_for(path, max_side=768):
    with Image.open(path) as im:
        im = im.convert("RGB")
        if max(im.size) > max_side:
            scale = max_side / max(im.size)
            im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=88)
    return base64.b64encode(buf.getvalue()).decode()


def gemini_batch(paths):
    payload = {"images": [{"image": b64_for(p), "mime": "image/jpeg"} for p in paths]}
    req = urllib.request.Request(
        API,
        data=json.dumps(payload).encode(),
        headers={"content-type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=90) as r:
        data = json.load(r)
    results = data.get("results") or []
    return [float(x.get("ai", 0)) for x in results]


def table(scores, labels):
    rows = []
    for t in [0.30, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]:
        tp = sum(1 for s, y in zip(scores, labels) if s >= t and y == 1)
        fp = sum(1 for s, y in zip(scores, labels) if s >= t and y == 0)
        fn = sum(1 for s, y in zip(scores, labels) if s < t and y == 1)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        rows.append({"t": t, "precision": round(prec, 3), "recall": round(rec, 3)})
    return rows


def main():
    if not os.path.exists(VAL):
        raise SystemExit("no val_items.json: run ml/train.py first")
    if not os.path.exists(MODEL):
        raise SystemExit("no model: run ml/train.py first")

    items = json.load(open(VAL))
    random.shuffle(items)
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 600
    items = items[:limit]
    print(f"held-out pictures: {len(items)}", flush=True)

    so = ort.SessionOptions()
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    sess = ort.InferenceSession(MODEL, so, providers=["CPUExecutionProvider"])

    scores, labels, lat = [], [], []
    for path, label in items:
        x = tensor_for(path)
        t = time.perf_counter()
        prob = sess.run(None, {"input": x})[0][0][1]
        lat.append((time.perf_counter() - t) * 1000)
        scores.append(float(prob))
        labels.append(int(label))

    lat.sort()
    local = {
        "n": len(scores),
        "acc_at_050": round(sum(1 for s, y in zip(scores, labels) if (s >= 0.5) == (y == 1)) / len(scores), 4),
        "latency_ms_p50": round(lat[len(lat) // 2], 1),
        "latency_ms_p90": round(lat[int(len(lat) * 0.9)], 1),
        "table": table(scores, labels),
    }
    print("LOCAL:", json.dumps({k: v for k, v in local.items() if k != "table"}), flush=True)

    # ---- ensemble: local decides the clear cases, Gemini the band ----
    band = [(p, y, s) for (p, y), s in zip(items, scores) if LOCAL_ASK_AT <= s < LOCAL_BLOCK_AT]
    print(f"borderline band: {len(band)} pictures -> Gemini", flush=True)

    gem = {}
    t0 = time.time()
    for i in range(0, len(band), 6):
        chunk = band[i:i + 6]
        try:
            vals = gemini_batch([c[0] for c in chunk])
        except (urllib.error.URLError, TimeoutError) as e:
            print("  api error:", e, flush=True)
            continue
        for (path, _y, _s), v in zip(chunk, vals):
            gem[path] = v
        print(f"  {min(i + 6, len(band))}/{len(band)} ({time.time()-t0:.0f}s)", flush=True)

    final_scores, final_labels = [], []
    for (path, label), s in zip(items, scores):
        if s >= LOCAL_BLOCK_AT:
            final_scores.append(s)
        elif s < LOCAL_ASK_AT:
            final_scores.append(s)
        else:
            final_scores.append(gem.get(path, s))
        final_labels.append(label)

    ens = {
        "n": len(final_scores),
        "acc_at_050": round(sum(1 for s, y in zip(final_scores, final_labels) if (s >= 0.5) == (y == 1)) / len(final_scores), 4),
        "table": table(final_scores, final_labels),
        "gemini_calls": len(gem),
        "gemini_share": round(len(gem) / max(1, len(items)), 3),
    }
    print("ENSEMBLE:", json.dumps({k: v for k, v in ens.items() if k != "table"}), flush=True)

    for row in ens["table"]:
        print(f"  t={row['t']:.2f} precision={row['precision']:.3f} recall={row['recall']:.3f}", flush=True)

    with open(OUT, "w") as f:
        json.dump({"local": local, "ensemble": ens}, f, indent=2)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()
