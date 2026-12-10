"use client";

import { useRouter, useSelectedLayoutSegment } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import { ConversationSidebar } from "@/components/ConversationSidebar";
import { api } from "@/lib/api";
import type { Conversation } from "@/lib/types";

export default function ChatLayout({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [open, setOpen] = useState(false);
  const segment = useSelectedLayoutSegment();
  const activeId = segment ? Number(segment) : NaN;

  const reload = useCallback(() => {
    api.conversations().then(setConversations).catch(() => undefined);
  }, []);

  useEffect(() => {
    if (loading) return;
    if (!user) router.replace("/login");
    else reload();
  }, [user, loading, router, reload]);

  useEffect(() => {
    const handler = () => reload();
    window.addEventListener("conversations:changed", handler);
    return () => window.removeEventListener("conversations:changed", handler);
  }, [reload]);

  if (loading || !user) return null;


  return (
    <div className="shell">
      <ConversationSidebar
        conversations={conversations}
        activeId={Number.isNaN(activeId) ? undefined : activeId}
        open={open}
        onChanged={reload}
      />
      <div className="main">
        <button
          className="btn"
          style={{ margin: "0.75rem", alignSelf: "flex-start" }}
          onClick={() => setOpen((v) => !v)}
          data-mobile-toggle
        >
          Conversations
        </button>
        {children}
      </div>
    </div>
  );
}
