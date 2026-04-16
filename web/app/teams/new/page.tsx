"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useSession } from "next-auth/react";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";

export default function NewTeamPage() {
  const router = useRouter();
  const { data: session } = useSession();
  const discordId = (session as { discordId?: string } | null)?.discordId;
  const username = session?.user?.name || "user";

  const [teamName, setTeamName] = useState("");

  const create = useMutation({
    mutationFn: () =>
      api.createTeam({
        team_name: teamName.trim(),
        discord_id: discordId!,
        username,
      }),
    onSuccess: (data) => {
      router.push(`/teams/${data.team_id}`);
    },
  });

  if (!session) return <p className="text-white/60">Sign in to create a team.</p>;

  return (
    <div className="space-y-6 max-w-md">
      <Link href="/teams" className="text-sm text-white/60 hover:text-white">
        ← Back to teams
      </Link>

      <h1 className="text-2xl font-semibold">New team</h1>
      <p className="text-white/60 text-sm">
        A team comes pre-seeded with five agents (PM, Engineer, Marketing,
        Finance, CEO). You can edit each agent after creation.
      </p>

      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (teamName.trim()) create.mutate();
        }}
      >
        <label className="block space-y-1">
          <span className="text-xs uppercase text-white/50">Team name</span>
          <input
            autoFocus
            className="w-full rounded border border-border bg-panel p-2 text-sm"
            value={teamName}
            onChange={(e) => setTeamName(e.target.value)}
            placeholder="e.g. Apollo, Atlas, Phoenix"
          />
        </label>

        {create.error && (
          <p className="text-red-400 text-sm">{(create.error as Error).message}</p>
        )}

        <div className="flex gap-3">
          <button
            type="submit"
            disabled={!teamName.trim() || create.isPending}
            className="rounded bg-accent px-4 py-2 font-medium disabled:opacity-50"
          >
            {create.isPending ? "Creating…" : "Create team"}
          </button>
          <Link
            href="/teams"
            className="rounded border border-border px-4 py-2"
          >
            Cancel
          </Link>
        </div>
      </form>
    </div>
  );
}
