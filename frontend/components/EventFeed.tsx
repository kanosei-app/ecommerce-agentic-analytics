"use client"

import type { AGUIEvent } from "@/lib/types"
import { SectionTitle } from "./AgentStatusBar"

const EVENT_COLORS: Record<string, string> = {
  RUN_STARTED:          "#3b82f6",
  RUN_FINISHED:         "#22c55e",
  RUN_ERROR:            "#ef4444",
  STEP_STARTED:         "#6366f1",
  STEP_FINISHED:        "#6366f1",
  TOOL_CALL_START:      "#f97316",
  TOOL_CALL_ARGS:       "#f59e0b",
  TOOL_CALL_END:        "#22c55e",
  TOOL_CALL_RESULT:     "#06b6d4",
  STATE_SNAPSHOT:       "#a855f7",
  STATE_DELTA:          "#a855f7",
  TEXT_MESSAGE_START:   "#94a3b8",
  TEXT_MESSAGE_CONTENT: "#94a3b8",
  TEXT_MESSAGE_END:     "#94a3b8",
}

function EventRow({ event, agentLabel }: { event: AGUIEvent; agentLabel: string }) {
  const color = EVENT_COLORS[event.type] ?? "#475569"
  const time = event.timestamp
    ? new Date(event.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
    : ""

  let detail = ""
  if (event.type === "TOOL_CALL_START") detail = (event as { toolCallName?: string }).toolCallName ?? ""
  if (event.type === "STATE_SNAPSHOT") detail = "data updated"
  if (event.type === "RUN_ERROR") detail = (event as { message?: string }).message ?? ""
  if (event.type === "STEP_STARTED" || event.type === "STEP_FINISHED")
    detail = (event as { stepName?: string }).stepName ?? ""

  return (
    <div
      style={{
        display: "flex", alignItems: "center", gap: 10,
        padding: "5px 0", borderBottom: "1px solid #111827",
        fontSize: 11,
      }}
    >
      <span style={{ color: "#475569", minWidth: 68, fontFamily: "monospace" }}>{time}</span>
      <span
        style={{
          background: color + "22", color, padding: "1px 7px",
          borderRadius: 20, fontFamily: "monospace", fontSize: 10, minWidth: 180,
        }}
      >
        {event.type}
      </span>
      <span style={{ color: "#64748b", minWidth: 80 }}>{agentLabel}</span>
      {detail && <span style={{ color: "#94a3b8" }}>{detail}</span>}
    </div>
  )
}

interface FeedEntry { event: AGUIEvent; agentLabel: string }

interface Props {
  entries: FeedEntry[]
}

export default function EventFeed({ entries }: Props) {
  return (
    <section style={{ padding: "0 32px 32px" }}>
      <SectionTitle>AG-UI Event Stream</SectionTitle>
      <div
        style={{
          background: "#0f1629",
          border: "1px solid #1e2d4a",
          borderRadius: 12,
          padding: "16px 20px",
          maxHeight: 280,
          overflowY: "auto",
        }}
      >
        <div style={{ display: "flex", gap: 8, marginBottom: 10, alignItems: "center" }}>
          <p style={{ fontSize: 13, fontWeight: 600, color: "#94a3b8", textTransform: "uppercase", letterSpacing: "0.4px" }}>
            Live Event Log
          </p>
          <span
            style={{
              background: "#1e3a5f", color: "#60a5fa",
              fontSize: 10, padding: "1px 8px", borderRadius: 20,
            }}
          >
            {entries.length} events
          </span>
        </div>
        {entries.length === 0 ? (
          <p style={{ color: "#1e2d4a", fontSize: 12, padding: "16px 0" }}>No events yet — run an agent to see the stream.</p>
        ) : (
          [...entries].reverse().map((e, i) => (
            <EventRow key={i} event={e.event} agentLabel={e.agentLabel} />
          ))
        )}
      </div>
    </section>
  )
}
