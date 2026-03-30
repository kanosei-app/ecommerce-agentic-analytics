"use client"

import { useEffect, useMemo, useRef, useState } from "react"
import { useAGUIAgent } from "@/lib/agui"
import type { SalesState } from "@/lib/types"
import TopNav from "./TopNav"
import { SectionTitle } from "./AgentStatusBar"
import { useAuthedFetch } from "@/lib/authedFetch"

type ProductInsight = { answer: string; metrics: unknown } | null

// Deterministic color from product name
const PALETTE = ["#3b82f6","#a855f7","#22c55e","#f97316","#ec4899","#06b6d4","#6366f1","#f59e0b","#ef4444","#14b8a6"]
function colorFor(name: string) {
  let h = 0
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) >>> 0
  return PALETTE[h % PALETTE.length]
}

function ProductAvatar({ title, type }: { title: string; type?: string }) {
  const color = colorFor(title)
  const initials = title.split(" ").slice(0, 2).map(w => w[0]).join("").toUpperCase()
  return (
    <div style={{
      width: 40, height: 40, borderRadius: 8, background: color + "22",
      border: `1.5px solid ${color}55`, display: "flex", flexDirection: "column",
      alignItems: "center", justifyContent: "center", flexShrink: 0,
    }}>
      <span style={{ fontSize: 13, fontWeight: 700, color }}>{initials}</span>
      {type && <span style={{ fontSize: 7, color: color + "aa", marginTop: 1, letterSpacing: 0.3 }}>
        {type.split(" ")[0].toUpperCase().slice(0, 5)}
      </span>}
    </div>
  )
}

function SalesBar({ value, max }: { value: number; max: number }) {
  const pct = max > 0 ? (value / max) * 100 : 0
  return (
    <div style={{ flex: 1, height: 6, background: "#1e2d4a", borderRadius: 3, overflow: "hidden" }}>
      <div style={{ width: `${pct}%`, height: "100%", background: "#3b82f6", borderRadius: 3, transition: "width 0.5s ease" }} />
    </div>
  )
}

export default function ProductsDashboardPage() {
  const sales = useAGUIAgent<SalesState>("sales")
  const boot = useRef(false)
  const [insight, setInsight] = useState<ProductInsight>(null)
  const authedFetch = useAuthedFetch()

  useEffect(() => {
    if (boot.current) return
    boot.current = true
    sales.trigger()
  }, [sales])

  useEffect(() => {
    async function loadInsight() {
      const res = await authedFetch("/api/insights/query", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          source: "sales",
          period: "All Time",
          question: "Provide product summary insights including top products.",
        }),
      })
      const payload = await res.json()
      if (res.ok) setInsight({ answer: payload.answer, metrics: payload.metrics })
    }
    loadInsight()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const topProducts = sales.state?.top_products ?? []
  const maxSales = useMemo(() => Math.max(...topProducts.map(p => p.net_sales), 1), [topProducts])

  const stats = useMemo(() => {
    if (!topProducts.length) return null
    const totalSales = topProducts.reduce((sum, p) => sum + p.net_sales, 0)
    const totalQty = topProducts.reduce((sum, p) => sum + p.net_quantity, 0)
    return { totalSales, totalQty, count: topProducts.length, top: topProducts[0] }
  }, [topProducts])

  return (
    <div style={{ minHeight: "100vh", background: "#0a0e1a", color: "#e2e8f0" }}>
      <TopNav title="Products Dashboard" />
      <div style={{ padding: "24px 32px", display: "flex", flexDirection: "column", gap: 24 }}>

        {/* Header */}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <SectionTitle>Product Performance</SectionTitle>
          <button
            onClick={sales.trigger}
            disabled={sales.run.status === "running"}
            style={{ background: "#3b82f6", color: "#fff", border: "none", borderRadius: 6, padding: "6px 12px", cursor: "pointer" }}
          >
            {sales.run.status === "running" ? "Refreshing..." : "Refresh"}
          </button>
        </div>

        {/* KPI strip */}
        <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 16 }}>
          {[
            { label: "Tracked Products", value: stats ? String(stats.count) : "--" },
            { label: "Net Sales (Top Set)", value: stats ? `$${stats.totalSales.toLocaleString()}` : "--" },
            { label: "Units Sold (Top Set)", value: stats ? stats.totalQty.toLocaleString() : "--" },
            { label: "Top Product", value: stats ? stats.top.product_title : "--", small: true },
          ].map(({ label, value, small }) => (
            <div key={label} style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 16 }}>
              <p style={{ fontSize: 11, color: "#64748b", textTransform: "uppercase" }}>{label}</p>
              <p style={{ fontSize: small ? 13 : 24, fontWeight: 700, marginTop: 4, lineHeight: 1.2 }}>{value}</p>
            </div>
          ))}
        </div>

        {/* Product cards */}
        {topProducts.length === 0 ? (
          <div style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 40, textAlign: "center", color: "#475569" }}>
            {sales.run.status === "running" ? "Loading product data…" : "Run the Sales agent to load products"}
          </div>
        ) : (
          <section style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, overflow: "hidden" }}>
            <div style={{ padding: "12px 16px", background: "#111827", display: "grid", gridTemplateColumns: "44px 1fr 80px 90px 90px 140px", gap: 12, alignItems: "center" }}>
              {["", "Product", "Units", "Net Sales", "Total Sales", "Share"].map((h, i) => (
                <span key={i} style={{ fontSize: 11, color: "#64748b", textTransform: "uppercase", letterSpacing: "0.4px" }}>{h}</span>
              ))}
            </div>
            {topProducts.map((p, i) => {
              // Use index to make key unique even when titles repeat
              const key = `${i}-${p.product_title}`
              const color = colorFor(p.product_title)
              return (
                <div
                  key={key}
                  style={{
                    display: "grid",
                    gridTemplateColumns: "44px 1fr 80px 90px 90px 140px",
                    gap: 12,
                    alignItems: "center",
                    padding: "10px 16px",
                    borderTop: "1px solid #1e293b",
                    transition: "background 0.15s",
                  }}
                  onMouseEnter={e => (e.currentTarget.style.background = "#0d1a2e")}
                  onMouseLeave={e => (e.currentTarget.style.background = "transparent")}
                >
                  <ProductAvatar title={p.product_title} type={p.product_type} />
                  <div>
                    <p style={{ fontSize: 13, fontWeight: 500, color: "#e2e8f0" }}>{p.product_title}</p>
                    {p.product_type && (
                      <p style={{ fontSize: 11, color: "#475569", marginTop: 1 }}>{p.product_type}</p>
                    )}
                  </div>
                  <span style={{ fontSize: 12, color: "#94a3b8" }}>{p.net_quantity.toLocaleString()}</span>
                  <span style={{ fontSize: 13, fontWeight: 600, color }}>${p.net_sales.toLocaleString()}</span>
                  <span style={{ fontSize: 12, color: "#64748b" }}>${p.total_sales.toLocaleString()}</span>
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <SalesBar value={p.net_sales} max={maxSales} />
                    <span style={{ fontSize: 10, color: "#475569", width: 34, textAlign: "right" }}>
                      {maxSales > 0 ? Math.round((p.net_sales / maxSales) * 100) : 0}%
                    </span>
                  </div>
                </div>
              )
            })}
          </section>
        )}

        {/* AI insight */}
        <section style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 18 }}>
          <SectionTitle>AI Summary</SectionTitle>
          <p style={{ color: "#cbd5e1", fontSize: 13, lineHeight: 1.7 }}>
            {insight?.answer ?? "Generating product insights…"}
          </p>
        </section>
      </div>
    </div>
  )
}
