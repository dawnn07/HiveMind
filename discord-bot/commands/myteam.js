const { SlashCommandBuilder, EmbedBuilder } = require('discord.js');
const api = require('../utils/api');

const WEB_URL = process.env.WEB_APP_URL || 'http://localhost:3000';

module.exports = {
  data: new SlashCommandBuilder()
    .setName('myteam')
    .setDescription('Show which HiveMind team is linked to this channel'),

  async execute(interaction) {
    await interaction.deferReply({ ephemeral: true });

    const channelId = interaction.channelId;
    const discordId = interaction.user.id;

    let binding = null;
    try {
      binding = await api.getChannelBinding(channelId);
    } catch (err) {
      await interaction.editReply({ content: `Lookup failed: ${err.message}` });
      return;
    }

    let teams = [];
    try {
      teams = await api.getTeamsByDiscord(discordId);
    } catch {
      /* non-fatal */
    }

    const embed = new EmbedBuilder()
      .setColor(0x4f86c6)
      .setTitle('🗂️  HiveMind — this channel');

    if (binding) {
      embed.setDescription(
        `This channel is linked to **${binding.team_name}**.\n` +
          `Use \`/discuss\`, \`/debate\`, or \`/ask\` to talk to them.`
      );
    } else {
      embed.setDescription(
        `This channel isn't linked to a team yet.\n` +
          `Open the web app to bind one: ${WEB_URL}/conversations/new`
      );
    }

    if (teams && teams.length) {
      const lines = teams.map((t) => `• **${t.team_name}**`).join('\n');
      embed.addFields({ name: 'Your teams', value: lines });
    }

    await interaction.editReply({ embeds: [embed] });
  },
};
