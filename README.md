# Sift

Sift blurs AI-generated images across the web and lets the reader reveal them one at a time.

Built for older readers who are being targeted by AI slop and deepfake scam ads.

**Live demo:** https://sift-steel.vercel.app/slop.html#sift-demo
**Download:** https://sift-steel.vercel.app/sift-extension.zip

---

## Zero glimpse

The point of Sift is that you never see the picture first.

Most blockers cover an image after it has already painted, which means the reader gets a
glimpse before the cover lands. Sift inverts that: a stylesheet rule hides **every** image on
the page from the very first paint, applied at `document_start` before any of the page's own
scripts run.

```css
html.sift-shield img:not([data-sift-safe]) { visibility: hidden !important; }
```

An image becomes visible in exactly three ways:

1. Sift judged it and it is real.
2. Sift judged it and it is AI — then it gets a cover instead.
3. The failsafe gave up on it.

There is no fourth path. The order is hide everything, judge, then reveal the real and cover
the fake.

The test harness scrolls a mixed page of AI and real pictures and records, every animation
frame, whether any image painted before its verdict. **0 glimpses across 354 frames and 36
images**, with 0 page errors.

---

## How it works

Three judges, cheapest first.

```
judge 0  known-generator URLs, AI alt text, generator-typical dimensions
         └─ covered instantly, no network, no model

judge 1  on-device model: MobileNetV3-small, ONNX fp32, WASM
         └─ score >= 0.85   -> blocked outright
         └─ score <  0.45   -> cleared outright
         └─ in between      -> judge 2

judge 2  Gemini second opinion, borderline images only
         └─ reads skin, hair, eye geometry, texture, impossible text
```

The on-device model is the reason a page can be judged in milliseconds without a network
call. It was fine-tuned for this project: MobileNetV3-small initialised from ImageNet, the
classifier head and last three feature blocks retrained on 3,511 generated images
(Midjourney, DALL·E 3) against 3,511 photographs from COCO, then exported to ONNX. Every
image is re-compressed and colour-jittered during training so the model cannot learn one
generator's colour grade or one dataset's compression artifacts instead of the picture
itself.

It ships as fp32, 10.2 MB. Inference is about 4 ms per image on CPU, or roughly 14 ms
including decode and resize. Int8 dynamic quantisation was tried and measured rather than
assumed: every variant collapsed to 50% accuracy (predicting "AI" for everything) and ran
3–8× slower, so it was rejected. `ml/export_quant.py` repeats that comparison and would
ship a smaller variant automatically if one ever held up.

<!-- MATRIX:START -->
### Measured on the held-out split

600 pictures the model never trained on, scored through the exported fp32 ONNX graph with onnxruntime on CPU. The shipped file is 10.2 MB.

| Judge | Accuracy | Notes |
| --- | --- | --- |
| On-device model alone | 96.5% | p50 4.1 ms, p90 6.0 ms per image, no network |
| Ensemble (local + second opinion) | 98.5% | second opinion on 4% of images |

At the shipped block threshold of **0.85**, 99.6% of blocked pictures really are generated (precision) and 96.9% of generated pictures are caught at or above it (recall). The rest of the recall comes from the borderline band going to the second opinion.

The held-out split comes from the same two generators as training, so these numbers
measure fit on that family, not generalisation to a generator the model has never
seen. That gap is the reason the borderline band still goes to the second opinion.
<!-- MATRIX:END -->

A blocked image is never removed. It gets a soft lilac cover with a flower, a
**blocked by sift** badge, and a **tap to peek** hint. Clicking the cover reveals the picture
and removes the cover. The first click can never follow the link behind the image, and the
same guard covers keyboard activation. Sift intercepts pointer events at `document_start`,
so image grids that navigate from document-level handlers (Bing Images) cannot act on a
covered picture either.

The Gemini key lives in a server-side environment variable on Vercel. It never enters the
extension bundle, so it cannot be extracted from a `.crx`. The on-device model needs no key
at all.

---

## Install from the download

