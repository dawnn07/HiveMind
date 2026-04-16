const { SlashCommandBuilder, ChannelType } = require('discord.js');
const api = require('../utils/api');
const { consumeSSE } = require('../utils/sse');
const { formatAgentResponse } = require('../utils/formatter');

const FOLLOWUP_REACTIONS = {
  '🔁': 'rediscuss',
  '📝': 'summarize',
};

const WEB_URL = process.env.WEB_APP_URL || 'http://localhost:3000';

module.exports = {
  data: new SlashCommandBuilder()
    .setName('debate')
    .setDescription('Start a structured debate with the team linked to this channel')
    .addStringOption((opt) =>
      opt.setName('topic').setDescription('The topic to debate').setRequired(true)
    ),

  async execute(interaction) {
    await interaction.deferReply();

    const topic = interaction.options.getString('topic');
    const channelId = interaction.channelId;

    // 1. Resolve team from channel binding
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

    // 2. Create a thread
    const parent = interaction.channel;
    let thread = null;
    const useThread =
      parent &&
      parent.type === ChannelType.GuildText &&
      typeof parent.threads?.create === 'function';

    if (useThread) {
      try {
        const title = `⚔️ ${topic.slice(0, 70)}${topic.length > 70 ? '…' : ''}`;
        thread = await parent.threads.create({
          name: title,
          autoArchiveDuration: 60,
          reason: `HiveMind debate for ${interaction.user.tag}`,
        });
        await interaction.editReply({
          content: `**${binding.team_name}** is debating — follow along in ${thread.toString()}.`,
        });
      } catch (err) {
        console.warn('thread create failed, falling back to channel:', err.message);
      }
    }

    let firstSent = !!thread;
    async function sendEmbed(embed) {
      if (thread) return thread.send({ embeds: [embed] });
      if (!firstSent) {
        firstSent = true;
        return interaction.editReply({ embeds: [embed] });
      }
      return interaction.followUp({ embeds: [embed] });
    }
    async function sendText(content) {
      if (thread) return thread.send({ content });
      if (!firstSent) {
        firstSent = true;
        return interaction.editReply({ content });
      }
      return interaction.followUp({ content });
    }

    // 3. Stream
    const { url, options } = api.getStreamOptions(topic, channelId, 'debate');
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 14 * 60 * 1000);
    options.signal = controller.signal;

    let thinkingMsg = null;
    let lastEmbedMsg = null;

    async function clearThinking() {
      if (thinkingMsg && typeof thinkingMsg.delete === 'function') {
        try { await thinkingMsg.delete(); } catch { /* ignore */ }
      }
      thinkingMsg = null;
    }

    try {
      await consumeSSE(url, options, async (eventName, data) => {
        if (eventName === 'error') {
          throw new Error(data.detail || 'Stream error from backend');
        }
        if (eventName !== 'agent') return;

        await clearThinking();
        const embed = formatAgentResponse(data);
        lastEmbedMsg = await sendEmbed(embed);

        try {
          thinkingMsg = await sendText('💭 *next agent is thinking...*');
        } catch { /* ignore */ }
      });

      await clearThinking();

      if (lastEmbedMsg && typeof lastEmbedMsg.react === 'function') {
        try {
          for (const emoji of Object.keys(FOLLOWUP_REACTIONS)) {
            await lastEmbedMsg.react(emoji);
          }
        } catch (err) {
          console.warn('react failed:', err.message);
        }
      }
    } catch (err) {
      console.error('debate stream error:', err.message);
      await clearThinking();
      await sendText(`Debate failed: ${err.message}`);
    } finally {
      clearTimeout(timeout);
    }
  },

  FOLLOWUP_REACTIONS,
};
