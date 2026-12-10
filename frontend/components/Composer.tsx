"use client";

import { useRef, useState } from "react";

interface Props {
  disabled: boolean;
  onSend: (text: string) => void;
  onStop: () => void;
  streaming: boolean;
}

export function Composer({ disabled, onSend, onStop, streaming }: Props) {
  const [text, setText] = useState("");
  const box = useRef<HTMLTextAreaElement>(null);

  function grow() {
    const el = box.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 192)}px`;
  }

  function send() {
    const trimmed = text.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setText("");
    requestAnimationFrame(grow);
  }

  return (
    <div className="composer">
      <div className="composer-inner">
        <textarea
          ref={box}
          rows={1}
          value={text}
          placeholder="Ask anything"
          aria-label="Message"
          onChange={(e) => {
            setText(e.target.value);
            grow();
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send();
            }
          }}
        />
        {streaming ? (
          <button className="btn" onClick={onStop}>
            Stop
          </button>
        ) : (
          <button className="btn btn-primary" disabled={disabled || !text.trim()} onClick={send}>
            Send
          </button>
        )}
      </div>
      <p className="hint mono">Enter sends · Shift+Enter adds a line</p>
    </div>
  );
}
