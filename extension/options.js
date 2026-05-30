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

const fields = Object.keys(DEFAULTS);
const statusEl = document.querySelector("#status");

function storageGet(defaults) {
  return new Promise((resolve) => chrome.storage.local.get(defaults, resolve));
}

function storageSet(values) {
  return new Promise((resolve) => chrome.storage.local.set(values, resolve));
}

function setStatus(value) {
  statusEl.textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

async function load() {
  const values = await storageGet(DEFAULTS);
  for (const field of fields) {
    const input = document.querySelector(`#${field}`);
    input.value = values[field] ?? DEFAULTS[field];
  }
}

async function save() {
  const values = {};
  for (const field of fields) {
    const input = document.querySelector(`#${field}`);
    values[field] = field === "maxVideoMinutes" ? Number(input.value || 180) : input.value;
  }
  await storageSet(values);
  setStatus("Settings saved.");
}

async function health() {
  const values = await storageGet(DEFAULTS);
  try {
    const response = await fetch(`${values.localServiceUrl.replace(/\/$/, "")}/health`);
    const data = await response.json();
    data.deepseekApiKey.savedInExtension = Boolean(values.deepseekApiKey);
    setStatus(data);
  } catch (error) {
    setStatus(`Local service unavailable: ${error.message}`);
  }
}

document.querySelector("#save").addEventListener("click", save);
document.querySelector("#health").addEventListener("click", health);
load();
