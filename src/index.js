const { ActivityType, ChannelType, Client, GatewayIntentBits } = require("discord.js");
const { handleCommand, registerGuildCommands } = require("./commands");
const { config, validateRuntimeConfig } = require("./config");
const { buildLiveMessage } = require("./embed");
const { checkSource } = require("./platforms");
const { loadState, saveState } = require("./stateStore");
const { loadStreamers } = require("./streamerStore");

const missingConfig = validateRuntimeConfig(config);

if (missingConfig.length > 0) {
  console.error(`Eksik .env alanları: ${missingConfig.join(", ")}`);
  console.error(".env.example dosyasını .env olarak kopyalayıp doldur.");
  process.exit(1);
}

const client = new Client({
  intents: [GatewayIntentBits.Guilds]
});

let announceChannel = null;
let checking = false;
let lastPresenceText = "";
const warnedSkips = new Set();

function log(message) {
  console.log(`[${new Date().toISOString()}] ${message}`);
}

async function getAnnounceChannel() {
  if (announceChannel) {
    return announceChannel;
  }

  const channel = await client.channels.fetch(config.announceChannelId);

  if (!channel || !channel.isTextBased() || channel.type === ChannelType.DM) {
    throw new Error(`Duyuru kanalı metin kanalı değil veya bulunamadı: ${config.announceChannelId}`);
  }

  announceChannel = channel;
  return announceChannel;
}

function updateStateForResult(state, result) {
  const previous = state.streams[result.key] || {};
  const now = new Date().toISOString();
  const shouldAnnounce = Boolean(
    result.isLive && result.liveId && previous.lastAnnouncedLiveId !== result.liveId
  );

  state.streams[result.key] = {
    platform: result.platform,
    name: result.displayName || result.sourceName,
    url: result.url,
    isLive: result.isLive,
    liveId: result.liveId,
    lastSeenAt: now,
    lastAnnouncedLiveId: shouldAnnounce ? result.liveId : previous.lastAnnouncedLiveId || null
  };

  return shouldAnnounce;
}

async function announceLive(result) {
  const channel = await getAnnounceChannel();
  const message = buildLiveMessage(result, config.mentionEveryone);
  await channel.send(message);
  log(`Duyuru atıldı: ${result.platform} / ${result.displayName || result.sourceName}`);
}

function updatePresence(liveCount) {
  if (!client.user) {
    return;
  }

  const activityName = liveCount === 0 ? "aktif yayın yok" : `${liveCount} aktif yayın`;

  if (activityName === lastPresenceText) {
    return;
  }

  lastPresenceText = activityName;
  client.user.setPresence({
    activities: [{ name: activityName, type: ActivityType.Watching }],
    status: "online"
  });
}

async function checkAll(reason = "interval") {
  if (checking) {
    return "Zaten kontrol çalışıyor, yeni kontrol atlandı.";
  }

  checking = true;

  const state = loadState(config.statePath);
  const streamers = loadStreamers(config.streamersPath).filter((streamer) => streamer.enabled);
  let liveCount = 0;
  let announcedCount = 0;
  let skippedCount = 0;
  let errorCount = 0;

  try {
    for (const streamer of streamers) {
      try {
        const result = await checkSource(streamer, config);

        if (result.skipped) {
          skippedCount += 1;
          const warningKey = `${result.key}:${result.skipReason}`;

          if (!warnedSkips.has(warningKey)) {
            warnedSkips.add(warningKey);
            log(`Atlandı: ${result.platform} / ${streamer.name} - ${result.skipReason}`);
          }

          continue;
        }

        if (result.isLive) {
          liveCount += 1;
        }

        const shouldAnnounce = updateStateForResult(state, result);

        if (shouldAnnounce) {
          await announceLive(result);
          announcedCount += 1;
        }
      } catch (error) {
        errorCount += 1;
        log(`Kontrol hatası: ${streamer.platform} / ${streamer.name} - ${error.message}`);
      }
    }

    saveState(config.statePath, state);
    updatePresence(liveCount);
    const summary = `Kontrol tamamlandı (${reason}). Yayında: ${liveCount}, duyuru: ${announcedCount}, atlanan: ${skippedCount}, hata: ${errorCount}.`;
    log(summary);
    return summary;
  } finally {
    checking = false;
  }
}

client.once("ready", async () => {
  log(`ON AİR aktif: ${client.user.tag}`);
  client.user.setPresence({
    activities: [{ name: "yayıncıları izliyor", type: ActivityType.Watching }],
    status: "online"
  });

  try {
    const commandCount = await registerGuildCommands(client, config.guildId);
    log(`${commandCount} slash komutu sunucuya yüklendi.`);
  } catch (error) {
    log(`Slash komutları yüklenemedi: ${error.message}`);
  }

  await checkAll("startup");
  setInterval(() => {
    checkAll("interval").catch((error) => log(`Genel kontrol hatası: ${error.message}`));
  }, config.checkIntervalSeconds * 1000);
});

client.on("interactionCreate", async (interaction) => {
  try {
    await handleCommand(interaction, config, checkAll);
  } catch (error) {
    const payload = {
      content: `İşlem başarısız: ${error.message}`,
      ephemeral: true
    };

    if (interaction.deferred || interaction.replied) {
      await interaction.editReply(payload);
    } else {
      await interaction.reply(payload);
    }
  }
});

process.on("SIGINT", () => {
  log("Kapatılıyor...");
  client.destroy();
  process.exit(0);
});

process.on("SIGTERM", () => {
  log("Kapatılıyor...");
  client.destroy();
  process.exit(0);
});

client.login(config.discordToken);
