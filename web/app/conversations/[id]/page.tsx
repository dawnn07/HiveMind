"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

const ROLE_EMOJI: Record<string, string> = {
  user: "🧑",
  pm: "🧑‍💼",
  engineer: "👨‍💻",
  marketing: "📣",
  finance: "💰",
  ceo: "👔",
};

export default function ConversationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data, isLoading, error } = useQuery({
    queryKey: ["conversation-messages", id],
    queryFn: () => api.conversationMessages(id),
    enabled: !!id,
  });

  if (isLoading) return <p className="text-white/60">Loading…</p>;
  if (error) return <p className="text-red-400">Failed: {(error as Error).message}</p>;

  return (
    <div className="space-y-6">
      <Link href="/conversations" className="text-sm text-white/60 hover:text-white">
        ← All conversations
      </Link>

      <h1 className="text-2xl font-semibold">Transcript</h1>

      {data && data.messages.length === 0 ? (
        <p className="text-white/60">No messages yet.</p>
      ) : (
        <ul className="space-y-3">
          {data?.messages.map((m) => (
            <li
              key={m.id}
              className="rounded-lg border border-border bg-panel p-4"
            >
              <div className="mb-2 flex items-center gap-2 text-xs text-white/50">
                <span>
                  {ROLE_EMOJI[m.role || m.sender_type] || "🤖"}{" "}
                  <strong className="text-white/80">
                    {m.sender || m.role || m.sender_type}
                  </strong>
                </span>
                <span>·</span>
                <span>{new Date(m.timestamp).toLocaleString()}</span>
              </div>
              <div className="whitespace-pre-wrap text-sm text-white/90">
                {m.content}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
