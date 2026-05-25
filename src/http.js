const { execFile } = require("child_process");
const { promisify } = require("util");

const execFileAsync = promisify(execFile);
const DEFAULT_TIMEOUT_MS = 20000;
const DEFAULT_USER_AGENT =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36";

async function fetchJson(url, options = {}) {
  const timeoutMs = options.timeoutMs || DEFAULT_TIMEOUT_MS;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(url, {
      ...options,
      signal: controller.signal,
      headers: {
        accept: "application/json, text/plain, */*",
        "accept-language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
        "user-agent": DEFAULT_USER_AGENT,
        ...(options.headers || {})
      }
    });

    const text = await response.text();

    if (!response.ok) {
      const details = text.slice(0, 250).replace(/\s+/g, " ").trim();
      throw new Error(`HTTP ${response.status} ${response.statusText}${details ? `: ${details}` : ""}`);
    }

    if (!text) {
      return null;
    }

    return JSON.parse(text);
  } finally {
    clearTimeout(timeout);
  }
}

async function fetchJsonWithCurl(url, options = {}) {
  const timeoutMs = options.timeoutMs || DEFAULT_TIMEOUT_MS;
  const curlBinary = process.platform === "win32" ? "curl.exe" : "curl";
  const args = [
    "-sSL",
    "--fail",
    "--max-time",
    String(Math.ceil(timeoutMs / 1000)),
    "-A",
    DEFAULT_USER_AGENT,
    "-H",
    "accept: application/json, text/plain, */*",
    "-H",
    "accept-language: tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7"
  ];

  for (const [name, value] of Object.entries(options.headers || {})) {
    args.push("-H", `${name}: ${value}`);
  }

  args.push(url);

  const { stdout } = await execFileAsync(curlBinary, args, {
    timeout: timeoutMs + 5000,
    maxBuffer: 8 * 1024 * 1024
  });

  return JSON.parse(stdout);
}

module.exports = {
  fetchJson,
  fetchJsonWithCurl
};
