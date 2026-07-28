export type GraphNode = {
  id: string;
  type: "person" | "belief";
  label: string;
  color: string;
  person?: string;
  x?: number;
  y?: number;
  fx?: number | null;
  fy?: number | null;
};

export type GraphEdge = {
  source: string | GraphNode;
  target: string | GraphNode;
  type: "holds" | "contradicts" | "builds_on";
};

export type ConnectorType = "contradicts" | "builds_on";

export type Person = {
  id: string;
  name: string;
  initial: string;
  accent: string;
  role: string;
  stance: string;
  reasoning: string;
  match: string;
  context: string;
  connectorToNext?: ConnectorType;
};