"""Sift — fine-tune MobileNetV3-small on real vs AI, export int8 ONNX.

Data
  real:  ml/data/raw/real/val2017   (COCO, natural photographs)
  ai:    ml/data/raw/ai_mj          (Midjourney, 2023)
         ml/data/raw/ai_dalle       (DALL-E 3, 2023)

Both classes are fetched as 384px JPEGs, so the model learns image content
rather than the compression signature of one particular source.

Preprocessing matches offscreen/onnx.js exactly: squish-resize to 224x224,
RGB, ImageNet mean/std. Images are opened lazily, so RAM stays flat.

The run also sweeps the decision threshold and prints a precision/recall
table, so LOCAL_BLOCK_AT in background.js is picked from data, not guessed.
"""
import io
import json
import os
import random
import sys
import time

import torch
import torch.nn as nn
import torchvision
from PIL import Image, ImageEnhance
from torch.utils.data import DataLoader, Dataset

ROOT = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(ROOT, "data", "raw")
REAL_DIRS = [
    os.path.join(RAW, "real"),      # COCO val2017: natural photographs
    os.path.join(RAW, "real_web"),  # real web photos
    os.path.join(RAW, "real_hf"),   # high-res real art/photos
]
AI_DIRS = [
    os.path.join(RAW, "ai_mj"),     # Midjourney
    os.path.join(RAW, "ai_dalle"),  # DALL-E 3
    os.path.join(RAW, "ai_web"),    # scraped AI article images
    os.path.join(RAW, "ai"),
]
MODEL_DIR = os.path.join(os.path.dirname(ROOT), "extension", "model")
OUT_DIR = os.path.join(ROOT, "out")

IMG = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]
MIN_SIDE = 128
MAX_PER_CLASS = 4000
EPOCHS = 3
BATCH = 32

random.seed(0)
torch.manual_seed(0)
torch.set_num_threads(max(1, (os.cpu_count() or 4)))


def collect(dirs, label):
    """Walk directories for images. Returns [(path, label)]."""
    exts = (".jpg", ".jpeg", ".png", ".webp")
    out = []
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for base, _dirs, files in os.walk(d):
            for name in files:
                if name.lower().endswith(exts):
                    out.append((os.path.join(base, name), label))
    return out


class SiftData(Dataset):
    """Lazy JPEG -> tensor. Augmentation is done on PIL images."""

    def __init__(self, items, train):
        self.items = items
        self.train = train

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        path, label = self.items[i]
        try:
            with Image.open(path) as im:
                im = im.convert("RGB")
                im.load()
        except Exception:
            # A corrupt file must not kill the run.
            im = Image.new("RGB", (IMG, IMG), (128, 128, 128))

        im = self._augment(im) if self.train else self._eval(im)

        x = torch.from_numpy(_to_array(im)).permute(2, 0, 1).float().div_(255.0)
        x = (x - torch.tensor(MEAN).view(3, 1, 1)) / torch.tensor(STD).view(3, 1, 1)
        return x, label

    def _eval(self, im):
        return im.resize((IMG, IMG), Image.BILINEAR)

    def _augment(self, im):
        # Crop hard: keeps the subject, stops the model memorising framing,
        # and often leaves a single cell of a multi-picture collage.
        w, h = im.size
        scale = random.uniform(0.55, 1.0)
        cw, ch = max(32, int(w * scale)), max(32, int(h * scale))
        left = random.randint(0, max(0, w - cw))
        top = random.randint(0, max(0, h - ch))
        im = im.crop((left, top, left + cw, top + ch))
        im = im.resize((IMG, IMG), Image.BILINEAR)

        if random.random() < 0.5:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)

        # Colour jitter on both classes: generators share a warm, contrasty
        # grade, and a model must not read "AI" off a colour cast alone.
        if random.random() < 0.6:
            im = ImageEnhance.Brightness(im).enhance(random.uniform(0.82, 1.18))
            im = ImageEnhance.Contrast(im).enhance(random.uniform(0.82, 1.18))
            im = ImageEnhance.Color(im).enhance(random.uniform(0.7, 1.3))

        # JPEG re-compression on both classes: no class may be identified
        # by compression artifacts alone.
        if random.random() < 0.45:
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=random.randint(55, 92))
            buf.seek(0)
            im = Image.open(buf).convert("RGB")
        return im


def _to_array(im):
    import numpy as np

    # np.array copies, so the tensor owns writable memory.
    return np.array(im, dtype="uint8")


