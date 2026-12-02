"use client";

import { useState } from "react";
import Markdown from "./Markdown";

export interface ChatMessage {
  role: "user" | "assistant";
  text: string;
  error?: boolean;
}

const SUGGESTIONS = ["올해 이직해도 괜찮을까요?", "저와 잘 맞는 사람의 특징은?", "부족한 오행을 보완하는 생활 습관은?"];

export default function ChatBox({
  messages,
  busy,
  onAsk,
}: {
  messages: ChatMessage[];
  busy: boolean;
  onAsk: (q: string) => void;
}) {
  const [q, setQ] = useState("");
  const submit = (text: string) => {
    const t = text.trim();
    if (!t || busy) return;
    onAsk(t);
    setQ("");
  };

  return (
    <div className="space-y-4">
      {messages.length === 0 && (
        <div className="flex flex-wrap gap-2">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              type="button"
              disabled={busy}
              onClick={() => submit(s)}
              className="rounded-full border border-line px-3 py-1.5 text-sm text-ink-soft transition hover:border-seal hover:text-seal disabled:opacity-50"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      {messages.map((m, i) => (
        <div key={i} className={m.role === "user" ? "flex justify-end" : ""}>
          {m.role === "user" ? (
            <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-ink px-4 py-2.5 text-paper">{m.text}</div>
          ) : m.error ? (
            <div className="rounded-lg border border-seal/40 bg-seal/5 px-4 py-3 text-sm text-seal">{m.text}</div>
          ) : (
            <div className={`reading rounded-2xl rounded-bl-sm border border-line bg-paper px-4 py-1 ${busy && i === messages.length - 1 ? "caret" : ""}`}>
              {m.text ? <Markdown>{m.text}</Markdown> : <p className="text-ink-soft">생각하는 중…</p>}
            </div>
          )}
        </div>
      ))}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          submit(q);
        }}
        className="flex gap-2"
      >
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="풀이에 대해 더 궁금한 점을 물어보세요"
          maxLength={2000}
          className="min-w-0 flex-1 rounded-lg border border-line bg-paper px-3 py-2.5 outline-none focus:border-seal focus:ring-2 focus:ring-seal/20"
        />
        <button
          type="submit"
          disabled={busy || !q.trim()}
          className="shrink-0 rounded-lg bg-ink px-4 font-medium text-paper transition disabled:opacity-40"
        >
          질문
        </button>
      </form>
    </div>
  );
}
