const fs = require("fs");
const path = require("path");
const { normalizePlatform } = require("./platforms");

const VALID_PLATFORMS = new Set(["kick", "twitch", "youtube"]);

function ensureParent(filePath) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
}

function normalizeStreamer(raw) {
  const name = String(raw.name || "").trim();
  const platform = normalizePlatform(raw.platform);
  const url = String(raw.url || "").trim();

  if (!name) {
    throw new Error("Yayıncı adı boş olamaz.");
  }

  if (!VALID_PLATFORMS.has(platform)) {
    throw new Error(`Platform kick, twitch veya youtube olmalı: ${raw.platform}`);
  }

  if (!url) {
    throw new Error("Yayıncı linki boş olamaz.");
  }

  return {
    name,
    platform,
    url,
    enabled: raw.enabled !== false
  };
}

function loadStreamers(filePath) {
  ensureParent(filePath);

  if (!fs.existsSync(filePath)) {
    fs.writeFileSync(filePath, "[]\n", "utf8");
  }

  const parsed = JSON.parse(fs.readFileSync(filePath, "utf8"));

  if (!Array.isArray(parsed)) {
    throw new Error("config/streamers.json bir dizi olmalı.");
  }

  return parsed.map(normalizeStreamer);
}

function saveStreamers(filePath, streamers) {
  ensureParent(filePath);
  const normalized = streamers.map(normalizeStreamer);
  fs.writeFileSync(filePath, `${JSON.stringify(normalized, null, 2)}\n`, "utf8");
  return normalized;
}

function addStreamer(filePath, streamer) {
  const streamers = loadStreamers(filePath);
  const normalized = normalizeStreamer(streamer);
  const exists = streamers.some(
    (item) => item.platform === normalized.platform && item.url.toLowerCase() === normalized.url.toLowerCase()
  );

  if (exists) {
    throw new Error("Bu yayıncı linki zaten listede.");
  }

  streamers.push(normalized);
  return saveStreamers(filePath, streamers);
}

function removeStreamer(filePath, platform, url) {
  const streamers = loadStreamers(filePath);
  const normalizedPlatform = normalizePlatform(platform);
  const normalizedUrl = String(url || "").trim().toLowerCase();
  const next = streamers.filter(
    (item) => !(item.platform === normalizedPlatform && item.url.toLowerCase() === normalizedUrl)
  );

  if (next.length === streamers.length) {
    throw new Error("Silinecek yayıncı bulunamadı.");
  }

  return saveStreamers(filePath, next);
}

module.exports = {
  VALID_PLATFORMS,
  addStreamer,
  loadStreamers,
  removeStreamer,
  saveStreamers
};
