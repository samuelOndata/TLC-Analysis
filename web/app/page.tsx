"use client";

import { FormEvent, KeyboardEvent, useEffect, useMemo, useRef, useState } from "react";

type Filter = { dimension: string; value: string | number | boolean };
type ReportSpec = {
  intent: "aggregate" | "clarification" | "unsupported";
  title: string;
  metrics: string[];
  dimensions: string[];
  filters: Filter[];
  start_date: string | null;
  end_date: string | null;
  comparison: string;
  chart_type: string;
  message: string;
};
type MetricDefinition = { name: string; label: string; description: string; caveats: string[] };
type Analysis = {
  session_id: string;
  status: "complete" | "clarification" | "unsupported";
  answer: string;
  report_spec: ReportSpec | null;
  rows: Record<string, string | number | boolean | null>[];
  provenance: Record<string, unknown>;
  metric_definitions: MetricDefinition[];
  chart_preview: {
    draft_id: string;
    title: string;
    chart_type: string;
    dimensions: string[];
    metrics: string[];
    rows: Record<string, string | number | boolean | null>[];
  } | null;
};
type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  analysis?: Analysis;
  error?: string;
  draftState?: string;
  dashboardUrl?: string;
  canPublish?: boolean;
};
type Conversation = { id: string; title: string; sessionId: string | null; messages: ChatMessage[] };

const colors = ["#f0bd25", "#4788df", "#aa73d1", "#e18a42", "#cc5962", "#5e9c76"];
const suggestions = [
  "Which borough had the most valid trips last month?",
  "Show valid trips by pickup week across the approved months.",
  "Show airport trips by pickup month.",
];

function formatValue(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "number") return new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(value);
  return String(value);
}