1. Download **sift-extension.zip** from the
   [landing page](https://sift-steel.vercel.app/#install) or
   [directly](https://sift-steel.vercel.app/sift-extension.zip).
2. Unzip it anywhere you can find again.
3. Open `chrome://extensions` and turn on **Developer mode**.
4. Click **Load unpacked** and select the unzipped folder.
5. Pin Sift to the toolbar.

### Install from the repo

1. Open `chrome://extensions`
2. Turn on **Developer mode**
3. Click **Load unpacked** and select the `extension` folder
4. Pin Sift to the toolbar

The toolbar popup shows the on/off switch, how many pictures Sift has covered this week, and
whether the on-device model is actually in the build you loaded. It also has a **Pause on this
site** switch, so a site the reader trusts can be left alone.

Chrome warns about unpacked extensions. That is normal for a developer build; the demo is not
on the Chrome Web Store.

---

## Demo script (90 seconds)

1. Open **https://sift-steel.vercel.app/slop.html#sift-demo**
2. The page is a fake advertorial, and all four of its pictures are AI-generated. They get
   Sift covers, each with a **blocked by sift** badge, before they can be seen.
3. Click one cover once — it reveals, and the link behind it does **not** open.
4. Click the revealed image again — now it behaves normally.
5. Open **https://sift-steel.vercel.app/article.html**. Real reporting stays sharp. That is
   the false-positive check.
6. Open a **Bing Images** or **Google Images** search for something AI-generated. Pictures the
   reader can see get a dashed **sift is checking** cover first, then either fade away (real)
   or upgrade to **blocked by sift** (synthetic).

If the venue Wi-Fi dies, append `#sift-demo` to either Sift URL to force the blur without a
network call.

---

## Layout

```
extension/
  manifest.json           MV3: two content scripts, no remote code
  background.js           three-judge ensemble, caching, site rules
  content/page-scorer.js  article detection, text extraction, verdict event
  content/image-shield.js zero-glimpse shield, covers, reveal, click blocking
  content/image-shield.css the hide rule, cover styling, checking sheen
  offscreen/onnx.html     offscreen document host
  offscreen/onnx.js       ONNX Runtime Web runner, 224px, ImageNet norm
  offscreen/ort.*         vendored onnxruntime-web
  model/sift-local.onnx   the fine-tuned detector, fp32, 10.2 MB
  popup/popup.html        on/off, weekly count, per-site pause, engine status
  icons/                  purple flower mark
api/
  score-page.js           article-text classifier
  score-image.js          per-image vision classifier (second opinion)
ml/
  fetch_ai.py             stream AI images from Hugging Face as small JPEGs
  clean_ai.py             drop 4-up grid previews that would teach a shortcut
  train.py                fine-tune, threshold sweep, ONNX export
  export_quant.py         quantisation bake-off, ships the smallest safe variant
  eval_matrix.py          held-out accuracy and latency for local vs ensemble
site/
  index.html              landing page, live in-page detector
  slop.html               advertorial demo that should blur
  article.html            control page that should stay sharp
  sift-extension.zip      downloadable developer build
  styles.css
```

---

## Honest limitations

- **The image model judges pixels, and it can be wrong.** It is conservative by design; a
  heavily compressed thumbnail may be missed. A wrong blur is reversible with one click.
- **The on-device model is trained on Midjourney and DALL·E 3.** It is strongest on that
  family of images and weakest on photoreal output from generators it has never seen. That is
  exactly what the second opinion is for: the local model only decides the clear cases, and
  the borderline band goes to Gemini.
- **Vision runs per page, with a budget.** Up to 120 images scored per page, six per request,
  and only images at least 128×96. That avoids scoring avatars, icons, and banners. Images one
  to two viewports ahead are scored silently; what is already on screen shows a neutral
  **sift is checking** cover until the verdict lands.
- **Nothing stays hidden forever.** A checking cover that never resolves fails open after 8
  seconds, a sweep reveals anything unclaimed every 6 seconds, and a scored image that never
  gets a verdict is released after 16. A broken classifier must never blank a page.
- **The first-click guarantee is an arms race.** Sift intercepts pointer events at
  `document_start`, which wins against today's image grids (verified on Bing Images). A site
  could still find a new trick; the cover does not remove the underlying risk of an
  AI-slop page, it delays it behind one deliberate click.
- **Verdicts are cached for a week** in extension storage. Reloading a page reapplies covers
  immediately; repeat pictures skip the judge entirely.
- **A flagged article page is covered as a whole.** If the text is flagged, every content
  image is covered, including real ones. That is deliberate: the cover is reversible.
- **Sift fails open.** If an endpoint is down, times out, or hits quota, nothing is covered
  and the page behaves normally.
- **No teaching layer yet.** Reveal is one tap, with no explanation or quiz.

---

## Security notes

- `.env` is gitignored; `.env.example` is the template. Production values live in Vercel.
- The extension never sees the key. It only knows the two `/api/score-*` URLs.
- Article text is capped at 6,000 characters. Images are downscaled to 768px before upload.
- The on-device model runs inside the extension's own offscreen document. No page can read it
  and no image leaves the machine to be scored locally.
- The server never fetches a URL supplied by a page; the extension fetches the image with its
  own host permissions and sends bytes. That avoids server-side request forgery.
- Both endpoints cache verdicts in memory and set CORS to `*` for the extension.
