const STEPS = ["Retrieve", "Score", "Synthesize"];

export default function PipelineIndicator({
  activeStep,
  horizontal = false,
}: {
  activeStep: -1 | 0 | 1 | 2;
  horizontal?: boolean;
}) {
  return (
    <div
      className={`font-mono text-[12px] ${horizontal ? "flex items-center gap-4" : "flex flex-col gap-2"}`}
    >
      {STEPS.map((s, i) => (
        <span key={s} className="flex items-center gap-2">
          <span
            className="inline-block size-2 rounded-full border"
            style={{
              borderColor: i === activeStep ? "var(--foreground)" : "#444",
              background: i === activeStep ? "var(--foreground)" : "transparent",
            }}
          />
          <span style={{ color: i === activeStep ? "var(--foreground)" : "#444" }}>{s}</span>
        </span>
      ))}
    </div>
  );
}