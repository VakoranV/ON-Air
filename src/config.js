const path = require("path");
const dotenv = require("dotenv");

dotenv.config();

const rootDir = path.resolve(__dirname, "..");

function boolEnv(name, fallback) {
  const value = process.env[name];
  if (value === undefined || value === "") {
    return fallback;
  }

  return ["1", "true", "yes", "evet", "on"].includes(value.toLowerCase());
}

function intEnv(name, fallback) {
  const value = Number.parseInt(process.env[name] || "", 10);
  return Number.isFinite(value) ? value : fallback;
}

const config = {
  rootDir,
  discordToken: process.env.DISCORD_TOKEN || "",
  guildId: process.env.GUILD_ID || "1364641319456346143",
  announceChannelId: process.env.ANNOUNCE_CHANNEL_ID || "1506265235701366804",
  mentionEveryone: boolEnv("MENTION_EVERYONE", true),
  checkIntervalSeconds: Math.max(intEnv("CHECK_INTERVAL_SECONDS", 60), 30),
  twitchClientId: process.env.TWITCH_CLIENT_ID || "",
  twitchClientSecret: process.env.TWITCH_CLIENT_SECRET || "",
  youtubeApiKey: process.env.YOUTUBE_API_KEY || "",
  streamersPath: path.join(rootDir, "config", "streamers.json"),
  statePath: path.join(rootDir, "data", "state.json")
};

function validateRuntimeConfig(runtimeConfig = config) {
  const missing = [];

  if (!runtimeConfig.discordToken) {
    missing.push("DISCORD_TOKEN");
  }

  if (!runtimeConfig.guildId) {
    missing.push("GUILD_ID");
  }

  if (!runtimeConfig.announceChannelId) {
    missing.push("ANNOUNCE_CHANNEL_ID");
  }

  return missing;
}

module.exports = {
  config,
  validateRuntimeConfig
};
