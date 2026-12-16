import { Activity, Box, Braces, FileCode2, GitBranch, Layers3, ShieldCheck } from "lucide-react";
import type { Analysis } from "../types";

interface Props {
  analysis: Analysis;
  onNavigate: (view: string) => void;
}

export function Overview({ analysis, onNavigate }: Props) {
  const totalLines = analysis.quality.files.reduce((sum, file) => sum + file.lines, 0);
  const health = Math.max(0, 100 - analysis.quality.summary.critical * 12 - analysis.quality.summary.high * 6 - analysis.quality.summary.medium * 2);
  return (
    <div className="overview-page">
      <div className="section-title">
        <span className="eyebrow">Project intelligence</span>
        <h2>Repository overview</h2>
        <p>A source-grounded snapshot of structure, complexity, and engineering risk.</p>
      </div>
      <div className="health-card">
        <div className="health-score">
          <span>Architecture health</span>
          <strong>{health}</strong>
          <small>Transparent estimate from detected findings</small>
        </div>
        <div className="health-copy">
          <ShieldCheck size={22} />
          <div>
            <strong>{analysis.insights.metrics.cycle_count ? "Dependency cycles need attention" : "No dependency cycles detected"}</strong>
            <p>{analysis.quality.summary.total} deterministic findings across {analysis.project.file_count} source files.</p>
          </div>
        </div>
      </div>
      <div className="metric-grid">
        <button onClick={() => onNavigate("explorer")}><FileCode2 /><span><b>{analysis.project.file_count}</b>Source files</span></button>
        <button onClick={() => onNavigate("explorer")}><Braces /><span><b>{analysis.project.symbol_count}</b>Symbols</span></button>
        <button onClick={() => onNavigate("architecture")}><GitBranch /><span><b>{analysis.insights.metrics.edge_count}</b>Relationships</span></button>
        <button onClick={() => onNavigate("insights")}><Layers3 /><span><b>{totalLines.toLocaleString()}</b>Lines analysed</span></button>
        <button onClick={() => onNavigate("review")}><Activity /><span><b>{analysis.quality.summary.high + analysis.quality.summary.critical}</b>Priority findings</span></button>
        <button onClick={() => onNavigate("architecture")}><Box /><span><b>{analysis.overview.entry_points.length}</b>Entry points</span></button>
      </div>
      <div className="overview-columns">
        <section>
          <h3>Largest files</h3>
          {analysis.overview.largest_files.slice(0, 6).map((file) => (
            <button key={file.file} onClick={() => onNavigate("explorer")}><span>{file.file}</span><b>{file.lines} lines</b></button>
          ))}
        </section>
        <section>
          <h3>Detected entry points</h3>
          {analysis.overview.entry_points.map((file) => (
            <button key={file} onClick={() => onNavigate("architecture")}><span>{file}</span><b>Entry</b></button>
          ))}
          {!analysis.overview.entry_points.length && <p className="muted">No conventional entry points detected.</p>}
        </section>
      </div>
    </div>
  );
}
