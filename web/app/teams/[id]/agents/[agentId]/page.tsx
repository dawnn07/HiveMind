"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, type AgentDetail } from "@/lib/api";

export default function AgentEditorPage() {
  const { id: teamId, agentId } = useParams<{ id: string; agentId: string }>();
  const router = useRouter();
  const qc = useQueryClient();

  const { data: agent, isLoading, error } = useQuery({
    queryKey: ["agent", agentId],
    queryFn: () => api.agent(agentId),
    enabled: !!agentId,
  });

  const [form, setForm] = useState<Partial<AgentDetail>>({});
  useEffect(() => {
    if (agent) {
      setForm({
        name: agent.name,
        description: agent.description ?? "",
        personality: agent.personality ?? "",
        system_prompt: agent.system_prompt,
        display_order: agent.display_order,
        is_decider: agent.is_decider,
      });
    }
  }, [agent]);

  const save = useMutation({
    mutationFn: () => api.updateAgent(agentId, form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["agent", agentId] });
      qc.invalidateQueries({ queryKey: ["team", teamId] });
      router.push(`/teams/${teamId}`);
    },
  });

  const remove = useMutation({
    mutationFn: () => api.deleteAgent(agentId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["team", teamId] });
      router.push(`/teams/${teamId}`);
    },
  });

  function confirmDelete() {
    const msg = agent?.is_decider
      ? `"${agent?.name}" is the decider for this team. ` +
        `Removing it means another agent will become the fallback decider. Continue?`
      : `Delete "${agent?.name}"? This cannot be undone.`;
    if (window.confirm(msg)) remove.mutate();
  }

  if (isLoading) return <p className="text-white/60">Loading…</p>;
  if (error) return <p className="text-red-400">Failed: {(error as Error).message}</p>;
  if (!agent) return null;

  const field = "w-full rounded border border-border bg-panel p-2 text-sm";

  return (
    <div className="space-y-6">
      <Link href={`/teams/${teamId}`} className="text-sm text-white/60 hover:text-white">
        ← Back to team
      </Link>

      <div>
        <h1 className="text-2xl font-semibold">{agent.name}</h1>
        <div className="text-xs uppercase text-white/50">{agent.role}</div>
      </div>

      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <label className="block space-y-1">
          <span className="text-xs uppercase text-white/50">Name</span>
          <input
            className={field}
            value={form.name ?? ""}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
          />
        </label>

        <label className="block space-y-1">
          <span className="text-xs uppercase text-white/50">Description</span>
          <input
            className={field}
            value={form.description ?? ""}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
          />
        </label>

        <label className="block space-y-1">
          <span className="text-xs uppercase text-white/50">Personality</span>
          <input
            className={field}
            value={form.personality ?? ""}
            onChange={(e) => setForm({ ...form, personality: e.target.value })}
          />
        </label>

        <label className="block space-y-1">
          <span className="text-xs uppercase text-white/50">System prompt</span>
          <textarea
            rows={12}
            className={`${field} font-mono`}
            value={form.system_prompt ?? ""}
            onChange={(e) => setForm({ ...form, system_prompt: e.target.value })}
          />
        </label>

        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block space-y-1">
            <span className="text-xs uppercase text-white/50">Display order</span>
            <input
              type="number"
              min={0}
              className={field}
              value={form.display_order ?? 0}
              onChange={(e) =>
                setForm({ ...form, display_order: parseInt(e.target.value) || 0 })
              }
            />
          </label>

          <label className="flex items-center gap-2 pt-5">
            <input
              type="checkbox"
              checked={form.is_decider ?? false}
              onChange={(e) => setForm({ ...form, is_decider: e.target.checked })}
              className="h-4 w-4 rounded border-border bg-panel"
            />
            <span className="text-sm text-white/80">Decider (writes the final summary)</span>
          </label>
        </div>

        {save.error && (
          <p className="text-red-400 text-sm">{(save.error as Error).message}</p>
        )}

        <div className="flex items-center justify-between">
          <div className="flex gap-3">
            <button
              type="submit"
              disabled={save.isPending}
              className="rounded bg-accent px-4 py-2 font-medium disabled:opacity-50"
            >
              {save.isPending ? "Saving…" : "Save"}
            </button>
            <Link
              href={`/teams/${teamId}`}
              className="rounded border border-border px-4 py-2"
            >
              Cancel
            </Link>
          </div>
          <button
            type="button"
            onClick={confirmDelete}
            disabled={remove.isPending}
            className="rounded border border-red-500/40 px-4 py-2 text-red-400 hover:bg-red-500/10 disabled:opacity-50"
          >
            {remove.isPending ? "Deleting…" : "Delete agent"}
          </button>
        </div>
        {remove.error && (
          <p className="text-red-400 text-sm">{(remove.error as Error).message}</p>
        )}
      </form>
    </div>
  );
}
