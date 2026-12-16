/* Sift — popup */

const toggle = document.getElementById("toggle");
const siteRow = document.getElementById("siteRow");
const siteLabel = document.getElementById("siteLabel");
const siteToggle = document.getElementById("siteToggle");
const statNum = document.getElementById("statNum");
const statLabel = document.getElementById("statLabel");
const statPages = document.getElementById("statPages");
const statTab = document.getElementById("statTab");
const statTabLabel = document.getElementById("statTabLabel");
const keysRow = document.getElementById("keysRow");
const engineDot = document.getElementById("engineDot");
const engineText = document.getElementById("engineText");
const versionEl = document.getElementById("version");

let siteHost = "";

/* The version comes from the manifest, so the popup can never claim a
 * release the bundle is not. */
try {
  const v = chrome.runtime.getManifest().version;
  versionEl.textContent = `v${v.replace(/\.0$/, "")}`;
} catch {
  /* ignore */
}

function shortHost(host) {
  return host.replace(/^www\./, "");
}

/* A real check, not a claim: is the model actually in this bundle? */
async function modelReady() {
  try {
    const res = await fetch(chrome.runtime.getURL("model/sift-local.onnx"), {
      method: "HEAD"
    });
    return res.ok;
  } catch {
    return false;
  }
}

function renderEngine(ready) {
  engineDot.classList.toggle("ready", ready);
  engineText.innerHTML = ready
    ? "<b>On-device model</b> · ready"
    : "<b>Second opinion</b> · model not in this build";
}

/* How many covers the page the user is actually looking at carries right
 * now. Asked the content script, so the number is the tab's truth even
 * when the weekly counter has already been flushed. */
function tabCovers(tabId) {
  return new Promise((resolve) => {
    try {
      chrome.tabs.sendMessage(tabId, { type: "siftCount" }, (reply) => {
        if (chrome.runtime.lastError) return resolve(null);
        resolve(reply || null);
      });
    } catch {
      resolve(null);
    }
  });
}

async function render() {
  try {
    const [state, tab, ready] = await Promise.all([
      chrome.runtime.sendMessage({ type: "getState" }),
      chrome.tabs.query({ active: true, currentWindow: true }).then(([t]) => t || null),
      modelReady()
    ]);

    toggle.checked = Boolean(state.enabled && state.blurImages);

    const n = state.stats ? state.stats.images : 0;
    statNum.textContent = n.toLocaleString();
    statLabel.textContent = n
      ? `${n === 1 ? "picture" : "pictures"} covered this week`
      : "No pictures covered yet this week";
    statPages.textContent = (state.stats ? state.stats.pages : 0).toLocaleString();

    renderEngine(ready);

    siteHost = tab && tab.url && /^https?:/i.test(tab.url) ? new URL(tab.url).hostname : "";
    if (siteHost && state.enabled) {
      const paused = state.pausedSites.includes(siteHost);
      siteRow.hidden = false;
      siteLabel.textContent = `Pause on ${shortHost(siteHost)}`;
      siteToggle.checked = paused;
    } else {
      siteRow.hidden = true;
    }

    keysRow.hidden = false;

    if (siteHost && tab && typeof tab.id === "number") {
      const counts = await tabCovers(tab.id);
      if (counts) {
        statTab.textContent = String(counts.covers);
        statTabLabel.textContent = counts.covers === 1 ? "cover on this tab" : "covers on this tab";
      } else {
        statTab.textContent = "0";
        statTabLabel.textContent = "no covers on this tab";
      }
    }
  } catch {
    statLabel.textContent = "Sift is waking up. Try again.";
  }
}

toggle.addEventListener("change", async () => {
  const on = toggle.checked;
  await chrome.runtime.sendMessage({
    type: "setSettings",
    patch: { enabled: on, blurImages: on }
  });
  render();
});

siteToggle.addEventListener("change", async () => {
  if (!siteHost) return;
  const state = await chrome.runtime.sendMessage({ type: "getState" });
  const paused = new Set(state.pausedSites);
  if (siteToggle.checked) paused.add(siteHost);
  else paused.delete(siteHost);
  await chrome.runtime.sendMessage({
    type: "setSettings",
    patch: { pausedSites: [...paused] }
  });
  render();
});

render();
