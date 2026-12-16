import { ArrowDownLeft, ArrowUpRight, Braces, FileCode2, Sparkles } from "lucide-react";
import type { Analysis, AtlasEdge, AtlasNode } from "../types";

interface Props {
  node?: AtlasNode;
  edge?: AtlasEdge;
  analysis: Analysis;
  onNavigate: (node: AtlasNode) => void;
  onImpact?: () => void;
}

export function Inspector({ node, edge, analysis, onNavigate, onImpact }: Props) {
  if (edge) {
    const source = analysis.graph.nodes.find((item) => item.id === edge.source);
    const target = analysis.graph.nodes.find((item) => item.id === edge.target);
    return (
      <aside className="inspector">
        <div className="inspector-head">
          <span className="kind-pill">{edge.kind} relationship</span>
          <h2>{source?.label ?? edge.source} → {target?.label ?? edge.target}</h2>
          <p>{edge.confidence} · {edge.line ? `line ${edge.line}` : "source evidence unavailable"}</p>
        </div>
        <section>
          <h3>Relationship evidence</h3>
          <p className="relationship-copy">
            This directional edge was extracted from static analysis. The source component references the target through a {edge.kind} relationship.
          </p>
        </section>
        {source && <button className="inspector-jump" onClick={() => onNavigate(source)}>Inspect source component</button>}
        {target && <button className="inspector-jump" onClick={() => onNavigate(target)}>Inspect target component</button>}
      </aside>
    );
  }
  if (!node) {
    return (
      <aside className="inspector empty-inspector">
        <Braces size={26} />
        <strong>Select a component</strong>
        <p>Choose a graph node to inspect its source, relationships, and metadata.</p>
      </aside>
    );
  }

  const incoming = analysis.graph.edges.filter((edge) => edge.target === node.id);
  const outgoing = analysis.graph.edges.filter((edge) => edge.source === node.id);
  const nodeById = (id: string) => analysis.graph.nodes.find((item) => item.id === id);

  return (
    <aside className="inspector">
      <div className="inspector-head">
        <span className={`kind-pill ${node.type}`}>{node.type}</span>
        <h2>{node.label}</h2>
        <p><FileCode2 size={13} /> {node.data.file ?? node.data.path}</p>
      </div>
      <section>
        <h3><ArrowDownLeft size={14} /> Incoming <b>{incoming.length}</b></h3>
        {incoming.slice(0, 5).map((edge) => {
          const related = nodeById(edge.source);
          return related ? (
            <button key={edge.id} onClick={() => onNavigate(related)}>
              <span>{related.label}</span><em>{edge.kind}</em>
            </button>
          ) : null;
        })}
        {!incoming.length && <p className="muted">No confirmed incoming relationships.</p>}
      </section>
      <section>
        <h3><ArrowUpRight size={14} /> Outgoing <b>{outgoing.length}</b></h3>
        {outgoing.slice(0, 5).map((edge) => {
          const related = nodeById(edge.target);
          return related ? (
            <button key={edge.id} onClick={() => onNavigate(related)}>
              <span>{related.label}</span><em>{edge.kind}</em>
            </button>
          ) : null;
        })}
        {!outgoing.length && <p className="muted">No confirmed outgoing relationships.</p>}
      </section>
      <section className="source-backed">
        <Sparkles size={15} />
        <div>
          <strong>Source-backed inspection</strong>
          <p>Relationships shown here come from the parsed syntax tree. Unresolved references are not presented as facts.</p>
        </div>
      </section>
      {onImpact && (
        <button className="inspector-jump" onClick={onImpact}>
          Analyse change impact
        </button>
      )}
    </aside>
  );
}
