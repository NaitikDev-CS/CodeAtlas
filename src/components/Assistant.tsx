import { Send, Sparkles } from "lucide-react";
import { useState } from "react";
import { api } from "../api";
import type { AtlasNode } from "../types";

interface Props {
  projectId: number;
  selected?: AtlasNode;
}

export function Assistant({ projectId, selected }: Props) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function submit() {
    if (!question.trim()) return;
    setLoading(true);
    setError("");
    try {
      const result = await api.ask(projectId, question, { nodeId: selected?.id });
      setAnswer(result.answer);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to ask the assistant");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="assistant-page">
      <div className="assistant-card">
        <div className="assistant-title">
          <div><Sparkles size={19} /></div>
          <span>
            <strong>Astra</strong>
            <p>Your guide through the project map, grounded in its analysis and source relationships.</p>
          </span>
        </div>
        {selected && <div className="scope-chip">Scope: {selected.label}</div>}
        <div className="answer">
          {answer || "Ask Astra to trace a dependency, explain a component, or help you read the shape of the whole project."}
        </div>
        {error && <div className="panel-error">{error}</div>}
        <div className="prompt-box">
          <textarea
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            aria-label="Ask Astra about this project"
            placeholder="Ask Astra what connects the important pieces…"
            onKeyDown={(event) => {
              if ((event.ctrlKey || event.metaKey) && event.key === "Enter") submit();
            }}
          />
          <button disabled={loading || !question.trim()} onClick={submit}>
            <Send size={15} /> {loading ? "Tracing..." : "Ask Astra"}
          </button>
        </div>
        <small>Press Ctrl/⌘ + Enter to submit</small>
      </div>
    </div>
  );
}
