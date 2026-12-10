"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { useAuth } from "@/components/AuthProvider";
import { api } from "@/lib/api";
import type { Conversation } from "@/lib/types";

interface Props {
  conversations: Conversation[];
  activeId?: number;
  open: boolean;
  onChanged: () => void;
}

export function ConversationSidebar({ conversations, activeId, open, onChanged }: Props) {
  const { user, signOut } = useAuth();
  const router = useRouter();

  async function startNew() {
    const created = await api.createConversation();
    onChanged();
    router.push(`/chat/${created.id}`);
  }

  async function remove(id: number) {
    await api.deleteConversation(id);
    onChanged();
    if (id === activeId) router.push("/chat");
  }

  return (
    <aside className="sidebar" data-open={open}>
      <div className="sidebar-head">
        <span className="mono">Conversations</span>
        <button className="btn" onClick={startNew}>
          New
        </button>
      </div>

      <nav className="sidebar-list">
        {conversations.length === 0 && (
          <p style={{ padding: "0.5rem 0.75rem", fontSize: "0.85rem", color: "var(--muted)" }}>
            Start a chat to see it here.
          </p>
        )}
        {conversations.map((conversation) => (
          <div key={conversation.id} className="convo" data-active={conversation.id === activeId}>
            <Link
              href={`/chat/${conversation.id}`}
              style={{ flex: 1, minWidth: 0, color: "inherit", textDecoration: "none", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
            >
              {conversation.title || "Untitled"}
            </Link>
            <button
              className="convo-delete"
              aria-label={`Delete ${conversation.title || "conversation"}`}
              onClick={() => remove(conversation.id)}
            >
              ×
            </button>
          </div>
        ))}
      </nav>

      <div className="sidebar-foot">
        <span className="mono">{user?.username}</span>
        <button
          className="btn-link"
          onClick={async () => {
            await signOut();
            router.replace("/login");
          }}
        >
          Sign out
        </button>
      </div>
    </aside>
  );
}
