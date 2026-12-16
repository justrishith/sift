/*
 * Sift — image shield
 * -------------------
 * Zero glimpse, structurally. The stylesheet hides every image on the page
 * from the first paint, and an image only becomes visible when Sift has
 * judged it real (or when the failsafe gives up on it). There is no window
 * in which pixels can be seen before a verdict — not even one frame.
 *
 * The order is: hide everything -> judge -> reveal the real, cover the fake.
 *
 * Three ways an image ends up blocked:
 *   1. the page is judged AI slop  -> every content image gets a cover
 *   2. the on-device model or a known-generator heuristic says AI instantly
 *   3. Gemini's second opinion says AI on a borderline image
 *
 * Blocked images get a soft lilac cover with the covered-frame mark, a "blocked by sift"
 * badge, and a "tap to peek" hint. Clicking a cover reveals that one picture.
 * A first click can never follow the link behind the image.
 *
 * Sift fails open: no verdict, or a verdict that never arrives, means the
 * image is revealed. A broken classifier must never blank a page.
 */

(() => {
  "use strict";

  const BLUR_MIN_EDGE = 120;    // page verdict: skip icons, avatars, sprites
  const SCORE_MIN_WIDTH = 128;  // per-image vision: covers grid thumbnails
  const SCORE_MIN_HEIGHT = 96;
  const MAX_BLUR_IMAGES = 120;
  const MAX_SCORE_CALLS = 120;  // safety cap per page; local scoring is free,
                                // only the borderline band reaches Gemini
  const BATCH_SIZE = 6;
  const BATCH_DELAY_MS = 60;
  const PREFETCH_MARGIN = "2600px 0px 2600px 0px"; // score 2-3 viewports early
  const MAX_CHECKING = 80;      // checking covers on screen at once
  const CHECKING_TTL_MS = 8000; // a cover that never resolves fails open
  const FAILSAFE_MS = 6000;     // nothing stays hidden longer than this
  const HIDE_CLASS = "sift-shield";

  /*
   * Instant local pre-blocks. A high-precision hit covers the image with
   * zero network latency; the vision call is skipped entirely.
   */
  const GENERATOR_HOSTS = /(openai|midjourney|dall[-_]?e|stability|ideogram|leonardo|thispersondoesnotexist|thiscatdoesnotexist|thisponydoesnotexist|generated\.photos|deepai|nightcafe|craiyon|flux1|stablediffusion)/i;
  const AI_ALT = /\b(ai[- ]?generated|midjourney|dall[- ]?e|stable diffusion|generated (with|by|using) ai|ai art)\b/i;

  function localVerdict(img) {
    const src = img.currentSrc || img.src || "";
    if (GENERATOR_HOSTS.test(src)) return { ai: 1, confidence: "high", local: "host" };

    if (AI_ALT.test(img.alt || "")) return { ai: 1, confidence: "high", local: "alt" };

    // Image dimensions deliberately do NOT pre-block here: plain real
    // photos are uploaded at generator-shaped sizes (1024x1024 etc.) all
    // the time, and a cover that survives the vision judge is worse than
    // one short checking cover.
    return null;
  }

  const covers = new Map();
  const positionedParents = new Map();
  const scored = new WeakSet();
  const pending = [];

  let batchTimer = null;
  let flushing = false;
  let scoreCalls = 0;
  let enabled = true;
  let flagged = false;
  let lastVerdict = null;
  let markUrl = "";

  try {
    markUrl = chrome.runtime.getURL("icons/mark.svg");
  } catch {
    markUrl = "";
  }

  function mark() {
    const img = document.createElement("img");
    img.src = markUrl;
    img.alt = "";
    img.setAttribute("aria-hidden", "true");
    // Our own overlay art must never be hidden by the shield rule.
    img.dataset.siftSafe = "1";
    return img;
  }

  /* ------------------------------------------------------------------ */
  /* zero glimpse: nothing is painted before it is judged                */
  /* ------------------------------------------------------------------ */

  /*
   * The stylesheet hides `img:not([data-sift-safe])` while <html> carries
   * the shield class. Hiding is synchronous and happens before the parser
   * can paint a single image; revealing is deliberate.
   */
  function armHide() {
    const apply = () => {
      try {
        document.documentElement.classList.add(HIDE_CLASS);
        return true;
      } catch {
        return false;
      }
    };

    if (apply()) return;

    // Very early document_start: <html> does not exist yet. Apply the moment
    // the parser creates it, before any image inside it can paint.
    try {
      const obs = new MutationObserver(() => {
        if (apply()) obs.disconnect();
      });
      obs.observe(document, { childList: true, subtree: true });
    } catch {
      /* ignore */
    }
  }

  function disarmHide() {
    try {
      document.documentElement.classList.remove(HIDE_CLASS);
    } catch {
      /* ignore */
    }
  }

  /* Judged real, too small to matter, or out of budget: let it paint. */
  function markSafe(img, why = "clear") {
    if (!(img instanceof HTMLImageElement)) return;
    img.dataset.siftSafe = "1";
    img.dataset.siftWhy = why;
  }

  function markAllSafe() {
    for (const img of document.querySelectorAll("img")) markSafe(img, "off");
  }

  function isSafe(img) {
    return img.dataset.siftSafe === "1";
  }

  /* ------------------------------------------------------------------ */
  /* messaging                                                           */
  /* ------------------------------------------------------------------ */

  function send(msg) {
    return new Promise((resolve) => {
      try {
        chrome.runtime.sendMessage(msg, (reply) => {
          if (chrome.runtime.lastError) return resolve(null);
          resolve(reply);
        });
      } catch {
        resolve(null);
      }
    });
  }

  /* ------------------------------------------------------------------ */
  /* the cover                                                           */
  /* ------------------------------------------------------------------ */

  function positionParent(parent) {
    const entry = positionedParents.get(parent);
    if (entry) {
      entry.count += 1;
      return;
    }

    const prev = parent.style.position;
    const changed = getComputedStyle(parent).position === "static";
    if (changed) parent.style.position = "relative";
    positionedParents.set(parent, { count: 1, prev, changed });
  }

  function unpositionParent(parent) {
    const entry = positionedParents.get(parent);
    if (!entry) return;

    entry.count -= 1;
    if (entry.count > 0) return;

    if (entry.changed) parent.style.position = entry.prev;
    positionedParents.delete(parent);
  }

  function positionCover(img) {
    const entry = covers.get(img);
    if (!entry) return;

    const { cover, parent } = entry;
    const rect = img.getBoundingClientRect();
    const parentRect = parent.getBoundingClientRect();

    cover.style.left = `${rect.left - parentRect.left + parent.scrollLeft}px`;
    cover.style.top = `${rect.top - parentRect.top + parent.scrollTop}px`;
    cover.style.width = `${rect.width}px`;
    cover.style.height = `${rect.height}px`;

    cover.classList.toggle("sift-cover-small", rect.width < 170 || rect.height < 140);
    cover.classList.toggle("sift-cover-tiny", rect.width < 90 || rect.height < 70);
  }

  function checkingCount() {
    let n = 0;
    for (const entry of covers.values()) {
      if (entry.checking) n += 1;
    }
    return n;
  }

  /*
   * Capture-phase blockers: while an image is covered or blurred, no
   * pointer event may reach it, its anchor, or site tile handlers that
   * navigate on mousedown/mouseup (image grids do this).
   */
  const POINTER_EVENTS = ["mousedown", "mouseup", "pointerdown", "pointerup", "touchend"];

  function blockPointer(event) {
    event.preventDefault();
    event.stopImmediatePropagation();
  }

  function addCover(img, checking = false) {
    const existing = covers.get(img);
    if (existing) {
      if (existing.checking && !checking) upgradeCover(existing);
      return;
    }

    const parent = img.parentElement;
    if (!parent) return;

    const cover = document.createElement("div");
    cover.className = checking ? "sift-cover sift-cover-checking" : "sift-cover";

    const badge = document.createElement("span");
    badge.className = "sift-cover-badge";
    const badgeLabel = document.createElement("span");
    badgeLabel.textContent = checking ? "sift is checking" : "blocked by sift";
    badge.append(mark(), badgeLabel);

    const markImg = mark();
    markImg.className = "sift-cover-mark";

    const hint = document.createElement("span");
    hint.className = "sift-cover-hint";
    hint.textContent = checking ? "" : "tap to peek";

    cover.append(badge, markImg, hint);

    const entry = { cover, parent, observer: null, checking, blocker: null, img, since: Date.now(), ttl: null };
    covers.set(img, entry);

    // A checking cover that never resolves must not blank the image forever.
    if (checking) {
      entry.ttl = window.setTimeout(() => {
        const live = covers.get(img);
        if (live && live.checking) removeCover(img);
      }, CHECKING_TTL_MS);
    }

    if (checking) {
      // While checking, no pointer event may reach the image or its link.
      entry.blocker = blockPointer;
      for (const type of POINTER_EVENTS) cover.addEventListener(type, blockPointer, true);
    } else {
      armReveal(img, entry);
      for (const type of POINTER_EVENTS) cover.addEventListener(type, blockPointer, true);
    }

    const observer = new ResizeObserver(() => positionCover(img));
    observer.observe(img);
    entry.observer = observer;

    positionParent(parent);
    parent.appendChild(cover);
    positionCover(img);
  }

  function armReveal(img, entry) {
    const { cover } = entry;

    const reveal = (event) => {
      event.preventDefault();
      event.stopImmediatePropagation();
      unblur(img);
    };

    entry.reveal = reveal;
    cover.setAttribute("role", "button");
    cover.tabIndex = 0;
    cover.setAttribute("aria-label", "Blocked by Sift. Activate to reveal this picture.");
    cover.addEventListener("click", reveal, true);
    cover.addEventListener(
      "keydown",
      (event) => {
        if (event.key === "Enter" || event.key === " ") reveal(event);
      },
      true
    );
  }

  function upgradeCover(entry) {
    entry.checking = false;
    if (entry.ttl) {
      clearTimeout(entry.ttl);
      entry.ttl = null;
    }
    const { cover } = entry;

    cover.classList.remove("sift-cover-checking");
    for (const type of POINTER_EVENTS) cover.removeEventListener(type, blockPointer, true);

    cover.querySelector(".sift-cover-badge span:last-child").textContent = "blocked by sift";
    cover.querySelector(".sift-cover-hint").textContent = "tap to peek";
    armReveal(entry.img, entry);
  }

  function removeCover(img) {
    // Whatever happens next, this image is allowed to paint again.
    markSafe(img);

    const entry = covers.get(img);
    if (!entry) return;

    if (entry.ttl) {
      clearTimeout(entry.ttl);
      entry.ttl = null;
    }
    entry.observer.disconnect();
    entry.cover.classList.add("sift-cover-out");
    entry.cover.disabled = true;
    const cover = entry.cover;
    window.setTimeout(() => cover.remove(), 190);

    unpositionParent(entry.parent);
    covers.delete(img);
  }

  window.addEventListener(
    "resize",
    () => {
      for (const img of covers.keys()) positionCover(img);
    },
    { passive: true }
  );

  /* ------------------------------------------------------------------ */
  /* blur / reveal                                                       */
  /* ------------------------------------------------------------------ */

  function blurImage(img, verdict) {
    if (img.dataset.siftBlurred === "1") return;

    img.dataset.siftBlurred = "1";
    img.classList.add("sift-blurred");
    img.setAttribute("title", "Sift: this picture may be AI-generated. Click to reveal it.");

    // Capture phase + preventDefault means the first click can never
    // follow a link behind the image.
    img.addEventListener("click", onBlurredClick, true);
    for (const type of POINTER_EVENTS) img.addEventListener(type, blockPointer, true);

    // Keyboard users reach the anchor, not the image. Guard that path too.
    const anchor = img.closest("a");
    if (anchor && anchor.dataset.siftGuard !== "1") {
      anchor.dataset.siftGuard = "1";
      anchor.addEventListener("click", onGuardedAnchor, true);
      anchor.addEventListener("keydown", onGuardedAnchorKey, true);
    }

    addCover(img);
    send({ type: "record", imagesHidden: 1, category: verdict && verdict.category });
  }

  function onBlurredClick(event) {
    const img = event.currentTarget;
    if (img.dataset.siftRevealed === "1") return; // second click: normal behaviour

    event.preventDefault();
    event.stopImmediatePropagation();
    unblur(img);
  }

  function onGuardedAnchor(event) {
    const img = event.currentTarget.querySelector("img.sift-blurred");
    if (!img) return;

    event.preventDefault();
    event.stopImmediatePropagation();
    unblur(img);
  }

  function onGuardedAnchorKey(event) {
    if (event.key !== "Enter" && event.key !== " ") return;
    onGuardedAnchor(event);
  }

  function unblur(img) {
    img.classList.remove("sift-blurred");
    img.dataset.siftRevealed = "1";
    img.removeEventListener("click", onBlurredClick, true);
    for (const type of POINTER_EVENTS) img.removeEventListener(type, blockPointer, true);
    img.removeAttribute("title");
    removeCover(img);
  }

  /* ------------------------------------------------------------------ */
  /* page verdict                                                        */
  /* ------------------------------------------------------------------ */

  function isContentImage(img) {
    if (!(img instanceof HTMLImageElement)) return false;
    if (img.dataset.siftBlurred === "1") return false;
    if (img.dataset.siftRevealed === "1") return false;

    const rect = img.getBoundingClientRect();
    const attrW = Number(img.getAttribute("width")) || 0;
    const attrH = Number(img.getAttribute("height")) || 0;

    const width = Math.max(img.naturalWidth || 0, rect.width || 0, attrW);
    const height = Math.max(img.naturalHeight || 0, rect.height || 0, attrH);

    // An image that has not decoded yet (loading="lazy" below the fold)
    // reports naturalWidth 0 and a height of about 1px. It still has a
    // real layout width, so judge it on width alone.
    if (img.naturalWidth === 0) return width >= BLUR_MIN_EDGE;

    return width >= BLUR_MIN_EDGE && height >= BLUR_MIN_EDGE;
  }

  function blurAll(verdict) {
    let count = 0;

    for (const img of document.querySelectorAll("img")) {
      if (count >= MAX_BLUR_IMAGES) break;
      if (!isContentImage(img)) continue;
      blurImage(img, verdict);
      count += 1;
    }
  }

  /* ------------------------------------------------------------------ */
  /* per-image vision                                                    */
  /* ------------------------------------------------------------------ */

  function isScorableImage(img) {
    if (!(img instanceof HTMLImageElement)) return false;
    if (scored.has(img)) return false;
    if (img.dataset.siftBlurred === "1" || img.dataset.siftRevealed === "1") return false;
    if (img.naturalWidth === 0) return false;

    const rect = img.getBoundingClientRect();
    const width = Math.max(img.naturalWidth, rect.width || 0);
    const height = Math.max(img.naturalHeight, rect.height || 0);
    if (width < SCORE_MIN_WIDTH || height < SCORE_MIN_HEIGHT) return false;

    const src = img.currentSrc || img.src || "";
    if (!/^https?:/.test(src)) return false;
    if (/\.svg(\?|$)/i.test(src)) return false;

    return true;
  }

  /* An image with no fetchable http(s) source — an inline data URI, a blob,
   * an SVG logo — can never be judged, so it must never be hidden. An image
   * with no source at all is not furniture yet: a script may still fill it. */
  function neverJudge(img) {
    const src = img.currentSrc || img.src || "";
    if (!src) return false;
    if (!/^https?:/.test(src)) return true;
    if (/\.svg(\?|$)/i.test(src)) return true;
    return false;
  }

  function hasSource(img) {
    return Boolean(img.currentSrc || img.src || "");
  }

  function observe(img) {
    if (!enabled || flagged) return;
    if (!(img instanceof HTMLImageElement)) return;
    if (scored.has(img)) return;
    if (img.dataset.siftBlurred === "1" || img.dataset.siftRevealed === "1") return;

    // No source yet: wait for the attribute observer to hand it back.
    if (!hasSource(img)) return;

    if (neverJudge(img)) {
      // Page furniture, not content: reveal it without a round trip.
      markSafe(img, "furniture");
      return;
    }

    // A laid-out box this small is an icon or a spacer, not a picture.
    const rect = img.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0 && (rect.width < 64 || rect.height < 48)) {
      markSafe(img, "furniture");
      return;
    }

    io.observe(img);
  }

  /* The checking cover is the zero-glimpse guarantee: what the reader can
   * already see gets covered before its pixels are judged, and the verdict
   * either upgrades or removes it. Covering needs a real layout box, not
   * decoded pixels. */
  function displayBoxBigEnough(img) {
    const rect = img.getBoundingClientRect();
    return rect.width >= 100 && rect.height >= 75;
  }

  function enqueue(img, inView = true) {
    if (!enabled || flagged) return;
    if (!(img instanceof HTMLImageElement)) return;
    if (scored.has(img)) return;
    if (img.dataset.siftBlurred === "1" || img.dataset.siftRevealed === "1") return;

    // Cover first, decide later. Nothing the reader can see is left bare
    // while a verdict is on its way.
    if (inView && checkingCount() < MAX_CHECKING && displayBoxBigEnough(img)) {
      addCover(img, true);
    }

    if (img.naturalWidth === 0) {
      img.addEventListener("load", () => enqueue(img, inView), { once: true });
      img.addEventListener(
        "error",
        () => {
          scored.add(img);
          removeCover(img);
        },
        { once: true }
      );
      return;
    }

    // Instant local pre-block: known generators and AI alt text never
    // need the network.
    const local = localVerdict(img);
    if (local) {
      scored.add(img);
      blurImage(img, local);
      return;
    }

    if (!isScorableImage(img)) {
      // Icons, sprites and data-URLs are never judged; reveal them now.
      removeCover(img);
      return;
    }
    if (scoreCalls >= MAX_SCORE_CALLS) {
      // Out of budget for this page: fail open rather than blank.
      removeCover(img);
      return;
    }

    scored.add(img);
    scoreCalls += 1;

    // Deadline: an image scored off-screen has no cover, so nothing else
    // would ever reveal it if the judge stalled.
    window.setTimeout(() => {
      if (!covers.has(img) && img.dataset.siftBlurred !== "1") markSafe(img);
    }, CHECKING_TTL_MS * 2);

    pending.push({
      img,
      src: img.currentSrc || img.src || "",
      alt: img.alt || ""
    });

    if (pending.length >= BATCH_SIZE) flushBatch();
    else scheduleBatch();
  }

  function scheduleBatch() {
    if (batchTimer) return;
    batchTimer = setTimeout(() => {
      batchTimer = null;
      flushBatch();
    }, BATCH_DELAY_MS);
  }

  async function flushBatch() {
    if (flushing) return;
    if (batchTimer) {
      clearTimeout(batchTimer);
      batchTimer = null;
    }
    if (!pending.length || !enabled || flagged) return;

    const chunk = pending.splice(0, BATCH_SIZE);
    flushing = true;

    try {
      const reply = await send({
        type: "scoreImages",
        items: chunk.map(({ src, alt }) => ({ src, alt }))
      });

      const results = reply && Array.isArray(reply.results) ? reply.results : [];
      const bySrc = new Map();
      for (const result of results) {
        if (result && result.src) bySrc.set(result.src, result);
      }

      for (const item of chunk) {
        const verdict = bySrc.get(item.src);
        const entry = covers.get(item.img);

        if (flagged) continue; // blurAll already handled every image

        if (!verdict || verdict.ok === false) {
          // Fail open, and do not leave the reader staring at a spinner.
          removeCover(item.img);
          continue;
        }

        if (verdict.blur) {
          blurImage(item.img, verdict);
        } else {
          removeCover(item.img);
        }
      }
    } finally {
      flushing = false;
      if (pending.length && !flagged) scheduleBatch();
    }
  }

  const io = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        io.unobserve(entry.target);

        const img = entry.target;
        if (scored.has(img)) continue;
        if (img.dataset.siftBlurred === "1" || img.dataset.siftRevealed === "1") continue;

        // The observer fires one to two viewports early (prefetch margin).
        // What the reader can already see gets a checking cover; the rest
        // is scored silently so a verdict is waiting before it scrolls in.
        const rect = img.getBoundingClientRect();
        const inView =
          rect.top < window.innerHeight + 100 &&
          rect.bottom > -100 &&
          rect.left < window.innerWidth + 100 &&
          rect.right > -100;

        enqueue(img, inView);
      }
    },
    { rootMargin: PREFETCH_MARGIN, threshold: 0.01 }
  );

  /* ------------------------------------------------------------------ */
  /* observation                                                         */
  /* ------------------------------------------------------------------ */

  function scan(root) {
    if (!enabled) return;
    const scope = root && root.querySelectorAll ? root : document;
    for (const img of scope.querySelectorAll("img")) observe(img);
  }

  function watchDom() {
    const observer = new MutationObserver((mutations) => {
      for (const mutation of mutations) {
        if (mutation.type === "attributes") {
          // A lazy loader swapped in a real picture after we cleared the
          // placeholder: judge the real thing, not the placeholder.
          const img = mutation.target;
          if (
            img instanceof HTMLImageElement &&
            img.dataset.siftSafe === "1" &&
            img.dataset.siftWhy === "furniture" &&
            /^https?:/.test(img.currentSrc || img.src || "")
          ) {
            delete img.dataset.siftSafe;
            observe(img);
          }
          continue;
        }

        for (const node of mutation.addedNodes) {
          if (node.nodeType !== 1) continue;

          if (node.tagName === "IMG") {
            if (flagged) {
              if (isContentImage(node)) blurImage(node, lastVerdict);
            } else {
              observe(node);
            }
            continue;
          }

          if (!node.querySelectorAll) continue;
          for (const img of node.querySelectorAll("img")) {
            if (flagged) {
              if (isContentImage(img)) blurImage(img, lastVerdict);
            } else {
              observe(img);
            }
          }
        }
      }
    });

    observer.observe(document.documentElement, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["src", "srcset"]
    });
  }

  /* ------------------------------------------------------------------ */
  /* verdict                                                             */
  /* ------------------------------------------------------------------ */

  document.addEventListener("sift:verdict", (event) => {
    if (!enabled) return;

    const verdict = event.detail;
    if (!verdict || !verdict.blur) return;

    flagged = true;
    lastVerdict = verdict;
    pending.length = 0;
    blurAll(verdict);
  });

  /* ------------------------------------------------------------------ */
  /* the gate                                                            */
  /* ------------------------------------------------------------------ */

  /*
   * Runs at document_start on window capture, before the site's own
   * handlers exist. Some sites (Bing Images) open a detail pane from a
   * document-level capture handler, which no listener on the cover itself
   * can stop. Registered first, this gate intercepts every pointer event
   * aimed at a covered or blurred image before the page can act on it.
   */
  let gateArmed = false;

  function gate(event) {
    if (covers.size === 0) return;

    const target = event.target;
    if (!(target instanceof Element)) return;

    const coverHit = target.closest(".sift-cover");
    if (coverHit) {
      event.preventDefault();
      event.stopImmediatePropagation();
      if (event.type === "click") {
        for (const [img, entry] of covers) {
          if (entry.cover === coverHit) {
            if (!entry.checking) unblur(img);
            break;
          }
        }
      }
      return;
    }

    if (target instanceof HTMLImageElement && target.dataset.siftBlurred === "1") {
      event.preventDefault();
      event.stopImmediatePropagation();
      if (event.type === "click") unblur(target);
    }
  }

  function armGate() {
    if (gateArmed) return;
    gateArmed = true;
    for (const type of [...POINTER_EVENTS, "click"]) {
      window.addEventListener(type, gate, true);
    }
  }

  /* ------------------------------------------------------------------ */
  /* boot                                                                */
  /* ------------------------------------------------------------------ */

  async function boot() {
    // Read settings directly. This avoids waking the service worker just to
    // ask whether Sift is on.
    let stored = {};
    try {
      stored = await chrome.storage.local.get(["enabled", "blurImages", "pausedSites"]);
    } catch {
      stored = {};
    }

    enabled = stored.enabled !== false && stored.blurImages !== false;
    const paused = Array.isArray(stored.pausedSites) ? stored.pausedSites : [];

    if (!enabled || paused.includes(location.hostname)) {
      // Sift is off here: give the page back, untouched. Paused also drops
      // `enabled`, so the sift:verdict listener cannot cover anything even
      // if the page scorer still fires.
      if (paused.includes(location.hostname)) enabled = false;
      disarmHide();
      markAllSafe();
      return;
    }

    // Settings say on. The shield class was already applied synchronously at
    // document_start, so nothing has painted uncovered in the meantime.
    armHide();
    watchDom();
    scan(document);
    document.addEventListener("DOMContentLoaded", () => scan(document), { once: true });
    startFailsafe();
  }

  /*
   * Nothing the reader can see stays hidden forever. The sweep only touches
   * images inside the viewport: a slow or broken judge can never leave a
   * page full of blank rectangles. Images below the fold are left alone —
   * they are not hidden by anything, and marking them safe here would make
   * them unjudgeable later, so they would paint uncovered the moment the
   * reader scrolled to them.
   */
  function startFailsafe() {
    const sweep = () => {
      if (!enabled) return;
      for (const img of document.querySelectorAll("img")) {
        if (covers.has(img)) continue; // a cover owns it
        if (scored.has(img)) continue; // a verdict is still on its way
        const rect = img.getBoundingClientRect();
        const visible =
          rect.width > 0 &&
          rect.height > 0 &&
          rect.top < window.innerHeight &&
          rect.bottom > 0 &&
          rect.left < window.innerWidth &&
          rect.right > 0;
        if (!visible) continue;
        markSafe(img, "failsafe");
      }
      window.setTimeout(sweep, FAILSAFE_MS);
    };
    window.setTimeout(sweep, FAILSAFE_MS);
  }

  chrome.storage.onChanged.addListener((changes, area) => {
    if (area !== "local") return;
    if (changes.enabled || changes.blurImages || changes.pausedSites) location.reload();
  });

  /* ------------------------------------------------------------------ */
  /* messages from the popup and the context menu                        */
  /* ------------------------------------------------------------------ */

  chrome.runtime.onMessage.addListener((msg, sender, reply) => {
    if (!msg || typeof msg.type !== "string") return;

    if (msg.type === "siftCount") {
      // What this tab actually shows, not what the week's counter says.
      reply({
        covers: covers.size,
        blurred: document.querySelectorAll("img.sift-blurred").length,
        revealed: document.querySelectorAll('[data-sift-revealed="1"]').length
      });
      return;
    }

    if (msg.type === "siftRevealAll") {
      let revealed = 0;
      for (const img of [...covers.keys()]) {
        unblur(img);
        revealed += 1;
      }
      reply({ ok: true, revealed });
      return true;
    }
  });

  // Both of these must exist before the page's own scripts run: the gate
  // stops clicks, and the shield class stops the very first paint.
  armHide();
  armGate();

  boot();
})();
