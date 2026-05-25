const { config, validateRuntimeConfig } = require("./config");
const { loadStreamers } = require("./streamerStore");

function status(ok, message) {
  console.log(`${ok ? "[OK]" : "[!!]"} ${message}`);
}

let failed = false;

const missing = validateRuntimeConfig(config);
status(missing.length === 0, missing.length === 0 ? "Discord zorunlu ayarları var." : `Eksik: ${missing.join(", ")}`);

if (missing.length > 0) {
  failed = true;
}

const streamers = loadStreamers(config.streamersPath);
status(streamers.length > 0, `${streamers.length} yayıncı kaydı bulundu.`);

const hasTwitch = streamers.some((streamer) => streamer.enabled && streamer.platform === "twitch");
const hasYouTube = streamers.some((streamer) => streamer.enabled && streamer.platform === "youtube");

if (hasTwitch) {
  const ready = Boolean(config.twitchClientId && config.twitchClientSecret);
  status(ready, ready ? "Twitch API ayarları var." : "Twitch için TWITCH_CLIENT_ID ve TWITCH_CLIENT_SECRET eksik.");
}

if (hasYouTube) {
  const ready = Boolean(config.youtubeApiKey);
  status(ready, ready ? "YouTube API anahtarı var." : "YouTube için YOUTUBE_API_KEY eksik.");
}

status(config.mentionEveryone, config.mentionEveryone ? "@everyone duyurusu açık." : "@everyone duyurusu kapalı.");
status(true, `Kontrol aralığı: ${config.checkIntervalSeconds} saniye.`);

if (failed) {
  process.exit(1);
}
