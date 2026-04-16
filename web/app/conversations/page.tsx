"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";

export default function ConversationsPage() {
  const qc = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["conversations"],
    queryFn: () => api.conversations(),
  });

  const unbind = useMutation({
    mutationFn: (id: string) => api.unbindConversation(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["conversations"] }),
  });

  if (isLoading) return <p className="text-white/60">Loading…</p>;
  if (error) return <p className="text-red-400">Failed: {(error as Error).message}</p>;

  const active = (data || []).filter((c) => c.status === "active");
  const ended = (data || []).filter((c) => c.status !== "active");

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Conversations</h1>
        <Link
          href="/conversations/new"
          className="rounded bg-accent px-4 py-2 text-sm font-medium"
        >
          + New conversation
        </Link>
      </div>

      <section className="space-y-3">
        <h2 className="text-sm uppercase tracking-wider text-white/50">Active</h2>
        {active.length === 0 ? (
          <p className="text-white/60">No active conversations.</p>
        ) : (
          <ul className="space-y-2">
            {active.map((c) => (
              <li
                key={c.id}
                className="flex items-center justify-between rounded border border-border bg-panel p-4"
              >
                <Link href={`/conversations/${c.id}`} className="flex-1">
                  <div className="font-medium">
                    {c.title || c.team_name}
                  </div>
                  <div className="text-xs text-white/50">
                    {c.team_name} · channel <code>{c.channel_id}</code> ·{" "}
                    {c.message_count} msgs
                  </div>
                </Link>
                <button
                  onClick={() => unbind.mutate(c.id)}
                  disabled={unbind.isPending}
                  className="rounded border border-border px-3 py-1 text-sm text-white/70 hover:text-red-400"
                >
                  Unbind
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      {ended.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-sm uppercase tracking-wider text-white/50">
            Ended
          </h2>
          <ul className="space-y-2">
            {ended.map((c) => (
              <li key={c.id}>
                <Link
                  href={`/conversations/${c.id}`}
                  className="block rounded border border-border bg-panel p-4 text-white/70 hover:border-accent"
                >
                  <div className="font-medium">
                    {c.title || c.team_name || "Untitled"}
                  </div>
                  <div className="text-xs text-white/50">
                    channel <code>{c.channel_id}</code>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
