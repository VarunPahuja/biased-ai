import { useCallback, useState } from "react";
import TopBar from "@/components/TopBar";
import InputBar from "@/components/InputBar";
import BeliefGraph from "@/components/BeliefGraph";
import PerspectiveCard from "@/components/PerspectiveCard";
import ConnectorPill from "@/components/ConnectorPill";
import PipelineIndicator from "@/components/PipelineIndicator";
import ConclusionPanel from "@/components/ConclusionPanel";
import FollowUpChat from "@/components/FollowUpChat";
import { useTheme } from "@/hooks/use-theme";
import type { Conclusion } from "@/components/ConclusionPanel";
import type { Person } from "@/components/types";
import {
  CONCLUSION,
  FOLLOW_UP_MESSAGES,
  GRAPH_EDGES,
  GRAPH_NODES,
  PERSPECTIVES,
  ROW_CONNECTOR,
} from "@/data/mockData";

// Color mapping for known founders
const getPersonColor = (personId: string): string => {
  const colors: Record<string, string> = {
    paul_graham: "#B7791F",
    pieter_levels: "#2D6A4F",
    rand_fishkin: "#9B2335",
    yiren_lu: "#553C9A",
    arvid_kahl: "#2B6CB0",
    joel_gascoigne: "#2D6A4F",
    saud_hashmi: "#B7791F",
    maxim_zavadskiy: "#9B2335",
  };
  return colors[personId] || "#555555";
};

