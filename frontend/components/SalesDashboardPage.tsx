"use client"

import { useEffect, useRef } from "react"
import { useAGUIAgent } from "@/lib/agui"
import type { SalesState, OrdersState } from "@/lib/types"
import TopNav from "./TopNav"
import { SectionTitle } from "./AgentStatusBar"
import { RevenueChart, ChannelPieChart } from "./Charts"

function Card({ title, value, sub }: { title: string; value: string; sub: string }) {
  return (
    <div style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 16 }}>
      <p style={{ fontSize: 11, color: "#64748b", textTransform: "uppercase" }}>{title}</p>
      <p style={{ fontSize: 24, fontWeight: 700, marginTop: 4 }}>{value}</p>
      <p style={{ fontSize: 11, color: "#475569", marginTop: 2 }}>{sub}</p>
    </div>
  )
}

export default function SalesDashboardPage() {
  const sales = useAGUIAgent<SalesState>("sales")
  const orders = useAGUIAgent<OrdersState>("orders")
  const boot = useRef(false)

  useEffect(() => {
    if (boot.current) return
    boot.current = true
    sales.trigger()
    setTimeout(() => orders.trigger(), 150)
  }, [sales, orders])

  const k = sales.state?.kpis
  const summary = sales.run.message || "Run sales agent to generate narrative summary insights."

  return (
    <div style={{ minHeight: "100vh", background: "#0a0e1a", color: "#e2e8f0" }}>
      <TopNav title="Sales Dashboard" />
      <div style={{ padding: "24px 32px", display: "flex", flexDirection: "column", gap: 24 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <SectionTitle>Sales KPIs</SectionTitle>
          <button
            onClick={sales.trigger}
            disabled={sales.run.status === "running"}
            style={{ background: "#3b82f6", color: "#fff", border: "none", borderRadius: 6, padding: "6px 12px", cursor: "pointer" }}
          >
            {sales.run.status === "running" ? "Refreshing..." : "Refresh"}
          </button>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 16 }}>
          <Card title="Revenue" value={k ? `$${k.total_revenue.toLocaleString()}` : "--"} sub="Total net revenue" />
          <Card title="Orders" value={k ? k.total_orders.toLocaleString() : "--"} sub="Total orders" />
          <Card title="AOV" value={k ? `$${k.avg_aov.toFixed(2)}` : "--"} sub="Average order value" />
          <Card title="Returns" value={k ? `$${k.total_returns.toLocaleString()}` : "--"} sub="Total returns" />
        </div>

        <section>
          <SectionTitle>Sales Trends</SectionTitle>
          <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 16 }}>
            <div style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 16, height: 280 }}>
              <RevenueChart data={sales.state} />
            </div>
            <div style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 16, height: 280 }}>
              <ChannelPieChart data={sales.state} />
            </div>
          </div>
        </section>

        <section style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 16 }}>
          <SectionTitle>Summary Insights</SectionTitle>
          <p style={{ color: "#cbd5e1", fontSize: 13 }}>{summary}</p>
        </section>
      </div>
    </div>
  )
}
