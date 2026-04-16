import type { NextAuthOptions } from "next-auth";
import Discord from "next-auth/providers/discord";

export const authOptions: NextAuthOptions = {
  providers: [
    Discord({
      clientId: process.env.DISCORD_CLIENT_ID!,
      clientSecret: process.env.DISCORD_CLIENT_SECRET!,
    }),
  ],
  callbacks: {
    async jwt({ token, profile }) {
      if (profile && (profile as { id?: string }).id) {
        token.discordId = (profile as { id: string }).id;
      }
      return token;
    },
    async session({ session, token }) {
      if (token.discordId) {
        (session as { discordId?: string }).discordId = token.discordId as string;
      }
      return session;
    },
  },
};
