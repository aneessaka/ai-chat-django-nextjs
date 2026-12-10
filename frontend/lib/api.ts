import type { Conversation, Message, User } from "./types";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let refreshing: Promise<boolean> | null = null;

async function refresh(): Promise<boolean> {
  // One in-flight refresh at a time; parallel 401s all wait on the same call.
  refreshing ??= fetch(`${API}/auth/refresh/`, {
    method: "POST",
    credentials: "include",
  })
    .then((r) => r.ok)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  retry = true,
): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...init,
    credentials: "include",
    headers: { "Content-Type": "application/json", ...(init.headers ?? {}) },
  });

  if (response.status === 401 && retry && (await refresh())) {
    return request<T>(path, init, false);
  }

  if (!response.ok) {
    const detail = await response
      .json()
      .then((body) => body.detail ?? JSON.stringify(body))
      .catch(() => response.statusText);
    throw new ApiError(response.status, detail);
  }

  return response.status === 204 ? (undefined as T) : ((await response.json()) as T);
}

export const api = {
  me: () => request<User>("/auth/me/"),
  login: (username: string, password: string) =>
    request<User>("/auth/login/", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  register: (username: string, email: string, password: string) =>
    request<User>("/auth/register/", {
      method: "POST",
      body: JSON.stringify({ username, email, password }),
    }),
  logout: () => request<void>("/auth/logout/", { method: "POST" }),

  conversations: () => request<Conversation[]>("/conversations/"),
  createConversation: () =>
    request<Conversation>("/conversations/", {
      method: "POST",
      body: JSON.stringify({ title: "" }),
    }),
  deleteConversation: (id: number) =>
    request<void>(`/conversations/${id}/`, { method: "DELETE" }),
  renameConversation: (id: number, title: string) =>
    request<Conversation>(`/conversations/${id}/`, {
      method: "PATCH",
      body: JSON.stringify({ title }),
    }),
  messages: (id: number) => request<Message[]>(`/conversations/${id}/messages/`),
};

export interface StreamHandlers {
  onStart?: (data: { title: string; assistant_message_id: number }) => void;
  onToken: (text: string) => void;
  onDone?: () => void;
  onError?: (detail: string) => void;
}

/**
 * Reads the SSE reply. EventSource can't be used here because the request is a
 * POST that carries the message body, so the stream is parsed by hand.
 */
export async function streamMessage(
  conversationId: number,
  content: string,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API}/conversations/${conversationId}/stream/`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content }),
    signal,
  });

  if (!response.ok || !response.body) {
    const detail = await response
      .json()
      .then((b) => b.detail)
      .catch(() => "The request failed.");
    handlers.onError?.(detail ?? "The request failed.");
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    // SSE frames are separated by a blank line; a partial frame stays buffered.
    let split: number;
    while ((split = buffer.indexOf("\n\n")) !== -1) {
      const frame = buffer.slice(0, split);
      buffer = buffer.slice(split + 2);

      const event = /^event: (.+)$/m.exec(frame)?.[1];
      const raw = /^data: (.*)$/m.exec(frame)?.[1];
      if (!event || raw === undefined) continue;

      let data: Record<string, string> = {};
      try {
        data = JSON.parse(raw);
      } catch {
        continue;
      }

      if (event === "token") handlers.onToken(String(data.text ?? ""));
      else if (event === "start") handlers.onStart?.(data as never);
      else if (event === "done") handlers.onDone?.();
      else if (event === "error") handlers.onError?.(String(data.detail ?? ""));
    }
  }
}
