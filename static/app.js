const HISTORY_KEY = "sonicdrop_history_v1";
const THEME_KEY = "sonicdrop_theme_v1";
const SAMPLE_URL = "https://www.youtube.com/watch?v=jNQXAC9IVRw";

const state = {
  currentMeta: null,
  selectedFormat: "mp3",
  selectedBitrate: "320",
  activeEventSource: null,
  currentJob: null,
  playlist: null,
  history: [],
};

// Elements
const $ = (id) => document.getElementById(id);

const themeToggle = $("themeToggle");
const fetchForm = $("fetchForm");
const urlInput = $("urlInput");
const clearBtn = $("clearBtn");
const pasteBtn = $("pasteBtn");
const sampleBtn = $("sampleBtn");
const fetchBtn = $("fetchBtn");
const errorBanner = $("errorBanner");
const errorText = $("errorText");
const errorClose = $("errorClose");

const videoWorkspace = $("videoWorkspace");
const videoThumb = $("videoThumb");
const videoDuration = $("videoDuration");
const thumbDlBtn = $("thumbDlBtn");
const videoChannel = $("videoChannel");
const videoViews = $("videoViews");
const videoDate = $("videoDate");
const dateDot = $("dateDot");
const videoTitle = $("videoTitle");
const estSizeLabel = $("estSizeLabel");

const formatPills = $("formatPills");
const bitrateGroup = $("bitrateGroup");
const bitratePills = $("bitratePills");

const studioOptionsToggle = $("studioOptionsToggle");
const studioDrawer = $("studioDrawer");
const trimToggle = $("trimToggle");
const trimControls = $("trimControls");
const trimStart = $("trimStart");
const trimEnd = $("trimEnd");
const timelineFill = $("timelineFill");
const trimSummaryLabel = $("trimSummaryLabel");
const timelineMaxLabel = $("timelineMaxLabel");

const embedArtToggle = $("embedArtToggle");
const metaTitleInput = $("metaTitleInput");
const metaArtistInput = $("metaArtistInput");
const metaAlbumInput = $("metaAlbumInput");

const copyInfoBtn = $("copyInfoBtn");
const convertBtn = $("convertBtn");
const convertBtnText = $("convertBtnText");

const progressPanel = $("progressPanel");
const progressMessage = $("progressMessage");
const progressSpeed = $("progressSpeed");
const progressEta = $("progressEta");
const progressPct = $("progressPct");
const progressBarFill = $("progressBarFill");
const stageSteps = $("stageSteps");

const resultPanel = $("resultPanel");
const resultFileMeta = $("resultFileMeta");
const playPauseBtn = $("playPauseBtn");
const playerTrackTitle = $("playerTrackTitle");
const playerCurrentTime = $("playerCurrentTime");
const playerTotalTime = $("playerTotalTime");
const seekSlider = $("seekSlider");
const volumeSlider = $("volumeSlider");
const audioEl = $("audioEl");
const downloadBtn = $("downloadBtn");
const convertAnotherBtn = $("convertAnotherBtn");

const playlistWorkspace = $("playlistWorkspace");
const playlistTitle = $("playlistTitle");
const playlistMeta = $("playlistMeta");
const playlistList = $("playlistList");
const playlistFormatSelect = $("playlistFormatSelect");
const convertAllBtn = $("convertAllBtn");

const historyGrid = $("historyGrid");
const historyCountBadge = $("historyCountBadge");
const clearHistoryBtn = $("clearHistoryBtn");
const toastContainer = $("toastContainer");

// Helpers
function toast(message, type = "info") {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  toastContainer.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transform = "translateY(8px)";
    el.style.transition = "opacity 0.2s, transform 0.2s";
    setTimeout(() => el.remove(), 220);
  }, 3000);
}

function showError(msg) {
  errorText.textContent = msg;
  errorBanner.classList.remove("hidden");
}

function hideError() {
  errorBanner.classList.add("hidden");
}

