export type NodeKind = "file" | "module" | "class" | "function" | "method";
export type GraphMode = "modules" | "calls" | "classes" | "imports" | "complexity";

export interface AtlasNode {
  id: string;
  label: string;
  type: NodeKind;
  data: {
    path?: string;
    file?: string;
    line?: number;
    end_line?: number;
    kind?: string;
    language?: string;
    line_count?: number;
    parent_id?: string;
  };
}

export interface AtlasEdge {
  id: string;
  source: string;
  target: string;
  kind: "imports" | "contains" | "calls" | "inherits";
  confidence: "confirmed" | "inferred";
  line?: number;
}

export interface Analysis {
  project: {
    file_count: number;
    symbol_count: number;
    languages: string[];
  };
  graph: {
    nodes: AtlasNode[];
    edges: AtlasEdge[];
    unresolved: Array<{ source: string; target: string; kind: string }>;
  };
  insights: {
    circular_dependencies: Array<{ nodes: string[]; explanation: string }>;
    hotspots: Array<{ id: string; incoming: number; outgoing: number; score: number }>;
    metrics: {
      node_count: number;
      edge_count: number;
      unresolved_relationship_count: number;
      cycle_count: number;
    };
  };
  quality: {
    findings: QualityFinding[];
    files: Array<{ file: string; lines: number; functions: number; classes: number }>;
    summary: {
      total: number;
      critical: number;
      high: number;
      medium: number;
      low: number;
      methodology: string;
    };
  };
  overview: {
    entry_points: string[];
    largest_files: Array<{ file: string; lines: number }>;
  };
  warnings: string[];
}

export interface QualityFinding {
  id: string;
  title: string;
  category: string;
  severity: "critical" | "high" | "medium" | "low";
  confidence: "confirmed" | "potential";
  file: string;
  line: number;
  end_line: number;
  evidence: string;
  why_it_matters: string;
  suggestion: string;
  locations?: Array<{ file: string; line: number }>;
}

export interface Comparison {
  left: { id: number; name: string };
  right: { id: number; name: string };
  files: { added: string[]; removed: string[] };
  symbols: { added: string[]; removed: string[] };
  metrics: {
    left: { files: number; symbols: number; findings: number };
    right: { files: number; symbols: number; findings: number };
  };
}

export interface Project {
  id: number;
  name: string;
  status: "pending" | "processing" | "ready" | "error";
  error?: string;
  created_at: string;
  updated_at: string;
  analysis?: Analysis;
}

export interface AISettingsResponse {
  provider: "openai" | "anthropic" | "gemini" | "xai" | "deepseek" | "custom";
  provider_label: string;
  configured: boolean;
  model: string;
  custom_base_url: string;
  has_api_key: boolean;
  custom_is_free: boolean;
  tone: "formal" | "casual" | "super_memes" | "great_wizard";
}

export interface AIModelOption {
  id: string;
  free_status: "free" | "paid" | "unknown";
}

export interface AIModelList {
  models: AIModelOption[];
}

export interface ImpactFinding {
  component_id: string;
  component_name: string;
  component_type: string;
  file?: string;
  line?: number;
  end_line?: number;
  impact_type: "direct" | "indirect";
  category: string;
  confidence: "confirmed" | "inferred";
  severity: "high" | "medium" | "low";
  relationship_path: AtlasEdge[];
  explanation: string;
}

export interface ImpactReport {
  report_id?: number;
  created_at?: string;
  selected: AtlasNode;
  summary: {
    direct_count: number;
    indirect_count: number;
    affected_count: number;
    test_count: number;
    path_count: number;
  };
  affected: ImpactFinding[];
  direct_ids: string[];
  indirect_ids: string[];
  paths: {
    downstream: Record<string, AtlasEdge[][]>;
    upstream: Record<string, AtlasEdge[][]>;
  };
  tests: Array<{
    file: string;
    component_name: string;
    relationship: string;
    confidence: string;
  }>;
  limitations: string[];
}

export interface ScenarioReport {
  report_id?: number;
  created_at?: string;
  hypothetical: boolean;
  component_id: string;
  description: string;
  category: string;
  impact: ImpactReport;
  breaking_changes: Array<{
    title: string;
    evidence: string;
    component_id: string;
    confidence: string;
  }>;
  risks: string[];
  recommendations: string[];
}

