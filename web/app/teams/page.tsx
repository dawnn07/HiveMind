"use client";

import Link from "next/link";
import { useSession } from "next-auth/react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

export default function TeamsPage() {
  const { data: session, status } = useSession();
  const discordId = (session as { discordId?: string } | null)?.discordId;

  const { data: teams, isLoading, error } = useQuery({
    queryKey: ["teams", discordId],
    queryFn: () => api.teamsByDiscord(discordId!),
    enabled: !!discordId,
  });

  if (status === "loading") return <p className="text-white/60">Loading…</p>;
  if (!session) return <p className="text-white/60">Sign in to see your teams.</p>;
  if (isLoading) return <p className="text-white/60">Loading teams…</p>;
  if (error) return <p className="text-red-400">Failed to load: {(error as Error).message}</p>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Your teams</h1>
        <Link
          href="/teams/new"
          className="rounded bg-accent px-4 py-2 text-sm font-medium"
        >
          + New team
        </Link>
      </div>
      {teams && teams.length ? (
        <ul className="grid gap-4 sm:grid-cols-2">
          {teams.map((t) => (
            <li key={t.team_id}>
              <Link
                href={`/teams/${t.team_id}`}
                className="block rounded-lg border border-border bg-panel p-4 hover:border-accent"
              >
                <div className="font-medium">{t.team_name}</div>
                <div className="text-xs text-white/50">
                  Created {new Date(t.created_at).toLocaleDateString()}
                </div>
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-white/60">
          No teams yet. Click{" "}
          <Link href="/teams/new" className="text-accent hover:underline">
            + New team
          </Link>{" "}
          to create your first one.
        </p>
      )}
    </div>
  );
}
