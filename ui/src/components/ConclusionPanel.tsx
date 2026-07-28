export type Conclusion = {
  summary: string;
  transfers: string[];
  doesnt: string[];
  confidence: number;
};

export default function ConclusionPanel({
  conclusion,
  visible,
}: {
  conclusion: Conclusion;
  visible: boolean;
}) {
  return (
    <div
      className="p-6 transition-opacity duration-500"
      style={{ opacity: visible ? 1 : 0 }}
    >
      <h2 className="text-[15px] font-semibold text-foreground">For your situation</h2>
      <p className="mt-2 text-[14px] leading-relaxed" style={{ color: "var(--muted-foreground)" }}>
        {conclusion.summary}
      </p>

      <div className="my-5 h-px bg-line" />
      <h3 className="font-mono text-[11px] uppercase text-muted-foreground">What transfers</h3>
      <ul className="mt-3 space-y-2">
        {conclusion.transfers.map((t) => (
          <li key={t} className="flex gap-2 text-[13px] text-foreground">
            <span style={{ color: "#2D6A4F" }}>✓</span>
            <span>{t}</span>
          </li>
        ))}
      </ul>

      <div className="my-5 h-px bg-line" />
      <h3 className="font-mono text-[11px] uppercase text-muted-foreground">What doesn't</h3>
      <ul className="mt-3 space-y-2">
        {conclusion.doesnt.map((t) => (
          <li key={t} className="flex gap-2 text-[13px] text-foreground">
            <span style={{ color: "#9B2335" }}>×</span>
            <span>{t}</span>
          </li>
        ))}
      </ul>

      <div className="my-5 h-px bg-line" />
      <div className="flex items-center justify-between font-mono text-[11px]">
        <span className="text-muted-foreground">Confidence</span>
        <span className="text-foreground">{conclusion.confidence}%</span>
      </div>
      <div className="mt-2 h-1 w-full rounded-sm" style={{ background: "var(--line)" }}>
        <div
          className="h-1 rounded-sm transition-all duration-700"
          style={{ width: `${visible ? conclusion.confidence : 0}%`, background: "#2D6A4F" }}
        />
      </div>
    </div>
  );
}