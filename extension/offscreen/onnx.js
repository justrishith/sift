/*
 * Sift — on-device detector (offscreen document)
 * ----------------------------------------------
 * Runs the fine-tuned MobileNetV3-small ONNX model through
 * onnxruntime-web (WASM). An image in is a probability out, in roughly
 * twenty milliseconds, with no network and no API key.
 *
 * Requires manifest CSP `script-src 'self' 'wasm-unsafe-eval'`: without
 * it Chrome blocks WebAssembly.instantiate in extension pages, the session
 * never builds, and scoring silently falls back to Gemini.
 *
 * Preprocessing must match training exactly: squish-resize to 224x224,
 * RGB, ImageNet mean/std normalization.
 */

const MODEL_URL = chrome.runtime.getURL("model/sift-local.onnx");
const WASM_DIR = chrome.runtime.getURL("offscreen/");
const INPUT_SIZE = 224;
const MEAN = [0.485, 0.456, 0.406];
const STD = [0.229, 0.224, 0.225];

let sessionPromise = null;

function getSession() {
  if (sessionPromise) return sessionPromise;

  sessionPromise = (async () => {
    ort.env.wasm.wasmPaths = WASM_DIR;

    // A 404 here means the model has not been added to the bundle yet;
    // the service worker falls back to Gemini-only scoring.
    const head = await fetch(MODEL_URL, { method: "HEAD" });
    if (!head.ok) throw new Error(`no-model (${head.status})`);

    return ort.InferenceSession.create(MODEL_URL, {
      executionProviders: ["wasm"],
      graphOptimizationLevel: "all"
    });
  })();

  sessionPromise.catch(() => {
    sessionPromise = null;
  });
  return sessionPromise;
}

function base64ToBlob(b64, mime) {
  const binary = atob(b64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  return new Blob([bytes], { type: mime || "image/jpeg" });
}

function bitmapToTensor(bitmap) {
  const canvas = new OffscreenCanvas(INPUT_SIZE, INPUT_SIZE);
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(bitmap, 0, 0, INPUT_SIZE, INPUT_SIZE);
  bitmap.close?.();

  const data = ctx.getImageData(0, 0, INPUT_SIZE, INPUT_SIZE).data;
  const pixels = INPUT_SIZE * INPUT_SIZE;
  const tensor = new Float32Array(3 * pixels);

  for (let i = 0; i < pixels; i += 1) {
    tensor[i] = (data[i * 4] / 255 - MEAN[0]) / STD[0];                 // R
    tensor[pixels + i] = (data[i * 4 + 1] / 255 - MEAN[1]) / STD[1];    // G
    tensor[2 * pixels + i] = (data[i * 4 + 2] / 255 - MEAN[2]) / STD[2]; // B
  }

  return new ort.Tensor("float32", tensor, [1, 3, INPUT_SIZE, INPUT_SIZE]);
}

async function scoreOne(session, item) {
  const blob = base64ToBlob(item.data, item.mime);
  const bitmap = await createImageBitmap(blob);
  const feeds = { [session.inputNames[0]]: bitmapToTensor(bitmap) };
  const output = await session.run(feeds);
  const probs = output[session.outputNames[0]];

  // Model exports softmax probabilities over [real, ai]; ai is index 1.
  const d = probs.data;
  const ai = d.length === 1 ? d[0] : d[1];
  return { index: item.index, ai: Math.min(1, Math.max(0, Number(ai))) };
}

async function handleScores(items) {
  let session;
  try {
    session = await getSession();
  } catch (e) {
    return { error: String((e && e.message) || e) };
  }

  const scores = [];
  for (const item of items) {
    try {
      scores.push(await scoreOne(session, item));
    } catch {
      scores.push({ index: item.index, error: "decode-failed" });
    }
  }

  return { scores };
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (!msg || msg.type !== "localScores") return;

  handleScores(Array.isArray(msg.items) ? msg.items : [])
    .then(sendResponse)
    .catch((e) => sendResponse({ error: String(e) }));
  return true;
});
