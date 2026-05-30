const DEFAULTS = {
  localServiceUrl: "http://127.0.0.1:8765",
  deepseekApiKey: "",
  vaultRoot: "C:\\Users\\YourName\\Documents\\ObsidianVault",
  rawDir: "raw",
  sourcesDir: "wiki\\sources",
  schemaPath: "schema\\CLAUDE.md",
  maxVideoMinutes: 180,
  whisperModel: "small",
  outputLanguage: "zh"
};

let currentUrl = "";

function storageGet(defaults) {
  return new Promise((resolve) => chrome.storage.local.get(defaults, resolve));
}

function findActionsContainer() {
  return (
    document.querySelector("#top-level-buttons-computed") ||
    document.querySelector("#actions #menu") ||
    document.querySelector("ytd-watch-metadata #actions")
  );
}

function ensureButton() {
  if (!location.href.includes("/watch")) {
    return;
  }

  const container = findActionsContainer();
  if (!container || document.querySelector(".yt-obsidian-button")) {
    return;
  }

  const button = document.createElement("button");
  button.className = "yt-obsidian-button";
  button.type = "button";
  button.textContent = "生成 Obsidian 教程";

  const progress = document.createElement("span");
  progress.className = "yt-obsidian-progress";
  progress.innerHTML = `
    <span class="yt-obsidian-progress-track">
      <span class="yt-obsidian-progress-fill"></span>
    </span>
    <span class="yt-obsidian-status"></span>
  `;

  button.addEventListener("click", () => processVideo(button, progress));

  container.appendChild(button);
  container.appendChild(progress);
}

function setProgress(progress, percent, text, kind = "") {
  const fill = progress.querySelector(".yt-obsidian-progress-fill");
  const status = progress.querySelector(".yt-obsidian-status");
  const safePercent = Math.max(0, Math.min(100, Number(percent || 0)));
  progress.classList.toggle("is-error", kind === "error");
  progress.classList.toggle("is-ok", kind === "ok");
  fill.style.width = `${safePercent}%`;
  status.textContent = text ? `${safePercent}% · ${text}` : "";
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function processVideo(button, progress) {
  const settings = await storageGet(DEFAULTS);
  if (!settings.deepseekApiKey) {
    setProgress(progress, 0, "请先在扩展选项页保存 DeepSeek API Key", "error");
    chrome.runtime.openOptionsPage();
    return;
  }

  button.disabled = true;
  setProgress(progress, 1, "转录");

  try {
    const baseUrl = settings.localServiceUrl.replace(/\/$/, "");
    const startResponse = await fetch(`${baseUrl}/process-youtube/start`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        url: location.href,
        maxMinutes: Number(settings.maxVideoMinutes || DEFAULTS.maxVideoMinutes),
        whisperModel: settings.whisperModel || DEFAULTS.whisperModel,
        outputLanguage: settings.outputLanguage || DEFAULTS.outputLanguage,
        deepseekApiKey: settings.deepseekApiKey,
        vaultRoot: settings.vaultRoot,
        rawDir: settings.rawDir,
        sourcesDir: settings.sourcesDir,
        schemaPath: settings.schemaPath
      })
    });

    const started = await startResponse.json();
    if (!startResponse.ok || !started.jobId) {
      throw new Error(started.error || `HTTP ${startResponse.status}`);
    }

    while (true) {
      await sleep(1500);
      const statusResponse = await fetch(`${baseUrl}/process-youtube/status?jobId=${encodeURIComponent(started.jobId)}`);
      const job = await statusResponse.json();
      if (!statusResponse.ok) {
        throw new Error(job.error || `HTTP ${statusResponse.status}`);
      }

      setProgress(progress, job.percent, job.message || job.stage || "处理中");

      if (job.status === "done") {
        const notePath = job.result?.notePath || "教程笔记已生成";
        setProgress(progress, 100, `完成：${notePath}`, "ok");
        break;
      }

      if (job.status === "error") {
        throw new Error(job.error || job.message || "处理失败");
      }
    }
  } catch (error) {
    setProgress(progress, 100, `失败：${error.message}`, "error");
  } finally {
    button.disabled = false;
  }
}

function tick() {
  if (location.href !== currentUrl) {
    currentUrl = location.href;
    setTimeout(ensureButton, 800);
  } else {
    ensureButton();
  }
}

setInterval(tick, 1000);
tick();
