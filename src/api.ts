import type {
  Analysis,
  AIModelList,
  AISettingsResponse,
  Comparison,
  ImpactReport,
  Project,
  ScenarioReport,
} from "./types";

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(body.detail ?? "Request failed");
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  aiSettings: () => request<AISettingsResponse>("/api/ai/settings"),
  aiModels: (freeOnly = false) =>
    request<AIModelList>(`/api/ai/models?free_only=${freeOnly}`),
  saveAISettings: (settings: {
    provider: AISettingsResponse["provider"];
    custom_base_url?: string;
    api_key?: string;
    clear_api_key?: boolean;
    custom_is_free: boolean;
    model?: string;
  }) =>
    request<AISettingsResponse>("/api/ai/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(settings),
    }),
  saveAIModel: (model: string) =>
    request<AISettingsResponse>("/api/ai/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model }),
    }),
  saveAITone: (tone: AISettingsResponse["tone"]) =>
    request<AISettingsResponse>("/api/ai/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tone }),
    }),
  projects: () => request<{ items: Project[] }>("/api/projects"),
  upload: (file: File) => {
    const body = new FormData();
    body.append("file", file);
    return request<Project>("/api/projects", { method: "POST", body });
  },
  project: (id: number) => request<Project>(`/api/projects/${id}`),
  source: (id: number, path: string) =>
    request<{ path: string; content: string }>(
      `/api/projects/${id}/files?path=${encodeURIComponent(path)}`,
    ),
  ask: (
    id: number,
    question: string,
    options?: {
      nodeId?: string;
      file?: string;
      startLine?: number;
      endLine?: number;
      conversation?: Array<{ role: "user" | "assistant"; content: string }>;
    },
  ) =>
    request<{ answer: string; evidence: Analysis["graph"]["nodes"]; provider: string }>(
      `/api/projects/${id}/ai`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          scope: options?.nodeId ? "component" : "project",
          node_id: options?.nodeId,
          file: options?.file,
          start_line: options?.startLine,
          end_line: options?.endLine,
          conversation: options?.conversation,
        }),
      },
    ),
  search: (id: number, query: string) =>
    request<{ items: Analysis["graph"]["nodes"] }>(
      `/api/projects/${id}/search?q=${encodeURIComponent(query)}`,
    ),
  compare: (left: number, right: number) =>
    request<Comparison>(`/api/projects/compare?left=${left}&right=${right}`),
  impact: (
    id: number,
    componentId: string,
    depth = 3,
    direction = "both",
  ) =>
    request<ImpactReport>(`/api/projects/${id}/impact`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        component_id: componentId,
        depth,
        direction,
      }),
    }),
  impactPath: (id: number, componentId: string, targetId: string, depth = 6) =>
    request<{ source_id: string; target_id: string; path: Analysis["graph"]["edges"]; confidence: string }>(
      `/api/projects/${id}/impact/path`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          component_id: componentId,
          target_id: targetId,
          depth,
        }),
      },
    ),
  impactScenario: (
    id: number,
    componentId: string,
    description: string,
    category: string,
  ) =>
    request<ScenarioReport>(`/api/projects/${id}/impact/scenario`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        component_id: componentId,
        description,
        category,
      }),
    }),
  impactChangeSet: (id: number, diff: string) =>
    request<{
      report_id: number;
      change_set: {
        files: Array<{ file: string; status: string; symbols: string[]; lines: Array<{ old: number; new: number }> }>;
        summary: { file_count: number; added: number; deleted: number; modified: number; changed_symbol_count: number };
      };
      findings: Array<{ file: string; status: string; symbols: string[]; direct_count: number; indirect_count: number; test_count: number }>;
      affected_component_ids: string[];
      summary: { changed_file_count: number; affected_component_count: number };
    }>(`/api/projects/${id}/impact/change-set`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ diff }),
    }),
  impactAssessment: (id: number, reportId: number, question: string) =>
    request<{ answer: string; evidence: Analysis["graph"]["nodes"]; provider: string }>(
      `/api/projects/${id}/impact/reports/${reportId}/assessment`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, scope: "impact" }),
      },
    ),
};
