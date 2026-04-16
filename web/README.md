# HiveMind web

Next.js 14 management UI. Two screens: Teams and Conversations.

## Setup

```bash
cd web
cp .env.example .env.local
# fill in DISCORD_CLIENT_ID, DISCORD_CLIENT_SECRET, NEXTAUTH_SECRET
npm install
npm run dev
```

The backend must be running at `BACKEND_URL` (default `http://localhost:8000`).

Discord OAuth redirect: add `http://localhost:3000/api/auth/callback/discord`
to your Discord application's OAuth2 redirects.
