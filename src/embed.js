const { EmbedBuilder } = require("discord.js");

function formatViewerCount(value) {
  if (value === null || value === undefined) {
    return null;
  }

  return Number(value).toLocaleString("tr-TR");
}

function buildLiveMessage(result, mentionEveryone) {
  const displayName = result.displayName || result.sourceName;
  const fields = [
    { name: "Platform", value: result.platform, inline: true }
  ];
  const viewerCount = formatViewerCount(result.viewerCount);

  if (result.category) {
    fields.push({ name: "Kategori", value: result.category, inline: true });
  }

  if (viewerCount) {
    fields.push({ name: "İzleyici", value: viewerCount, inline: true });
  }

  const embed = new EmbedBuilder()
    .setColor(0xff1f45)
    .setAuthor({ name: "ON AİR" })
    .setTitle(`${displayName} yayında!`)
    .setURL(result.url)
    .setDescription(result.title || "Yayın başladı.")
    .addFields(fields)
    .setTimestamp(new Date())
    .setFooter({ text: "Yayın bildirimi" });

  if (result.thumbnailUrl) {
    embed.setImage(result.thumbnailUrl);
  }

  return {
    content: `${mentionEveryone ? "@everyone " : ""}**${displayName} ${result.platform} üzerinde yayına girdi!**\n${result.url}`,
    embeds: [embed],
    allowedMentions: mentionEveryone ? { parse: ["everyone"] } : { parse: [] }
  };
}

module.exports = {
  buildLiveMessage
};
