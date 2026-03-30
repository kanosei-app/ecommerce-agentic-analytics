"use client"

import { useEffect, useRef, useState } from "react"
import dynamic from "next/dynamic"
import { useAGUIAgent } from "@/lib/agui"
import type { SalesState, OrdersState, CustomerState, MarketingState } from "@/lib/types"
import AgentStatusBar, { SectionTitle } from "./AgentStatusBar"
import KPIRow from "./KPIRow"
import EventFeed from "./EventFeed"
import InsightsWorkbench from "./InsightsWorkbench"
import TopNav from "./TopNav"
import ErrorBoundary from "./ErrorBoundary"

const AvalonCharts = dynamic(() => import("./ChartSection"), { ssr: false })

export default function Dashboard() {
  const [period, setPeriod] = useState("All Time")

  const sales    = useAGUIAgent<SalesState>("sales")
  const orders   = useAGUIAgent<OrdersState>("orders")
  const customer = useAGUIAgent<CustomerState>("customer")
  const marketing = useAGUIAgent<MarketingState>("marketing")

  const anyRunning =
    sales.run.status    === "running" ||
    orders.run.status   === "running" ||
    customer.run.status === "running" ||
    marketing.run.status === "running"

  const bootstrapped = useRef(false)
  useEffect(() => {
    if (bootstrapped.current) return
    bootstrapped.current = true
    sales.trigger()
    setTimeout(() => orders.trigger(),   200)
    setTimeout(() => customer.trigger(), 400)
    setTimeout(() => marketing.trigger(), 600)
  }, []) // eslint-disable-line

  function runAll() {
    sales.trigger()
    setTimeout(() => orders.trigger(),   150)
    setTimeout(() => customer.trigger(), 300)
    setTimeout(() => marketing.trigger(), 450)
  }

  const allEvents = [
    ...sales.run.events.map((e)    => ({ event: e, agentLabel: "sales" })),
    ...orders.run.events.map((e)   => ({ event: e, agentLabel: "orders" })),
    ...customer.run.events.map((e) => ({ event: e, agentLabel: "customer" })),
    ...marketing.run.events.map((e)=> ({ event: e, agentLabel: "marketing" })),
  ].sort((a, b) => ((a.event.timestamp as number) ?? 0) - ((b.event.timestamp as number) ?? 0)).slice(-150)

  return (
    <div style={{ minHeight: "100vh", background: "#0a0e1a", color: "#e2e8f0" }}>
      <TopNav title="Overall Summary Dashboard" />

      <div style={{ display: "flex", gap: 6, padding: "14px 32px 0", alignItems: "center" }}>
        {["All Time", "2024", "2023", "2022"].map((p) => (
          <button key={p} onClick={() => setPeriod(p)} style={{
            background: period === p ? "#3b82f6" : "#1e2d4a",
            border: `1px solid ${period === p ? "#3b82f6" : "#2a3f5f"}`,
            color: period === p ? "#fff" : "#94a3b8",
            padding: "5px 14px", borderRadius: 6, fontSize: 12, cursor: "pointer",
          }}>{p}</button>
        ))}
        <span style={{
          marginLeft: 8,
          background: anyRunning ? "#14532d" : "#1e2d4a",
          color: anyRunning ? "#4ade80" : "#60a5fa",
          fontSize: 11, padding: "3px 10px", borderRadius: 20, fontWeight: 500,
        }}>
          {anyRunning ? "● RUNNING" : "● IDLE"}
        </span>
        <button onClick={runAll} disabled={anyRunning} style={{
          background: anyRunning ? "#1e2d4a" : "#3b82f6",
          color: anyRunning ? "#64748b" : "#fff",
          border: "none", borderRadius: 8, padding: "7px 18px",
          fontSize: 13, fontWeight: 600, cursor: anyRunning ? "not-allowed" : "pointer",
        }}>
          {anyRunning ? "Running…" : "Run all agents"}
        </button>
        <span style={{ marginLeft: "auto", fontSize: 11, color: "#475569" }}>
          Unified ecommerce summary view
        </span>
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: 24, padding: "24px 0" }}>
        <ErrorBoundary>
          <InsightsWorkbench />
        </ErrorBoundary>

        <AgentStatusBar agents={{
          sales:    { run: sales.run,    trigger: sales.trigger,    label: "Sales Analyst" },
          orders:   { run: orders.run,   trigger: orders.trigger,   label: "Orders Monitor" },
          customer: { run: customer.run, trigger: customer.trigger, label: "Customer Insights" },
          marketing:{ run: marketing.run,trigger: marketing.trigger,label: "Acquisition" },
        }} />

        <KPIRow kpis={sales.state?.kpis ?? null} loading={sales.run.status === "running"} />

        <ErrorBoundary>
          <AvalonCharts
            salesData={sales.state}
            customerData={customer.state}
            marketingData={marketing.state}
          />
        </ErrorBoundary>

        <EventFeed entries={allEvents} />
      </div>
    </div>
  )
}
