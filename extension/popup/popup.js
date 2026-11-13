/* Sift — popup */

const toggle = document.getElementById("toggle");
const siteRow = document.getElementById("siteRow");
const siteLabel = document.getElementById("siteLabel");
const siteToggle = document.getElementById("siteToggle");
const statNum = document.getElementById("statNum");
const statLabel = document.getElementById("statLabel");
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

async function activeHost() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab || !tab.url || !/^https?:/i.test(tab.url)) return "";
    return new URL(tab.url).hostname;
  } catch {
    return "";
  }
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

async function render() {
  try {
    const [state, host, ready] = await Promise.all([
      chrome.runtime.sendMessage({ type: "getState" }),
      activeHost(),
      modelReady()
    ]);

    toggle.checked = Boolean(state.enabled && state.blurImages);

    const n = state.stats ? state.stats.images : 0;
    statNum.textContent = n.toLocaleString();
    statLabel.textContent = n
      ? `${n === 1 ? "picture" : "pictures"} covered this week`
      : "No pictures covered yet this week";

    renderEngine(ready);

    siteHost = host;
    if (host && state.enabled) {
      const paused = state.pausedSites.includes(host);
      siteRow.hidden = false;
      siteLabel.textContent = `Pause on ${shortHost(host)}`;
      siteToggle.checked = paused;
    } else {
      siteRow.hidden = true;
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
