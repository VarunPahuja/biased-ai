import { useState, type FormEvent } from "react";
import { Link } from "@tanstack/react-router";
import { PAST_CHATS } from "@/data/mockData";
import { useTheme } from "@/hooks/use-theme";

type Msg = { role: "user" | "ai"; text: string };

export default function ChatPage() {
  useTheme();
  const [activeId, setActiveId] = useState<string | null>(null);
  const [threads, setThreads] = useState(PAST_CHATS);
  const [value, setValue] = useState("");

  const active = threads.find((t) => t.id === activeId) ?? null;

  async function send(e: FormEvent) {
    e.preventDefault();
    const text = value.trim();
    if (!text) return;

    const userMsg: Msg = { role: "user", text };
    const id = active ? active.id : `c${Date.now()}`;

    if (!active) {
      setThreads((prev) => [{ id, title: text, messages: [userMsg] }, ...prev]);
      setActiveId(id);
    } else {
      setThreads((prev) =>
        prev.map((t) => (t.id === id ? { ...t, messages: [...t.messages, userMsg] } : t)),
      );
    }
    setValue("");

    try {
      const response = await fetch(`${import.meta.env.VITE_API_URL ?? "http://localhost:8000"}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, domain: "founder decisions" }),
      });
      const data = await response.json();

      let replyText: string;
      if (data.error) {
        replyText = `Error: ${data.error}`;
      } else if (data.clarification_needed && data.clarification_question) {
        replyText = data.clarification_question;
      } else if (data.perspectives?.length > 0) {
        const names = data.perspectives.map((p: any) => p.person_name).join(", ");
        const topStance = data.perspectives[0]?.stance ?? "";
        replyText = `${names} weigh in on this. ${topStance}`;
      } else {
        replyText = "Could not generate a response.";
      }

      const reply: Msg = { role: "ai", text: replyText };
      setThreads((prev) =>
        prev.map((t) => (t.id === id ? { ...t, messages: [...t.messages, reply] } : t)),
      );
    } catch {
      const reply: Msg = { role: "ai", text: "Connection error. Is the backend running?" };
      setThreads((prev) =>
        prev.map((t) => (t.id === id ? { ...t, messages: [...t.messages, reply] } : t)),
      );
    }
  }

  return (
    <div className="flex h-screen overflow-hidden bg-background font-sans text-foreground">
      {/* sidebar */}
      <aside
        className="hidden w-[260px] shrink-0 flex-col border-r border-line md:flex"
        style={{ background: "var(--topbar)" }}
      >
        <div className="border-b border-line p-5">
          <Link to="/" className="text-[14px] font-bold text-foreground">
            Biased AI
          </Link>
        </div>

        <div className="p-4">
          <button
            type="button"
            onClick={() => setActiveId(null)}
            className="h-9 w-full rounded-lg border border-border text-[13px] font-medium text-foreground transition-colors hover:opacity-80"
            style={{ background: "var(--chip)" }}
          >
            New chat
          </button>

          <p className="mt-5 font-mono text-[11px] uppercase text-muted-foreground">Domain</p>
          <select
            className="mt-2 w-full rounded-lg border border-line p-2 text-[13px] text-foreground outline-none"
            style={{ background: "var(--input-bar)" }}
            defaultValue="founder"
          >
            <option value="founder">Founder Decisions</option>
            <option disabled>Career moves — Coming soon</option>
            <option disabled>Investing — Coming soon</option>
          </select>

          <p className="pt-4 font-mono text-[10px] uppercase" style={{ color: "#444" }}>
            Recent
          </p>
          <div className="mt-2 flex flex-col">
            {threads.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setActiveId(t.id)}
                className="truncate rounded-lg px-2 py-3 text-left text-[13px] text-muted-foreground transition-colors hover:text-foreground"
                style={{ background: t.id === activeId ? "var(--input-bar)" : "transparent" }}
              >
                {t.title}
              </button>
            ))}
          </div>
        </div>
      </aside>

      {/* main */}
      <section className="flex min-w-0 flex-1 flex-col bg-background">
        {!active ? (
          <div className="flex flex-1 items-center justify-center px-6 text-center font-mono text-[12px]" style={{ color: "#333" }}>
            Select a conversation or start a new one.
          </div>
        ) : (
          <>
            <div className="truncate border-b border-line p-5 text-[14px] font-semibold text-foreground">
              {active.title}
            </div>
            <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-6">
              {active.messages.map((m, i) =>
                m.role === "user" ? (
                  <div
                    key={i}
                    className="ml-auto max-w-[85%] rounded-lg border border-border px-4 py-2 text-[14px] text-foreground"
                    style={{ background: "var(--chip)" }}
                  >
                    {m.text}
                  </div>
                ) : (
                  <div key={i} className="max-w-[600px]">
                    <p className="text-[14px] leading-relaxed" style={{ color: "var(--body-text)" }}>
                      {m.text}
                    </p>
                    <Link
                      to="/advisor"
                      className="mt-2 inline-block font-mono text-[11px] text-muted-foreground transition-colors hover:text-foreground"
                    >
                      View full debate →
                    </Link>
                  </div>
                ),
              )}
            </div>
          </>
        )}

        <form
          onSubmit={send}
          className="flex items-center gap-3 border-t border-line p-5"
          style={{ background: "var(--input-bar)" }}
        >
          <input
            value={value}
            onChange={(e) => setValue(e.target.value)}
            placeholder="Ask about a founder decision..."
            className="w-full rounded-xl border border-border bg-background p-3.5 text-[14px] text-foreground outline-none placeholder:text-muted-foreground"
          />
          <button type="submit" className="shrink-0 px-2 text-[16px] text-foreground">
            →
          </button>
        </form>
      </section>
    </div>
  );
}