"use client";

import Link from "next/link";
import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";

export default function NewAgentPage() {
  const { id: teamId } = useParams<{ id: string }>();
  const router = useRouter();
  const qc = useQueryClient();

  const [form, setForm] = useState({
    role: "",
    name: "",
    description: "",
    personality: "",
    system_prompt: "",
  });

  const create = useMutation({
    mutationFn: () =>
      api.createAgent({
        team_id: teamId,
        role: form.role.trim(),
        name: form.name.trim(),
        description: form.description.trim() || undefined,
        personality: form.personality.trim() || undefined,
        system_prompt: form.system_prompt.trim(),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["team", teamId] });
      router.push(`/teams/${teamId}`);
    },
  });

  const ready = form.role.trim() && form.name.trim() && form.system_prompt.trim();
  const field = "w-full rounded border border-border bg-panel p-2 text-sm";

  return (
    <div className="space-y-6 max-w-2xl">
      <Link href={`/teams/${teamId}`} className="text-sm text-white/60 hover:text-white">
        ← Back to team
      </Link>

      <h1 className="text-2xl font-semibold">Add agent</h1>
      <p className="text-white/60 text-sm">
        Define a new agent for this team. The agent will be available in
        discussions and debates running in any channel bound to this team.
      </p>

      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (ready) create.mutate();
        }}
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block space-y-1">
            <span className="text-xs uppercase text-white/50">Role *</span>
            <input
              className={field}
              value={form.role}
              onChange={(e) => setForm({ ...form, role: e.target.value })}
              placeholder="e.g. legal, designer, scientist"
            />
          </label>

          <label className="block space-y-1">
            <span className="text-xs uppercase text-white/50">Name *</span>
            <input
              className={field}
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="e.g. Lex-AI"
            />
          </label>
        </div>

        <label className="block space-y-1">
          <span className="text-xs uppercase text-white/50">Description</span>
          <input
            className={field}
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            placeholder="One-liner about what this agent does"
          />
        </label>

        <label className="block space-y-1">
          <span className="text-xs uppercase text-white/50">Personality</span>
          <input
            className={field}
            value={form.personality}
            onChange={(e) => setForm({ ...form, personality: e.target.value })}
            placeholder="e.g. cautious, blunt, optimistic"
          />
        </label>

        <label className="block space-y-1">
          <span className="text-xs uppercase text-white/50">System prompt *</span>
          <textarea
            rows={10}
            className={`${field} font-mono`}
            value={form.system_prompt}
            onChange={(e) => setForm({ ...form, system_prompt: e.target.value })}
            placeholder="You are a senior IP lawyer. When asked about ideas, focus on..."
          />
        </label>

        {create.error && (
          <p className="text-red-400 text-sm">{(create.error as Error).message}</p>
        )}

        <div className="flex gap-3">
          <button
            type="submit"
            disabled={!ready || create.isPending}
            className="rounded bg-accent px-4 py-2 font-medium disabled:opacity-50"
          >
            {create.isPending ? "Adding…" : "Add agent"}
          </button>
          <Link
            href={`/teams/${teamId}`}
            className="rounded border border-border px-4 py-2"
          >
            Cancel
          </Link>
        </div>
      </form>
    </div>
  );
}
