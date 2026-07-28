import { useState, type FormEvent } from "react";

export type ChatMessage = { role: "user" | "ai"; text: string };

export default function FollowUpChat({ initialMessages }: { initialMessages: ChatMessage[] }) {
  const [messages, setMessages] = useState<ChatMessage[]>(initialMessages);
  const [value, setValue] = useState("");

  function send(e: FormEvent) {
    e.preventDefault();
    const text = value.trim();
    if (!text) return;
    setMessages((m) => [
      ...m,
      { role: "user", text },
      {
        role: "ai",
        text: "Based on this debate, weigh Levels and Kahl highest — their constraints match yours most closely.",
      },
    ]);
    setValue("");
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="border-b border-line p-4 text-[13px] font-semibold text-foreground">
        Follow up
      </div>

      <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto p-4">
        {messages.map((m, i) =>
          m.role === "user" ? (
            <div
              key={i}
              className="ml-auto max-w-[85%] rounded-lg border border-border px-3 py-2 text-[13px] text-foreground"
              style={{ background: "var(--chip)" }}
            >
              {m.text}
            </div>
          ) : (
            <p key={i} className="text-[13px] leading-relaxed" style={{ color: "var(--body-text)" }}>
              {m.text}
            </p>
          ),
        )}
      </div>

      <form onSubmit={send} className="border-t border-line p-3">
        <input
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="Ask a follow-up..."
          className="w-full rounded-lg border border-border p-2.5 text-[13px] text-foreground outline-none placeholder:text-muted-foreground"
          style={{ background: "var(--input-bar)" }}
        />
      </form>
    </div>
  );
}