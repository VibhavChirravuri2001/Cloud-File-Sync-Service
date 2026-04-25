import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  CloudUpload,
  FileClock,
  Folder,
  Gauge,
  History,
  RefreshCcw,
  RotateCcw,
  Share2,
  Upload,
} from "lucide-react";
import "./styles.css";

const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";
const demoNow = new Date().toISOString();
const demoFileId = "demo-resume-pdf";
const demoBootstrap = {
  user_id: "demo-user",
  workspace_id: "demo-workspace",
  root_folder_id: "demo-root",
};
const demoDashboard = {
  total_files: 3,
  failed_syncs: 1,
  metrics: {
    uploads_total: 42,
    failed_uploads: 2,
    avg_upload_latency_ms: 218,
    downloads_total: 19,
    avg_download_latency_ms: 87,
    conflicts_detected: 3,
    restore_operations: 5,
    background_job_failures: 0,
    cache_hit_rate: 0.91,
  },
  recent_changes: [
    { file_id: demoFileId, change_type: "updated", version: 4, updated_at: demoNow },
    { file_id: "demo-project-docx", change_type: "restored", version: 2, updated_at: demoNow },
    { file_id: "demo-photo-png", change_type: "conflict", version: 7, updated_at: demoNow },
  ],
};
const demoChildren = {
  folders: [
    {
      id: "demo-documents",
      workspace_id: "demo-workspace",
      parent_folder_id: "demo-root",
      name: "documents",
      path: "/documents",
      created_at: demoNow,
      updated_at: demoNow,
    },
    {
      id: "demo-school",
      workspace_id: "demo-workspace",
      parent_folder_id: "demo-root",
      name: "school",
      path: "/school",
      created_at: demoNow,
      updated_at: demoNow,
    },
  ],
  files: [
    {
      id: demoFileId,
      workspace_id: "demo-workspace",
      folder_id: "demo-root",
      owner_id: "demo-user",
      name: "resume.pdf",
      path: "/resume.pdf",
      current_version_id: "demo-version-4",
      size_bytes: 284112,
      content_hash: "62d9b42f7e8a-demo-hash",
      is_deleted: false,
      deleted_at: null,
      created_at: demoNow,
      updated_at: demoNow,
      version_number: 4,
    },
    {
      id: "demo-project-docx",
      workspace_id: "demo-workspace",
      folder_id: "demo-root",
      owner_id: "demo-user",
      name: "project.docx",
      path: "/school/project.docx",
      current_version_id: "demo-version-2",
      size_bytes: 91244,
      content_hash: "1ec9a-demo-hash",
      is_deleted: false,
      deleted_at: null,
      created_at: demoNow,
      updated_at: demoNow,
      version_number: 2,
    },
  ],
};
const demoVersions = [
  {
    id: "demo-version-1",
    file_id: demoFileId,
    version_number: 1,
    storage_path: "storage/objects/demo-resume/v1.pdf",
    size_bytes: 199840,
    content_hash: "demo-v1",
    created_by: "demo-user",
    created_at: demoNow,
  },
  {
    id: "demo-version-4",
    file_id: demoFileId,
    version_number: 4,
    storage_path: "storage/objects/demo-resume/v4.pdf",
    size_bytes: 284112,
    content_hash: "62d9b42f7e8a-demo-hash",
    created_by: "demo-user",
    created_at: demoNow,
  },
];
const demoAudit = [
  { id: "audit-1", user_id: "demo-user", action: "file.version_created", created_at: demoNow },
  { id: "audit-2", user_id: "demo-user", action: "file.shared", created_at: demoNow },
];

