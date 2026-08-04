import { useEffect, useMemo, useRef, useState } from "react";
import {
  forceCenter,
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  forceX,
  forceY,
  type Simulation,
} from "d3-force";
import type { GraphEdge, GraphNode } from "./types";

export default function BeliefGraph({
  nodes,
  edges,
  width = 240,
  height = 320,
  scale = 1,
  activePeopleIds = [],
}: {
  nodes: GraphNode[];
  edges: GraphEdge[];
  width?: number;
  height?: number;
  scale?: number;
  activePeopleIds?: string[];
}) {
  const simNodes = useMemo(() => nodes.map((n) => ({ ...n })), [nodes]);
  const simEdges = useMemo(() => edges.map((e) => ({ ...e })), [edges]);
  const [, setTick] = useState(0);
  const simRef = useRef<Simulation<GraphNode, undefined> | null>(null);
  const [hover, setHover] = useState<GraphNode | null>(null);

  useEffect(() => {
    const sim = forceSimulation(simNodes as GraphNode[])
      .force(
        "link",
        forceLink(simEdges as unknown as { source: string; target: string }[])
          .id((d) => (d as unknown as GraphNode).id)
          .distance(48)
          .strength(0.5),
      )
      .force("charge", forceManyBody().strength(-160 * scale))
      .force("center", forceCenter(width / 2, height / 2))
      .force("x", forceX(width / 2).strength(0.09))
      .force("y", forceY(height / 2).strength(0.09))
      .force("collide", forceCollide(24 * scale))
      .on("tick", () => {
        const pad = 24 * scale;
        for (const n of simNodes as GraphNode[]) {
          n.x = Math.max(pad, Math.min(width - pad, n.x ?? width / 2));
          n.y = Math.max(pad, Math.min(height - pad, n.y ?? height / 2));
        }
        setTick((t) => t + 1);
      });
    simRef.current = sim as unknown as Simulation<GraphNode, undefined>;
    return () => {
      sim.stop();
    };
  }, [simNodes, simEdges, width, height, scale]);

  const isActive = (n: GraphNode) =>
    activePeopleIds.length === 0 ||
    activePeopleIds.includes(n.id) ||
    (n.person ? activePeopleIds.includes(n.person) : false);
  const pad = 26 * scale;
  const cx = (n: GraphNode) => Math.max(pad, Math.min(width - pad, n.x ?? width / 2));
  const cy = (n: GraphNode) => Math.max(pad, Math.min(height - pad, n.y ?? height / 2));

  const dragId = useRef<string | null>(null);

  function onPointerDown(n: GraphNode) {
    dragId.current = n.id;
    simRef.current?.alphaTarget(0.3).restart();
  }

  function onPointerMove(e: React.PointerEvent<SVGSVGElement>) {
    if (!dragId.current) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * width;
    const y = ((e.clientY - rect.top) / rect.height) * height;
    const node = (simNodes as GraphNode[]).find((n) => n.id === dragId.current);
    if (node) {
      node.fx = x;
      node.fy = y;
    }
  }

  function endDrag() {
    const node = (simNodes as GraphNode[]).find((n) => n.id === dragId.current);
    if (node) {
      node.fx = null;
      node.fy = null;
    }
    dragId.current = null;
    simRef.current?.alphaTarget(0);
  }

  return (
    <div className="relative">
      <svg
        width={width}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        className="max-w-full overflow-hidden touch-none"
        onPointerMove={onPointerMove}
        onPointerUp={endDrag}
        onPointerLeave={endDrag}
      >
        {(simEdges as GraphEdge[]).map((e, i) => {
          const s = e.source as GraphNode;
          const t = e.target as GraphNode;
          if (typeof s !== "object" || typeof t !== "object") return null;
          const stroke =
            e.type === "contradicts"
              ? "#9B2335"
              : e.type === "builds_on"
                ? "#2D6A4F"
                : "var(--edge-holds)";
          const opacity = e.type === "contradicts" ? 0.7 : e.type === "builds_on" ? 0.4 : 0.2;
          return (
            <line
              key={i}
              x1={cx(s)}
              y1={cy(s)}
              x2={cx(t)}
              y2={cy(t)}
              stroke={stroke}
              strokeWidth={1}
              strokeOpacity={opacity}
              strokeDasharray={e.type === "contradicts" ? "4 3" : undefined}
            />
          );
        })}

        {(simNodes as GraphNode[]).map((n) => {
          const r = (n.type === "person" ? 20 : 12) * scale;
          const active = isActive(n);
          const nodeOpacity = active ? 1 : 0.25;
          return (
            <g
              key={n.id}
              transform={`translate(${cx(n)}, ${cy(n)})`}
              opacity={nodeOpacity}
              onMouseEnter={() => setHover(n)}
              onMouseLeave={() => setHover(null)}
              onPointerDown={() => onPointerDown(n)}
              style={{ cursor: "pointer" }}
            >
              <circle
                r={r}
                fill={n.type === "person" ? "var(--node-person)" : n.color}
                stroke={active ? n.color : "transparent"}
                strokeWidth={active ? 1.5 : 0}
              />
              {n.type === "person" && (
                <text
                  textAnchor="middle"
                  dy="3.5"
                  fill="var(--node-person-text)"
                  fontFamily="'IBM Plex Mono', monospace"
                  fontSize={10 * scale}
                  fontWeight={700}
                >
                  {n.label}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      {hover && (
        <div
          className="pointer-events-none absolute rounded border border-line bg-card px-2 py-1 font-mono text-[10px] text-card-foreground"
          style={{ left: cx(hover) + 12, top: cy(hover) + 12 }}
        >
          {hover.label}
        </div>
      )}
    </div>
  );
}