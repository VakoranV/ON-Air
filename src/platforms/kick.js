const { fetchJson, fetchJsonWithCurl } = require("../http");

function getKickSlug(url) {
  const parsed = new URL(url);
  const host = parsed.hostname.replace(/^www\./, "");

  if (host !== "kick.com") {
    throw new Error("Kick linki kick.com ile başlamalı.");
  }

  const [slug] = parsed.pathname.split("/").filter(Boolean);

  if (!slug) {
    throw new Error("Kick kullanıcı adı bulunamadı.");
  }

  return slug.toLowerCase();
}

function getKickThumbnail(livestream, channel) {
  return (
    livestream?.thumbnail?.src ||
    livestream?.thumbnail?.url ||
    livestream?.thumbnail ||
    channel?.user?.profile_pic ||
    channel?.banner_image?.url ||
    null
  );
}

async function checkKick(source) {
  const slug = getKickSlug(source.url);
  const url = `https://kick.com/api/v2/channels/${encodeURIComponent(slug)}`;
  const options = {
    headers: {
      referer: "https://kick.com/",
      origin: "https://kick.com"
    }
  };
  let channel;

  try {
    channel = await fetchJson(url, options);
  } catch (error) {
    if (!String(error.message).includes("HTTP 403")) {
      throw error;
    }

    channel = await fetchJsonWithCurl(url, options);
  }

  const livestream = channel?.livestream || null;
  const category = Array.isArray(livestream?.categories) ? livestream.categories[0] : null;

  return {
    key: `kick:${slug}`,
    platform: "Kick",
    sourceName: source.name,
    displayName: channel?.user?.username || channel?.slug || source.name,
    isLive: Boolean(livestream),
    liveId: livestream ? String(livestream.id || livestream.slug || livestream.start_time || slug) : null,
    title: livestream?.session_title || "Yayında",
    category: category?.name || livestream?.category?.name || null,
    viewerCount: livestream?.viewer_count ?? null,
    startedAt: livestream?.start_time || null,
    thumbnailUrl: getKickThumbnail(livestream, channel),
    url: `https://kick.com/${slug}`
  };
}

module.exports = {
  checkKick,
  getKickSlug
};
