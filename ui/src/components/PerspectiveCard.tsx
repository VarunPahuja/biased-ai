import { useState } from "react";
import RobloxAvatar from "./RobloxAvatar";
import type { Person } from "./types";

export default function PerspectiveCard({
  person,
  offset = 0,
  visible,
  onDismiss,
}: {
  person: Person;
  offset?: number;
  visible: boolean;
  onDismiss?: (id: string) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const truncatable = person.reasoning.length > 110;

  return (
    <article
      className="relative h-full rounded-xl border border-border bg-card p-4 transition-all duration-500"
      style={{
        marginLeft: offset,
        borderLeft: `4px solid ${person.accent}`,
        opacity: visible ? 1 : 0,
        transform: visible ? "translateY(0)" : "translateY(8px)",
        boxShadow: "0 2px 8px rgba(0,0,0,0.2)",
      }}
    >
      {onDismiss && (
        <button
          type="button"
          onClick={() => onDismiss(person.id)}
          aria-label={`Dismiss ${person.name}`}
          className="absolute right-2 top-1.5 text-[12px] leading-none text-muted-foreground transition-colors hover:text-foreground"
          style={{ color: "#444" }}
        >
          ×
        </button>
      )}

      <div className="flex items-center gap-2.5">
        <RobloxAvatar color={person.accent} initial={person.initial} size={32} />
        <div className="min-w-0">
          <div className="truncate text-[13px] font-semibold text-card-foreground">
            {person.name}
          </div>
          <div className="truncate font-mono text-[10px] text-muted-foreground">{person.role}</div>
        </div>
      </div>

      <h3 className="mt-2.5 line-clamp-2 text-[15px] font-bold leading-snug text-card-foreground">
        {person.stance}
      </h3>
      <p
        className={`mt-1.5 text-[12px] leading-relaxed text-muted-foreground ${expanded ? "" : "line-clamp-3"}`}
      >
        {person.reasoning}
      </p>
      {truncatable && (
        <button
          type="button"
          onClick={() => setExpanded((e) => !e)}
          className="mt-1 font-mono text-[11px] text-muted-foreground transition-colors hover:text-foreground"
        >
          {expanded ? "show less" : "show more"}
        </button>
      )}

      <div className="mt-3 flex items-center gap-1.5 font-mono text-[11px]">
        <span style={{ color: person.accent }}>{person.match}</span>
        <span className="text-muted-foreground">·</span>
        <span className="truncate text-muted-foreground">{person.context}</span>
      </div>
    </article>
  );
}