import { ChevronDown, Send, Sparkles, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { AtlasNode, QualityFinding } from "../types";

interface Props {
  projectId: number;
  selected?: AtlasNode;
  finding?: QualityFinding;
  expanded: boolean;
  onExpandedChange: (value: boolean) => void;
}

export function ContextAssistant({ projectId, selected, finding, expanded, onExpandedChange }: Props) {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<Array<{ role: "user" | "assistant"; content: string }>>([]);
  const [loading, setLoading] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (finding) {
      setQuestion(`Explain this finding and propose a safe resolution: ${finding.title}`);
      onExpandedChange(true);
    }
  }, [finding, onExpandedChange]);

  useEffect(() => endRef.current?.scrollIntoView({ behavior: "smooth" }), [messages]);

  async function submit() {
    const text = question.trim();
    if (!text || loading) return;
    const next = [...messages, { role: "user" as const, content: text }];
    setMessages(next);
    setQuestion("");
    setLoading(true);
    try {
      const result = await api.ask(projectId, text, {
        nodeId: selected?.id,
        file: finding?.file ?? selected?.data.file ?? selected?.data.path,
        startLine: finding?.line ?? selected?.data.line,
        endLine: finding?.end_line ?? selected?.data.end_line,
        conversation: next,
      });
      setMessages([...next, { role: "assistant", content: result.answer }]);
    } catch (reason) {
      setMessages([...next, { role: "assistant", content: reason instanceof Error ? reason.message : "Unable to reach the assistant." }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <aside className={expanded ? "context-assistant expanded" : "context-assistant"}>
      <button
        className="assistant-toggle"
        aria-expanded={expanded}
        aria-label={expanded ? "Close Astra assistant" : "Open Astra assistant"}
        onClick={() => onExpandedChange(!expanded)}
      >
        <span><Sparkles size={15} /> Astra</span>
        {expanded ? <ChevronDown size={15} /> : <Sparkles size={15} />}
      </button>
      {expanded && (
        <div className="assistant-body">
          <div className="assistant-context">
            <span>{finding ? `${finding.file}:${finding.line}` : selected ? selected.label : "Project context"}</span>
            <button aria-label="Close Astra assistant" onClick={() => onExpandedChange(false)}><X size={13} /></button>
          </div>
          <div className="assistant-messages">
            {!messages.length && <p>Astra is your lantern through this project. Ask about the selected component or finding; answers draw on retrieved source and analysis.</p>}
            {messages.map((message, index) => <div className={message.role} key={index}>{message.content}</div>)}
            {loading && <div className="assistant assistant-loading">Astra is tracing the connections…</div>}
            <div ref={endRef} />
          </div>
          <div className="assistant-prompt">
            <textarea aria-label="Ask Astra about the current context" value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Ask about the current context…" onKeyDown={(event) => {
              if ((event.ctrlKey || event.metaKey) && event.key === "Enter") submit();
            }} />
            <button aria-label="Send message to Astra" disabled={!question.trim() || loading} onClick={submit}><Send size={14} /></button>
          </div>
        </div>
      )}
    </aside>
  );
}
