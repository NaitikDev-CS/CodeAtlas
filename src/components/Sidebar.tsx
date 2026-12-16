import {
  Boxes,
  Braces,
  GitCompareArrows,
  Gauge,
  LayoutDashboard,
  SearchCheck,
  Settings,
  Sparkles,
  WandSparkles,
  Upload,
  PanelLeftClose,
  PanelLeftOpen,
  Route,
} from "lucide-react";
import { CodeAtlasLogo } from "./Logo";

interface Props {
  active: string;
  onSelect: (view: string) => void;
  onUpload: () => void;
  collapsed: boolean;
  onCollapsedChange: (value: boolean) => void;
}

const items = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "architecture", label: "Architecture", icon: Boxes },
  { id: "explorer", label: "Code explorer", icon: Braces },
  { id: "review", label: "Code review", icon: SearchCheck },
  { id: "optimisation", label: "Optimisation", icon: WandSparkles },
  { id: "insights", label: "Insights", icon: Gauge },
  { id: "git", label: "Git intelligence", icon: GitCompareArrows },
  { id: "impact", label: "Impact intelligence", icon: Route },
  { id: "assistant", label: "Astra", icon: Sparkles },
];

export function Sidebar({ active, onSelect, onUpload, collapsed, onCollapsedChange }: Props) {
  return (
    <aside className={collapsed ? "sidebar collapsed" : "sidebar"}>
      <div className="brand">
        <CodeAtlasLogo size={34} variant={collapsed ? "mark" : "full"} />
        <button
          className="sidebar-collapse"
          type="button"
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          onClick={() => onCollapsedChange(!collapsed)}
        >
          {collapsed ? <PanelLeftOpen size={15} /> : <PanelLeftClose size={15} />}
        </button>
      </div>
      <button className="upload-button" onClick={onUpload}>
        <Upload size={16} /> Analyze project
      </button>
      <nav>
        <span className="nav-label">Workspace</span>
        {items.map(({ id, label, icon: Icon }) => (
          <button
            className={active === id ? "nav-item active" : "nav-item"}
            key={id}
            onClick={() => onSelect(id)}
          >
            <Icon size={17} /> <span>{label}</span>
          </button>
        ))}
      </nav>
      <div className="sidebar-footer">
        <button className="nav-item" onClick={() => onSelect("settings")}><Settings size={17} /> Settings</button>
        <div className="local-status"><i /> Local analysis</div>
      </div>
    </aside>
  );
}
