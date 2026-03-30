"use client"

import { useEffect, useMemo, useRef } from "react"
import { useAGUIAgent } from "@/lib/agui"
import type { UCOCampaignsState } from "@/lib/types"
import AgentStatusBar, { SectionTitle } from "./AgentStatusBar"
import EventFeed from "./EventFeed"

function Header({ onRun, isRunning }: { onRun: () => void; isRunning: boolean }) {
  return (
    <header
      style={{
        background: "#0f1629",
        borderBottom: "1px solid #1e2d4a",
        padding: "16px 32px",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
        <h1 style={{ fontSize: 17, fontWeight: 700 }}>
          <span style={{ color: "#3b82f6" }}>Agentic</span> Analytics
        </h1>
        <div style={{ display: "flex", gap: 4 }}>
          <a
            href="/"
            style={{
              background: "#1e2d4a",
              color: "#94a3b8",
              border: "1px solid #2a3f5f",
              padding: "4px 14px",
              borderRadius: 6,
              fontSize: 12,
              cursor: "pointer",
              textDecoration: "none",
            }}
          >
            Avalon Sunshine
          </a>
          {[
            { label: "Sales", href: "/sales" },
            { label: "Marketing", href: "/marketing" },
            { label: "Products", href: "/products" },
          ].map((item) => (
            <a
              key={item.label}
              href={item.href}
              style={{
                background: "#1e2d4a",
                color: "#94a3b8",
                border: "1px solid #2a3f5f",
                padding: "4px 10px",
                borderRadius: 6,
                fontSize: 12,
                cursor: "pointer",
                textDecoration: "none",
              }}
            >
              {item.label}
            </a>
          ))}
          <a
            href="/uco-gear"
            style={{
              background: "#3b82f6",
              color: "#fff",
              border: "1px solid #3b82f6",
              padding: "4px 14px",
              borderRadius: 6,
              fontSize: 12,
              cursor: "pointer",
              textDecoration: "none",
            }}
          >
            UCO Gear
          </a>
        </div>
      </div>
      <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
        <span
          style={{
            background: isRunning ? "#14532d" : "#1e2d4a",
            color: isRunning ? "#4ade80" : "#60a5fa",
            fontSize: 11,
            padding: "3px 10px",
            borderRadius: 20,
            fontWeight: 500,
          }}
        >
          {isRunning ? "● RUNNING" : "● IDLE"}
        </span>
        <button
          onClick={onRun}
          disabled={isRunning}
          style={{
            background: isRunning ? "#1e2d4a" : "#3b82f6",
            color: isRunning ? "#64748b" : "#fff",
            border: "none",
            borderRadius: 8,
            padding: "7px 18px",
            fontSize: 13,
            fontWeight: 600,
            cursor: isRunning ? "not-allowed" : "pointer",
          }}
        >
          {isRunning ? "Running..." : "Run campaign agent"}
        </button>
      </div>
    </header>
  )
}

function fmtMoney(n: number) {
  return `$${n.toLocaleString("en-US", { maximumFractionDigits: 0 })}`
}

function fmtPct(n: number) {
  return `${n.toFixed(1)}%`
}

function KPICard({ label, value, sub, accent }: { label: string; value: string; sub: string; accent: string }) {
  return (
    <div
      style={{
        background: "#0f1629",
        border: "1px solid #1e2d4a",
        borderRadius: 12,
        padding: "16px 18px",
        borderTop: `2px solid ${accent}`,
      }}
    >
      <p style={{ fontSize: 10, color: "#64748b", textTransform: "uppercase", letterSpacing: "0.4px" }}>{label}</p>
      <p style={{ fontSize: 24, fontWeight: 700, marginTop: 6 }}>{value}</p>
      <p style={{ fontSize: 11, color: "#475569", marginTop: 4 }}>{sub}</p>
    </div>
  )
}

function BarList({
  title,
  rows,
  valueKey,
  maxValue,
  formatter,
}: {
  title: string
  rows: { label: string; value: number }[]
  valueKey: string
  maxValue: number
  formatter: (n: number) => string
}) {
  return (
    <div style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 20 }}>
      <p style={{ fontSize: 13, fontWeight: 600, color: "#94a3b8", marginBottom: 12 }}>{title}</p>
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        {rows.map((row) => (
          <div key={`${valueKey}-${row.label}`}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 4 }}>
              <span style={{ color: "#cbd5e1" }}>{row.label}</span>
              <span style={{ color: "#60a5fa", fontFamily: "monospace" }}>{formatter(row.value)}</span>
            </div>
            <div style={{ height: 8, background: "#111827", borderRadius: 999 }}>
              <div
                style={{
                  height: "100%",
                  width: `${maxValue > 0 ? Math.max(4, (row.value / maxValue) * 100) : 0}%`,
                  background: "#3b82f6",
                  borderRadius: 999,
                }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

export default function UCOCampaignDashboard() {
  const campaigns = useAGUIAgent<UCOCampaignsState>("uco-campaigns")
  const bootstrapped = useRef(false)

  useEffect(() => {
    if (bootstrapped.current) return
    bootstrapped.current = true
    campaigns.trigger()
  }, [campaigns])

  const state = campaigns.state
  const k = state?.kpis

  const byTypeRows = useMemo(
    () =>
      (state?.by_type ?? []).map((row) => ({
        label: row["Campaign Type"],
        value: row.total_revenue,
      })),
    [state]
  )

  const byDayRows = useMemo(
    () =>
      (state?.by_day ?? []).map((row) => ({
        label: row.Weekday,
        value: row.total_revenue,
      })),
    [state]
  )

  const events = campaigns.run.events
    .map((event) => ({ event, agentLabel: "uco-campaigns" }))
    .slice(-120)

  return (
    <div style={{ minHeight: "100vh", background: "#0a0e1a", color: "#e2e8f0" }}>
      <Header onRun={campaigns.trigger} isRunning={campaigns.run.status === "running"} />

      <div style={{ display: "flex", flexDirection: "column", gap: 24, padding: "24px 0" }}>
        <AgentStatusBar
          agents={{
            "uco-campaigns": {
              run: campaigns.run,
              trigger: campaigns.trigger,
              label: "Email Campaigns",
            },
          }}
        />

        <section style={{ padding: "0 32px" }}>
          <SectionTitle>Campaign KPIs</SectionTitle>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 16 }}>
            <KPICard
              label="Email Revenue"
              value={k ? fmtMoney(k.total_revenue) : "--"}
              sub={k ? `${k.total_campaigns} campaigns` : "Waiting for run..."}
              accent="#3b82f6"
            />
            <KPICard
              label="Open Rate"
              value={k ? fmtPct(k.avg_open_rate) : "--"}
              sub={k ? `${fmtPct(k.avg_click_rate)} click rate` : "Waiting for run..."}
              accent="#22c55e"
            />
            <KPICard
              label="Recipients"
              value={k ? k.total_recipients.toLocaleString("en-US") : "--"}
              sub={k ? `${k.total_orders.toLocaleString("en-US")} orders placed` : "Waiting for run..."}
              accent="#a855f7"
            />
            <KPICard
              label="Unsubscribes"
              value={k ? k.total_unsubscribes.toLocaleString("en-US") : "--"}
              sub={k ? `${fmtPct(k.avg_order_rate)} placed order rate` : "Waiting for run..."}
              accent="#f97316"
            />
          </div>
        </section>

        <section style={{ padding: "0 32px" }}>
          <SectionTitle>Revenue Breakdown</SectionTitle>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
            <BarList
              title="Revenue by Campaign Type"
              rows={byTypeRows}
              valueKey="type-revenue"
              maxValue={Math.max(0, ...byTypeRows.map((r) => r.value))}
              formatter={fmtMoney}
            />
            <BarList
              title="Revenue by Send Day"
              rows={byDayRows}
              valueKey="day-revenue"
              maxValue={Math.max(0, ...byDayRows.map((r) => r.value))}
              formatter={fmtMoney}
            />
          </div>
        </section>

        <section style={{ padding: "0 32px" }}>
          <SectionTitle>Top Campaigns</SectionTitle>
          <div style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, overflow: "hidden" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
              <thead>
                <tr style={{ background: "#111827", color: "#94a3b8", textAlign: "left" }}>
                  <th style={{ padding: "10px 12px" }}>Campaign</th>
                  <th style={{ padding: "10px 12px" }}>Type</th>
                  <th style={{ padding: "10px 12px" }}>Open</th>
                  <th style={{ padding: "10px 12px" }}>Click</th>
                  <th style={{ padding: "10px 12px" }}>Revenue</th>
                </tr>
              </thead>
              <tbody>
                {(state?.top_revenue ?? []).slice(0, 8).map((row) => (
                  <tr key={`${row.Date}-${row["Campaign Name"]}`} style={{ borderTop: "1px solid #1e293b" }}>
                    <td style={{ padding: "10px 12px", color: "#e2e8f0" }}>{row["Campaign Name"]}</td>
                    <td style={{ padding: "10px 12px", color: "#94a3b8" }}>{row["Campaign Type"]}</td>
                    <td style={{ padding: "10px 12px", color: "#60a5fa" }}>{fmtPct(row["Open Rate"])}</td>
                    <td style={{ padding: "10px 12px", color: "#22c55e" }}>{fmtPct(row["Click Rate"])}</td>
                    <td style={{ padding: "10px 12px", color: "#c084fc", fontFamily: "monospace" }}>
                      {fmtMoney(row.Revenue)}
                    </td>
                  </tr>
                ))}
                {!state && (
                  <tr>
                    <td colSpan={5} style={{ padding: "18px 12px", color: "#475569" }}>
                      Waiting for agent to load campaign data...
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        <EventFeed entries={events} />
      </div>
    </div>
  )
}
