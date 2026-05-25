const { checkKick } = require("./kick");
const { checkTwitch } = require("./twitch");
const { checkYouTube } = require("./youtube");

const CHECKERS = {
  kick: checkKick,
  twitch: checkTwitch,
  youtube: checkYouTube
};

function normalizePlatform(platform) {
  return String(platform || "").trim().toLowerCase();
}

async function checkSource(source, config) {
  const platform = normalizePlatform(source.platform);
  const checker = CHECKERS[platform];

  if (!checker) {
    throw new Error(`Desteklenmeyen platform: ${source.platform}`);
  }

  return checker(source, config);
}

module.exports = {
  checkSource,
  normalizePlatform
};
