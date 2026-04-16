"use client";

import Link from "next/link";
import { useSession } from "next-auth/react";

export default function Home() {
  const { data: session } = useSession();
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">HiveMind</h1>
      <p className="text-white/70">
        Manage your agent teams and monitor the conversations they run in
        Discord.
      </p>
      {session ? (
        <div className="flex gap-3">
          <Link
            href="/teams"
            className="rounded bg-accent px-4 py-2 font-medium"
          >
            Manage teams
          </Link>
          <Link
            href="/conversations"
            className="rounded border border-border px-4 py-2"
          >
            View conversations
          </Link>
        </div>
      ) : (
        <p className="text-white/60">Sign in with Discord to get started.</p>
      )}
    </div>
  );
}
