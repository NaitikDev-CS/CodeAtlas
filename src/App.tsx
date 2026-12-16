import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Box,
  GitBranch,
  Layers3,
  Search,
  UploadCloud,
  Sun,
  Moon,
} from "lucide-react";
import { api } from "./api";
import { ArchitectureGraph } from "./components/ArchitectureGraph";
import { Assistant } from "./components/Assistant";
import { CommandPalette } from "./components/CommandPalette";
import { ContextAssistant } from "./components/ContextAssistant";
import { Inspector } from "./components/Inspector";
import { Overview } from "./components/Overview";
import { QualityDashboard } from "./components/QualityDashboard";
import { Sidebar } from "./components/Sidebar";
import { SourceExplorer } from "./components/SourceExplorer";
import { ImpactWorkspace } from "./components/ImpactWorkspace";
import { AIProviderSettings } from "./components/AIProviderSettings";
import type { AtlasEdge, AtlasNode, Comparison, GraphMode, Project, QualityFinding } from "./types";

export default function App() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [project, setProject] = useState<Project>();
  const [view, setView] = useState("overview");
  const [selected, setSelected] = useState<AtlasNode>();
  const [selectedEdge, setSelectedEdge] = useState<AtlasEdge>();
  const [selectedFinding, setSelectedFinding] = useState<QualityFinding>();
  const [filter, setFilter] = useState("");
  const [graphMode, setGraphMode] = useState<GraphMode>("modules");
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [assistantExpanded, setAssistantExpanded] = useState(false);
  const [comparison, setComparison] = useState<Comparison>();
  const [compareId, setCompareId] = useState("");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    api.projects().then(({ items }) => {
      setProjects(items);
      if (items[0]) api.project(items[0].id).then(setProject);
    }).catch((reason) => setError(reason instanceof Error ? reason.message : "Unable to load projects"));
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen(true);
      }
      if (event.key === "Escape") setPaletteOpen(false);
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);

  async function switchProject(id: number) {
    setError("");
    try {
      setProject(await api.project(id));
      setSelected(undefined);
      setSelectedEdge(undefined);
      setSelectedFinding(undefined);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to load project");
    }
  }

  async function upload(file?: File) {
    if (!file) return;
    setUploading(true);
    setError("");
    try {
      const created = await api.upload(file);
      setProject(created);
      setProjects((items) => [created, ...items]);
      setView("overview");
      setSelected(undefined);
      setSelectedEdge(undefined);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function runComparison() {
    if (!project || !compareId) return;
    try {
      setComparison(await api.compare(project.id, Number(compareId)));
      setError("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Comparison failed");
    }
  }

  function selectNode(node: AtlasNode) {
    setSelected(node);
    setSelectedEdge(undefined);
  }

  function selectEdge(edge: AtlasEdge) {
    setSelectedEdge(edge);
    setSelected(undefined);
  }

  const analysis = project?.analysis;
  const noProject = !analysis;

  return (
    <div className={sidebarCollapsed ? "app-shell collapsed" : "app-shell"}>
      <Sidebar
        active={view}
        onSelect={setView}
        onUpload={() => inputRef.current?.click()}
        collapsed={sidebarCollapsed}
        onCollapsedChange={setSidebarCollapsed}
      />
      <input ref={inputRef} type="file" accept=".zip,application/zip" hidden onChange={(event) => upload(event.target.files?.[0])} />
      <main>
        <header className="topbar">
          <div className="project-picker">
            <span className="eyebrow">Current project</span>
            {projects.length ? (
              <select value={project?.id ?? ""} onChange={(event) => switchProject(Number(event.target.value))}>
                {projects.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select>
            ) : <h1>No project loaded</h1>}
          </div>
          <div className="topbar-actions">
            <button className="command-trigger" onClick={() => setPaletteOpen(true)}><Search size={14} /> Search <kbd>Ctrl K</kbd></button>
            {analysis && <span className="analysis-ready"><i /> Analysis ready</span>}
            <button
              className="theme-toggle"
              type="button"
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
              onClick={() => setTheme((value) => value === "dark" ? "light" : "dark")}
            >
              {theme === "dark" ? <Sun size={15} /> : <Moon size={15} />}
            </button>
            <button onClick={() => inputRef.current?.click()} disabled={uploading}><UploadCloud size={15} /> {uploading ? "Analyzing..." : "Upload ZIP"}</button>
          </div>
        </header>
        {error && <div className="global-error"><AlertCircle size={16} /> {error}</div>}
        {noProject ? (
          <div className="welcome">
            <img className="welcome-icon" src="/codeatlas-icon.png" alt="CodeAtlas emblem" />
            <span>A living map for real codebases</span>
            <h2>Every codebase has a story. Find the plot.</h2>
            <p>Upload a Python, JavaScript, or TypeScript project to uncover its structure, relationships, quality signals, and change impact.</p>
            <button onClick={() => inputRef.current?.click()} disabled={uploading}><UploadCloud size={17} /> {uploading ? "Analyzing project..." : "Choose project archive"}</button>
            <small>ZIP · 100 MB maximum · source is analyzed locally</small>
          </div>
        ) : (
          <>
            <div className="stats-row">
              <div><Box size={16} /><span><b>{analysis.project.file_count}</b> files</span></div>
              <div><GitBranch size={16} /><span><b>{analysis.project.symbol_count}</b> symbols</span></div>
              <div><Layers3 size={16} /><span><b>{analysis.insights.metrics.edge_count}</b> relationships</span></div>
              <div className={analysis.quality.summary.critical ? "warning-stat" : ""}><AlertCircle size={16} /><span><b>{analysis.quality.summary.critical + analysis.quality.summary.high}</b> priority findings</span></div>
            </div>

            {view === "overview" && <Overview analysis={analysis} onNavigate={setView} />}

            {view === "architecture" && (
              <div className="workspace">
                <section className="work-area">
                  <div className="view-toolbar">
                    <div><span className="eyebrow">Architecture map</span><h2>Dependency overview</h2></div>
                    <label className="search-field"><Search size={15} /><input value={filter} onChange={(event) => setFilter(event.target.value)} placeholder="Search components" /></label>
                  </div>
                  <ArchitectureGraph
                    analysis={analysis}
                    selectedId={selected?.id}
                    filter={filter}
                    mode={graphMode}
                    onModeChange={setGraphMode}
                    onSelect={selectNode}
                    onEdgeSelect={selectEdge}
                  />
                </section>
                <Inspector
                  node={selected}
                  edge={selectedEdge}
                  analysis={analysis}
                  onNavigate={selectNode}
                  onImpact={() => setView("impact")}
                />
              </div>
            )}

            {view === "explorer" && (
              <SourceExplorer
                projectId={project!.id}
                analysis={analysis}
                selected={selected}
                onSelect={selectNode}
                onImpact={() => setView("impact")}
              />
            )}
            {(view === "review" || view === "optimisation") && (
              <QualityDashboard
                analysis={analysis}
                mode={view}
                onSelectFinding={(finding) => {
                  setSelectedFinding(finding);
                  setAssistantExpanded(true);
                }}
                onAsk={(finding) => {
                  setSelectedFinding(finding);
                  setAssistantExpanded(true);
                }}
              />
            )}

            {view === "insights" && (
              <div className="insights-page">
                <div className="section-title"><span className="eyebrow">Architecture intelligence</span><h2>Structural insights</h2><p>Findings are calculated from confirmed static relationships.</p></div>
                <div className="insight-grid">
                  <article><span>Cycles</span><strong>{analysis.insights.metrics.cycle_count}</strong><p>{analysis.insights.circular_dependencies[0]?.explanation ?? "No circular dependency detected."}</p></article>
                  <article><span>Unresolved</span><strong>{analysis.insights.metrics.unresolved_relationship_count}</strong><p>References that could not be resolved safely remain separate from confirmed relationships.</p></article>
                  <article><span>Warnings</span><strong>{analysis.warnings.length}</strong><p>{analysis.warnings[0] ?? "No parse warnings for this analysis."}</p></article>
                </div>
                <section className="hotspots">
                  <h3>Most connected components</h3>
                  {analysis.insights.hotspots.map((hotspot) => {
                    const node = analysis.graph.nodes.find((item) => item.id === hotspot.id);
                    return <button key={hotspot.id} onClick={() => { if (node) selectNode(node); setView("architecture"); }}><span>{node?.label ?? hotspot.id}</span><em>{hotspot.incoming} incoming · {hotspot.outgoing} outgoing</em><b>{hotspot.score}</b></button>;
                  })}
                </section>
              </div>
            )}

            {view === "git" && (
              <div className="git-page">
                <div className="section-title"><span className="eyebrow">Version intelligence</span><h2>Project comparison</h2><p>Compare two stored analyses to identify structural changes and issue regressions.</p></div>
                <div className="compare-controls">
                  <select value={compareId} onChange={(event) => setCompareId(event.target.value)}>
                    <option value="">Select another project</option>
                    {projects.filter((item) => item.id !== project.id).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                  </select>
                  <button disabled={!compareId} onClick={runComparison}>Compare projects</button>
                </div>
                {comparison && (
                  <div className="comparison-grid">
                    <article><span>Files</span><strong>+{comparison.files.added.length} / -{comparison.files.removed.length}</strong><p>{comparison.files.added.slice(0, 5).join(", ") || "No files added"}</p></article>
                    <article><span>Symbols</span><strong>+{comparison.symbols.added.length} / -{comparison.symbols.removed.length}</strong><p>{comparison.symbols.added.slice(0, 5).join(", ") || "No symbols added"}</p></article>
                    <article><span>Quality findings</span><strong>{comparison.metrics.left.findings} → {comparison.metrics.right.findings}</strong><p>Deterministic finding count comparison.</p></article>
                  </div>
                )}
                {!projects.some((item) => item.id !== project.id) && <div className="empty-state"><GitBranch size={26} /><strong>One project analysed</strong><p>Upload another project version to compare architecture and quality changes.</p></div>}
              </div>
            )}

            {view === "impact" && (
              <ImpactWorkspace
                projectId={project.id}
                analysis={analysis}
                selected={selected}
                onSelect={selectNode}
              />
            )}

            {view === "assistant" && <Assistant projectId={project.id} selected={selected} />}
            {view === "settings" && (
              <div className="settings-page">
                <div className="section-title"><span className="eyebrow">Local configuration</span><h2>Settings</h2><p>Connect an AI provider, manage its credentials, and choose a model.</p></div>
                <AIProviderSettings />
                <section><Box size={18} /><div><strong>Data handling</strong><p>Analysis remains local. Source context is sent only when you submit an AI request.</p></div></section>
                <section className="theme-settings">
                  <Sun size={18} />
                  <div><strong>Interface theme</strong><p>Select the primary visual mode.</p></div>
                  <div className="theme-options">
                    <button className={theme === "dark" ? "active" : ""} onClick={() => setTheme("dark")}>Dark</button>
                    <button className={theme === "light" ? "active" : ""} onClick={() => setTheme("light")}>Light</button>
                  </div>
                </section>
              </div>
            )}
          </>
        )}
      </main>
      {analysis && (
        <ContextAssistant
          projectId={project!.id}
          selected={selected}
          finding={selectedFinding}
          expanded={assistantExpanded}
          onExpandedChange={setAssistantExpanded}
        />
      )}
      <CommandPalette projectId={project?.id ?? 0} analysis={analysis!} open={paletteOpen && !!analysis} onClose={() => setPaletteOpen(false)} onNavigate={setView} onSelect={selectNode} />
    </div>
  );
}
