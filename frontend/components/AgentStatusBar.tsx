"use client"

import type { AgentRunState, ActiveToolCall } from "@/lib/types"

interface AgentCardProps {
  id: string
  label: string
  run: AgentRunState
  onTrigger: () => void
}

function ToolPill({ tc }: { tc: ActiveToolCall }) {
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 4,
        background: tc.status === "done" ? "#14532d" : "#1e3a5f",
        color: tc.status === "done" ? "#4ade80" : "#60a5fa",
        fontSize: 10,
        padding: "1px 7px",
        borderRadius: 20,
        fontFamily: "monospace",
        marginRight: 4,
        marginBottom: 2,
      }}
    >
      {tc.status === "running" ? (
        <span style={{ animation: "spin 1s linear infinite", display: "inline-block" }}>⟳</span>
      ) : "✓"}{" "}
      {tc.name}
    </span>
  )
}

function AgentCard({ id, label, run, onTrigger }: AgentCardProps) {
  const dotColor =
    run.status === "running" ? "#22c55e"
    : run.status === "done"    ? "#3b82f6"
    : run.status === "error"   ? "#ef4444"
    : "#475569"

  const dotGlow = run.status === "running" ? `0 0 6px ${dotColor}` : "none"

  const lastRun = run.lastRunAt
    ? run.lastRunAt.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
    : "Never"

  return (
    <div
      style={{
        background: "#0f1629",
        border: "1px solid #1e2d4a",
        borderRadius: 12,
        padding: "14px 16px",
        display: "flex",
        flexDirection: "column",
        gap: 8,
      }}
    >
      {/* Header row */}
      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <div
          style={{
            width: 9, height: 9, borderRadius: "50%",
            background: dotColor, boxShadow: dotGlow, flexShrink: 0,
          }}
        />
        <span style={{ fontWeight: 600, fontSize: 13, flex: 1 }}>{label}</span>
        <span
          style={{
            fontSize: 11, color: "#60a5fa",
            background: "#1e3a5f", padding: "1px 8px", borderRadius: 20,
          }}
        >
          {run.runCount} runs
        </span>
        <button
          onClick={onTrigger}
          disabled={run.status === "running"}
          style={{
            background: run.status === "running" ? "#1e2d4a" : "#3b82f6",
            color: run.status === "running" ? "#64748b" : "#fff",
            border: "none",
            borderRadius: 6,
            padding: "3px 10px",
            fontSize: 11,
            cursor: run.status === "running" ? "not-allowed" : "pointer",
            fontWeight: 500,
          }}
        >
          {run.status === "running" ? "Running…" : "Run"}
        </button>
      </div>

      {/* Active tool calls */}
      {run.toolCalls.length > 0 && (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 2 }}>
          {run.toolCalls.map((tc) => (
            <ToolPill key={tc.id} tc={tc} />
          ))}
        </div>
      )}

      {/* Streaming insight */}
      {run.message && (
        <p
          style={{
            fontSize: 11, color: "#94a3b8",
            borderLeft: "2px solid #3b82f6",
            paddingLeft: 8,
            lineHeight: 1.5,
            maxHeight: 50,
            overflow: "hidden",
            textOverflow: "ellipsis",
          }}
        >
          {run.message}
          {run.status === "running" && (
            <span style={{ animation: "blink 1s step-end infinite" }}>▍</span>
          )}
        </p>
      )}

      {/* Last run */}
      <p style={{ fontSize: 10, color: "#475569" }}>
        {run.status === "running" ? "Analysing…" : `Last run: ${lastRun}`}
      </p>

      <style>{`
        @keyframes spin { to { transform: rotate(360deg); } }
        @keyframes blink { 50% { opacity: 0; } }
      `}</style>
    </div>
  )
}

interface AgentEntry { run: AgentRunState; trigger: () => void; label: string }

interface Props {
  agents: Record<string, AgentEntry>
}

export default function AgentStatusBar({ agents }: Props) {
  const entries = Object.entries(agents)
  return (
    <section style={{ padding: "0 32px" }}>
      <SectionTitle>Agent Status</SectionTitle>
      <div style={{
        display: "grid",
        gridTemplateColumns: `repeat(${entries.length}, 1fr)`,
        gap: 16,
      }}>
        {entries.map(([id, { run, trigger, label }]) => (
          <AgentCard key={id} id={id} label={label} run={run} onTrigger={trigger} />
        ))}
      </div>
    </section>
  )
}

export function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <p style={{
      fontSize: 10, textTransform: "uppercase", letterSpacing: "0.6px",
      color: "#3b82f6", fontWeight: 600, marginBottom: 12,
    }}>
      {children}
    </p>
  )
}
