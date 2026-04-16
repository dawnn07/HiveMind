const BASE = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";
const API_KEY = process.env.NEXT_PUBLIC_BACKEND_API_KEY || "";

type Opts = { method?: string; body?: unknown };

async function request<T>(path: string, opts: Opts = {}): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: opts.method || "GET",
    headers: {
      "Content-Type": "application/json",
      ...(API_KEY ? { "X-API-Key": API_KEY } : {}),
    },
    body: opts.body ? JSON.stringify(opts.body) : undefined,
    cache: "no-store",
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.json();
}

export type AgentOut = {
  id: string;
  role: string;
  name: string;
  display_order: number;
  is_decider: boolean;
};

export type TeamSummary = {
  team_id: string;
  team_name: string;
  created_at: string;
};

export type TeamDetail = {
  id: string;
  team_name: string;
  description: string | null;
  is_active: boolean;
  created_at: string;
  agents: AgentOut[];
};

export type AgentDetail = {
  id: string;
  team_id: string;
  role: string;
  name: string;
  description: string | null;
  personality: string | null;
  system_prompt: string;
  is_active: boolean;
  display_order: number;
  is_decider: boolean;
};

export type Conversation = {
  id: string;
  channel_id: string;
  guild_id: string | null;
  team_id: string;
  team_name: string;
  title: string | null;
  status: string;
  started_at: string;
  bound_at: string | null;
  ended_at: string | null;
  message_count: number;
};

export type ConversationMessage = {
  id: string;
  sender_type: string;
  sender: string | null;
  content: string;
  graph_node: string | null;
  role: string | null;
  timestamp: string;
};

export type ConversationHistory = {
  channel_id: string;
  conversation_id: string;
  team_id: string;
  total_messages: number;
  messages: ConversationMessage[];
};

export type Guild = { id: string; name: string; icon: string | null };
export type Channel = { id: string; name: string; type: number };

export type BindRequest = {
  team_id: string;
  channel_id: string;
  guild_id: string;
  title?: string;
  bound_by_discord_id?: string;
};

export type CreateTeamRequest = {
  team_name: string;
  discord_id: string;
  username: string;
};

export type CreateTeamResponse = {
  team_id: string;
  team_name: string;
  agents: AgentOut[];
  created_at: string;
};

export const api = {
  teamsByDiscord: (discordId: string) =>
    request<TeamSummary[]>(`/teams/by-discord/${discordId}`),
  team: (id: string) => request<TeamDetail>(`/teams/${id}`),
  createTeam: (body: CreateTeamRequest) =>
    request<CreateTeamResponse>(`/teams/create`, { method: "POST", body }),
  updateTeam: (id: string, patch: Partial<TeamDetail>) =>
    request<TeamDetail>(`/teams/${id}`, { method: "PATCH", body: patch }),
  agent: (id: string) => request<AgentDetail>(`/agents/${id}`),
  updateAgent: (id: string, patch: Partial<AgentDetail>) =>
    request<AgentDetail>(`/agents/${id}`, { method: "PATCH", body: patch }),
  createAgent: (body: {
    team_id: string;
    role: string;
    name: string;
    description?: string;
    personality?: string;
    system_prompt: string;
    display_order?: number;
    is_decider?: boolean;
  }) => request<AgentDetail>(`/agents`, { method: "POST", body }),
  deleteAgent: (id: string) =>
    request<{ ok: boolean }>(`/agents/${id}`, { method: "DELETE" }),

  conversations: (params: { team_id?: string; status?: string } = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v) as [string, string][]
    ).toString();
    return request<Conversation[]>(`/conversations${qs ? `?${qs}` : ""}`);
  },
  conversationMessages: (id: string) =>
    request<ConversationHistory>(`/conversations/id/${id}/messages`),
  bindConversation: (body: BindRequest) =>
    request<Conversation>(`/conversations/bind`, { method: "POST", body }),
  unbindConversation: (id: string) =>
    request<{ ok: boolean }>(`/conversations/${id}/unbind`, { method: "DELETE" }),
  guilds: () => request<Guild[]>(`/discord/guilds`),
  guildChannels: (guildId: string) =>
    request<Channel[]>(`/discord/guilds/${guildId}/channels`),
  installUrl: () => request<{ url: string }>(`/discord/install-url`),
};