export default function AdvisorPage() {
  const { dark, toggle } = useTheme();
  const [people, setPeople] = useState(PERSPECTIVES);
  const [queryContext, setQueryContext] = useState<Record<string, any> | null>(null);
  const [rawPerspectives, setRawPerspectives] = useState<any[]>([]);
  const [pipelineStep, setPipelineStep] = useState<-1 | 0 | 1 | 2>(-1);
  const [visibleCards, setVisibleCards] = useState(PERSPECTIVES.length);
  const [showConclusion, setShowConclusion] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [clarification, setClarification] = useState<string | null>(null);
  const [originalQuestion, setOriginalQuestion] = useState<string>("");
  const [sessionId] = useState<string>(() => crypto.randomUUID());
  const [graphOpen, setGraphOpen] = useState(false);
  const [sheetOpen, setSheetOpen] = useState(false);

  const run = useCallback(async (question: string) => {
    if (!question.trim()) return;

    // If we're waiting on a clarification answer, fold the original
    // question and the user's follow-up into one enriched message so
    // the stateless backend gets full context on the retry.
    const isFollowUp = Boolean(clarification);
    const enrichedMessage = isFollowUp
      ? `${originalQuestion} — Additional context: ${question.trim()}`
      : question.trim();

    setLoading(true);
    setError(null);
    setClarification(null);
    setOriginalQuestion("");
    setPipelineStep(0); // Retrieve

    try {
      // Animate pipeline steps while waiting
      const stepTimer1 = setTimeout(() => setPipelineStep(1), 1000);
      const stepTimer2 = setTimeout(() => setPipelineStep(2), 2000);

      const response = await fetch(`${import.meta.env.VITE_API_URL ?? "http://localhost:8000"}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: enrichedMessage,
          domain: "founder decisions",
          session_id: sessionId,
        }),
      });

      clearTimeout(stepTimer1);
      clearTimeout(stepTimer2);

      if (!response.ok) {
        throw new Error(`API error: ${response.status}`);
      }

      const data = await response.json();

      if (data.error) {
        setError(data.error);
        return;
      }

      if (data.clarification_needed && data.clarification_question) {
        setOriginalQuestion(enrichedMessage);
        setClarification(data.clarification_question);
        setPeople([]);
        setRawPerspectives([]);
        setQueryContext(null);
        setVisibleCards(0);
        setShowConclusion(false);
        return;
      }

      // Map API response to the Person shape PerspectiveCard/RobloxAvatar expect
      if (data.perspectives && data.perspectives.length > 0) {
        const mapped: Person[] = data.perspectives.map((p: any) => ({
          id: p.person_id,
          name: p.person_name,
          initial: (p.person_name?.[0] ?? "?").toUpperCase(),
          accent: getPersonColor(p.person_id),
          role: p.bias_disclosure,
          stance: p.stance,
          reasoning: p.reasoning,
          match: `${Math.round((p.transferability?.similarity_score ?? 0.5) * 100)}%`,
          context: p.transferability?.differences?.[0] ?? "context assessed",
        }));
        setPeople(mapped);
        setVisibleCards(mapped.length);
        setRawPerspectives(data.perspectives);
      }

      setQueryContext(data.query_context ?? null);
      setShowConclusion(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
      // Fall back to mock data so UI still shows something
      setPeople(PERSPECTIVES);
      setVisibleCards(PERSPECTIVES.length);
      setRawPerspectives([]);
      setQueryContext(null);
      setShowConclusion(true);
    } finally {
      setLoading(false);
      setPipelineStep(-1);
    }
  }, [clarification, originalQuestion, sessionId]);

  const activePeopleIds = people.map((p) => p.id);

  // Derived from the live API response when available; falls back to the
  // static mock CONCLUSION content before any query has run or after a
  // fetch error, so the panel never shows an empty/blank state.
  const confidence =
    rawPerspectives.length > 0
      ? Math.round((rawPerspectives[0]?.transferability?.similarity_score ?? 0.75) * 100)
      : 82;

  const conclusionText = queryContext?.situation
    ? `Based on your situation: ${queryContext.situation} Stakes assessed as ${
        queryContext.stakes || "high"
      } at ${queryContext.endeavor_stage || "early"} stage.`
    : CONCLUSION.summary;

  const transfers =
    rawPerspectives.length > 0
      ? rawPerspectives
          .filter((p: any) => p.recommendation !== "low_relevance")
          .flatMap((p: any) => {
            const diffs = p.transferability?.differences || [];
            return diffs.length > 0 ? [] : [`${p.person_name}'s experience applies directly`];
          })
          .filter(Boolean)
          .slice(0, 3)
      : CONCLUSION.transfers;

  const doesntTransfer =
    rawPerspectives.length > 0
      ? rawPerspectives
          .flatMap((p: any) => p.transferability?.differences || [])
          .filter(Boolean)
          .slice(0, 3)
      : CONCLUSION.doesnt;

  const conclusion: Conclusion = {
    summary: conclusionText,
    transfers,
    doesnt: doesntTransfer,
    confidence,
  };

  const rows = [people.slice(0, 2), people.slice(2)].filter((r) => r.length > 0);

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-background font-sans text-foreground">
      <TopBar dark={dark} onToggle={toggle} />
      <InputBar onSubmit={run} loading={loading} />

      {error && (
        <div className="mx-5 mt-2 shrink-0 rounded-lg border border-destructive/40 bg-destructive/10 px-3 py-2 font-mono text-[12px] text-destructive">
          {error}
        </div>
      )}

      {/* mobile pipeline bar */}
      <div className="flex h-[3px] w-full shrink-0 lg:hidden">
        {[0, 1, 2].map((i) => (
          <span
            key={i}
            className="h-full flex-1 transition-colors"
            style={{ background: i === pipelineStep ? "var(--foreground)" : "#333" }}
          />
        ))}
      </div>

      <main className="flex min-h-0 flex-1 flex-col overflow-y-auto lg:flex-row lg:overflow-hidden">
        {/* Column 1 — graph + pipeline */}
        <aside className="hidden w-[20%] shrink-0 flex-col border-r border-line bg-graph-panel lg:flex">
          <div className="flex min-h-0 flex-[3] flex-col p-4">
            <h2 className="font-mono text-[11px] uppercase text-muted-foreground">Belief Graph</h2>
            <div className="mt-3 min-h-0 flex-1">
              <BeliefGraph
                nodes={GRAPH_NODES}
                edges={GRAPH_EDGES}
                width={240}
                height={340}
                activePeopleIds={activePeopleIds}
              />
            </div>
          </div>
          <div className="flex-[2] border-t border-line p-3">
            <h2 className="mb-3 font-mono text-[11px] uppercase text-muted-foreground">Pipeline</h2>
            <PipelineIndicator activeStep={pipelineStep} />
          </div>
        </aside>

        {/* Column 2 — debate */}
        <section className="min-w-0 flex-1 bg-background p-5 lg:w-[40%] lg:flex-none lg:overflow-y-auto lg:border-r lg:border-line">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-[14px] font-semibold text-foreground">Perspectives</h2>
            <span className="font-mono text-[11px] text-muted-foreground">
              {people.length} founders
            </span>
          </div>

          {clarification && (
            <div className="mb-4 rounded-lg border border-amber-400/30 p-3 font-mono text-[12px] text-amber-400">
              {clarification}
            </div>
          )}

          {rows.map((row, r) => (
            <div key={r}>
              {r > 0 && <ConnectorPill type={ROW_CONNECTOR} />}
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {row.map((p, i) => {
                  const index = r * 2 + i;
                  return (
                    <PerspectiveCard
                      key={p.id}
                      person={p}
                      visible={index < visibleCards}
                      offset={index % 2 === 1 ? 8 : 0}
                      onDismiss={(id) => setPeople((prev) => prev.filter((x) => x.id !== id))}
                    />
                  );
                })}
              </div>
            </div>
          ))}

          {/* mobile conclusion */}
          <div className="mt-6 rounded-xl border border-line bg-conclusion-panel lg:hidden">
            <ConclusionPanel conclusion={conclusion} visible={showConclusion} />
          </div>
        </section>

        {/* Column 3 — conclusion */}
        <aside className="hidden w-[20%] shrink-0 overflow-y-auto border-r border-line bg-conclusion-panel lg:block">
          <ConclusionPanel conclusion={conclusion} visible={showConclusion} />
        </aside>

        {/* Column 4 — follow-up chat */}
        <aside
          className="hidden w-[20%] shrink-0 lg:block"
          style={{ background: "var(--topbar)" }}
        >
          <FollowUpChat initialMessages={FOLLOW_UP_MESSAGES} />
        </aside>
      </main>

      {/* mobile graph thumbnail */}
      <button
        type="button"
        onClick={() => setGraphOpen(true)}
        aria-label="Expand belief graph"
        className="fixed bottom-20 right-4 z-40 rounded-lg border border-line bg-graph-panel p-1 lg:hidden"
      >
        <BeliefGraph
          nodes={GRAPH_NODES}
          edges={GRAPH_EDGES}
          width={100}
          height={100}
          scale={0.5}
          activePeopleIds={activePeopleIds}
        />
      </button>

      {/* mobile chat button */}
      <button
        type="button"
        onClick={() => setSheetOpen(true)}
        className="fixed bottom-4 right-4 z-40 rounded-lg border border-border px-3 py-2 font-mono text-[12px] text-foreground lg:hidden"
        style={{ background: "var(--chip)" }}
      >
        Chat ↑
      </button>

      {graphOpen && (
        <div className="fixed inset-0 z-50 flex flex-col bg-graph-panel p-4 lg:hidden">
          <div className="flex items-center justify-between">
            <h2 className="font-mono text-[11px] uppercase text-muted-foreground">Belief Graph</h2>
            <button
              type="button"
              onClick={() => setGraphOpen(false)}
              className="font-mono text-[11px] text-muted-foreground"
            >
              close
            </button>
          </div>
          <div className="flex flex-1 items-center justify-center">
            <BeliefGraph
              nodes={GRAPH_NODES}
              edges={GRAPH_EDGES}
              width={320}
              height={420}
              activePeopleIds={activePeopleIds}
            />
          </div>
          <PipelineIndicator activeStep={pipelineStep} horizontal />
        </div>
      )}

      {sheetOpen && (
        <div className="fixed inset-0 z-50 flex flex-col justify-end lg:hidden">
          <button
            type="button"
            aria-label="Close chat"
            onClick={() => setSheetOpen(false)}
            className="flex-1 bg-black/50"
          />
          <div
            className="h-1/2 border-t border-line"
            style={{ background: "var(--topbar)" }}
          >
            <FollowUpChat initialMessages={FOLLOW_UP_MESSAGES} />
          </div>
        </div>
      )}
    </div>
  );
}
