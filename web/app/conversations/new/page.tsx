"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useSession } from "next-auth/react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

async function openInstallUrl() {
  const { url } = await api.installUrl();
  window.open(url, "_blank", "noopener,noreferrer");
}

type Step = "team" | "channel" | "done";

export default function NewConversationPage() {
  const router = useRouter();
  const { data: session } = useSession();
  const discordId = (session as { discordId?: string } | null)?.discordId;

  const [step, setStep] = useState<Step>("team");
  const [teamId, setTeamId] = useState<string | null>(null);
  const [teamName, setTeamName] = useState<string>("");
  const [guildId, setGuildId] = useState<string | null>(null);
  const [title, setTitle] = useState<string>("");

  const teamsQ = useQuery({
    queryKey: ["teams", discordId],
    queryFn: () => api.teamsByDiscord(discordId!),
    enabled: !!discordId,
  });

  const guildsQ = useQuery({
    queryKey: ["guilds"],
    queryFn: () => api.guilds(),
    enabled: step === "channel",
  });

  const channelsQ = useQuery({
    queryKey: ["channels", guildId],
    queryFn: () => api.guildChannels(guildId!),
    enabled: !!guildId,
  });

  const bind = useMutation({
    mutationFn: (channelId: string) =>
      api.bindConversation({
        team_id: teamId!,
        channel_id: channelId,
        guild_id: guildId!,
        title: title || teamName,
        bound_by_discord_id: discordId,
      }),
    onSuccess: (conv) => {
      router.push(`/conversations/${conv.id}`);
    },
  });

  if (!session) return <p className="text-white/60">Sign in to start.</p>;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">New conversation</h1>

      <ol className="flex gap-2 text-xs uppercase text-white/50">
        <li className={step === "team" ? "text-accent" : ""}>1. Team</li>
        <li>/</li>
        <li className={step === "channel" ? "text-accent" : ""}>2. Channel</li>
      </ol>

      {step === "team" && (
        <section className="space-y-3">
          <p className="text-white/70">Which team should run this conversation?</p>
          {teamsQ.isLoading && <p className="text-white/60">Loading teams…</p>}
          {teamsQ.data?.length === 0 && (
            <p className="text-white/60">
              No teams yet — create one in Discord with{" "}
              <code className="rounded bg-panel px-1">/create-team</code>.
            </p>
          )}
          <ul className="grid gap-3 sm:grid-cols-2">
            {teamsQ.data?.map((t) => (
              <li key={t.team_id}>
                <button
                  onClick={() => {
                    setTeamId(t.team_id);
                    setTeamName(t.team_name);
                    setStep("channel");
                  }}
                  className="block w-full rounded-lg border border-border bg-panel p-4 text-left hover:border-accent"
                >
                  <div className="font-medium">{t.team_name}</div>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {step === "channel" && (
        <section className="space-y-4">
          <p className="text-white/70">
            Binding <strong>{teamName}</strong> to a Discord channel.
          </p>

          <div className="space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-xs uppercase text-white/50">Server</span>
              <button
                type="button"
                onClick={openInstallUrl}
                className="text-xs text-accent hover:underline"
              >
                + Add bot to a server
              </button>
            </div>
            <select
              className="w-full rounded border border-border bg-panel p-2"
              value={guildId ?? ""}
              onChange={(e) => setGuildId(e.target.value || null)}
            >
              <option value="">— pick a server —</option>
              {guildsQ.data?.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </select>
            <div className="flex items-center justify-between">
              {guildsQ.isLoading && (
                <span className="text-xs text-white/50">Loading servers…</span>
              )}
              {guildsQ.error && (
                <span className="text-xs text-red-400">
                  {(guildsQ.error as Error).message}
                </span>
              )}
              <button
                type="button"
                onClick={() => guildsQ.refetch()}
                className="ml-auto text-xs text-white/50 hover:text-white"
              >
                Refresh
              </button>
            </div>
          </div>

          {guildId && (
            <label className="block space-y-1">
              <span className="text-xs uppercase text-white/50">Channel</span>
              {channelsQ.isLoading && (
                <p className="text-white/60 text-sm">Loading channels…</p>
              )}
              {channelsQ.data && (
                <ul className="space-y-2">
                  {channelsQ.data.map((ch) => (
                    <li key={ch.id}>
                      <button
                        disabled={bind.isPending}
                        onClick={() => bind.mutate(ch.id)}
                        className="flex w-full items-center justify-between rounded border border-border bg-panel p-3 text-left hover:border-accent disabled:opacity-50"
                      >
                        <span># {ch.name}</span>
                        <span className="text-xs text-white/40">
                          {bind.isPending ? "binding…" : "bind →"}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </label>
          )}

          <label className="block space-y-1">
            <span className="text-xs uppercase text-white/50">
              Title (optional)
            </span>
            <input
              className="w-full rounded border border-border bg-panel p-2 text-sm"
              placeholder={teamName}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </label>

          {bind.error && (
            <p className="text-red-400 text-sm">{(bind.error as Error).message}</p>
          )}

          <button
            onClick={() => setStep("team")}
            className="text-sm text-white/60 hover:text-white"
          >
            ← Pick a different team
          </button>
        </section>
      )}
    </div>
  );
}
