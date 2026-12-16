import { AlertTriangle, ArrowRight, CheckCircle2, Code2, ShieldAlert, Sparkles } from "lucide-react";
import { useMemo, useState } from "react";
import type { Analysis, QualityFinding } from "../types";

interface Props {
  analysis: Analysis;
  onSelectFinding: (finding: QualityFinding) => void;
  onAsk: (finding: QualityFinding) => void;
  mode: "review" | "optimisation";
}

export function QualityDashboard({ analysis, onSelectFinding, onAsk, mode }: Props) {
  const [severity, setSeverity] = useState("all");
  const findings = useMemo(() => {
    const categories = mode === "optimisation"
      ? ["complexity", "performance", "duplication"]
      : ["correctness", "maintainability", "architecture", "security", "duplication"];
    return analysis.quality.findings.filter(
      (finding) =>
        categories.includes(finding.category) &&
        (severity === "all" || finding.severity === severity),
    );
  }, [analysis, mode, severity]);

  const iconFor = (category: string) =>
    category === "security" ? <ShieldAlert size={15} /> :
    category === "correctness" ? <AlertTriangle size={15} /> :
    <Code2 size={15} />;

  return (
    <div className="quality-page">
      <div className="section-title">
        <span className="eyebrow">{mode === "review" ? "Deterministic review" : "Improvement engine"}</span>
        <h2>{mode === "review" ? "Code review findings" : "Optimisation opportunities"}</h2>
        <p>{analysis.quality.summary.methodology}</p>
      </div>
      <div className="quality-summary">
        <div><strong>{analysis.quality.summary.total}</strong><span>Total findings</span></div>
        <div><strong className="critical">{analysis.quality.summary.critical}</strong><span>Critical</span></div>
        <div><strong className="high">{analysis.quality.summary.high}</strong><span>High</span></div>
        <div><strong>{analysis.quality.summary.medium + analysis.quality.summary.low}</strong><span>Other</span></div>
      </div>
      <div className="filter-row">
        {["all", "critical", "high", "medium", "low"].map((item) => (
          <button key={item} className={severity === item ? "active" : ""} onClick={() => setSeverity(item)}>
            {item}
          </button>
        ))}
      </div>
      <div className="finding-list">
        {findings.map((finding) => (
          <article key={finding.id} onClick={() => onSelectFinding(finding)}>
            <div className={`finding-icon ${finding.category}`}>{iconFor(finding.category)}</div>
            <div className="finding-main">
              <div>
                <span className={`severity ${finding.severity}`}>{finding.severity}</span>
                <span className="confidence">{finding.confidence}</span>
              </div>
              <h3>{finding.title}</h3>
              <p>{finding.evidence}</p>
              <small>{finding.file}:{finding.line}</small>
            </div>
            <button
              className="ask-finding"
              onClick={(event) => {
                event.stopPropagation();
                onAsk(finding);
              }}
            >
              <Sparkles size={13} /> Explain
            </button>
            <ArrowRight size={15} />
          </article>
        ))}
        {!findings.length && (
          <div className="empty-state"><CheckCircle2 size={25} /><strong>No matching findings</strong><p>The selected rules found no issues at this severity.</p></div>
        )}
      </div>
    </div>
  );
}
