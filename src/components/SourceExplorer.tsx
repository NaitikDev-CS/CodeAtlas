import Editor from "@monaco-editor/react";
import { ChevronRight, FileCode2, Search } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import type { Analysis, AtlasNode } from "../types";

interface Props {
  projectId: number;
  analysis: Analysis;
  selected?: AtlasNode;
  onSelect: (node: AtlasNode) => void;
  onImpact?: () => void;
}

export function SourceExplorer({ projectId, analysis, selected, onSelect, onImpact }: Props) {
  const files = useMemo(
    () => analysis.graph.nodes.filter((node) => node.type === "file"),
    [analysis],
  );
  const [query, setQuery] = useState("");
  const [path, setPath] = useState(selected?.data.file ?? selected?.data.path ?? files[0]?.data.path ?? "");
  const [content, setContent] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const next = selected?.data.file ?? selected?.data.path;
    if (next) setPath(next);
  }, [selected]);

  useEffect(() => {
    if (!path) return;
    api.source(projectId, path).then((result) => {
      setContent(result.content);
      setError("");
    }).catch((reason) => setError(reason instanceof Error ? reason.message : "Unable to load source"));
  }, [projectId, path]);

  const filtered = files.filter((file) => file.data.path?.toLowerCase().includes(query.toLowerCase()));
  const language = path.endsWith(".py") ? "python" : "plaintext";

  return (
    <div className="explorer-layout">
      <div className="file-panel">
        <div className="panel-heading">
          <span>Files</span>
          <b>{files.length}</b>
        </div>
        <label className="search-field compact">
          <Search size={14} />
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Filter files" />
        </label>
        <div className="file-tree">
          {filtered.map((file) => (
            <button
              key={file.id}
              className={path === file.data.path ? "file-row active" : "file-row"}
              onClick={() => {
                setPath(file.data.path ?? "");
                onSelect(file);
              }}
            >
              <ChevronRight size={12} />
              <FileCode2 size={14} />
              <span>{file.data.path}</span>
            </button>
          ))}
        </div>
      </div>
      <div className="editor-panel">
        <div className="editor-tabs">
          <span>{path.split("/").pop()}</span>
          {selected?.data.line && <em>Symbol at line {selected.data.line}</em>}
          {onImpact && selected && (
            <button className="editor-impact-action" onClick={onImpact}>Analyse impact</button>
          )}
        </div>
        {error ? (
          <div className="panel-error">{error}</div>
        ) : (
          <Editor
            height="100%"
            language={language}
            theme="vs-dark"
            value={content}
            options={{
              readOnly: true,
              minimap: { enabled: false },
              fontSize: 13,
              fontFamily: "JetBrains Mono, Consolas, monospace",
              lineNumbersMinChars: 3,
              scrollBeyondLastLine: false,
            }}
          />
        )}
      </div>
    </div>
  );
}
