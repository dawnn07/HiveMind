"use client";

import Link from "next/link";
import { signIn, signOut, useSession } from "next-auth/react";

export default function NavBar() {
  const { data: session, status } = useSession();
  return (
    <header className="border-b border-border bg-panel">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-3">
        <Link href="/" className="text-lg font-semibold">
          🐝 HiveMind
        </Link>
        <nav className="flex items-center gap-4 text-sm">
          <Link href="/teams" className="text-white/80 hover:text-white">
            Teams
          </Link>
          <Link href="/conversations" className="text-white/80 hover:text-white">
            Conversations
          </Link>
          {status === "loading" ? null : session ? (
            <button
              onClick={() => signOut()}
              className="rounded border border-border px-3 py-1 text-white/80 hover:text-white"
            >
              Sign out
            </button>
          ) : (
            <button
              onClick={() => signIn("discord")}
              className="rounded bg-accent px-3 py-1 font-medium"
            >
              Sign in with Discord
            </button>
          )}
        </nav>
      </div>
    </header>
  );
}
