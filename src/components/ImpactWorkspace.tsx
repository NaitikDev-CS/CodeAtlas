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
import {
  AlertTriangle,
  ArrowRight,
  GitBranch,
  Layers3,
  Route,
  Sparkles,
  TestTube2,
} from "lucide-react";
import { api } from "../api";
import type {
  Analysis,
  AtlasNode,
  ImpactReport,
  ScenarioReport,
} from "../types";

interface Props {
  projectId: number;
  analysis: Analysis;
  selected?: AtlasNode;
  onSelect: (node: AtlasNode) => void;
}

export function ImpactWorkspace({
  projectId,
  analysis,
  selected,
  onSelect,
}: Props) {
  const candidates = useMemo(
    () => analysis.graph.nodes.filter((node) => node.type !== "module"),
    [analysis],
  );
  const [componentId, setComponentId] = useState(
    selected?.id ?? candidates[0]?.id ?? "",
  );
  const [depth, setDepth] = useState(3);
  const [direction, setDirection] = useState("both");
  const [report, setReport] = useState<ImpactReport>();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [tab, setTab] = useState<"findings" | "scenario" | "changes">("findings");
  const [scenarioDescription, setScenarioDescription] = useState("");
  const [scenarioCategory, setScenarioCategory] = useState("refactor");
  const [scenarios, setScenarios] = useState<ScenarioReport[]>([]);
  const [diffText, setDiffText] = useState("");
  const [changeReport, setChangeReport] = useState<Awaited<ReturnType<typeof api.impactChangeSet>>>();
  const [assessment, setAssessment] = useState("");

  async function runImpact() {
    if (!componentId) return;
    setLoading(true);
    setError("");
    setAssessment("");
    try {
      const next = await api.impact(projectId, componentId, depth, direction);
      setReport(next);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Impact analysis failed");
    } finally {
      setLoading(false);
    }
  }

  async function runScenario() {
    if (!scenarioDescription.trim()) return;
    setLoading(true);
    setError("");
    try {
      const next = await api.impactScenario(
        projectId,
        componentId,
        scenarioDescription,
        scenarioCategory,
      );
      setScenarios((items) => [...items, next].slice(-4));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Scenario analysis failed");
    } finally {
      setLoading(false);
    }
  }

  async function runChangeSet() {
    if (!diffText.trim()) return;
    setLoading(true);
    setError("");
    try {
      setChangeReport(await api.impactChangeSet(projectId, diffText));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Change-set analysis failed");
    } finally {
      setLoading(false);
    }
  }

  async function runAssessment() {
    if (!report?.report_id) return;
    setLoading(true);
    setError("");
    try {
      const result = await api.impactAssessment(
        projectId,
        report.report_id,
        "Produce an evidence-based impact overview, regression risks, and prioritized test recommendations.",
      );
      setAssessment(result.answer);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "AI impact assessment failed");
    } finally {
      setLoading(false);
    }
  }

  const graph = useMemo(() => {
    if (!report) return { nodes: [] as Node[], edges: [] as Edge[] };
    const affectedIds = new Set(report.affected.map((finding) => finding.component_id));
    const selectedNode = report.selected;
    const nodes: Node[] = [
      {
        id: selectedNode.id,
        position: { x: 320, y: 180 },
        data: { label: selectedNode.label },
        style: {
          width: 180,
          border: "2px solid #D9B65C",
          background: "#191820",
          color: "#F4F0FA",
          borderRadius: 8,
          boxShadow: "0 0 0 5px rgba(217,182,92,.10)",
          fontSize: 11,
          fontWeight: 700,
        },
      },
      ...report.affected.slice(0, 32).map((finding, index) => {
        const node = analysis.graph.nodes.find((item) => item.id === finding.component_id);
        const angle = (index / Math.max(1, report.affected.length)) * Math.PI * 2;
        return {
          id: finding.component_id,
          position: {
            x: 320 + Math.cos(angle) * 270,
            y: 180 + Math.sin(angle) * 210,
          },
          data: { label: finding.component_name },
          style: {
            width: 174,
            border: finding.impact_type === "direct"
              ? "1px solid #A78BFA"
              : "1px dashed #71599A",
            background: finding.impact_type === "direct" ? "#241A35" : "#191820",
            color: "#F4F0FA",
            borderRadius: 7,
            fontSize: 10,
            fontWeight: 600,
          },
        } as Node;
      }),
    ];
    const edges: Edge[] = [];
    report.affected.forEach((finding) => {
      finding.relationship_path.forEach((edge, index) => {
        if (
          (edge.source === selectedNode.id || edge.target === selectedNode.id)
          && affectedIds.has(edge.source)
          && affectedIds.has(edge.target)
        ) {
          return;
        }
        edges.push({
          id: `${finding.component_id}-${index}-${edge.id}`,
          source: edge.source,
          target: edge.target,
          label: edge.kind,
          type: "smoothstep",
          markerEnd: { type: MarkerType.ArrowClosed, color: finding.impact_type === "direct" ? "#A78BFA" : "#71599A" },
          style: {
            stroke: finding.impact_type === "direct" ? "#A78BFA" : "#71599A",
            strokeWidth: finding.impact_type === "direct" ? 2 : 1,
            strokeDasharray: finding.impact_type === "indirect" ? "7 5" : undefined,
          },
          labelStyle: { fill: "#A7A1B2", fontSize: 8 },
        });
      });
    });
    return { nodes, edges };
  }, [report, analysis]);

  return (
    <div className="impact-page">
      <div className="impact-header">
        <div>
          <span className="eyebrow">Change Impact Intelligence</span>
          <h2>Predict the consequences of a change</h2>
        </div>
        <div className="impact-controls">
          <select value={componentId} onChange={(event) => setComponentId(event.target.value)}>
            {candidates.map((node) => (
              <option key={node.id} value={node.id}>
                {node.label} · {node.type}
              </option>
            ))}
          </select>
          <select value={direction} onChange={(event) => setDirection(event.target.value)}>
            <option value="both">Upstream and downstream</option>
            <option value="upstream">Upstream dependants</option>
            <option value="downstream">Downstream dependencies</option>
          </select>
          <select value={depth} onChange={(event) => setDepth(Number(event.target.value))}>
            {[1, 2, 3, 4, 5, 6].map((value) => (
              <option key={value} value={value}>Depth {value}</option>
            ))}
          </select>
          <button className="gold-action" disabled={!componentId || loading} onClick={runImpact}>
            <Route size={14} /> {loading ? "Tracing..." : "Analyse impact"}
          </button>
        </div>
      </div>

      {error && <div className="global-error"><AlertTriangle size={15} /> {error}</div>}

      <div className="impact-tabs">
        {(["findings", "scenario", "changes"] as const).map((item) => (
          <button className={tab === item ? "active" : ""} key={item} onClick={() => setTab(item)}>
            {item === "findings" ? "Impact network" : item === "scenario" ? "What-if scenarios" : "Change set"}
          </button>
        ))}
      </div>

      {tab === "findings" && (
        <div className="impact-workspace">
          <section className="impact-graph">
            {report ? (
              <ReactFlow
                nodes={graph.nodes}
                edges={graph.edges}
                fitView
                minZoom={0.12}
                onNodeClick={(_, node) => {
                  const selectedNode = analysis.graph.nodes.find((item) => item.id === node.id);
                  if (selectedNode) onSelect(selectedNode);
                }}
              >
                <Background color="#30283D" gap={24} size={1} />
                <Controls showInteractive={false} />
                <MiniMap pannable zoomable />
              </ReactFlow>
            ) : (
              <div className="impact-empty">
                <GitBranch size={28} />
                <strong>Start with a component</strong>
                <p>Select a function, class, file or module to trace its static impact network.</p>
              </div>
            )}
          </section>
          <aside className="impact-findings">
            {report ? (
              <>
                <div className="impact-summary">
                  <div><strong>{report.summary.direct_count}</strong><span>Direct</span></div>
                  <div><strong>{report.summary.indirect_count}</strong><span>Indirect</span></div>
                  <div><strong>{report.summary.test_count}</strong><span>Tests</span></div>
                </div>
                <h3>Affected components</h3>
                <div className="impact-list">
                  {report.affected.map((finding) => (
                    <button
                      key={finding.component_id}
                      onClick={() => {
                        const node = analysis.graph.nodes.find((item) => item.id === finding.component_id);
                        if (node) onSelect(node);
                      }}
                    >
                      <span>
                        <b>{finding.component_name}</b>
                        <small>{finding.file ?? "source evidence unavailable"}</small>
                      </span>
                      <em className={finding.impact_type}>{finding.impact_type}</em>
                      <ArrowRight size={13} />
                    </button>
                  ))}
                  {!report.affected.length && <p className="muted">No resolved affected components.</p>}
                </div>
                <h3>Test impact</h3>
                {report.tests.map((test) => (
                  <div className="test-impact" key={test.file}>
                    <TestTube2 size={13} />
                    <span>{test.file}<small>{test.relationship} · {test.confidence}</small></span>
                  </div>
                ))}
                {!report.tests.length && <p className="muted">No related test files were identified.</p>}
                <button className="assessment-action" disabled={loading} onClick={runAssessment}>
                  <Sparkles size={14} /> Generate AI assessment
                </button>
                {assessment && <div className="impact-assessment">{assessment}</div>}
              </>
            ) : (
              <div className="impact-empty compact">
                <Layers3 size={24} />
                <strong>Impact findings</strong>
                <p>Direct and indirect evidence will appear here.</p>
              </div>
            )}
          </aside>
        </div>
      )}

      {tab === "scenario" && (
        <div className="scenario-workspace">
          <div className="scenario-composer">
            <label>
              Change category
              <select value={scenarioCategory} onChange={(event) => setScenarioCategory(event.target.value)}>
                <option value="refactor">Refactor</option>
                <option value="removal">Remove component</option>
                <option value="replacement">Replace dependency</option>
                <option value="signature">Change public interface</option>
                <option value="architecture">Architecture move</option>
              </select>
            </label>
            <label>
              Proposed change
              <textarea
                value={scenarioDescription}
                onChange={(event) => setScenarioDescription(event.target.value)}
                placeholder="What would happen if this component was replaced or removed?"
              />
            </label>
            <button className="gold-action" disabled={!scenarioDescription.trim() || loading} onClick={runScenario}>
              <Sparkles size={14} /> Analyse hypothetical change
            </button>
          </div>
          <div className="scenario-list">
            {scenarios.map((scenario, index) => (
              <article key={`${scenario.report_id ?? index}-${scenario.description}`}>
                <header>
                  <span>Scenario {index + 1} · Hypothetical</span>
                  <em>{scenario.category}</em>
                </header>
                <h3>{scenario.description}</h3>
                <p>{scenario.risks.join(" ")}</p>
                <div className="scenario-metrics">
                  <span>{scenario.impact.summary.affected_count} potentially affected</span>
                  <span>{scenario.breaking_changes.length} potential breaking changes</span>
                </div>
                <ul>
                  {scenario.recommendations.map((recommendation) => <li key={recommendation}>{recommendation}</li>)}
                </ul>
              </article>
            ))}
            {!scenarios.length && (
              <div className="impact-empty compact">
                <Sparkles size={24} />
                <strong>Scenario comparison</strong>
                <p>Descriptions are analysed without modifying project source.</p>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "changes" && (
        <div className="change-set-workspace">
          <div className="diff-input">
            <label>Unified diff</label>
            <textarea
              value={diffText}
              onChange={(event) => setDiffText(event.target.value)}
              placeholder={"diff --git a/service.py b/service.py\n@@ -1,1 +1,2 @@\n"}
            />
            <button className="gold-action" disabled={!diffText.trim() || loading} onClick={runChangeSet}>
              <GitBranch size={14} /> Analyse change set
            </button>
          </div>
          {changeReport && (
            <div className="change-results">
              <div className="impact-summary">
                <div><strong>{changeReport.summary.changed_file_count}</strong><span>Changed files</span></div>
                <div><strong>{changeReport.summary.affected_component_count}</strong><span>Affected components</span></div>
              </div>
              {changeReport.findings.map((finding) => (
                <article key={finding.file}>
                  <header><strong>{finding.file}</strong><em>{finding.status}</em></header>
                  <p>{finding.symbols.length ? finding.symbols.join(", ") : "No extracted symbol changes"}</p>
                  <span>{finding.direct_count} direct · {finding.indirect_count} indirect · {finding.test_count} test candidates</span>
                </article>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
