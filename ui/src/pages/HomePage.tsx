import { Link } from "@tanstack/react-router";
import RobloxAvatar from "@/components/RobloxAvatar";
import { HOME_UNCLES } from "@/data/mockData";

export default function HomePage() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-5 py-16">
      <div className="w-full max-w-[720px]">
        <p className="font-mono text-[11px] tracking-wide" style={{ color: "#555" }}>
          BIASED AI · FOUNDER DECISIONS
        </p>

        <h1 className="mt-5 text-[34px] font-bold leading-[1.1] text-foreground sm:text-[52px]">
          Stop asking AI.
          <br />
          Start asking someone
          <br />
          who lived it.
        </h1>

        <p className="mt-4 max-w-[620px] text-[18px] leading-relaxed text-muted-foreground">
          Advice from people who actually made the decision you're facing — with their bias, their
          experience, and their honest hindsight.
        </p>

        <div className="mt-10 flex flex-wrap gap-4">
          {HOME_UNCLES.map((u) => (
            <div
              key={u.id}
              className="w-[200px] rounded-xl border border-border bg-card p-5"
              style={{ borderLeft: `3px solid ${u.color}` }}
            >
              <RobloxAvatar color={u.color} initial={u.initial} size={40} />
              <div className="mt-3 text-[14px] font-semibold text-card-foreground">{u.name}</div>
              <p className="mt-2 line-clamp-2 text-[13px] italic leading-relaxed text-muted-foreground">
                "{u.quote}"
              </p>
            </div>
          ))}
        </div>

        <div className="mt-10">
          <Link
            to="/advisor"
            className="inline-flex h-12 items-center rounded-lg bg-foreground px-6 text-[15px] font-semibold text-background transition-colors hover:opacity-90"
          >
            Ask the founders →
          </Link>
        </div>

        <p className="mt-5 font-mono text-[11px]" style={{ color: "#444" }}>
          Currently available: founder decisions · more domains soon
        </p>
      </div>
    </main>
  );
}