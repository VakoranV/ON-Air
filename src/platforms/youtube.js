const { fetchJson } = require("../http");

function parseYouTubeTarget(url) {
  const parsed = new URL(url);
  const host = parsed.hostname.replace(/^www\./, "");

  if (!["youtube.com", "m.youtube.com", "youtu.be"].includes(host)) {
    throw new Error("YouTube linki youtube.com ile başlamalı.");
  }

  const parts = parsed.pathname.split("/").filter(Boolean);

  if (parts[0] === "channel" && parts[1]) {
    return { type: "channelId", value: parts[1] };
  }

  if (parts[0]?.startsWith("@")) {
    return { type: "handle", value: parts[0] };
  }

  if (parts[0] === "c" && parts[1]) {
    return { type: "search", value: parts[1] };
  }

  if (parts[0] === "user" && parts[1]) {
    return { type: "search", value: parts[1] };
  }

  throw new Error("YouTube için /channel/UC... veya /@handle linki kullan.");
}

async function resolveChannelId(target, config) {
  if (target.type === "channelId") {
    return target.value;
  }

  if (target.type === "handle") {
    const params = new URLSearchParams({
      part: "id,snippet",
      forHandle: target.value,
      key: config.youtubeApiKey
    });
    const data = await fetchJson(`https://www.googleapis.com/youtube/v3/channels?${params.toString()}`);
    const channel = Array.isArray(data?.items) ? data.items[0] : null;

    if (channel?.id) {
      return channel.id;
    }
  }

  const params = new URLSearchParams({
    part: "snippet",
    q: target.value.replace(/^@/, ""),
    type: "channel",
    maxResults: "1",
    key: config.youtubeApiKey
  });
  const data = await fetchJson(`https://www.googleapis.com/youtube/v3/search?${params.toString()}`);
  const channel = Array.isArray(data?.items) ? data.items[0] : null;

  if (!channel?.id?.channelId) {
    throw new Error(`YouTube kanalı çözülemedi: ${target.value}`);
  }

  return channel.id.channelId;
}

async function checkYouTube(source, config) {
  const target = parseYouTubeTarget(source.url);

  if (!config.youtubeApiKey) {
    return {
      key: `youtube:${target.value.toLowerCase()}`,
      platform: "YouTube",
      sourceName: source.name,
      displayName: source.name,
      isLive: false,
      skipped: true,
      skipReason: "YouTube kontrolü için YOUTUBE_API_KEY gerekli.",
      url: source.url
    };
  }

  const channelId = await resolveChannelId(target, config);
  const params = new URLSearchParams({
    part: "snippet",
    channelId,
    eventType: "live",
    type: "video",
    maxResults: "1",
    key: config.youtubeApiKey
  });
  const data = await fetchJson(`https://www.googleapis.com/youtube/v3/search?${params.toString()}`);
  const video = Array.isArray(data?.items) ? data.items[0] : null;
  const videoId = video?.id?.videoId || null;

  return {
    key: `youtube:${channelId}`,
    platform: "YouTube",
    sourceName: source.name,
    displayName: video?.snippet?.channelTitle || source.name,
    isLive: Boolean(videoId),
    liveId: videoId,
    title: video?.snippet?.title || "Yayında",
    category: null,
    viewerCount: null,
    startedAt: video?.snippet?.publishedAt || null,
    thumbnailUrl:
      video?.snippet?.thumbnails?.high?.url ||
      video?.snippet?.thumbnails?.medium?.url ||
      video?.snippet?.thumbnails?.default?.url ||
      null,
    url: videoId ? `https://www.youtube.com/watch?v=${videoId}` : source.url
  };
}

module.exports = {
  checkYouTube,
  parseYouTubeTarget
};
