import { Moon, Sun } from "lucide-react";
import { Link } from "@tanstack/react-router";

export default function TopBar({ dark, onToggle }: { dark: boolean; onToggle: () => void }) {
  return (
    <header
      className="flex h-12 shrink-0 items-center justify-between border-b border-line px-4"
      style={{ background: "var(--topbar)" }}
    >
      <Link to="/" className="text-[16px] font-bold tracking-tight text-foreground">
        Biased AI
      </Link>

      <span className="hidden rounded-md border border-border px-2 py-0.5 font-mono text-[12px] text-muted-foreground sm:inline">
        #founder decisions
      </span>

      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onToggle}
          aria-label="Toggle color mode"
          className="text-muted-foreground transition-colors hover:text-foreground"
        >
          {dark ? <Sun size={14} /> : <Moon size={14} />}
        </button>
        <Link
          to="/chat"
          className="hidden font-mono text-[11px] text-muted-foreground transition-colors hover:text-foreground md:inline"
        >
          open chat →
        </Link>
      </div>
    </header>
  );
}