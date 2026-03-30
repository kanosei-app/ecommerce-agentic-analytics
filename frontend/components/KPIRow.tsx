"use client"

import type { SalesKPIs } from "@/lib/types"
import { SectionTitle } from "./AgentStatusBar"

interface KPICardProps {
  label: string
  value: string
  delta?: string
  sub?: string
  accent: string
  loading?: boolean
}

function KPICard({ label, value, delta, sub, accent, loading }: KPICardProps) {
  return (
    <div
      style={{
        background: "#0f1629",
        border: "1px solid #1e2d4a",
        borderRadius: 12,
        padding: "18px 20px",
        position: "relative",
        overflow: "hidden",
        opacity: loading ? 0.5 : 1,
        transition: "opacity 0.3s",
      }}
    >
      <div
        style={{
          position: "absolute", top: 0, left: 0, right: 0, height: 2,
          background: accent,
        }}
      />
      <p style={{ fontSize: 10, color: "#64748b", textTransform: "uppercase", letterSpacing: "0.5px", marginBottom: 8 }}>
        {label}
      </p>
      <p style={{ fontSize: 26, fontWeight: 700, marginBottom: 6, fontVariantNumeric: "tabular-nums" }}>
        {loading ? "—" : value}
      </p>
      {delta && (
        <p style={{ fontSize: 12, color: delta.startsWith("▲") ? "#22c55e" : "#ef4444" }}>{delta}</p>
      )}
      {sub && (
        <p style={{ fontSize: 11, color: "#475569", marginTop: 2 }}>{sub}</p>
      )}
    </div>
  )
}

interface Props {
  kpis: SalesKPIs | null
  loading: boolean
}

export default function KPIRow({ kpis, loading }: Props) {
  const fmt = (n: number) => n.toLocaleString("en-US")

  return (
    <section style={{ padding: "0 32px" }}>
      <SectionTitle>Key Metrics</SectionTitle>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(5,1fr)", gap: 16 }}>
        <KPICard
          label="Total Revenue"
          value={kpis ? `$${fmt(Math.round(kpis.total_revenue))}` : "—"}
          delta={kpis ? `${kpis.rev_delta_pct >= 0 ? "▲" : "▼"} ${Math.abs(kpis.rev_delta_pct).toFixed(1)}% vs prior month` : undefined}
          sub={kpis ? `${kpis.latest_month_label}: $${fmt(Math.round(kpis.latest_month_revenue))}` : undefined}
          accent="#3b82f6"
          loading={loading}
        />
        <KPICard
          label="Orders"
          value={kpis ? fmt(kpis.total_orders) : "—"}
          delta={kpis ? `${kpis.order_delta_pct >= 0 ? "▲" : "▼"} ${Math.abs(kpis.order_delta_pct).toFixed(1)}% vs prior month` : undefined}
          sub={kpis ? `${kpis.latest_month_orders} in latest month` : undefined}
          accent="#22c55e"
          loading={loading}
        />
        <KPICard
          label="Average AOV"
          value={kpis ? `$${kpis.avg_aov.toFixed(2)}` : "—"}
          delta={kpis ? `Shop Pay GMV: $${fmt(Math.round(kpis.shop_pay_total))}` : undefined}
          sub={kpis ? `Gross: $${fmt(Math.round(kpis.total_gross))}` : undefined}
          accent="#a855f7"
          loading={loading}
        />
        <KPICard
          label="Discounts"
          value={kpis ? `$${fmt(Math.round(kpis.total_discounts))}` : "—"}
          delta={kpis ? "Includes all order-level discounts" : undefined}
          sub={kpis ? `Shipping: $${fmt(Math.round(kpis.total_shipping))}` : undefined}
          accent="#f97316"
          loading={loading}
        />
        <KPICard
          label="Returns"
          value={kpis ? `$${fmt(Math.round(kpis.total_returns))}` : "—"}
          delta={kpis ? "Net impact from returned items" : undefined}
          sub={kpis ? `Across ${fmt(kpis.total_orders)} orders` : undefined}
          accent="#ec4899"
          loading={loading}
        />
      </div>
    </section>
  )
}
