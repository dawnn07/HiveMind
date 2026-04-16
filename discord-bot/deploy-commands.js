require('dotenv').config();
const { REST, Routes } = require('discord.js');
const fs = require('fs');
const path = require('path');

const token = process.env.DISCORD_TOKEN;
const clientId = process.env.CLIENT_ID;

if (!token || !clientId) {
  console.error('Missing DISCORD_TOKEN or CLIENT_ID in environment.');
  process.exit(1);
}

const commands = [];
const commandsPath = path.join(__dirname, 'commands');
const commandFiles = fs.readdirSync(commandsPath).filter((f) => f.endsWith('.js'));

for (const file of commandFiles) {
  const command = require(path.join(commandsPath, file));
  if (command.data) {
    commands.push(command.data.toJSON());
    console.log(`Loaded command: ${command.data.name}`);
  }
}

const rest = new REST({ version: '10' }).setToken(token);

(async () => {
  try {
    console.log(`Registering ${commands.length} slash commands...`);

    // Fetch every guild the bot is currently in and register commands per-guild.
    // Guild commands propagate instantly (vs ~1h for global), and we no longer
    // need a fixed GUILD_ID since the bot can join many servers via the install URL.
    const guilds = await rest.get(Routes.userGuilds());

    if (!guilds || guilds.length === 0) {
      console.warn(
        'Bot is not in any guilds yet — falling back to global registration.\n' +
          'Install the bot in a server, then re-run this script for instant updates.'
      );
      await rest.put(Routes.applicationCommands(clientId), { body: commands });
      console.log(`Registered ${commands.length} global commands.`);
      return;
    }

    for (const g of guilds) {
      await rest.put(Routes.applicationGuildCommands(clientId, g.id), {
        body: commands,
      });
      console.log(`  ✓ ${g.name} (${g.id})`);
    }
    console.log(`Registered ${commands.length} commands across ${guilds.length} guild(s).`);
  } catch (err) {
    console.error('Failed to register commands:', err);
    process.exit(1);
  }
})();
