const { SlashCommandBuilder } = require('discord.js');
const api = require('../utils/api');
const { formatTeamCreated } = require('../utils/formatter');

const WEB_URL = process.env.WEB_APP_URL || 'http://localhost:3000';

module.exports = {
  data: new SlashCommandBuilder()
    .setName('create-team')
    .setDescription('Create a new HiveMind agent team')
    .addStringOption((opt) =>
      opt.setName('team_name').setDescription('Name for your team').setRequired(true)
    ),

  async execute(interaction) {
    await interaction.deferReply();

    try {
      const teamName = interaction.options.getString('team_name');
      const data = await api.createTeam(
        teamName,
        interaction.user.id,
        interaction.user.username
      );

      const embed = formatTeamCreated(data);
      await interaction.editReply({
        embeds: [embed],
        content:
          `Team created. Link it to a channel to start chatting: ${WEB_URL}/conversations/new`,
      });
    } catch (err) {
      console.error('create-team error:', err.response?.data || err.message);
      await interaction.editReply({
        content: `Failed to create team. ${err.response?.data?.detail || err.message}`,
      });
    }
  },
};
