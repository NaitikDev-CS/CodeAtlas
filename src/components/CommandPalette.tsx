import { Braces, Boxes, FileSearch, Gauge, Sparkles } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import type { Analysis, AtlasNode } from "../types";

interface Props {
  projectId: number;
  analysis: Analysis;
  open: boolean;
  onClose: () => void;
  onNavigate: (view: string) => void;
  onSelect: (node: AtlasNode) => void;
}

export function CommandPalette({ projectId, analysis, open, onClose, onNavigate, onSelect }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<AtlasNode[]>([]);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setQuery("");
      inputRef.current?.focus();
    }
  }, [open]);

  useEffect(() => {
    if (!query.trim()) {
      setResults([]);
      return;
    }
    const timer = window.setTimeout(() => {
      api.search(projectId, query).then((response) => setResults(response.items)).catch(() => setResults([]));
    }, 120);
    return () => window.clearTimeout(timer);
  }, [projectId, query]);

  const actions = useMemo(() => [
    { label: "Open architecture", icon: Boxes, run: () => onNavigate("architecture") },
    { label: "Open code explorer", icon: Braces, run: () => onNavigate("explorer") },
    { label: "Open code review", icon: Gauge, run: () => onNavigate("review") },
    { label: "Open Impact Intelligence", icon: Braces, run: () => onNavigate("impact") },
    { label: "Ask Astra about this project", icon: Sparkles, run: () => onNavigate("assistant") },
  ].filter((action) => action.label.toLowerCase().includes(query.toLowerCase())),
  [query, onNavigate]);

  if (!open) return null;
  return (
    <div className="palette-backdrop" onMouseDown={onClose}>
      <div className="command-palette" onMouseDown={(event) => event.stopPropagation()}>
        <div className="palette-input"><FileSearch size={16} /><input ref={inputRef} value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search files, symbols, or actions..." /></div>
        <div className="palette-results">
          {actions.map(({ label, icon: Icon, run }) => (
            <button key={label} onClick={() => { run(); onClose(); }}><Icon size={15} /><span>{label}</span><kbd>↵</kbd></button>
          ))}
          {results.map((node) => (
            <button key={node.id} onClick={() => { onSelect(node); onNavigate(node.type === "file" ? "explorer" : "architecture"); onClose(); }}>
              <Braces size={15} /><span>{node.label}<small>{node.data.file ?? node.data.path}</small></span><em>{node.type}</em>
            </button>
          ))}
          {!actions.length && !results.length && <p>Type to search the current project.</p>}
        </div>
        <footer><span><kbd>Esc</kbd> close</span><span><kbd>Ctrl K</kbd> command palette</span></footer>
      </div>
    </div>
  );
}