function formatBytes(bytes) {
  if (!bytes || bytes <= 0) return "—";
  const mb = bytes / (1024 * 1024);
  if (mb >= 1) return `${mb.toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function formatViews(num) {
  if (!num) return "YouTube";
  if (num >= 1e9) return `${(num / 1e9).toFixed(1)}B views`;
  if (num >= 1e6) return `${(num / 1e6).toFixed(1)}M views`;
  if (num >= 1e3) return `${(num / 1e3).toFixed(1)}K views`;
  return `${num} views`;
}

function formatSeconds(sec) {
  if (!sec || isNaN(sec) || sec < 0) return "0:00";
  const total = Math.floor(sec);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (h > 0) return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  return `${m}:${String(s).padStart(2, "0")}`;
}

function parseTimestamp(str) {
  if (!str) return null;
  const parts = str.trim().split(":").map((p) => Number(p));
  if (parts.some((n) => isNaN(n) || n < 0)) return null;
  if (parts.length === 1) return parts[0];
  if (parts.length === 2) return parts[0] * 60 + parts[1];
  if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
  return null;
}

// Theme
function initTheme() {
  const saved = localStorage.getItem(THEME_KEY) || "dark";
  document.documentElement.setAttribute("data-theme", saved);
}

themeToggle.addEventListener("click", () => {
  const current = document.documentElement.getAttribute("data-theme") || "dark";
  const next = current === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem(THEME_KEY, next);
});

// Input UX
urlInput.addEventListener("input", () => {
  clearBtn.hidden = !urlInput.value;
});

clearBtn.addEventListener("click", () => {
  urlInput.value = "";
  clearBtn.hidden = true;
  urlInput.focus();
});

pasteBtn.addEventListener("click", async () => {
  try {
    const text = await navigator.clipboard.readText();
    if (text && text.trim()) {
      urlInput.value = text.trim();
      clearBtn.hidden = false;
      toast("Link pasted from clipboard", "success");
      fetchForm.requestSubmit();
    } else {
      toast("Clipboard is empty", "error");
    }
  } catch {
    toast("Clipboard permission denied — press Ctrl+V", "error");
    urlInput.focus();
  }
});

sampleBtn.addEventListener("click", () => {
  urlInput.value = SAMPLE_URL;
  clearBtn.hidden = false;
  fetchForm.requestSubmit();
});

errorClose.addEventListener("click", hideError);

// Studio Accordion
studioOptionsToggle.addEventListener("click", () => {
  const expanded = studioOptionsToggle.getAttribute("aria-expanded") === "true";
  studioOptionsToggle.setAttribute("aria-expanded", String(!expanded));
  studioDrawer.classList.toggle("hidden", expanded);
});

// Format & Bitrate
function updateFormatUI() {
  const fmt = state.selectedFormat;
  const br = state.selectedBitrate;
  const supportsBitrate = fmt === "mp3" || fmt === "m4a" || fmt === "opus";
  bitrateGroup.classList.toggle("hidden", !supportsBitrate);

  if (state.currentMeta && state.currentMeta.estimated_sizes) {
    const sizes = state.currentMeta.estimated_sizes;
    let est = 0;
    if (fmt === "mp3") est = sizes[br] || 0;
    else est = sizes[fmt] || 0;
    estSizeLabel.textContent = est ? `Est. ~${formatBytes(est)}` : "Est. —";
  }

  const label = supportsBitrate ? `${fmt.toUpperCase()} (${br}k)` : fmt.toUpperCase();
  convertBtnText.textContent = `Convert to ${label}`;
}

formatPills.addEventListener("click", (e) => {
  const btn = e.target.closest(".pill");
  if (!btn) return;
  formatPills.querySelectorAll(".pill").forEach((p) => p.classList.remove("active"));
  btn.classList.add("active");
  state.selectedFormat = btn.dataset.format;
  updateFormatUI();
});

bitratePills.addEventListener("click", (e) => {
  const btn = e.target.closest(".pill");
  if (!btn) return;
  bitratePills.querySelectorAll(".pill").forEach((p) => p.classList.remove("active"));
  btn.classList.add("active");
  state.selectedBitrate = btn.dataset.bitrate;
  updateFormatUI();
});

// Trimmer
function updateTimelineVisual() {
  const dur = state.currentMeta?.duration || 0;
  timelineMaxLabel.textContent = formatSeconds(dur);
  if (!trimToggle.checked || dur <= 0) {
    timelineFill.style.left = "0%";
    timelineFill.style.width = "100%";
    trimSummaryLabel.textContent = "Full duration";
    return;
  }
  const s = Math.max(0, Math.min(dur, parseTimestamp(trimStart.value) ?? 0));
  const e = Math.max(s + 1, Math.min(dur, parseTimestamp(trimEnd.value) ?? dur));
  const leftPct = (s / dur) * 100;
  const widthPct = Math.max(2, ((e - s) / dur) * 100);
  timelineFill.style.left = `${leftPct}%`;
  timelineFill.style.width = `${widthPct}%`;
  trimSummaryLabel.textContent = `Clip: ${formatSeconds(e - s)}`;
}

trimToggle.addEventListener("change", () => {
  trimControls.setAttribute("aria-disabled", String(!trimToggle.checked));
  updateTimelineVisual();
});

trimStart.addEventListener("input", updateTimelineVisual);
trimEnd.addEventListener("input", updateTimelineVisual);

document.querySelectorAll(".mini-chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    const dur = state.currentMeta?.duration || 0;
    if (!dur) return;
    const preset = chip.dataset.preset;
    if (preset === "full") {
      trimStart.value = "0:00";
      trimEnd.value = formatSeconds(dur);
    } else if (preset === "first30") {
      trimStart.value = "0:00";
      trimEnd.value = formatSeconds(Math.min(30, dur));
    } else if (preset === "first60") {
      trimStart.value = "0:00";
      trimEnd.value = formatSeconds(Math.min(60, dur));
    } else if (preset === "middle30") {
      const mid = Math.max(0, Math.floor(dur / 2 - 15));
      trimStart.value = formatSeconds(mid);
      trimEnd.value = formatSeconds(Math.min(dur, mid + 30));
    }
    updateTimelineVisual();
  });
});

// Fetch Metadata
function setFetchLoading(loading) {
  fetchBtn.disabled = loading;
  fetchBtn.querySelector(".btn-label").textContent = loading ? "Analyzing..." : "Analyze Link";
  fetchBtn.querySelector(".spinner").classList.toggle("hidden", !loading);
  fetchBtn.querySelector(".btn-arrow").classList.toggle("hidden", loading);
}

fetchForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const url = urlInput.value.trim();
  if (!url) return;

  hideError();
  closeActiveStream();
  setFetchLoading(true);
  progressPanel.classList.add("hidden");
  resultPanel.classList.add("hidden");

  try {
    const res = await fetch("/api/info", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Could not analyze this YouTube link.");
    }

    if (data.type === "playlist") {
      renderPlaylist(data);
    } else {
      renderVideoMeta(data);
    }
  } catch (err) {
    showError(err.message || "Failed to fetch video info.");
  } finally {
    setFetchLoading(false);
  }
});

function renderVideoMeta(meta) {
  state.currentMeta = meta;
  playlistWorkspace.classList.add("hidden");
  videoWorkspace.classList.remove("hidden");

  videoThumb.src = meta.thumbnail || "";
  videoDuration.textContent = meta.duration_formatted || "0:00";
  videoChannel.textContent = meta.channel || "YouTube";
  videoViews.textContent = formatViews(meta.view_count);
  if (meta.upload_date) {
    videoDate.textContent = meta.upload_date;
    dateDot.classList.remove("hidden");
  } else {
    videoDate.textContent = "";
    dateDot.classList.add("hidden");
  }
  videoTitle.textContent = meta.title;

  metaTitleInput.value = meta.title || "";
  metaArtistInput.value = meta.channel || "";
  metaAlbumInput.value = "YouTube Audio";

  trimStart.value = "0:00";
  trimEnd.value = formatSeconds(Math.min(30, meta.duration || 30));
  trimToggle.checked = false;
  trimControls.setAttribute("aria-disabled", "true");
  updateTimelineVisual();
  updateFormatUI();

  videoWorkspace.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

// Thumbnail download & Copy Info
thumbDlBtn.addEventListener("click", () => {
  if (!state.currentMeta?.thumbnail) return;
  const dlUrl = `/api/thumbnail?url=${encodeURIComponent(state.currentMeta.thumbnail)}&title=${encodeURIComponent(state.currentMeta.title || "cover")}`;
  const a = document.createElement("a");
  a.href = dlUrl;
  a.download = "";
  document.body.appendChild(a);
  a.click();
  a.remove();
  toast("Downloading HD cover image...", "success");
});

copyInfoBtn.addEventListener("click", async () => {
  if (!state.currentMeta) return;
  const text = `${state.currentMeta.title} — ${state.currentMeta.channel}\n${state.currentMeta.url}`;
  try {
    await navigator.clipboard.writeText(text);
    toast("Track info copied!", "success");
  } catch {
    toast("Could not copy to clipboard", "error");
  }
});

// Conversion & Progress
function closeActiveStream() {
  if (state.activeEventSource) {
    state.activeEventSource.close();
    state.activeEventSource = null;
  }
}

const STAGE_ORDER = ["fetching", "downloading", "converting", "tagging", "done"];

function updateStageIndicators(status) {
  const idx = STAGE_ORDER.indexOf(status);
  stageSteps.querySelectorAll("span").forEach((el) => {
    const sIdx = STAGE_ORDER.indexOf(el.dataset.stage);
    el.classList.toggle("done", idx > sIdx || status === "done");
    el.classList.toggle("active", idx === sIdx && status !== "done");
  });
}

convertBtn.addEventListener("click", async () => {
  if (!state.currentMeta) return;
  hideError();
  closeActiveStream();

  let startTime = null;
  let endTime = null;
  if (trimToggle.checked) {
    startTime = parseTimestamp(trimStart.value);
    endTime = parseTimestamp(trimEnd.value);
    if (startTime === null || endTime === null || endTime <= startTime) {
      showError("Invalid trim timestamps. Ensure End time is greater than Start time (MM:SS).");
      return;
    }
  }

  convertBtn.disabled = true;
  progressPanel.classList.remove("hidden");
  resultPanel.classList.add("hidden");
  progressBarFill.style.width = "4%";
  progressPct.textContent = "4%";
  progressMessage.textContent = "Starting conversion...";
  progressSpeed.textContent = "";
  progressEta.textContent = "";
  updateStageIndicators("fetching");

  try {
    const res = await fetch("/api/convert", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url: state.currentMeta.url,
        format: state.selectedFormat,
        bitrate: state.selectedBitrate,
        title: metaTitleInput.value.trim() || state.currentMeta.title,
        artist: metaArtistInput.value.trim() || state.currentMeta.channel,
        album: metaAlbumInput.value.trim() || "YouTube Audio",
        embed_art: embedArtToggle.checked,
        start_time: startTime,
        end_time: endTime,
      }),
    });
    const job = await res.json();
    if (!res.ok) throw new Error(job.detail || "Failed to start conversion.");

    state.currentJob = job;
    listenToJob(job.job_id);
  } catch (err) {
    convertBtn.disabled = false;
    progressPanel.classList.add("hidden");
    showError(err.message);
  }
});

function listenToJob(jobId) {
  const es = new EventSource(`/api/events/${jobId}`);
  state.activeEventSource = es;

  es.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      handleJobUpdate(data);
      if (data.status === "done" || data.status === "error") {
        es.close();
        state.activeEventSource = null;
      }
    } catch {
      // ignore parse errors
    }
  };

  es.onerror = () => {
    es.close();
    state.activeEventSource = null;
    pollJobStatus(jobId);
  };
}

async function pollJobStatus(jobId) {
  try {
    const res = await fetch(`/api/status/${jobId}`);
    if (!res.ok) return;
    const data = await res.json();
    handleJobUpdate(data);
    if (data.status !== "done" && data.status !== "error") {
      setTimeout(() => pollJobStatus(jobId), 900);
    }
  } catch {
    setTimeout(() => pollJobStatus(jobId), 1500);
  }
}

function handleJobUpdate(job) {
  state.currentJob = job;
  progressBarFill.style.width = `${Math.max(4, job.progress || 0)}%`;
  progressPct.textContent = `${Math.round(job.progress || 0)}%`;
  progressMessage.textContent = job.message || "Processing...";
  progressSpeed.textContent = job.speed || "";
  progressEta.textContent = job.eta ? `ETA ${job.eta}` : "";
  updateStageIndicators(job.status);

  if (job.status === "done") {
    convertBtn.disabled = false;
    progressPanel.classList.add("hidden");
    showResult(job);
    saveToHistory(job);
    toast("Your audio is ready!", "success");
  } else if (job.status === "error") {
    convertBtn.disabled = false;
    progressPanel.classList.add("hidden");
    showError(job.error || "Conversion failed.");
    toast("Conversion failed", "error");
  }
}

function showResult(job) {
  resultPanel.classList.remove("hidden");
  const brLabel = ["mp3", "m4a", "opus"].includes(job.format) ? ` · ${job.bitrate} kbps` : "";
  resultFileMeta.textContent = `${job.format.toUpperCase()}${brLabel} · ${formatBytes(job.file_size)}`;
  playerTrackTitle.textContent = job.filename || job.title || "Converted Audio";
  downloadBtn.href = job.download_url;
  downloadBtn.setAttribute("download", job.filename || `audio.${job.format}`);

  audioEl.src = job.stream_url;
  audioEl.volume = Number(volumeSlider.value);
  audioEl.load();
  updatePlayIcon(false);
  seekSlider.value = 0;
  playerCurrentTime.textContent = "0:00";
  playerTotalTime.textContent = formatSeconds(job.duration || 0);
}

// Custom Audio Player
function updatePlayIcon(playing) {
  playPauseBtn.querySelector(".icon-play").classList.toggle("hidden", playing);
  playPauseBtn.querySelector(".icon-pause").classList.toggle("hidden", !playing);
}

playPauseBtn.addEventListener("click", () => {
  if (!audioEl.src) return;
  if (audioEl.paused) {
    audioEl.play().catch(() => {});
  } else {
    audioEl.pause();
  }
});

audioEl.addEventListener("play", () => updatePlayIcon(true));
audioEl.addEventListener("pause", () => updatePlayIcon(false));
audioEl.addEventListener("ended", () => updatePlayIcon(false));
audioEl.addEventListener("loadedmetadata", () => {
  playerTotalTime.textContent = formatSeconds(audioEl.duration);
});
audioEl.addEventListener("timeupdate", () => {
  if (audioEl.duration) {
    seekSlider.value = (audioEl.currentTime / audioEl.duration) * 100;
    playerCurrentTime.textContent = formatSeconds(audioEl.currentTime);
  }
});

seekSlider.addEventListener("input", () => {
  if (audioEl.duration) {
    audioEl.currentTime = (Number(seekSlider.value) / 100) * audioEl.duration;
  }
});

volumeSlider.addEventListener("input", () => {
  audioEl.volume = Number(volumeSlider.value);
});

convertAnotherBtn.addEventListener("click", () => {
  audioEl.pause();
  resultPanel.classList.add("hidden");
  urlInput.value = "";
  clearBtn.hidden = true;
  urlInput.focus();
  window.scrollTo({ top: 0, behavior: "smooth" });
});

// Playlist Mode
function renderPlaylist(pl) {
  state.playlist = pl;
  videoWorkspace.classList.add("hidden");
  playlistWorkspace.classList.remove("hidden");
  playlistTitle.textContent = pl.title;
  playlistMeta.textContent = `${pl.count} tracks loaded (max 15 per batch)`;
  playlistList.innerHTML = "";

  pl.entries.forEach((entry, idx) => {
    const row = document.createElement("div");
    row.className = "playlist-item";
    row.id = `pl-row-${idx}`;
    row.innerHTML = `
      <img src="${entry.thumbnail || ""}" alt="" loading="lazy" />
      <div class="playlist-item-info">
        <div class="playlist-item-title">${escapeHtml(entry.title)}</div>
        <div class="playlist-item-sub">${escapeHtml(entry.channel)} · ${entry.duration_formatted || "—"}</div>
      </div>
      <div class="playlist-item-action" id="pl-action-${idx}">
        <button type="button" class="pl-btn" data-idx="${idx}">Convert</button>
      </div>
    `;
    playlistList.appendChild(row);
  });

  playlistList.querySelectorAll(".pl-btn").forEach((btn) => {
    btn.addEventListener("click", () => convertPlaylistItem(Number(btn.dataset.idx)));
  });

  playlistWorkspace.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

async function convertPlaylistItem(idx) {
  const entry = state.playlist?.entries?.[idx];
  if (!entry) return;
  const actionEl = $(`pl-action-${idx}`);
  const [fmt, bitrate] = playlistFormatSelect.value.split(":");

  actionEl.innerHTML = `<span class="pl-btn">Starting...</span>`;
  try {
    const res = await fetch("/api/convert", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url: entry.url,
        format: fmt,
        bitrate,
        title: entry.title,
        artist: entry.channel,
        embed_art: true,
      }),
    });
    const job = await res.json();
    if (!res.ok) throw new Error(job.detail || "Failed");

    await new Promise((resolve) => {
      const es = new EventSource(`/api/events/${job.job_id}`);
      es.onmessage = (ev) => {
        const d = JSON.parse(ev.data);
        if (d.status === "done") {
          actionEl.innerHTML = `<a href="${d.download_url}" download class="pl-btn ready">Download</a>`;
          saveToHistory(d);
          es.close();
          resolve();
        } else if (d.status === "error") {
          actionEl.innerHTML = `<span class="pl-btn error" title="${escapeHtml(d.error || "Error")}">Failed</span>`;
          es.close();
          resolve();
        } else {
          actionEl.innerHTML = `<span class="pl-btn">${Math.round(d.progress || 0)}%</span>`;
        }
      };
      es.onerror = () => {
        actionEl.innerHTML = `<span class="pl-btn error">Error</span>`;
        es.close();
        resolve();
      };
    });
  } catch {
    actionEl.innerHTML = `<span class="pl-btn error">Failed</span>`;
  }
}

convertAllBtn.addEventListener("click", async () => {
  if (!state.playlist?.entries?.length) return;
  convertAllBtn.disabled = true;
  convertAllBtn.textContent = "Converting...";
  for (let i = 0; i < state.playlist.entries.length; i++) {
    await convertPlaylistItem(i);
  }
  convertAllBtn.disabled = false;
  convertAllBtn.textContent = "Convert All";
  toast("Playlist batch finished!", "success");
});

// History (localStorage)
function loadHistory() {
  try {
    state.history = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
  } catch {
    state.history = [];
  }
  renderHistory();
}

function saveToHistory(job) {
  const entry = {
    job_id: job.job_id,
    url: job.url,
    title: job.title || job.filename,
    artist: job.artist || "",
    thumbnail: job.thumbnail || "",
    format: job.format,
    bitrate: job.bitrate,
    file_size: job.file_size,
    download_url: job.download_url,
    timestamp: Date.now(),
  };
  state.history = [entry, ...state.history.filter((h) => h.url !== entry.url || h.format !== entry.format)].slice(0, 12);
  localStorage.setItem(HISTORY_KEY, JSON.stringify(state.history));
  renderHistory();
}

function renderHistory() {
  const count = state.history.length;
  historyCountBadge.textContent = String(count);
  historyCountBadge.classList.toggle("hidden", count === 0);
  clearHistoryBtn.classList.toggle("hidden", count === 0);

  if (count === 0) {
    historyGrid.innerHTML = `<div class="history-empty glass-card"><p>No conversions yet. Paste a YouTube link above to get started!</p></div>`;
    return;
  }

  historyGrid.innerHTML = state.history
    .map(
      (item, idx) => `
      <div class="glass-card history-card">
        <img src="${item.thumbnail || ""}" alt="" loading="lazy" />
        <div class="history-info">
          <div>
            <div class="history-title" title="${escapeHtml(item.title)}">${escapeHtml(item.title)}</div>
            <div class="history-meta">${item.format.toUpperCase()} · ${formatBytes(item.file_size)}</div>
          </div>
          <div class="history-actions">
            <a href="${item.download_url}" download class="history-link">Download</a>
            <button type="button" class="history-link" data-reconvert="${idx}">Re-convert</button>
          </div>
        </div>
      </div>`
    )
    .join("");

  historyGrid.querySelectorAll("[data-reconvert]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const item = state.history[Number(btn.dataset.reconvert)];
      if (!item) return;
      urlInput.value = item.url;
      clearBtn.hidden = false;
      window.scrollTo({ top: 0, behavior: "smooth" });
      fetchForm.requestSubmit();
    });
  });
}

clearHistoryBtn.addEventListener("click", () => {
  state.history = [];
  localStorage.removeItem(HISTORY_KEY);
  renderHistory();
  toast("History cleared", "info");
});

function escapeHtml(str) {
  return String(str || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

// Init
initTheme();
loadHistory();
