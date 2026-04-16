const { EmbedBuilder } = require('discord.js');

const ROLE_COLORS = {
  pm: 0x4f86c6,
  engineer: 0x5ba55b,
  marketing: 0xe07b39,
  finance: 0x9b59b6,
  ceo: 0xc0392b,
};

const ROLE_EMOJIS = {
  pm: '\ud83e\uddd1\u200d\ud83d\udcbc',
  engineer: '\ud83d\udc68\u200d\ud83d\udcbb',
  marketing: '\ud83d\udce3',
  finance: '\ud83d\udcb0',
  ceo: '\ud83d\udc54',
};

const STANCE_BADGES = {
  for: '\ud83d\udfe2 FOR',
  against: '\ud83d\udd34 AGAINST',
  neutral: '\ud83d\udfe1 NEUTRAL',
};

function truncate(text, max = 4096) {
  if (!text) return '';
  if (text.length <= max) return text;
  return text.slice(0, max - 3) + '...';
}

function getRoleKey(role) {
  if (!role) return 'pm';
  return role.toLowerCase().replace(/\s+/g, '');
}

function formatAgentResponse(response) {
  const role = getRoleKey(response.role);
  const color = ROLE_COLORS[role] || 0x95a5a6;
  const emoji = ROLE_EMOJIS[role] || '\ud83e\udd16';
  const name = response.agent || response.agent_name || response.name || 'Agent';

  // Label the node so users see the flow: Brief → Discussion R1 → Discussion R2 → CEO Decision
  const NODE_LABELS = {
    intake: '📋 Brief',
    discussion_loop: '💬 Discussion',
    debate: '⚔️ Debate',
    decider_summary: '✅ Decision',
  };
  const nodeLabel = NODE_LABELS[response.node] || response.node || '';
  const footerText = nodeLabel ? `${nodeLabel}  ·  ${response.role}` : (response.role || 'Agent');

  return new EmbedBuilder()
    .setColor(color)
    .setTitle(`${emoji} ${name}`)
    .setDescription(truncate(response.content || response.message || ''))
    .setFooter({ text: footerText });
}

function formatDebateResponse(response) {
  const role = getRoleKey(response.role);
  const color = ROLE_COLORS[role] || 0x95a5a6;
  const emoji = ROLE_EMOJIS[role] || '\ud83e\udd16';
  const name = response.agent || response.agent_name || response.name || 'Agent';
  const stanceKey = (response.stance || 'neutral').toLowerCase();
  const badge = STANCE_BADGES[stanceKey] || STANCE_BADGES.neutral;

  return new EmbedBuilder()
    .setColor(color)
    .setTitle(`${emoji} ${name} \u2014 ${badge}`)
    .setDescription(truncate(response.content || response.message || ''))
    .setFooter({ text: response.role || 'Agent' });
}

function formatTeamCreated(data) {
  const agents = data.agents || [];
  const agentList = agents.length > 0
    ? agents.map((a) => {
        const emoji = ROLE_EMOJIS[getRoleKey(a.role)] || '\ud83e\udd16';
        return `${emoji} **${a.name}** \u2014 ${a.role}`;
      }).join('\n')
    : 'Default agent roster seeded.';

  return new EmbedBuilder()
    .setColor(0x2ecc71)
    .setTitle(`\u2705 Team Created: ${data.team_name || data.name || 'New Team'}`)
    .setDescription(agentList)
    .addFields(
      { name: 'Team ID', value: `\`${data.team_id || data.id || 'N/A'}\``, inline: true }
    )
    .setFooter({ text: 'Use this Team ID in /discuss and /debate commands' });
}

function formatHistory(data) {
  const messages = data.messages || data || [];

  if (!Array.isArray(messages) || messages.length === 0) {
    return new EmbedBuilder()
      .setColor(0x95a5a6)
      .setTitle('\ud83d\udcdc Conversation History')
      .setDescription('No messages found for this channel.');
  }

  const lines = messages.map((msg) => {
    const isAgent = msg.sender_type === 'agent';
    const emoji = isAgent ? (ROLE_EMOJIS[getRoleKey(msg.role)] || '\ud83e\udd16') : '\ud83d\udcac';
    const name = msg.sender || msg.agent_name || msg.name || msg.role || 'Unknown';
    const content = msg.content || msg.message || '';
    const short = content.length > 120 ? content.slice(0, 117) + '...' : content;
    return `${emoji} **${name}**: ${short}`;
  });

  return new EmbedBuilder()
    .setColor(0x3498db)
    .setTitle('\ud83d\udcdc Conversation History')
    .setDescription(truncate(lines.join('\n\n')));
}

module.exports = {
  formatAgentResponse,
  formatDebateResponse,
  formatTeamCreated,
  formatHistory,
};