function formatChartValue(value: number, metric: string): string {
  const compact = new Intl.NumberFormat("en-US", {
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(value);
  return metric === "total_revenue" ? `$${compact}` : compact;
}

function draftLimitation(spec: ReportSpec | null): string | null {
  if (!spec) return "A validated analysis is required before creating a Superset draft.";
  if (spec.comparison !== "none") return "Comparison charts are available in the chat preview only.";
  if (spec.metrics.length !== 1 || !["trips", "total_revenue", "valid_trip_rate"].includes(spec.metrics[0])) {
    return "Superset drafts currently support trips, TLC-reported revenue, and valid-trip rate.";
  }
  if (spec.dimensions.some(dimension => !["pickup_week", "pickup_month", "pickup_borough", "source_month"].includes(dimension))) {
    return "This breakdown is available in the chat preview only; the Superset aggregate does not contain that dimension.";
  }
  if (spec.chart_type === "line" && (spec.dimensions.length !== 1 || !["pickup_week", "pickup_month"].includes(spec.dimensions[0]))) {
    return "Superset line charts require a pickup week or pickup month.";
  }
  if (spec.chart_type === "pie" && (spec.dimensions.length !== 1 || spec.dimensions[0] !== "pickup_borough")) {
    return "Superset pie charts currently require pickup borough.";
  }
  return null;
}

function PreviewChart({ preview }: { preview: NonNullable<Analysis["chart_preview"]> }) {
  const metric = preview.metrics[0];
  const points = useMemo(() => preview.rows.map((row, index) => ({
    label: preview.dimensions.length ? String(row[preview.dimensions[0]] ?? "Unknown") : String(index + 1),
    value: Number(row[metric]),
  })).filter(point => Number.isFinite(point.value)).slice(0, 40), [preview, metric]);
  if (!points.length) return <div className="empty-result">No values to chart for this request.</div>;
  const maximum = Math.max(...points.map(point => point.value), 1);
  const minimum = Math.min(0, ...points.map(point => point.value));
  const span = maximum - minimum || 1;
  if (preview.chart_type === "table") return <div className="empty-result">This request is best read as a table. The returned rows are below.</div>;
  if (preview.chart_type === "number") return <div className="big-number">{formatValue(points[0].value)}<small>{preview.metrics[0]}</small></div>;
  if (preview.chart_type === "pie") {
    const total = points.reduce((sum, point) => sum + Math.max(0, point.value), 0) || 1;
    let offset = 0;
    const circumference = 2 * Math.PI * 76;
    return <div className="pie-preview">
      <svg viewBox="0 0 220 190" role="img" aria-label={`${preview.title} preview`}>
        {points.slice(0, colors.length).map((point, index) => {
          const dash = Math.max(0, point.value) / total * circumference;
          const circle = <circle key={point.label} cx="110" cy="92" r="76" fill="none" stroke={colors[index]} strokeWidth="30" strokeDasharray={`${dash} ${circumference - dash}`} strokeDashoffset={-offset} transform="rotate(-90 110 92)" />;
          offset += dash;
          return circle;
        })}
      </svg>
      <div>{points.slice(0, colors.length).map((point, index) => <div className="legend" key={point.label}><i style={{ background: colors[index] }} />{point.label}: {formatValue(point.value)}</div>)}</div>
    </div>;
  }
  const barWidth = Math.max(8, Math.min(42, 800 / points.length - 8));
  return <div className="chart-frame">
    <svg viewBox="0 0 900 270" role="img" aria-label={`${preview.title} preview`}>
      <line x1="48" x2="870" y1="232" y2="232" stroke="var(--chart-axis)" />
      {preview.chart_type === "line" && points.length > 1 ? <>
        <polyline fill="none" stroke={colors[0]} strokeWidth="4" points={points.map((point, index) => `${50 + index * 818 / (points.length - 1)},${228 - (point.value - minimum) / span * 205}`).join(" ")} />
        {points.map((point, index) => <circle key={`${point.label}-${index}`} cx={50 + index * 818 / Math.max(points.length - 1, 1)} cy={228 - (point.value - minimum) / span * 205} r="4" fill={colors[0]} />)}
      </> : points.map((point, index) => {
        const height = Math.max(1, (point.value - minimum) / span * 205);
        return <rect key={`${point.label}-${index}`} x={50 + index * 818 / points.length + 2} y={228 - height} width={barWidth} height={height} rx="3" fill={colors[index % colors.length]} />;
      })}
      {points.slice(0, 12).map((point, index) => <text key={`${point.label}-label`} x={55 + index * 818 / Math.min(points.length, 12)} y="254" fontSize="11" fill="var(--chart-label)">{point.label.slice(0, 12)}</text>)}
      {preview.chart_type !== "line" && points.length <= 12 && points.map((point, index) => {
        const height = Math.max(1, (point.value - minimum) / span * 205);
        const x = 50 + index * 818 / points.length + 2 + barWidth / 2;
        const y = Math.max(13, 228 - height - 8);
        return <text key={`${point.label}-value`} x={x} y={y} textAnchor="middle" fontSize="11" fontWeight="600" fill="var(--chart-value)">
          <title>{`${point.label}: ${formatValue(point.value)}`}</title>
          {formatChartValue(point.value, metric)}
        </text>;
      })}
    </svg>
  </div>;
}

function AnalysisCard({
  message,
  busy,
  onStage,
  onPublish,
}: {
  message: ChatMessage;
  busy: boolean;
  onStage: (messageId: string, draftId: string) => void;
  onPublish: (messageId: string, draftId: string) => void;
}) {
  const analysis = message.analysis;
  if (!analysis) return null;
  const provenance = analysis.provenance || {};
  const sourceModel = typeof provenance.source_model === "string" ? provenance.source_model : undefined;
  const period = provenance.current_period as { start?: string; end_inclusive?: string } | undefined;
  const activeFilters = (provenance.filters as Filter[] | undefined) || [];
  const limitation = draftLimitation(analysis.report_spec);
  return <div className="analysis-result">
    {analysis.status !== "complete" && analysis.report_spec && <div className={`inline-status ${analysis.status}`}>{analysis.status}</div>}
    {analysis.report_spec && <details className="inline-details"><summary>Validated request</summary><pre>{JSON.stringify(analysis.report_spec, null, 2)}</pre></details>}
    {(analysis.metric_definitions.length > 0 || period || activeFilters.length > 0 || sourceModel) && <details className="inline-details metric-details">
      <summary>Détails</summary>
      {analysis.metric_definitions.length > 0 && <div className="metric-definitions">
        {analysis.metric_definitions.map(metric => <div key={metric.name}><strong>{metric.label}</strong><span>{metric.description}</span>{metric.caveats.map(caveat => <small key={caveat}>{caveat}</small>)}</div>)}
      </div>}
      {(period || activeFilters.length > 0 || sourceModel) && <div className="provenance-line">
        {period && <span><b>Period</b> {period.start} – {period.end_inclusive}</span>}
        {activeFilters.map(filter => <span key={`${filter.dimension}-${filter.value}`}><b>{filter.dimension.replaceAll("_", " ")}</b> {String(filter.value)}</span>)}
        {sourceModel && <span><b>Source</b> {sourceModel}</span>}
      </div>}
    </details>}
    {analysis.chart_preview && <section className="preview-card">
      <div className="preview-heading"><div><span className="subtle-label">CHART PREVIEW</span><h3>{analysis.chart_preview.title}</h3></div><span className="type-pill">{analysis.chart_preview.chart_type}</span></div>
      <PreviewChart preview={analysis.chart_preview} />
      <div className="chart-meta">{analysis.chart_preview.dimensions.length ? `By ${analysis.chart_preview.dimensions.join(", ")}` : "Overall"} · {analysis.chart_preview.metrics.join(", ")}</div>
      <div className="superset-action">
        <div><b>Superset</b><span>{message.draftState || "Create an unpublished dashboard from this analysis."}</span>
          {message.dashboardUrl && <a href={message.dashboardUrl} target="_blank" rel="noreferrer">Open dashboard ↗</a>}
        </div>
        <div className="action-buttons">
          {!message.dashboardUrl && !limitation && <button className="secondary-button" type="button" disabled={busy} onClick={() => onStage(message.id, analysis.chart_preview!.draft_id)}>Create draft</button>}
          {!message.dashboardUrl && limitation && <span className="draft-limitation" title={limitation}>Preview only in chat</span>}
          {message.canPublish && <button className="primary-button" type="button" disabled={busy} onClick={() => onPublish(message.id, analysis.chart_preview!.draft_id)}>Review and publish</button>}
        </div>
      </div>
    </section>}
    {analysis.rows.length > 0 && <details className="inline-details rows-details"><summary>View {analysis.rows.length} result rows</summary><div className="table-scroll"><table><thead><tr>{Object.keys(analysis.rows[0]).map(key => <th key={key}>{key.replaceAll("_", " ")}</th>)}</tr></thead><tbody>{analysis.rows.map((row, index) => <tr key={index}>{Object.keys(analysis.rows[0]).map(key => <td key={key}>{formatValue(row[key])}</td>)}</tr>)}</tbody></table></div></details>}
  </div>;
}

function newConversation(): Conversation {
  return { id: crypto.randomUUID(), title: "New chat", sessionId: null, messages: [] };
}

export default function Home() {
  const [threads, setThreads] = useState<Conversation[]>(() => [{ id: "initial", title: "New chat", sessionId: null, messages: [] }]);
  const [activeId, setActiveId] = useState("initial");
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [modelName, setModelName] = useState("Loading model…");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const active = threads.find(thread => thread.id === activeId) || threads[0];

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [active?.messages.length, busy]);

  useEffect(() => {
    let cancelled = false;
    fetch("/api/health", { cache: "no-store" })
      .then(async response => {
        if (!response.ok) throw new Error("Model information unavailable");
        return response.json();
      })
      .then(data => {
        if (!cancelled) setModelName(typeof data.llm_model === "string" ? data.llm_model : "Configured model");
      })
      .catch(() => { if (!cancelled) setModelName("Model name unavailable"); });
    return () => { cancelled = true; };
  }, []);

  function addMessage(threadId: string, message: ChatMessage) {
    setThreads(previous => previous.map(thread => thread.id === threadId ? { ...thread, messages: [...thread.messages, message] } : thread));
  }

  function patchMessage(threadId: string, messageId: string, update: Partial<ChatMessage>) {
    setThreads(previous => previous.map(thread => thread.id === threadId ? {
      ...thread, messages: thread.messages.map(message => message.id === messageId ? { ...message, ...update } : message),
    } : thread));
  }

  function startNewChat() {
    const thread = newConversation();
    setThreads(previous => [thread, ...previous]);
    setActiveId(thread.id);
    setQuestion("");
    setSidebarOpen(false);
  }

  async function ask(event?: FormEvent<HTMLFormElement>, suggestedQuestion?: string) {
    event?.preventDefault();
    const text = (suggestedQuestion ?? question).trim();
    if (!text || busy) return;
    const threadId = active.id;
    const sessionId = active.sessionId;
    const userMessage: ChatMessage = { id: crypto.randomUUID(), role: "user", content: text };
    setThreads(previous => previous.map(thread => thread.id === threadId
      ? {
        ...thread,
        title: thread.messages.length === 0 ? text.slice(0, 42) : thread.title,
        messages: [...thread.messages, userMessage],
      }
      : thread));
    setQuestion("");
    setBusy(true);
    try {
      const response = await fetch("/api/chat", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, session_id: sessionId }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || "The analysis request failed. Try again or start a new chat.");
      setThreads(previous => previous.map(thread => thread.id === threadId ? { ...thread, sessionId: body.session_id } : thread));
      addMessage(threadId, { id: crypto.randomUUID(), role: "assistant", content: body.answer, analysis: body });
    } catch (error) {
      addMessage(threadId, {
        id: crypto.randomUUID(), role: "assistant", content: "I couldn’t complete that request.",
        error: error instanceof Error ? error.message : "The analysis request failed. Try again or start a new chat.",
      });
    } finally { setBusy(false); }
  }

  function handleComposerKey(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void ask();
    }
  }

  async function stageDraft(messageId: string, draftId: string) {
    patchMessage(active.id, messageId, { draftState: "Creating an unpublished Superset draft…", error: undefined });
    setBusy(true);
    try {
      const response = await fetch(`/api/drafts/${draftId}/superset`, { method: "POST" });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || "Superset could not stage the draft.");
      patchMessage(active.id, messageId, {
        dashboardUrl: body.dashboard_url,
        canPublish: !body.published,
        draftState: body.published ? "This dashboard is already published." : "Unpublished draft created. Review it in Superset before publishing.",
      });
    } catch (error) {
      patchMessage(active.id, messageId, { draftState: "", error: error instanceof Error ? error.message : "Superset could not stage the draft." });
    } finally { setBusy(false); }
  }

  async function publishDraft(messageId: string, draftId: string) {
    if (!window.confirm("Publish this new AI dashboard? It will not replace an existing dashboard.")) return;
    setBusy(true);
    try {
      const response = await fetch(`/api/drafts/${draftId}/publish`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ confirmed: true }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || "Superset could not publish the dashboard.");
      patchMessage(active.id, messageId, { dashboardUrl: body.dashboard_url, canPublish: false, draftState: "Published after your confirmation." });
    } catch (error) {
      patchMessage(active.id, messageId, { error: error instanceof Error ? error.message : "Superset could not publish the dashboard." });
    } finally { setBusy(false); }
  }

  return <main className="chat-app">
    <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
      <div className="sidebar-brand"><span className="brand-mark">NYC</span><b>Taxi Insight Hub</b></div>
      <button className="new-chat-button" onClick={startNewChat} type="button"><span>＋</span> New chat</button>
      <div className="history-heading">Your chats</div>
      <nav className="thread-list" aria-label="Chat history">
        {threads.map(thread => <button key={thread.id} type="button" className={`thread-item ${thread.id === activeId ? "selected" : ""}`} onClick={() => { setActiveId(thread.id); setSidebarOpen(false); }} title={thread.title}>
          <span className="thread-icon">◌</span><span>{thread.title}</span>
        </button>)}
      </nav>
      <div className="sidebar-footer" title={`Model: ${modelName}`}><span className="local-dot" /><span className="model-label">{modelName} · governed metrics</span></div>
    </aside>
    {sidebarOpen && <button aria-label="Close navigation" className="sidebar-scrim" onClick={() => setSidebarOpen(false)} />}
    <section className="chat-main">
      <header className="chat-header"><button className="menu-button" type="button" aria-label="Toggle sidebar" onClick={() => setSidebarOpen(value => !value)}>☰</button><div className="header-title"><strong>Taxi Insight Hub</strong><span>Yellow Taxi · approved analytics</span></div><button className="header-new-chat" type="button" onClick={startNewChat}>＋ <span>New chat</span></button></header>
      <div className={`conversation ${active.messages.length === 0 ? "empty-conversation" : ""}`}>
        {active.messages.length === 0 ? <div className="welcome">
          <div className="welcome-mark">NYC</div><h1>What would you like to know?</h1><p>Ask about approved NYC Yellow Taxi metrics. I’ll show the request, results and data source.</p>
          <div className="suggestion-grid">{suggestions.map(suggestion => <button key={suggestion} type="button" onClick={() => void ask(undefined, suggestion)}>{suggestion}<span>↗</span></button>)}</div>
        </div> : <div className="message-list">
          {active.messages.map(message => <article key={message.id} className={`message-row ${message.role}`}>
            {message.role === "assistant" && <div className="assistant-avatar">NYC</div>}
            <div className="message-content">
              {message.role === "user" ? <div className="user-bubble">{message.content}</div> : <>
                <div className="assistant-answer">{message.content}</div>
                {message.error && <div className="message-error"><b>Request failed</b><span>{message.error}</span><small>Your earlier answers remain above; this message has no result.</small></div>}
                <AnalysisCard message={message} busy={busy} onStage={stageDraft} onPublish={publishDraft} />
              </>}
            </div>
          </article>)}
          {busy && <article className="message-row assistant"><div className="assistant-avatar">NYC</div><div className="thinking"><span /><span /><span /> Working with the approved metrics…</div></article>}
          <div ref={bottomRef} />
        </div>}
      </div>
      <div className="composer-area"><form className="composer" onSubmit={ask}>
        <textarea value={question} onChange={event => setQuestion(event.target.value)} onKeyDown={handleComposerKey} maxLength={2000} rows={1} placeholder="Message Taxi Insight Hub" aria-label="Ask a taxi analytics question" />
        <div className="composer-bottom"><span>Enter to send · Shift + Enter for a new line</span><button type="submit" disabled={busy || !question.trim()} aria-label="Send message">↑</button></div>
      </form><p className="composer-note">AI can make mistakes. Results are limited to the approved metric catalogue and data period.</p></div>
    </section>
  </main>;
}
