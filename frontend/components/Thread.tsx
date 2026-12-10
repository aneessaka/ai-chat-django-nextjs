"use client";

import { useEffect, useRef } from "react";

import { MessageBody } from "@/components/MessageBody";
import type { Message } from "@/lib/types";

interface Props {
  messages: Message[];
  streaming: string | null;
  error: string;
}

export function Thread({ messages, streaming, error }: Props) {
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [messages.length, streaming]);

  return (
    <div className="thread">
      <div className="thread-inner">
        {messages.map((message) => (
          <article key={message.id} className="turn" data-role={message.role}>
            <div className="turn-label mono">
              {message.role === "user" ? "You" : "Model"}
            </div>
            <div>
              {message.role === "assistant" ? (
                <MessageBody content={message.content} />
              ) : (
                <div className="turn-body">{message.content}</div>
              )}
              {message.truncated && (
                <p className="flag">This reply was cut short before it finished.</p>
              )}
            </div>
          </article>
        ))}

        {streaming !== null && (
          <article className="turn" data-role="assistant">
            <div className="turn-label mono">Model</div>
            <div>
              <MessageBody content={streaming} />
              <i className="caret" aria-hidden />
              <span className="mono" style={{ position: "absolute", left: "-9999px" }}>
                Replying
              </span>
            </div>
          </article>
        )}

        {error && (
          <article className="turn">
            <div className="turn-label mono">Error</div>
            <p className="flag" style={{ margin: 0 }}>
              {error}
            </p>
          </article>
        )}

        <div ref={bottom} />
      </div>
    </div>
  );
}