async function api(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, options);
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed: ${response.status}`);
  }
  return response.json();
}

function Stat({ icon: Icon, label, value, tone = "default" }) {
  return (
    <section className={`stat stat-${tone}`}>
      <Icon size={18} />
      <span>{label}</span>
      <strong>{value}</strong>
    </section>
  );
}

function Dashboard({ state, reload }) {
  const metrics = state.dashboard?.metrics || {};
  return (
    <main className="view">
      <div className="toolbar">
        <h1>Operations Dashboard</h1>
        <button onClick={reload} title="Refresh data">
          <RefreshCcw size={16} />
          Refresh
        </button>
      </div>
      <div className="stats-grid">
        <Stat icon={Folder} label="Total files" value={state.dashboard?.total_files ?? 0} />
        <Stat
          icon={Gauge}
          label="Avg upload latency"
          value={`${metrics.avg_upload_latency_ms ?? 0} ms`}
        />
        <Stat
          icon={AlertTriangle}
          label="Conflicts"
          value={metrics.conflicts_detected ?? 0}
          tone="warn"
        />
        <Stat
          icon={CheckCircle2}
          label="Restores"
          value={metrics.restore_operations ?? 0}
          tone="good"
        />
      </div>
      <section className="panel">
        <div className="panel-title">
          <Activity size={18} />
          Recent sync changes
        </div>
        <div className="event-list">
          {(state.dashboard?.recent_changes || []).map((event) => (
            <button key={`${event.file_id}-${event.updated_at}`} onClick={() => state.selectFile(event.file_id)}>
              <span>{event.change_type}</span>
              <strong>v{event.version ?? "-"}</strong>
              <time>{new Date(event.updated_at).toLocaleString()}</time>
            </button>
          ))}
          {!state.dashboard?.recent_changes?.length && <p className="empty">No sync events yet.</p>}
        </div>
      </section>
    </main>
  );
}

function Browser({ state }) {
  const files = state.children?.files || [];
  const folders = state.children?.folders || [];
  return (
    <main className="view">
      <div className="toolbar">
        <h1>File Browser</h1>
        <button onClick={state.createFolder} title="Create documents folder">
          <Folder size={16} />
          New folder
        </button>
      </div>
      <section className="table-panel">
        <div className="table-row table-head">
          <span>Name</span>
          <span>Owner</span>
          <span>Size</span>
          <span>Version</span>
          <span>Modified</span>
        </div>
        {folders.map((folder) => (
          <button className="table-row" key={folder.id}>
            <span className="name-cell">
              <Folder size={16} />
              {folder.name}
            </span>
            <span>workspace</span>
            <span>-</span>
            <span>-</span>
            <time>{new Date(folder.updated_at).toLocaleString()}</time>
          </button>
        ))}
        {files.map((file) => (
          <button className="table-row" key={file.id} onClick={() => state.selectFile(file.id)}>
            <span className="name-cell">
              <FileClock size={16} />
              {file.name}
            </span>
            <span>{file.owner_id.slice(0, 8)}</span>
            <span>{file.size_bytes} B</span>
            <span>v{file.version_number}</span>
            <time>{new Date(file.updated_at).toLocaleString()}</time>
          </button>
        ))}
        {!folders.length && !files.length && <p className="empty">Upload a file to populate this workspace.</p>}
      </section>
    </main>
  );
}

function UploadPage({ state }) {
  const [file, setFile] = useState(null);
  const [chunkFile, setChunkFile] = useState(null);
  const [progress, setProgress] = useState("");

  async function normalUpload(event) {
    event.preventDefault();
    if (!file) return;
    const form = new FormData();
    form.append("folder_id", state.bootstrap.root_folder_id);
    form.append("user_id", state.bootstrap.user_id);
    form.append("file", file);
    const saved = await api("/files/upload", { method: "POST", body: form });
    state.afterFileSaved(saved.id);
    setProgress(`Uploaded ${saved.name} as version ${saved.version_number}`);
  }

  async function chunkedUpload(event) {
    event.preventDefault();
    if (!chunkFile) return;
    const chunkSize = 256 * 1024;
    const totalChunks = Math.ceil(chunkFile.size / chunkSize) || 1;
    const session = await api("/uploads/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        file_name: chunkFile.name,
        folder_id: state.bootstrap.root_folder_id,
        user_id: state.bootstrap.user_id,
        total_chunks: totalChunks,
      }),
    });
    for (let index = 0; index < totalChunks; index += 1) {
      const chunk = chunkFile.slice(index * chunkSize, (index + 1) * chunkSize);
      const form = new FormData();
      form.append("chunk_index", String(index));
      form.append("chunk", chunk, chunkFile.name);
      await api(`/uploads/${session.id}/chunk`, { method: "POST", body: form });
      setProgress(`Chunk ${index + 1} of ${totalChunks} uploaded`);
    }
    const saved = await api(`/uploads/${session.id}/complete`, { method: "POST" });
    state.afterFileSaved(saved.id);
    setProgress(`Resumable upload completed for ${saved.name}`);
  }

  return (
    <main className="view upload-layout">
      <form className="panel" onSubmit={normalUpload}>
        <div className="panel-title">
          <Upload size={18} />
          Normal upload
        </div>
        <input type="file" onChange={(event) => setFile(event.target.files?.[0])} />
        <button type="submit">
          <CloudUpload size={16} />
          Upload
        </button>
      </form>
      <form className="panel" onSubmit={chunkedUpload}>
        <div className="panel-title">
          <History size={18} />
          Chunked upload
        </div>
        <input type="file" onChange={(event) => setChunkFile(event.target.files?.[0])} />
        <button type="submit">
          <CloudUpload size={16} />
          Start chunks
        </button>
      </form>
      {progress && <p className="status-line">{progress}</p>}
    </main>
  );
}

function Detail({ state }) {
  const file = state.selectedFile;
  if (!file) {
    return (
      <main className="view centered">
        <FileClock size={42} />
        <h1>Select a file</h1>
      </main>
    );
  }
  return (
    <main className="view detail-grid">
      <section className="panel">
        <div className="panel-title">
          <FileClock size={18} />
          {file.name}
        </div>
        <dl className="facts">
          <dt>Path</dt>
          <dd>{file.path}</dd>
          <dt>Current version</dt>
          <dd>v{file.version_number}</dd>
          <dt>Content hash</dt>
          <dd>{file.content_hash}</dd>
          <dt>Deleted</dt>
          <dd>{file.is_deleted ? "yes" : "no"}</dd>
        </dl>
        <div className="button-row">
          <button onClick={state.simulateConflict}>
            <AlertTriangle size={16} />
            Conflict check
          </button>
          <button onClick={state.softDelete}>
            <RotateCcw size={16} />
            Soft delete
          </button>
          <button onClick={state.shareFile}>
            <Share2 size={16} />
            Share
          </button>
        </div>
      </section>
      <section className="panel">
        <div className="panel-title">
          <History size={18} />
          Versions
        </div>
        <div className="version-list">
          {state.versions.map((version) => (
            <button key={version.id} onClick={() => state.restoreVersion(version.id)}>
              <span>v{version.version_number}</span>
              <strong>{version.size_bytes} B</strong>
              <time>{new Date(version.created_at).toLocaleString()}</time>
            </button>
          ))}
        </div>
      </section>
      <section className="panel">
        <div className="panel-title">
          <Activity size={18} />
          Audit log
        </div>
        <div className="event-list compact">
          {state.audit.map((entry) => (
            <span key={entry.id}>
              {entry.action} · {new Date(entry.created_at).toLocaleString()}
            </span>
          ))}
        </div>
      </section>
    </main>
  );
}

function Monitoring({ state }) {
  const metrics = state.metrics || {};
  const rows = Object.entries(metrics);
  return (
    <main className="view">
      <div className="toolbar">
        <h1>Monitoring</h1>
        <button onClick={state.reload}>
          <BarChart3 size={16} />
          Refresh
        </button>
      </div>
      <section className="metrics-wall">
        {rows.map(([key, value]) => (
          <div className="metric" key={key}>
            <span>{key.replaceAll("_", " ")}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </section>
    </main>
  );
}

function App() {
  const [tab, setTab] = useState("dashboard");
  const [bootstrap, setBootstrap] = useState(null);
  const [dashboard, setDashboard] = useState(null);
  const [children, setChildren] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [versions, setVersions] = useState([]);
  const [audit, setAudit] = useState([]);
  const [toast, setToast] = useState("");
  const [demoMode, setDemoMode] = useState(false);

  async function reload(root = bootstrap) {
    try {
      const boot = root || (await api("/bootstrap"));
      setBootstrap(boot);
      const [dash, folderChildren, metricData] = await Promise.all([
        api("/dashboard"),
        api(`/folders/${boot.root_folder_id}/children`),
        api("/metrics"),
      ]);
      setDashboard(dash);
      setChildren(folderChildren);
      setMetrics(metricData);
      setDemoMode(false);
    } catch (error) {
      setBootstrap(demoBootstrap);
      setDashboard(demoDashboard);
      setChildren(demoChildren);
      setMetrics(demoDashboard.metrics);
      setSelectedFile(demoChildren.files[0]);
      setVersions(demoVersions);
      setAudit(demoAudit);
      setDemoMode(true);
      setToast("Demo mode: connect VITE_API_BASE to use a live FastAPI backend.");
    }
  }

  async function selectFile(fileId) {
    if (demoMode) {
      const file = demoChildren.files.find((item) => item.id === fileId) || demoChildren.files[0];
      setSelectedFile(file);
      setVersions(demoVersions.filter((version) => version.file_id === file.id));
      setAudit(demoAudit);
      setTab("detail");
      return;
    }
    const [file, versionData, auditData] = await Promise.all([
      api(`/files/${fileId}`),
      api(`/files/${fileId}/versions`),
      api(`/audit/${fileId}`),
    ]);
    setSelectedFile(file);
    setVersions(versionData);
    setAudit(auditData.audit_log);
    setTab("detail");
  }

  useEffect(() => {
    reload().catch((error) => setToast(error.message));
  }, []);

  const state = useMemo(
    () => ({
      bootstrap,
      dashboard,
      children,
      metrics,
      selectedFile,
      versions,
      audit,
      selectFile,
      reload,
      afterFileSaved: async (fileId) => {
        await reload();
        await selectFile(fileId);
      },
      createFolder: async () => {
        if (demoMode) {
          setToast("Demo mode: folder creation is available when the API is connected.");
          return;
        }
        await api("/folders", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            workspace_id: bootstrap.workspace_id,
            parent_folder_id: bootstrap.root_folder_id,
            name: "documents",
          }),
        });
        await reload();
      },
      restoreVersion: async (versionId) => {
        if (demoMode) {
          setToast(`Demo mode: would restore ${versionId}.`);
          return;
        }
        const restored = await api(`/files/${selectedFile.id}/restore/${versionId}`, { method: "POST" });
        await selectFile(restored.id);
        await reload();
      },
      simulateConflict: async () => {
        if (demoMode) {
          setToast("File was updated by another client");
          return;
        }
        const response = await api(`/files/${selectedFile.id}/sync`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            client_base_version: Math.max(0, selectedFile.version_number - 1),
            new_content_hash: "client-side-edit",
          }),
        });
        setToast(response.message || response.status);
        await reload();
      },
      softDelete: async () => {
        if (demoMode) {
          setToast("Demo mode: soft delete is available when the API is connected.");
          return;
        }
        const response = await api(`/files/${selectedFile.id}`, { method: "DELETE" });
        setSelectedFile(response);
        await reload();
      },
      shareFile: async () => {
        if (demoMode) {
          setToast("Permission set: editor");
          return;
        }
        const response = await api(`/files/${selectedFile.id}/share`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ user_id: bootstrap.user_id, permission_type: "editor" }),
        });
        setToast(`Permission set: ${response.permission_type}`);
      },
    }),
    [bootstrap, dashboard, children, metrics, selectedFile, versions, audit, demoMode],
  );

  if (!bootstrap) {
    return <main className="loading">Connecting to sync service...</main>;
  }

  const tabs = [
    ["dashboard", Activity, "Dashboard"],
    ["browser", Folder, "Files"],
    ["upload", CloudUpload, "Upload"],
    ["detail", FileClock, "Detail"],
    ["monitoring", BarChart3, "Monitoring"],
  ];

  return (
    <div className="shell">
      <aside>
        <div className="brand">
          <CloudUpload size={24} />
          <span>Cloud Sync</span>
        </div>
        {demoMode && <div className="demo-pill">Pages demo</div>}
        <nav>
          {tabs.map(([key, Icon, label]) => (
            <button className={tab === key ? "active" : ""} key={key} onClick={() => setTab(key)}>
              <Icon size={17} />
              {label}
            </button>
          ))}
        </nav>
      </aside>
      {tab === "dashboard" && <Dashboard state={state} reload={reload} />}
      {tab === "browser" && <Browser state={state} />}
      {tab === "upload" && <UploadPage state={state} />}
      {tab === "detail" && <Detail state={state} />}
      {tab === "monitoring" && <Monitoring state={state} />}
      {toast && (
        <button className="toast" onClick={() => setToast("")}>
          {toast}
        </button>
      )}
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
