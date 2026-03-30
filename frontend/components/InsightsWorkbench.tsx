"use client"

import { useCallback, useEffect, useMemo, useState } from "react"
import { SectionTitle } from "./AgentStatusBar"
import { useAuthedFetch } from "@/lib/authedFetch"

type ApiState = { kind: "idle" | "loading" | "ok" | "error"; message: string }

interface EmailJob {
  job_id: string
  email: string
  frequency_hours: number
  question: string
  period: string | null
  source: string | null
  active: boolean
  created_at: string
  last_sent_at: string | null
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 18 }}>
      <p style={{ fontSize: 12, textTransform: "uppercase", letterSpacing: "0.4px", color: "#94a3b8", marginBottom: 12 }}>
        {title}
      </p>
      {children}
    </div>
  )
}

function Status({ state }: { state: ApiState }) {
  if (state.kind === "idle") return null
  const color = state.kind === "ok" ? "#22c55e" : state.kind === "error" ? "#ef4444" : "#60a5fa"
  return <p style={{ fontSize: 12, color, marginTop: 10 }}>{state.message}</p>
}

export default function InsightsWorkbench() {
  const [dragging, setDragging] = useState(false)
  const [uploadState, setUploadState] = useState<ApiState>({ kind: "idle", message: "" })
  const [uploadedSource, setUploadedSource] = useState("")
  const [pendingUploadFile, setPendingUploadFile] = useState<File | null>(null)
  const [uploadType, setUploadType] = useState<"sales" | "marketing" | "products">("sales")

  const [provider, setProvider] = useState("shopify")
  const [credentialsJson, setCredentialsJson] = useState('{"shop":"","access_token":""}')
  const [integrationState, setIntegrationState] = useState<ApiState>({ kind: "idle", message: "" })

  const [query, setQuery] = useState("How is revenue trending?")
  const [period, setPeriod] = useState("All Time")
  const [source, setSource] = useState("sales")
  const [queryState, setQueryState] = useState<ApiState>({ kind: "idle", message: "" })
  const [queryResult, setQueryResult] = useState<{ answer: string; metrics: unknown } | null>(null)

  const [email, setEmail] = useState("")
  const [frequencyHours, setFrequencyHours] = useState(24)
  const [emailState, setEmailState] = useState<ApiState>({ kind: "idle", message: "" })
  const [jobs, setJobs] = useState<EmailJob[]>([])
  const [sourceCatalog, setSourceCatalog] = useState<string[]>(["sales"])

  const [testConnState, setTestConnState] = useState<ApiState>({ kind: "idle", message: "" })

  const [advancedState, setAdvancedState] = useState<ApiState>({ kind: "idle", message: "" })
  const [advancedResult, setAdvancedResult] = useState<Record<string, unknown> | null>(null)
  const [copilotPrompt, setCopilotPrompt] = useState("Detect anomalies and summarize root cause")

  const authedFetch = useAuthedFetch()

  const sources = useMemo(
    () => Array.from(new Set([...sourceCatalog, "sales", uploadedSource].filter(Boolean))),
    [sourceCatalog, uploadedSource]
  )

  const refreshJobs = useCallback(async () => {
    try {
      const res = await authedFetch("/api/insights/email/schedules")
      const payload = await res.json()
      setJobs(payload.schedules ?? [])
    } catch {
      // ignore transient fetch errors
    }
  }, [authedFetch])

  const refreshSources = useCallback(async () => {
    try {
      const res = await authedFetch("/api/advanced/sources")
      const payload = await res.json()
      setSourceCatalog(payload.sources ?? ["sales"])
    } catch {
      // ignore transient fetch errors
    }
  }, [authedFetch])

  useEffect(() => {
    refreshJobs()
    refreshSources()
  }, [refreshJobs, refreshSources])

  const uploadFile = useCallback(async (file: File) => {
    setUploadState({ kind: "loading", message: `Uploading ${file.name}...` })
    try {
      const form = new FormData()
      form.append("file", file)
      if (uploadedSource.trim()) form.append("source", uploadedSource.trim())
      form.append("file_type", uploadType)

      const res = await authedFetch("/api/uploads/csv", { method: "POST", body: form })
      const payload = await res.json()
      if (!res.ok) throw new Error(payload.detail || "Upload failed")
      setUploadedSource(payload.source)
      setSource(payload.source)
      refreshSources()
      setPendingUploadFile(null)
      if (payload.comprehensive_analytics) {
        setQueryResult({
          answer: "Generated comprehensive sales and marketing analytics from uploaded data.",
          metrics: payload.comprehensive_analytics,
        })
      }
      setUploadState({
        kind: "ok",
        message: `Uploaded ${payload.file_name} (${payload.rows} rows, ${payload.columns} columns) as '${payload.source}'. Analytics ready.`,
      })
    } catch (err) {
      const message = err instanceof Error ? err.message : "Upload failed"
      setUploadState({ kind: "error", message })
    }
  }, [uploadedSource, uploadType, refreshSources])

  async function syncIntegration() {
    setIntegrationState({ kind: "loading", message: `Syncing ${provider}...` })
    try {
      const credentials = JSON.parse(credentialsJson)
      const res = await authedFetch("/api/integrations/sync", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ provider, credentials, limit: 50 }),
      })
      const payload = await res.json()
      if (!res.ok) throw new Error(payload.detail || "Integration failed")
      setUploadedSource(payload.source)
      setSource(payload.source)
      refreshSources()
      setIntegrationState({
        kind: "ok",
        message: `Synced ${payload.records} records from ${payload.provider}. Source '${payload.source}' is ready for querying.`,
      })
    } catch (err) {
      const message = err instanceof Error ? err.message : "Integration failed"
      setIntegrationState({ kind: "error", message })
    }
  }

  async function runAdvanced(path: string, body: object, successMessage: string) {
    setAdvancedState({ kind: "loading", message: "Running advanced analysis..." })
    setAdvancedResult(null)
    try {
      const res = await authedFetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      })
      const payload = await res.json()
      if (!res.ok) throw new Error(payload.detail || "Advanced analysis failed")
      setAdvancedResult(payload as Record<string, unknown>)
      setAdvancedState({ kind: "ok", message: successMessage })
    } catch (err) {
      const message = err instanceof Error ? err.message : "Advanced analysis failed"
      setAdvancedState({ kind: "error", message })
    }
  }

  async function runQuery() {
    setQueryState({ kind: "loading", message: "Generating insight..." })
    setQueryResult(null)
    try {
      const res = await authedFetch("/api/insights/query", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: query, period, source }),
      })
      const payload = await res.json()
      if (!res.ok) throw new Error(payload.detail || "Query failed")
      setQueryResult({ answer: payload.answer, metrics: payload.metrics })
      setQueryState({ kind: "ok", message: `Insight generated from '${payload.source}'.` })
    } catch (err) {
      const message = err instanceof Error ? err.message : "Query failed"
      setQueryState({ kind: "error", message })
    }
  }

  async function scheduleEmail() {
    setEmailState({ kind: "loading", message: "Scheduling periodic email..." })
    try {
      const res = await authedFetch("/api/insights/email/schedule", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email,
          frequency_hours: frequencyHours,
          question: query,
          period,
          source,
        }),
      })
      const payload = await res.json()
      if (!res.ok) throw new Error(payload.detail || "Scheduling failed")
      setEmailState({ kind: "ok", message: `Scheduled email job ${payload.job_id} every ${payload.frequency_hours}h.` })
      refreshJobs()
    } catch (err) {
      const message = err instanceof Error ? err.message : "Scheduling failed"
      setEmailState({ kind: "error", message })
    }
  }

  async function cancelJob(jobId: string) {
    await authedFetch(`/api/insights/email/schedules/${jobId}`, { method: "DELETE" })
    refreshJobs()
  }

  async function testConnection() {
    setTestConnState({ kind: "loading", message: `Testing ${provider} connection...` })
    try {
      const credentials = JSON.parse(credentialsJson)
      // A lightweight validation: send empty limit=1 sync and check for errors
      const res = await authedFetch("/api/integrations/sync", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ provider, credentials, limit: 1 }),
      })
      const payload = await res.json()
      if (!res.ok) throw new Error(payload.detail || "Connection failed")
      setTestConnState({ kind: "ok", message: `Connected to ${provider}. ${payload.records} record(s) fetched.` })
    } catch (err) {
      const message = err instanceof Error ? err.message : "Connection failed"
      setTestConnState({ kind: "error", message })
    }
  }

  return (
    <section style={{ padding: "0 32px" }}>
      <SectionTitle>Data Ingestion and AI Insights</SectionTitle>
      <div className="insight-grid" style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
        <Panel title="Drag and drop upload (Sales / Marketing / Products)">
          <div
            onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault()
              setDragging(false)
              const file = e.dataTransfer.files?.[0]
              if (file) setPendingUploadFile(file)
            }}
            style={{
              border: dragging ? "2px solid #3b82f6" : "1px dashed #2a3f5f",
              borderRadius: 10,
              padding: "20px 14px",
              textAlign: "center",
              color: dragging ? "#60a5fa" : "#94a3b8",
              background: dragging ? "#10223f" : "#0b1325",
            }}
          >
            Drop CSV or ZIP here or use file picker
            <div style={{ marginTop: 10 }}>
              <input
                type="file"
                accept=".csv,.zip,text/csv,application/zip"
                onChange={(e) => {
                  const file = e.target.files?.[0]
                  if (file) setPendingUploadFile(file)
                }}
              />
            </div>
            {pendingUploadFile && (
              <p style={{ marginTop: 8, fontSize: 12, color: "#cbd5e1" }}>
                Selected: {pendingUploadFile.name}
              </p>
            )}
            <input
              placeholder="Optional source name (e.g. q1_orders)"
              value={uploadedSource}
              onChange={(e) => setUploadedSource(e.target.value)}
              style={{ marginTop: 10, width: "100%", background: "#111827", color: "#e2e8f0", border: "1px solid #1f2937", borderRadius: 6, padding: "8px 10px" }}
            />
            <div style={{ marginTop: 8, display: "flex", alignItems: "center", justifyContent: "center", gap: 8 }}>
              <span style={{ fontSize: 12, color: "#94a3b8" }}>Type:</span>
              <select
                value={uploadType}
                onChange={(e) => setUploadType(e.target.value as "sales" | "marketing" | "products")}
                style={{ background: "#111827", color: "#e2e8f0", border: "1px solid #1f2937", borderRadius: 6, padding: "6px 10px", fontSize: 12 }}
              >
                <option value="sales">Sales</option>
                <option value="marketing">Marketing</option>
                <option value="products">Products</option>
              </select>
            </div>
            <div style={{ marginTop: 10, display: "flex", justifyContent: "center", gap: 8 }}>
              <button
                onClick={() => pendingUploadFile && uploadFile(pendingUploadFile)}
                disabled={!pendingUploadFile || uploadState.kind === "loading"}
                style={{
                  background: !pendingUploadFile || uploadState.kind === "loading" ? "#1f2937" : "#3b82f6",
                  color: !pendingUploadFile || uploadState.kind === "loading" ? "#64748b" : "#fff",
                  border: "none",
                  borderRadius: 6,
                  padding: "8px 12px",
                  cursor: !pendingUploadFile || uploadState.kind === "loading" ? "not-allowed" : "pointer",
                  fontWeight: 600,
                }}
              >
                {uploadState.kind === "loading" ? "Uploading..." : "Upload file"}
              </button>
              <button
                onClick={() => setPendingUploadFile(null)}
                disabled={!pendingUploadFile || uploadState.kind === "loading"}
                style={{
                  background: "#1f2937",
                  color: "#e2e8f0",
                  border: "1px solid #334155",
                  borderRadius: 6,
                  padding: "8px 12px",
                  cursor: !pendingUploadFile || uploadState.kind === "loading" ? "not-allowed" : "pointer",
                }}
              >
                Clear
              </button>
            </div>
          </div>
          <Status state={uploadState} />
        </Panel>

        <Panel title="API integration (Shopify / WooCommerce / BigCommerce)">
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <select value={provider} onChange={(e) => setProvider(e.target.value)} style={{ background: "#111827", color: "#e2e8f0", border: "1px solid #1f2937", borderRadius: 6, padding: "8px 10px" }}>
              <option value="shopify">Shopify</option>
              <option value="woocommerce">WooCommerce</option>
              <option value="bigcommerce">BigCommerce</option>
            </select>
            <button
              onClick={testConnection}
              disabled={testConnState.kind === "loading"}
              style={{ background: "#1e2d4a", color: "#60a5fa", border: "1px solid #2a3f5f", borderRadius: 6, padding: "8px 12px", cursor: "pointer", fontSize: 12 }}
            >
              {testConnState.kind === "loading" ? "Testing…" : "Test Connection"}
            </button>
            <button onClick={syncIntegration} style={{ background: "#3b82f6", color: "#fff", border: "none", borderRadius: 6, padding: "8px 14px", cursor: "pointer" }}>
              Sync Data
            </button>
          </div>
          {testConnState.kind !== "idle" && (
            <p style={{ fontSize: 12, marginTop: 6, color: testConnState.kind === "ok" ? "#22c55e" : testConnState.kind === "error" ? "#ef4444" : "#60a5fa" }}>
              {testConnState.message}
            </p>
          )}
          <textarea
            value={credentialsJson}
            onChange={(e) => setCredentialsJson(e.target.value)}
            rows={6}
            style={{ marginTop: 10, width: "100%", background: "#111827", color: "#e2e8f0", border: "1px solid #1f2937", borderRadius: 6, padding: "8px 10px", fontFamily: "monospace", fontSize: 12 }}
          />
          <p style={{ color: "#64748b", fontSize: 11, marginTop: 6 }}>Provide provider-specific credentials JSON. Data is imported into a queryable source.</p>
          <Status state={integrationState} />
        </Panel>

        <Panel title="Natural language query">
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            rows={3}
            style={{ width: "100%", background: "#111827", color: "#e2e8f0", border: "1px solid #1f2937", borderRadius: 6, padding: "8px 10px" }}
          />
          <div style={{ display: "flex", gap: 10, marginTop: 10 }}>
            <select value={source} onChange={(e) => setSource(e.target.value)} style={{ background: "#111827", color: "#e2e8f0", border: "1px solid #1f2937", borderRadius: 6, padding: "8px 10px" }}>
              {sources.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
            <select value={period} onChange={(e) => setPeriod(e.target.value)} style={{ background: "#111827", color: "#e2e8f0", border: "1px solid #1f2937", borderRadius: 6, padding: "8px 10px" }}>
              <option>All Time</option>
              <option>2024</option>
              <option>2023</option>
              <option>2022</option>
            </select>
            <button onClick={runQuery} style={{ background: "#22c55e", color: "#03210e", border: "none", borderRadius: 6, padding: "8px 14px", fontWeight: 600, cursor: "pointer" }}>
              Ask
            </button>
          </div>
          <Status state={queryState} />
          {queryResult && (
            <div style={{ marginTop: 10, borderTop: "1px solid #1f2937", paddingTop: 10 }}>
              <p style={{ color: "#e2e8f0", fontSize: 13 }}>{queryResult.answer}</p>
              <pre style={{ marginTop: 8, background: "#0b1325", border: "1px solid #1f2937", borderRadius: 6, padding: 8, color: "#94a3b8", fontSize: 11, overflowX: "auto" }}>
                {JSON.stringify(queryResult.metrics, null, 2)}
              </pre>
            </div>
          )}
        </Panel>

        <Panel title="Periodic email insights">
          <div style={{ display: "flex", gap: 10 }}>
            <input
              type="email"
              placeholder="ops@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              style={{ flex: 1, background: "#111827", color: "#e2e8f0", border: "1px solid #1f2937", borderRadius: 6, padding: "8px 10px" }}
            />
            <input
              type="number"
              min={1}
              value={frequencyHours}
              onChange={(e) => setFrequencyHours(Number(e.target.value))}
              style={{ width: 120, background: "#111827", color: "#e2e8f0", border: "1px solid #1f2937", borderRadius: 6, padding: "8px 10px" }}
            />
            <button onClick={scheduleEmail} style={{ background: "#a855f7", color: "#fff", border: "none", borderRadius: 6, padding: "8px 14px", cursor: "pointer" }}>
              Schedule
            </button>
          </div>
          <p style={{ color: "#64748b", fontSize: 11, marginTop: 6 }}>Uses SMTP settings from backend environment variables.</p>
          <Status state={emailState} />

          <div style={{ marginTop: 10, borderTop: "1px solid #1f2937", paddingTop: 10 }}>
            <p style={{ fontSize: 12, color: "#94a3b8", marginBottom: 6 }}>Active schedules</p>
            {jobs.length === 0 ? (
              <p style={{ color: "#64748b", fontSize: 12 }}>No schedules yet.</p>
            ) : (
              jobs.map((job) => (
                <div key={job.job_id} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "6px 0", borderBottom: "1px solid #111827" }}>
                  <div>
                    <p style={{ fontSize: 12, color: "#e2e8f0" }}>{job.email} every {job.frequency_hours}h</p>
                    <p style={{ fontSize: 11, color: "#64748b" }}>{job.question}</p>
                  </div>
                  <button onClick={() => cancelJob(job.job_id)} style={{ background: "#1f2937", color: "#e2e8f0", border: "1px solid #334155", borderRadius: 6, padding: "5px 10px", cursor: "pointer" }}>
                    Cancel
                  </button>
                </div>
              ))
            )}
          </div>
        </Panel>

        <Panel title="Advanced Intelligence Suite">
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button onClick={() => runAdvanced("/api/advanced/anomalies", { source, sensitivity: 2.0 }, "Anomaly detection complete.")} style={{ background: "#1f2937", color: "#e2e8f0", border: "1px solid #334155", borderRadius: 6, padding: "7px 10px", cursor: "pointer" }}>Anomalies</button>
            <button onClick={() => runAdvanced("/api/advanced/forecast", { source, horizon_months: 3 }, "Forecast generated.")} style={{ background: "#1f2937", color: "#e2e8f0", border: "1px solid #334155", borderRadius: 6, padding: "7px 10px", cursor: "pointer" }}>Forecast</button>
            <button onClick={() => runAdvanced("/api/advanced/simulate", { source, spend_delta_pct: 10, conversion_delta_pct: 5, price_delta_pct: 2 }, "Scenario simulation generated.")} style={{ background: "#1f2937", color: "#e2e8f0", border: "1px solid #334155", borderRadius: 6, padding: "7px 10px", cursor: "pointer" }}>What-if</button>
            <button onClick={() => runAdvanced("/api/advanced/root-cause", { source }, "Root-cause analysis complete.")} style={{ background: "#1f2937", color: "#e2e8f0", border: "1px solid #334155", borderRadius: 6, padding: "7px 10px", cursor: "pointer" }}>Root Cause</button>
            <button onClick={() => runAdvanced("/api/advanced/benchmark", { sources }, "Benchmarking complete.")} style={{ background: "#1f2937", color: "#e2e8f0", border: "1px solid #334155", borderRadius: 6, padding: "7px 10px", cursor: "pointer" }}>Benchmark</button>
            <button onClick={() => runAdvanced("/api/advanced/schema-map", { source }, "Semantic schema mapping complete.")} style={{ background: "#1f2937", color: "#e2e8f0", border: "1px solid #334155", borderRadius: 6, padding: "7px 10px", cursor: "pointer" }}>Schema Map</button>
          </div>
          <textarea
            value={copilotPrompt}
            onChange={(e) => setCopilotPrompt(e.target.value)}
            rows={2}
            style={{ marginTop: 10, width: "100%", background: "#111827", color: "#e2e8f0", border: "1px solid #1f2937", borderRadius: 6, padding: "8px 10px" }}
          />
          <div style={{ marginTop: 8 }}>
            <button onClick={() => runAdvanced("/api/advanced/copilot", { command: copilotPrompt, source }, "Copilot action executed.")} style={{ background: "#0ea5e9", color: "#062235", border: "none", borderRadius: 6, padding: "8px 12px", fontWeight: 600, cursor: "pointer" }}>
              Run Copilot
            </button>
          </div>
          <Status state={advancedState} />
          {advancedResult && (
            <pre style={{ marginTop: 8, background: "#0b1325", border: "1px solid #1f2937", borderRadius: 6, padding: 8, color: "#94a3b8", fontSize: 11, overflowX: "auto" }}>
              {JSON.stringify(advancedResult, null, 2)}
            </pre>
          )}
        </Panel>
      </div>
    </section>
  )
}
