const { SlashCommandBuilder } = require('discord.js');
const api = require('../utils/api');
const { formatHistory } = require('../utils/formatter');

module.exports = {
  data: new SlashCommandBuilder()
    .setName('history')
    .setDescription('View recent conversation history in this channel')
    .addIntegerOption((opt) =>
      opt
        .setName('limit')
        .setDescription('Number of messages to retrieve (default: 10)')
        .setRequired(false)
        .setMinValue(1)
        .setMaxValue(50)
    ),

  async execute(interaction) {
    await interaction.deferReply();

    try {
      const limit = interaction.options.getInteger('limit') || 10;
      const data = await api.getHistory(interaction.channelId, limit);

      const embed = formatHistory(data);
      await interaction.editReply({ embeds: [embed] });
    } catch (err) {
      console.error('history error:', err.response?.data || err.message);
      await interaction.editReply({
        content: `Failed to load history. ${err.response?.data?.detail || err.message}`,
      });
    }
  },
};