class WithProbs(nn.Module):
    """Softmax inside the graph, so the ONNX output is a probability."""

    def __init__(self, net):
        super().__init__()
        self.net = net
        self.softmax = nn.Softmax(dim=1)

    def forward(self, x):
        return self.softmax(self.net(x))


def evaluate(net, loader):
    net.eval()
    scores, labels = [], []
    with torch.no_grad():
        for x, y in loader:
            # Softmax only here: the model itself speaks logits.
            p = torch.softmax(net(x), dim=1)[:, 1]
            scores.extend(p.tolist())
            labels.extend(y.tolist())
    return scores, labels


def threshold_table(scores, labels):
    """Precision/recall for 'block when ai >= t' at a range of thresholds."""
    rows = []
    for t in [0.30, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]:
        tp = sum(1 for s, y in zip(scores, labels) if s >= t and y == 1)
        fp = sum(1 for s, y in zip(scores, labels) if s >= t and y == 0)
        fn = sum(1 for s, y in zip(scores, labels) if s < t and y == 1)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        rows.append({"t": t, "precision": round(prec, 3), "recall": round(rec, 3)})
    return rows


def main():
    t0 = time.time()
    real = collect(REAL_DIRS, 0)
    ai = collect(AI_DIRS, 1)
    random.shuffle(real)
    random.shuffle(ai)
    real = real[:MAX_PER_CLASS]
    ai = ai[:MAX_PER_CLASS]
    print(f"real={len(real)} ai={len(ai)}", flush=True)

    if len(ai) < 500 or len(real) < 500:
        raise SystemExit("not enough data: need >=500 images per class")

    # Balance the classes: an unbalanced set just teaches the prior.
    n = min(len(real), len(ai))
    items = real[:n] + ai[:n]
    random.shuffle(items)

    n_val = max(200, int(len(items) * 0.12))
    val_items = items[:n_val]
    train_items = items[n_val:]
    print(f"train={len(train_items)} val={len(val_items)}", flush=True)

    # The eval harness reuses exactly this split, so no picture the model
    # reports on was ever trained on.
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "val_items.json"), "w") as f:
        json.dump(val_items, f)

    train = DataLoader(
        SiftData(train_items, True), batch_size=BATCH, shuffle=True,
        num_workers=2, drop_last=True,
    )
    val = DataLoader(SiftData(val_items, False), batch_size=64, shuffle=False, num_workers=2)

    net = torchvision.models.mobilenet_v3_small(weights="IMAGENET1K_V1")
    for p in net.features.parameters():
        p.requires_grad = False
    for block in list(net.features.children())[-3:]:
        for p in block.parameters():
            p.requires_grad = True
    for p in net.classifier.parameters():
        p.requires_grad = True

    model = net  # train on logits: CrossEntropyLoss expects them
    loss_fn = nn.CrossEntropyLoss()
    opt = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad], lr=8e-4, weight_decay=1e-4
    )
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=EPOCHS * len(train))

    best_acc = 0.0
    os.makedirs(OUT_DIR, exist_ok=True)

    # --export-only reuses a checkpoint that already trained, so a broken
    # export step does not cost another full run.
    export_only = "--export-only" in sys.argv
    if export_only:
        net.load_state_dict(torch.load(os.path.join(OUT_DIR, "best.pt"), weights_only=True))
        scores, labels = evaluate(net, val)
        best_acc = sum(1 for s, y in zip(scores, labels) if (s >= 0.5) == (y == 1)) / max(1, len(labels))
        print(f"export-only: checkpoint val acc {best_acc:.3f}", flush=True)

    for epoch in range(0 if export_only else EPOCHS):
        model.train()
        running, seen = 0.0, 0
        te = time.time()
        for bi, (x, y) in enumerate(train):
            opt.zero_grad()
            out = model(x)
            loss = loss_fn(out, y)
            loss.backward()
            opt.step()
            sched.step()
            running += loss.item() * y.size(0)
            seen += y.size(0)
            if (bi + 1) % 20 == 0:
                print(
                    f"  e{epoch} {bi+1}/{len(train)} loss {running/seen:.3f} "
                    f"({time.time()-te:.0f}s)",
                    flush=True,
                )

        scores, labels = evaluate(model, val)
        correct = sum(1 for s, y in zip(scores, labels) if (s >= 0.5) == (y == 1))
        acc = correct / max(1, len(labels))
        print(f"epoch {epoch}: val acc {acc:.3f} ({time.time()-te:.0f}s)", flush=True)

        if acc > best_acc:
            best_acc = acc
            torch.save(model.state_dict(), os.path.join(OUT_DIR, "best.pt"))
            print(f"  saved best.pt (acc {acc:.3f})", flush=True)

    # ---- export ----
    print("exporting ONNX...", flush=True)
    net.load_state_dict(torch.load(os.path.join(OUT_DIR, "best.pt"), weights_only=True))
    net.eval()
    # Softmax goes into the graph only now, so the ONNX output is a
    # probability in [0, 1] that the extension can read directly.
    export_model = WithProbs(net).eval()
    dummy = torch.randn(1, 3, IMG, IMG)

    os.makedirs(MODEL_DIR, exist_ok=True)
    fp32_path = os.path.join(OUT_DIR, "sift-local-fp32.onnx")
    torch.onnx.export(
        export_model, dummy, fp32_path,
        input_names=["input"], output_names=["probs"],
        dynamic_axes={"input": {0: "batch"}, "probs": {0: "batch"}},
        opset_version=17, do_constant_folding=True, dynamo=False,
    )

    from onnxruntime.quantization import quantize_dynamic, QuantType

    # Dynamic int8 is measured, not assumed. On this graph it collapses to
    # chance (0.50) and runs slower than fp32, so the shipped model is the
    # fp32 graph. ml/export_quant.py re-runs that comparison and picks the
    # smallest variant that keeps the accuracy.
    q_path = os.path.join(OUT_DIR, "sift-local-int8.onnx")
    quantize_dynamic(fp32_path, q_path, weight_type=QuantType.QUInt8)

    # ---- validate the exported graph itself ----
    import numpy as np
    import onnxruntime as ort

    so = ort.SessionOptions()
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    sess = ort.InferenceSession(fp32_path, so, providers=["CPUExecutionProvider"])

    q_scores, q_labels = [], []
    for x, y in val:
        probs = sess.run(None, {"input": x.numpy()})[0]
        q_scores.extend(probs[:, 1].tolist())
        q_labels.extend(y.tolist())

    q_acc = sum(1 for s, y in zip(q_scores, q_labels) if (s >= 0.5) == (y == 1)) / max(1, len(q_labels))
    print(f"onnx fp32 val acc: {q_acc:.3f}", flush=True)

    table = threshold_table(q_scores, q_labels)
    for row in table:
        print(f"  t={row['t']:.2f} precision={row['precision']:.3f} recall={row['recall']:.3f}", flush=True)

    # Block threshold: highest precision with real recall. Clear threshold:
    # the point below which few AI images remain.
    block = next((r for r in table if r["precision"] >= 0.97 and r["recall"] >= 0.55), None)
    if block is None:
        block = next((r for r in table if r["precision"] >= 0.95), table[-1])

    latency = None
    x, _ = next(iter(val))
    t = time.time()
    for _ in range(10):
        sess.run(None, {"input": x[:1].numpy()})
    latency = (time.time() - t) * 100

    report = {
        "val_acc_pt": round(best_acc, 4),
        "val_acc_onnx_fp32": round(q_acc, 4),
        "latency_ms_cpu": round(latency, 1),
        "block_threshold": block["t"],
        "block_precision": block["precision"],
        "block_recall": block["recall"],
        "table": table,
        "n_train": len(train_items),
        "n_val": len(val_items),
    }
    with open(os.path.join(OUT_DIR, "report.json"), "w") as f:
        json.dump(report, f, indent=2)

    import shutil

    # Ship the fp32 graph here so a bare train.py run always leaves a working
    # model behind. ml/export_quant.py is the step that may replace it with a
    # smaller quantised variant, and only if the measurement says it is safe.
    shutil.copy2(fp32_path, os.path.join(MODEL_DIR, "sift-local.onnx"))
    size_mb = os.path.getsize(os.path.join(MODEL_DIR, "sift-local.onnx")) / 1e6
    print(f"SHIPPED model/sift-local.onnx ({size_mb:.1f} MB, fp32)", flush=True)
    print(f"BLOCK_AT={block['t']} precision={block['precision']} recall={block['recall']}", flush=True)
    print("next: python ml/export_quant.py  (tries to shrink it without losing accuracy)", flush=True)
    print(f"total {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
