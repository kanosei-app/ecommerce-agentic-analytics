"use client"

import { useEffect, useMemo, useRef } from "react"
import { useAGUIAgent } from "@/lib/agui"
import type { MarketingState } from "@/lib/types"
import TopNav from "./TopNav"
import { SectionTitle } from "./AgentStatusBar"
import { ROASChart, SpendRevenueChart } from "./Charts"

export default function MarketingDashboardPage() {
  const marketing = useAGUIAgent<MarketingState>("marketing")
  const boot = useRef(false)

  useEffect(() => {
    if (boot.current) return
    boot.current = true
    marketing.trigger()
  }, [marketing])

  const k = marketing.state?.kpis
  const topChannels = useMemo(() => (marketing.state?.attribution ?? []).slice(0, 5), [marketing.state])

  return (
    <div style={{ minHeight: "100vh", background: "#0a0e1a", color: "#e2e8f0" }}>
      <TopNav title="Marketing Dashboard" />
      <div style={{ padding: "24px 32px", display: "flex", flexDirection: "column", gap: 24 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <SectionTitle>Marketing KPIs</SectionTitle>
          <button
            onClick={marketing.trigger}
            disabled={marketing.run.status === "running"}
            style={{ background: "#3b82f6", color: "#fff", border: "none", borderRadius: 6, padding: "6px 12px", cursor: "pointer" }}
          >
            {marketing.run.status === "running" ? "Refreshing..." : "Refresh"}
          </button>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 16 }}>
          <div style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 16 }}>
            <p style={{ fontSize: 11, color: "#64748b", textTransform: "uppercase" }}>Sessions</p>
            <p style={{ fontSize: 24, fontWeight: 700 }}>{k ? k.total_sessions.toLocaleString() : "--"}</p>
          </div>
          <div style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 16 }}>
            <p style={{ fontSize: 11, color: "#64748b", textTransform: "uppercase" }}>Visitors</p>
            <p style={{ fontSize: 24, fontWeight: 700 }}>{k ? k.total_visitors.toLocaleString() : "--"}</p>
          </div>
          <div style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 16 }}>
            <p style={{ fontSize: 11, color: "#64748b", textTransform: "uppercase" }}>Orders</p>
            <p style={{ fontSize: 24, fontWeight: 700 }}>{k ? k.total_orders.toLocaleString() : "--"}</p>
          </div>
          <div style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 16 }}>
            <p style={{ fontSize: 11, color: "#64748b", textTransform: "uppercase" }}>Conversion</p>
            <p style={{ fontSize: 24, fontWeight: 700 }}>{k ? `${k.avg_conversion_pct.toFixed(2)}%` : "--"}</p>
          </div>
        </div>

        <section>
          <SectionTitle>Marketing Performance</SectionTitle>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
            <div style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 16, height: 280 }}>
              <ROASChart data={marketing.state} />
            </div>
            <div style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 16, height: 280 }}>
              <SpendRevenueChart data={marketing.state} />
            </div>
          </div>
        </section>

        <section style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 16 }}>
          <SectionTitle>Summary Insights</SectionTitle>
          {topChannels.length === 0 ? (
            <p style={{ color: "#94a3b8", fontSize: 13 }}>Run marketing agent to generate channel summary insights.</p>
          ) : (
            <p style={{ color: "#cbd5e1", fontSize: 13 }}>
              Top channel is <strong>{topChannels[0].referring_channel}</strong> with {topChannels[0].orders} orders and $
              {Number(topChannels[0].total_sales).toLocaleString()} attributed sales. Overall conversion is {k?.avg_conversion_pct.toFixed(2)}%.
            </p>
          )}
        </section>
      </div>
    </div>
  )
}
