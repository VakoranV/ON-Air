const { PermissionFlagsBits, SlashCommandBuilder } = require("discord.js");
const { addStreamer, loadStreamers, removeStreamer } = require("./streamerStore");

const commands = [
  new SlashCommandBuilder()
    .setName("yayinci-liste")
    .setDescription("ON AİR yayıncı listesini gösterir."),
  new SlashCommandBuilder()
    .setName("yayinci-ekle")
    .setDescription("ON AİR takip listesine yayıncı ekler.")
    .setDefaultMemberPermissions(PermissionFlagsBits.ManageGuild)
    .addStringOption((option) =>
      option.setName("ad").setDescription("Discord mesajında görünecek yayıncı adı.").setRequired(true)
    )
    .addStringOption((option) =>
      option
        .setName("platform")
        .setDescription("Yayın platformu.")
        .setRequired(true)
        .addChoices(
          { name: "Kick", value: "kick" },
          { name: "Twitch", value: "twitch" },
          { name: "YouTube", value: "youtube" }
        )
    )
    .addStringOption((option) => option.setName("link").setDescription("Yayıncı kanal linki.").setRequired(true)),
  new SlashCommandBuilder()
    .setName("yayinci-sil")
    .setDescription("ON AİR takip listesinden yayıncı siler.")
    .setDefaultMemberPermissions(PermissionFlagsBits.ManageGuild)
    .addStringOption((option) =>
      option
        .setName("platform")
        .setDescription("Yayın platformu.")
        .setRequired(true)
        .addChoices(
          { name: "Kick", value: "kick" },
          { name: "Twitch", value: "twitch" },
          { name: "YouTube", value: "youtube" }
        )
    )
    .addStringOption((option) => option.setName("link").setDescription("Silinecek kanal linki.").setRequired(true)),
  new SlashCommandBuilder()
    .setName("yayin-kontrol")
    .setDescription("Yayın listesini hemen kontrol eder.")
    .setDefaultMemberPermissions(PermissionFlagsBits.ManageGuild)
].map((command) => command.toJSON());

async function registerGuildCommands(client, guildId) {
  const guild = await client.guilds.fetch(guildId);
  await guild.commands.set(commands);
  return commands.length;
}

function formatStreamerList(streamers) {
  if (streamers.length === 0) {
    return "Listede yayıncı yok.";
  }

  return streamers
    .map((streamer, index) => {
      const status = streamer.enabled ? "aktif" : "pasif";
      return `${index + 1}. ${streamer.name} - ${streamer.platform} - ${streamer.url} (${status})`;
    })
    .join("\n");
}

async function handleCommand(interaction, config, runManualCheck) {
  if (!interaction.isChatInputCommand()) {
    return false;
  }

  if (interaction.commandName === "yayinci-liste") {
    const streamers = loadStreamers(config.streamersPath);
    await interaction.reply({
      content: `ON AİR yayıncı listesi:\n\`\`\`\n${formatStreamerList(streamers)}\n\`\`\``,
      ephemeral: true
    });
    return true;
  }

  if (interaction.commandName === "yayinci-ekle") {
    const name = interaction.options.getString("ad", true);
    const platform = interaction.options.getString("platform", true);
    const url = interaction.options.getString("link", true);
    const streamers = addStreamer(config.streamersPath, { name, platform, url, enabled: true });
    await interaction.reply({
      content: `Eklendi: ${name} (${platform})\nToplam kayıt: ${streamers.length}`,
      ephemeral: true
    });
    return true;
  }

  if (interaction.commandName === "yayinci-sil") {
    const platform = interaction.options.getString("platform", true);
    const url = interaction.options.getString("link", true);
    const streamers = removeStreamer(config.streamersPath, platform, url);
    await interaction.reply({
      content: `Silindi: ${platform} - ${url}\nKalan kayıt: ${streamers.length}`,
      ephemeral: true
    });
    return true;
  }

  if (interaction.commandName === "yayin-kontrol") {
    await interaction.deferReply({ ephemeral: true });
    const summary = await runManualCheck("slash-command");
    await interaction.editReply(summary);
    return true;
  }

  return false;
}

module.exports = {
  handleCommand,
  registerGuildCommands
};
