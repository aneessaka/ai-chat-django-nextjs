"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { Composer } from "@/components/Composer";
import { Thread } from "@/components/Thread";
import { api, streamMessage } from "@/lib/api";
import type { Message } from "@/lib/types";

export default function ConversationPage() {
  const params = useParams<{ id: string }>();
  const conversationId = Number(params.id);

  const [messages, setMessages] = useState<Message[]>([]);
  const [streaming, setStreaming] = useState<string | null>(null);
  const [error, setError] = useState("");
  const abort = useRef<AbortController | null>(null);

  const load = useCallback(() => {
    api
      .messages(conversationId)
      .then(setMessages)
      .catch((err) => setError(err.message));
  }, [conversationId]);

  useEffect(() => {
    setMessages([]);
    setStreaming(null);
    setError("");
    load();
  }, [load]);

  async function send(text: string) {
    setError("");
    // Show the user's own turn immediately; the id is replaced on reload.
    setMessages((prev) => [
      ...prev,
      {
        id: -Date.now(),
        role: "user",
        content: text,
        truncated: false,
        created_at: new Date().toISOString(),
      },
    ]);
    setStreaming("");

    const controller = new AbortController();
    abort.current = controller;
    let buffer = "";

    try {
      await streamMessage(
        conversationId,
        text,
        {
          onStart: () => window.dispatchEvent(new Event("conversations:changed")),
          onToken: (token) => {
            buffer += token;
            setStreaming(buffer);
          },
          onError: (detail) => setError(detail),
        },
        controller.signal,
      );
    } catch (err) {
      if (!(err instanceof DOMException && err.name === "AbortError")) {
        setError("The connection dropped. Your reply so far has been saved.");
      }
    } finally {
      abort.current = null;
      setStreaming(null);
      load(); // canonical state, including a partial reply if the stream was cut
    }
  }

  function stop() {
    abort.current?.abort();
  }

  return (
    <>
      <Thread messages={messages} streaming={streaming} error={error} />
      <Composer
        disabled={streaming !== null}
        streaming={streaming !== null}
        onSend={send}
        onStop={stop}
      />
    </>
  );
}
