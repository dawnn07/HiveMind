"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";
import { api } from "@/lib/api";

const ROLE_EMOJI: Record<string, string> = {
  pm: "🧑‍💼",
  engineer: "👨‍💻",
  marketing: "📣",
  finance: "💰",
  ceo: "👔",
  legal: "⚖️",
  designer: "🎨",
  scientist: "🔬",
};

export default function TeamDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: team, isLoading, error } = useQuery({
    queryKey: ["team", id],
    queryFn: () => api.team(id),
    enabled: !!id,
  });

  if (isLoading) return <p className="text-white/60">Loading…</p>;
  if (error) return <p className="text-red-400">Failed: {(error as Error).message}</p>;
  if (!team) return null;

  return (
    <div className="space-y-6">
      <div>
        <Link href="/teams" className="text-sm text-white/60 hover:text-white">
          ← All teams
        </Link>
        <h1 className="mt-2 text-2xl font-semibold">{team.team_name}</h1>
        {team.description && <p className="text-white/60">{team.description}</p>}
      </div>

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm uppercase tracking-wider text-white/50">
            Agents
          </h2>
          <Link
            href={`/teams/${team.id}/agents/new`}
            className="text-xs text-accent hover:underline"
          >
            + Add agent
          </Link>
        </div>
        <ul className="grid gap-3 sm:grid-cols-2">
          {team.agents.map((a) => (
            <li key={a.id}>
              <Link
                href={`/teams/${team.id}/agents/${a.id}`}
                className="block rounded-lg border border-border bg-panel p-4 hover:border-accent"
              >
                <div className="flex items-center gap-2 text-lg">
                  <span>{ROLE_EMOJI[a.role] || "🤖"} {a.name}</span>
                  {a.is_decider && (
                    <span className="rounded bg-accent/20 px-1.5 py-0.5 text-[10px] uppercase text-accent">
                      decider
                    </span>
                  )}
                </div>
                <div className="text-xs uppercase text-white/50">
                  #{a.display_order} &middot; {a.role}
                </div>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
