const { fetchJson } = require("../http");

let tokenCache = {
  accessToken: "",
  expiresAt: 0
};

function getTwitchLogin(url) {
  const parsed = new URL(url);
  const host = parsed.hostname.replace(/^www\./, "");

  if (host !== "twitch.tv") {
    throw new Error("Twitch linki twitch.tv ile başlamalı.");
  }

  const [login] = parsed.pathname.split("/").filter(Boolean);

  if (!login) {
    throw new Error("Twitch kullanıcı adı bulunamadı.");
  }

  return login.toLowerCase();
}

async function getTwitchToken(config) {
  if (!config.twitchClientId || !config.twitchClientSecret) {
    return null;
  }

  if (tokenCache.accessToken && tokenCache.expiresAt > Date.now() + 60000) {
    return tokenCache.accessToken;
  }

  const params = new URLSearchParams({
    client_id: config.twitchClientId,
    client_secret: config.twitchClientSecret,
    grant_type: "client_credentials"
  });

  const token = await fetchJson(`https://id.twitch.tv/oauth2/token?${params.toString()}`, {
    method: "POST"
  });

  tokenCache = {
    accessToken: token.access_token,
    expiresAt: Date.now() + Math.max(Number(token.expires_in || 3600) - 60, 60) * 1000
  };

  return tokenCache.accessToken;
}

async function checkTwitch(source, config) {
  const login = getTwitchLogin(source.url);
  const accessToken = await getTwitchToken(config);

  if (!accessToken) {
    return {
      key: `twitch:${login}`,
      platform: "Twitch",
      sourceName: source.name,
      displayName: source.name,
      isLive: false,
      skipped: true,
      skipReason: "Twitch kontrolü için TWITCH_CLIENT_ID ve TWITCH_CLIENT_SECRET gerekli.",
      url: `https://www.twitch.tv/${login}`
    };
  }

  const params = new URLSearchParams({ user_login: login });
  const data = await fetchJson(`https://api.twitch.tv/helix/streams?${params.toString()}`, {
    headers: {
      "client-id": config.twitchClientId,
      authorization: `Bearer ${accessToken}`
    }
  });
  const stream = Array.isArray(data?.data) ? data.data[0] : null;

  return {
    key: `twitch:${login}`,
    platform: "Twitch",
    sourceName: source.name,
    displayName: stream?.user_name || source.name,
    isLive: Boolean(stream),
    liveId: stream ? String(stream.id) : null,
    title: stream?.title || "Yayında",
    category: stream?.game_name || null,
    viewerCount: stream?.viewer_count ?? null,
    startedAt: stream?.started_at || null,
    thumbnailUrl: stream?.thumbnail_url
      ? stream.thumbnail_url.replace("{width}", "1280").replace("{height}", "720")
      : null,
    url: `https://www.twitch.tv/${login}`
  };
}

module.exports = {
  checkTwitch,
  getTwitchLogin
};
