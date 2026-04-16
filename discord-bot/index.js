require('dotenv').config();
const fs = require('fs');
const path = require('path');
const { Client, Collection, GatewayIntentBits, Partials, REST, Routes } = require('discord.js');
const api = require('./utils/api');

const client = new Client({
  intents: [
    GatewayIntentBits.Guilds,
    GatewayIntentBits.GuildMessages,
    GatewayIntentBits.GuildMessageReactions,
  ],
  partials: [Partials.Message, Partials.Reaction, Partials.Channel],
});

// Load commands
client.commands = new Collection();
const commandsPath = path.join(__dirname, 'commands');
const commandFiles = fs.readdirSync(commandsPath).filter((f) => f.endsWith('.js'));

for (const file of commandFiles) {
  const command = require(path.join(commandsPath, file));
  if (command.data && command.execute) {
    client.commands.set(command.data.name, command);
    console.log(`Loaded command: ${command.data.name}`);
  }
}

// Handle slash commands
client.on('interactionCreate', async (interaction) => {
  if (!interaction.isChatInputCommand()) return;

  const command = client.commands.get(interaction.commandName);
  if (!command) return;

  try {
    await command.execute(interaction);
  } catch (err) {
    console.error(`Error executing /${interaction.commandName}:`, err);
    const reply = {
      content: 'Something went wrong while running that command.',
      ephemeral: true,
    };
    if (interaction.deferred || interaction.replied) {
      await interaction.editReply(reply).catch(() => {});
    } else {
      await interaction.reply(reply).catch(() => {});
    }
  }
});

// Handle @mentions
client.on('messageCreate', async (message) => {
  if (message.author.bot) return;
  if (!message.mentions.has(client.user)) return;

  // Strip the mention from the message
  const content = message.content
    .replace(/<@!?\d+>/g, '')
    .trim();

  if (!content) {
    await message.reply(
      'Hey! Use `/discuss` with your team ID to start a discussion, or `/create-team` to get started.'
    );
    return;
  }

  await message.reply(
    `Got it! To discuss "${content.slice(0, 80)}${content.length > 80 ? '...' : ''}" with your agent team, use:\n` +
    '```\n/discuss message: ' + content.slice(0, 60) + ' team_id: YOUR_TEAM_ID\n```\n' +
    "Don't have a team yet? Use `/create-team` first!"
  );
});

// Reaction follow-ups: 🔁 re-discuss, ⚔️ escalate to debate, 📝 summarize
// Attached on CEO embeds by commands/discuss.js. Works on any bot-authored message.
const FOLLOWUP_EMOJIS = new Set(['🔁', '⚔️', '📝']);

client.on('messageReactionAdd', async (reaction, user) => {
  try {
    if (user.bot) return;

    // Fetch partials if needed
    if (reaction.partial) await reaction.fetch();
    if (reaction.message.partial) await reaction.message.fetch();

    const emoji = reaction.emoji.name;
    if (!FOLLOWUP_EMOJIS.has(emoji)) return;
    if (reaction.message.author?.id !== client.user.id) return; // only react to our own embeds

    const channelId = reaction.message.channelId;

    const binding = await api.getChannelBinding(channelId);
    if (!binding) {
      await reaction.message.reply(
        `${user.toString()} this channel isn't linked to a team — bind one in the web app first.`
      );
      return;
    }

    if (emoji === '📝') {
      // Summarize the current conversation via the REST endpoint
      try {
        // Conversation lookup by channel: use history endpoint to get conv id
        const hist = await api.getHistory(channelId, 1, 0);
        const convId = hist?.conversation_id || hist?.messages?.[0]?.conversation_id;
        if (!convId) {
          await reaction.message.reply('No conversation to summarize in this channel yet.');
          return;
        }
        const summary = await api.summarize(convId);
        await reaction.message.reply({
          content: `📝 **Summary for ${user.toString()}:**\n${summary.summary || summary.content || '(no summary)'}`,
        });
      } catch (err) {
        console.error('summarize reaction error:', err.message);
        await reaction.message.reply(`Summarize failed: ${err.message}`);
      }
      return;
    }

    // 🔁 and ⚔️ both need a prompt — pull the user's latest /discuss or /debate message
    // from the channel history. We ask the user to re-send as a new interaction instead,
    // since reactions can't open a fresh deferred-reply context.
    const mode = emoji === '⚔️' ? 'debate' : 'discuss';
    await reaction.message.reply({
      content:
        `${user.toString()} to ${mode === 'debate' ? 'escalate to a debate' : 'run another round'}, ` +
        `use \`/${mode}\` again in this channel.`,
    });
  } catch (err) {
    console.error('reaction handler error:', err);
  }
});

// Auto-register slash commands per-guild. Guild commands propagate instantly,
// vs ~1h for global, so we re-register on startup AND whenever the bot joins
// a new server. No manual deploy step needed.
const rest = new REST({ version: '10' }).setToken(process.env.DISCORD_TOKEN);

async function registerCommandsForGuild(guildId) {
  const body = client.commands.map((c) => c.data.toJSON());
  try {
    await rest.put(
      Routes.applicationGuildCommands(process.env.CLIENT_ID, guildId),
      { body }
    );
    console.log(`  ✓ commands registered in guild ${guildId}`);
  } catch (err) {
    console.error(`  ✗ register failed for guild ${guildId}:`, err.message);
  }
}

client.once('ready', async () => {
  console.log(`HiveMind bot online as ${client.user.tag}`);
  console.log(`Serving ${client.guilds.cache.size} guild(s) — registering commands...`);
  for (const [guildId] of client.guilds.cache) {
    await registerCommandsForGuild(guildId);
  }
});

client.on('guildCreate', async (guild) => {
  console.log(`Joined new guild: ${guild.name} (${guild.id}) — registering commands...`);
  await registerCommandsForGuild(guild.id);
});

// Login
client.login(process.env.DISCORD_TOKEN).catch((err) => {
  console.error('Failed to login:', err.message);
  process.exit(1);
});
