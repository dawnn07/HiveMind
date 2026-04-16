const { SlashCommandBuilder } = require('discord.js');
const api = require('../utils/api');
const { formatAgentResponse } = require('../utils/formatter');

const ROLE_CHOICES = [
  { name: '🧑‍💼 PM', value: 'pm' },
  { name: '👨‍💻 Engineer', value: 'engineer' },
  { name: '📣 Marketing', value: 'marketing' },
  { name: '💰 Finance', value: 'finance' },
  { name: '👔 CEO', value: 'ceo' },
];

const WEB_URL = process.env.WEB_APP_URL || 'http://localhost:3000';

module.exports = {
  data: new SlashCommandBuilder()
    .setName('ask')
    .setDescription('Ask a single HiveMind agent directly (no full team discussion)')
    .addStringOption((opt) =>
      opt
        .setName('agent')
        .setDescription('Which agent to ask')
        .setRequired(true)
        .addChoices(...ROLE_CHOICES)
    )
    .addStringOption((opt) =>
      opt.setName('question').setDescription('Your question').setRequired(true)
    ),

  async execute(interaction) {
    await interaction.deferReply();

    const role = interaction.options.getString('agent');
    const question = interaction.options.getString('question');
    const channelId = interaction.channelId;

    let binding;
    try {
      binding = await api.getChannelBinding(channelId);
    } catch (err) {
      await interaction.editReply({ content: `Lookup failed: ${err.message}` });
      return;
    }
    if (!binding) {
      await interaction.editReply({
        content:
          `This channel isn't linked to a HiveMind team yet.\n` +
          `Open the web app to bind one: ${WEB_URL}/conversations/new`,
      });
      return;
    }

    try {
      const data = await api.askAgent(question, channelId, role);
      const embed = formatAgentResponse({ ...data, node: 'ask' });
      await interaction.editReply({ embeds: [embed] });
    } catch (err) {
      console.error('ask error:', err.response?.data || err.message);
      await interaction.editReply({
        content: `Ask failed: ${err.response?.data?.detail || err.message}`,
      });
    }
  },
};
