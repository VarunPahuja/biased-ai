import type { ConnectorType } from "./types";

const STYLES: Record<ConnectorType, { label: string; bg: string; border: string; color: string }> = {
  contradicts: { label: "contradicts", bg: "#1a0a0a", border: "#9B2335", color: "#9B2335" },
  builds_on: { label: "builds on", bg: "#0a1a0f", border: "#2D6A4F", color: "#2D6A4F" },
};

export default function ConnectorPill({ type }: { type: ConnectorType }) {
  const s = STYLES[type];
  return (
    <div
      className="relative my-3 flex h-8 items-center justify-center"
      style={{ background: "var(--strip)" }}
    >
      <span className="absolute left-0 right-0 top-1/2 h-px -translate-y-1/2 bg-line" />
      <span
        className="relative rounded-full border px-2 py-0.5 font-mono text-[11px]"
        style={{ background: s.bg, borderColor: s.border, color: s.color }}
      >
        {s.label}
      </span>
    </div>
  );
}