const axios = require('axios');

const client = axios.create({
  baseURL: process.env.BACKEND_URL || 'http://localhost:8000',
  timeout: 120000,
  headers: {
    'Content-Type': 'application/json',
    'X-API-Key': process.env.API_KEY || '',
  },
});

async function createTeam(teamName, discordId, username) {
  const res = await client.post('/teams/create', {
    team_name: teamName,
    discord_id: discordId,
    username: username,
  });
  return res.data;
}

async function discuss(message, teamId, channelId) {
  const res = await client.post('/graph/run', {
    message,
    team_id: teamId,
    channel_id: channelId,
    mode: 'discuss',
  });
  return res.data;
}

async function debate(topic, teamId, channelId) {
  const res = await client.post('/graph/run', {
    message: topic,
    team_id: teamId,
    channel_id: channelId,
    mode: 'debate',
  });
  return res.data;
}

async function summarize(conversationId) {
  const res = await client.post('/agents/summarize', {
    conversation_id: conversationId,
  });
  return res.data;
}

async function getTeamsByDiscord(discordId) {
  const res = await client.get(`/teams/by-discord/${discordId}`);
  return res.data;
}

async function askAgent(message, channelId, role) {
  const res = await client.post('/graph/ask', {
    message,
    channel_id: channelId,
    role,
  });
  return res.data;
}

async function getHistory(channelId, limit = 10, offset = 0) {
  const res = await client.get(`/conversations/${channelId}`, {
    params: { limit, offset },
  });
  return res.data;
}

/**
 * Returns the URL + fetch options needed to open the streaming SSE endpoint.
 * team_id is NOT sent — the backend resolves it from the channel binding.
 */
function getStreamOptions(message, channelId, mode) {
  const base = process.env.BACKEND_URL || 'http://localhost:8000';
  return {
    url: `${base}/graph/stream`,
    options: {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-API-Key': process.env.API_KEY || '',
      },
      body: JSON.stringify({ message, channel_id: channelId, mode }),
    },
  };
}

/** Return the bound team for a channel, or null if not linked. */
async function getChannelBinding(channelId) {
  try {
    const res = await client.get(`/conversations/by-channel/${channelId}`);
    return res.data;
  } catch (err) {
    if (err.response?.status === 404) return null;
    throw err;
  }
}

module.exports = {
  createTeam,
  discuss,
  debate,
  summarize,
  getHistory,
  getStreamOptions,
  getTeamsByDiscord,
  askAgent,
  getChannelBinding,
};
