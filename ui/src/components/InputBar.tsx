import { useState, type FormEvent } from "react";

export default function InputBar({
  onSubmit,
  loading,
}: {
  onSubmit: (q: string) => void;
  loading: boolean;
}) {
  const [value, setValue] = useState(
    "Should I raise VC at $2k MRR as a solo founder in India?",
  );

  function submit(e: FormEvent) {
    e.preventDefault();
    if (!value.trim()) return;
    onSubmit(value.trim());
  }

  return (
    <form
      onSubmit={submit}
      className="flex h-14 shrink-0 items-center gap-3 border-b border-line px-4 md:px-8"
      style={{ background: "var(--input-bar)" }}
    >
      <input
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder="Describe your situation..."
        className="w-full bg-transparent text-[15px] text-foreground outline-none placeholder:text-muted-foreground"
      />
      <button
        type="submit"
        disabled={loading}
        className="shrink-0 rounded-lg border border-border px-3 py-1.5 font-mono text-[12px] text-foreground transition-colors disabled:opacity-40"
        style={{ background: "var(--chip)" }}
      >
        {loading ? "running…" : "Ask →"}
      </button>
    </form>
  );
}