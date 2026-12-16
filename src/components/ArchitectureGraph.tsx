import { useMemo, useState } from "react";
import {
  Background,
  Controls,
  MarkerType,
  MiniMap,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import { Focus, GitBranch, LocateFixed, Route } from "lucide-react";
import type { Analysis, AtlasEdge, AtlasNode, GraphMode } from "../types";

interface Props {
  analysis: Analysis;
  selectedId?: string;
  filter: string;
  mode: GraphMode;
  onModeChange: (mode: GraphMode) => void;
  onSelect: (node: AtlasNode) => void;
  onEdgeSelect: (edge: AtlasEdge) => void;
}

const kindColor: Record<string, string> = {
  file: "#9a78d8",
  module: "#7138c8",
  class: "#d9b65c",
  function: "#a78bfa",
  method: "#d4c0a1",
};

const edgeStyle: Record<string, { color: string; dash?: string; width: number }> = {
  imports: { color: "#60a5fa", width: 1.4 },
  calls: { color: "#34d399", width: 1.8 },
  inherits: { color: "#f0abfc", dash: "8 5", width: 2 },
  contains: { color: "#64748b", dash: "2 5", width: 1 },
};

function layout(nodes: AtlasNode[], mode: GraphMode): Node[] {
  const columns = Math.max(3, Math.ceil(Math.sqrt(nodes.length * 1.55)));
  return nodes.map((node, index) => {
    const complexity = Number(node.data.line_count ?? 0);
    const size = mode === "complexity" ? Math.min(214, 160 + complexity / 5) : 174;
    return {
      id: node.id,
      position: {
        x: (index % columns) * (size + 38),
        y: Math.floor(index / columns) * 122,
      },
      data: {
        label: node.label,
        subtitle: node.type,
        lines: complexity || undefined,
      },
      style: {
        background: mode === "complexity" ? "#191820" : "#111116",
        border: `1px solid ${kindColor[node.type] ?? "#64748b"}`,
        color: "#e5e7eb",
        borderRadius: 8,
        width: size,
        fontSize: 11,
        fontWeight: 600,
        boxShadow: "0 10px 30px rgba(0,0,0,.24)",
      },
    };
  });
}

export function ArchitectureGraph({
  analysis,
  selectedId,
  filter,
  mode,
  onModeChange,
  onSelect,
  onEdgeSelect,
}: Props) {
  const [focusMode, setFocusMode] = useState(false);
  const [pathStart, setPathStart] = useState("");
  const [pathEnd, setPathEnd] = useState("");
  const [tracedPath, setTracedPath] = useState<string[]>([]);

  const visibleNodes = useMemo(() => {
    const query = filter.toLowerCase();
    let nodes = analysis.graph.nodes.filter(
      (node) =>
        (!query || node.label.toLowerCase().includes(query) || node.type.includes(query)) &&
        node.type !== "module",
    );
    if (mode === "calls") nodes = nodes.filter((node) => node.type !== "file");
    if (mode === "classes") nodes = nodes.filter((node) => node.type === "class" || node.type === "method");
    if (mode === "imports") nodes = nodes.filter((node) => node.type === "file" || node.type === "module");
    if (mode === "complexity") nodes = nodes.filter((node) => node.type !== "module");
    return nodes.slice(0, 180);
  }, [analysis, filter, mode]);

  const nodeIds = new Set(visibleNodes.map((node) => node.id));
  const connected = useMemo(() => {
    const ids = new Set<string>();
    if (!selectedId) return ids;
    for (const edge of analysis.graph.edges) {
      if (edge.source === selectedId) ids.add(edge.target);
      if (edge.target === selectedId) ids.add(edge.source);
    }
    ids.add(selectedId);
    return ids;
  }, [analysis, selectedId]);

  const nodes = layout(visibleNodes, mode).map((node) => {
    const selected = node.id === selectedId;
    const dimmed = focusMode && selectedId && !connected.has(node.id);
    return {
      ...node,
      style: {
        ...node.style,
        border: selected ? "2px solid #ffffff" : node.style?.border,
        opacity: dimmed ? 0.18 : 1,
        boxShadow: selected
          ? "0 0 0 5px rgba(125,211,252,.14), 0 12px 35px rgba(0,0,0,.35)"
          : node.style?.boxShadow,
      },
    };
  });

  const edges: Edge[] = analysis.graph.edges
    .filter((edge) => {
      if (!nodeIds.has(edge.source) || !nodeIds.has(edge.target)) return false;
      if (mode === "calls") return edge.kind === "calls";
      if (mode === "imports") return edge.kind === "imports";
      if (mode === "classes") return edge.kind === "inherits" || edge.kind === "contains";
      return edge.kind !== "contains";
    })
    .slice(0, 360)
    .map((edge) => {
      const style = edgeStyle[edge.kind] ?? edgeStyle.contains;
      const relevant = selectedId === edge.source || selectedId === edge.target;
      const onTrace = tracedPath.length > 1 &&
        tracedPath.some((id, index) => id === edge.source && tracedPath[index + 1] === edge.target);
      const dimmed = (focusMode && selectedId && !relevant) || (tracedPath.length > 1 && !onTrace);
      return {
        id: edge.id,
        source: edge.source,
        target: edge.target,
        label: edge.kind,
        type: "smoothstep",
        animated: edge.kind === "calls" && relevant,
        markerEnd: { type: MarkerType.ArrowClosed, color: style.color, width: 16 },
        style: {
          stroke: style.color,
          strokeWidth: onTrace ? style.width + 2 : relevant ? style.width + 1 : style.width,
          strokeDasharray: style.dash,
          opacity: dimmed ? 0.12 : 0.86,
        },
        labelStyle: { fill: "#8895a7", fontSize: 8 },
        labelBgStyle: { fill: "#0a0d13", fillOpacity: 0.9 },
        data: edge as unknown as Record<string, unknown>,
      };
    });

  const pathAvailable = pathStart && pathEnd;

  function tracePath() {
    const start = visibleNodes.find((node) => node.label.toLowerCase() === pathStart.toLowerCase());
    const end = visibleNodes.find((node) => node.label.toLowerCase() === pathEnd.toLowerCase());
    if (!start || !end) {
      setTracedPath([]);
      return;
    }
    const queue: string[][] = [[start.id]];
    const visited = new Set([start.id]);
    while (queue.length) {
      const path = queue.shift()!;
      const current = path[path.length - 1];
      if (current === end.id) {
        setTracedPath(path);
        return;
      }
      for (const edge of analysis.graph.edges) {
        if (edge.source === current && !visited.has(edge.target)) {
          visited.add(edge.target);
          queue.push([...path, edge.target]);
        }
      }
    }
    setTracedPath([]);
  }

  return (
    <div className="graph-shell">
      <div className="graph-controls">
        <div className="mode-tabs">
          {(["modules", "calls", "classes", "imports", "complexity"] as GraphMode[]).map((item) => (
            <button className={mode === item ? "active" : ""} key={item} onClick={() => onModeChange(item)}>
              {item}
            </button>
          ))}
        </div>
        <button className={focusMode ? "icon-button active" : "icon-button"} onClick={() => setFocusMode((value) => !value)} title="Focus selected connections">
          <Focus size={14} />
        </button>
      </div>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        fitView
        minZoom={0.08}
        nodesDraggable
        selectionOnDrag
        onNodeClick={(_, node) => {
          const selected = analysis.graph.nodes.find((item) => item.id === node.id);
          if (selected) onSelect(selected);
        }}
        onEdgeClick={(_, edge) => {
          if (edge.data) onEdgeSelect(edge.data as unknown as AtlasEdge);
        }}
      >
        <Background color="#263040" gap={24} size={1} />
        <Controls showInteractive={false} />
        <MiniMap
          pannable
          zoomable
          nodeColor={(node) => kindColor[String(node.data?.subtitle)] ?? "#64748b"}
          maskColor="rgba(5,7,11,.68)"
        />
      </ReactFlow>
      <div className="graph-legend">
        <span><i className="imports" /> Imports</span>
        <span><i className="calls" /> Calls</span>
        <span><i className="inherits" /> Inherits</span>
        <span><i className="contains" /> Contains</span>
      </div>
      <div className="path-builder">
        <Route size={14} />
        <input value={pathStart} onChange={(event) => setPathStart(event.target.value)} placeholder="From component" />
        <span>→</span>
        <input value={pathEnd} onChange={(event) => setPathEnd(event.target.value)} placeholder="To component" />
        <button disabled={!pathAvailable} title="Trace matching component names" onClick={tracePath}>
          <LocateFixed size={13} /> Trace
        </button>
      </div>
      {analysis.graph.nodes.length > 180 && (
        <div className="graph-limit"><GitBranch size={12} /> Showing 180 of {analysis.graph.nodes.length} nodes</div>
      )}
      {tracedPath.length > 1 && (
        <div className="trace-result">
          Trace: {tracedPath.map((id) => analysis.graph.nodes.find((node) => node.id === id)?.label ?? id).join(" → ")}
        </div>
      )}
    </div>
  );
}
