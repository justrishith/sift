"""Sift v0.6 — export the trained checkpoint and pick a quantisation that
actually keeps its accuracy.

Dynamic int8 quantisation of this graph collapsed to chance (0.50) in the
first attempt: every image came back "AI". Rather than guess, this measures
fp32 and three quantisation variants on the held-out split and ships the
smallest one that keeps the accuracy.

Run after train.py has produced ml/out/best.pt.
"""
import json
import os
import shutil
import sys
import time

import numpy as np
import onnxruntime as ort
import torch
import torchvision
from PIL import Image
from onnxruntime.quantization import QuantType, quantize_dynamic
from onnxruntime.quantization.shape_inference import quant_pre_process

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(ROOT, "out")
MODEL_DIR = os.path.join(os.path.dirname(ROOT), "extension", "model")
VAL = os.path.join(OUT_DIR, "val_items.json")
IMG = 224
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def build_net():
    net = torchvision.models.mobilenet_v3_small(weights=None)
    net.classifier[3] = torch.nn.Linear(net.classifier[3].in_features, 2)
    return net


class WithProbs(torch.nn.Module):
    def __init__(self, net):
        super().__init__()
        self.net = net

    def forward(self, x):
        return torch.softmax(self.net(x), dim=1)


def tensor_for(path):
    with Image.open(path) as im:
        im = im.convert("RGB").resize((IMG, IMG), Image.BILINEAR)
        arr = np.array(im, dtype=np.float32) / 255.0
    arr = (arr - MEAN) / STD
    return np.transpose(arr, (2, 0, 1))[None, ...].astype(np.float32)


def evaluate(path, items):
    so = ort.SessionOptions()
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    sess = ort.InferenceSession(path, so, providers=["CPUExecutionProvider"])
    input_name = sess.get_inputs()[0].name

    scores, labels = [], []
    t0 = time.time()
    for item_path, label in items:
        try:
            x = tensor_for(item_path)
        except Exception:
            continue
        probs = sess.run(None, {input_name: x})[0]
        scores.append(float(probs[0][1]))
        labels.append(int(label))
    elapsed = time.time() - t0

    correct = sum(1 for s, y in zip(scores, labels) if (s >= 0.5) == (y == 1))
    return {
        "acc": round(correct / max(1, len(labels)), 4),
        "n": len(labels),
        "ms_per_image": round(elapsed / max(1, len(labels)) * 1000, 1),
        "size_mb": round(os.path.getsize(path) / 1e6, 2),
    }


def main():
    items = json.load(open(VAL))
    if not os.path.exists(os.path.join(OUT_DIR, "best.pt")):
        raise SystemExit("no best.pt: run train.py first")

    fp32 = os.path.join(OUT_DIR, "sift-local-fp32.onnx")
    if not os.path.exists(fp32):
        print("exporting fp32 ONNX...", flush=True)
        net = build_net()
        net.load_state_dict(torch.load(os.path.join(OUT_DIR, "best.pt"), weights_only=True))
        export_model = WithProbs(net).eval()
        torch.onnx.export(
            export_model, torch.randn(1, 3, IMG, IMG), fp32,
            input_names=["input"], output_names=["probs"],
            dynamic_axes={"input": {0: "batch"}, "probs": {0: "batch"}},
            opset_version=17, do_constant_folding=True, dynamo=False,
        )

    candidates = {"fp32": fp32}

    # 1. plain dynamic quantisation, both weight types
    for name, wtype in [("quint8", QuantType.QUInt8), ("qint8", QuantType.QInt8)]:
        dst = os.path.join(OUT_DIR, f"sift-{name}.onnx")
        try:
            quantize_dynamic(fp32, dst, weight_type=wtype)
            candidates[name] = dst
        except Exception as exc:
            print(f"  {name}: failed ({type(exc).__name__})", flush=True)

    # 2. pre-processed graph first: the quantiser recommends it, and it is
    #    what keeps the classifier head from collapsing.
    pre = os.path.join(OUT_DIR, "sift-pre.onnx")
    try:
        quant_pre_process(fp32, pre, skip_symbolic_shape=True)
        for name, wtype in [("pre-quint8", QuantType.QUInt8), ("pre-qint8", QuantType.QInt8)]:
            dst = os.path.join(OUT_DIR, f"sift-{name}.onnx")
            quantize_dynamic(pre, dst, weight_type=wtype)
            candidates[name] = dst
    except Exception as exc:
        print(f"  pre-process failed: {type(exc).__name__}: {exc}", flush=True)

    results = {}
    for name, path in candidates.items():
        res = evaluate(path, items)
        results[name] = res
        print(f"{name:12s} acc={res['acc']:.3f} size={res['size_mb']:.2f}MB "
              f"{res['ms_per_image']:.1f}ms/img", flush=True)

    # Ship the smallest model that keeps at least 99% of fp32's accuracy.
    best_fp32 = results["fp32"]["acc"]
    floor = best_fp32 - 0.01
    viable = [(n, r) for n, r in results.items() if r["acc"] >= floor]
    viable.sort(key=lambda kv: kv[1]["size_mb"])
    choice = viable[0][0] if viable else "fp32"

    os.makedirs(MODEL_DIR, exist_ok=True)
    shutil.copy2(candidates[choice], os.path.join(MODEL_DIR, "sift-local.onnx"))
    size_mb = os.path.getsize(os.path.join(MODEL_DIR, "sift-local.onnx")) / 1e6

    print(f"\nSHIPPED {choice} -> extension/model/sift-local.onnx ({size_mb:.1f} MB)", flush=True)
    print(f"accuracy floor was {floor:.3f} (fp32 {best_fp32:.3f})", flush=True)

    with open(os.path.join(OUT_DIR, "quant_report.json"), "w") as f:
        json.dump({"choice": choice, "results": results}, f, indent=2)


if __name__ == "__main__":
    main()
