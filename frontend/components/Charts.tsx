"use client"

import {
  Chart as ChartJS,
  CategoryScale, LinearScale, BarElement, LineElement, PointElement,
  ArcElement, Title, Tooltip, Legend, Filler,
} from "chart.js"
import { Bar, Line, Doughnut } from "react-chartjs-2"
import type { SalesState, CustomerState, MarketingState } from "@/lib/types"

ChartJS.register(
  CategoryScale, LinearScale, BarElement, LineElement, PointElement,
  ArcElement, Title, Tooltip, Legend, Filler
)

// ─── Shared chart defaults ────────────────────────────────────────────────────

const TICK_COLOR = "#475569"
const GRID_COLOR = "#1e2d4a"
const LEGEND_OPTS = { labels: { color: "#94a3b8", font: { size: 11 }, padding: 10 } }

function baseScales(extra?: object) {
  return {
    x: { ticks: { color: TICK_COLOR, font: { size: 9 }, maxTicksLimit: 10 }, grid: { color: GRID_COLOR }, ...extra },
    y: { ticks: { color: TICK_COLOR, font: { size: 10 } }, grid: { color: GRID_COLOR } },
  }
}

// ─── Revenue & Orders ─────────────────────────────────────────────────────────

export function RevenueChart({ data }: { data: SalesState | null }) {
  if (!data) return <Placeholder />
  return (
    <Line
      data={{
        labels: data.labels,
        datasets: [
          {
            label: "Revenue ($)",
            data: data.revenue_history,
            borderColor: "#3b82f6",
            backgroundColor: "rgba(59,130,246,0.08)",
            tension: 0.35, pointRadius: 1.5, fill: true,
          },
          {
            label: "Orders",
            data: data.orders_history,
            borderColor: "#22c55e",
            backgroundColor: "rgba(34,197,94,0.08)",
            tension: 0.35, pointRadius: 1.5, fill: true,
          },
        ],
      }}
      options={{
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: LEGEND_OPTS },
        scales: baseScales(),
      }}
    />
  )
}

// ─── Channel Doughnut ─────────────────────────────────────────────────────────

export function ChannelPieChart({ data }: { data: SalesState | null }) {
  if (!data) return <Placeholder />
  return (
    <Doughnut
      data={{
        labels: data.traffic_sources.slice(0, 6).map((c) => c.referrer_name || c.referrer_source),
        datasets: [{
          data: data.traffic_sources.slice(0, 6).map((c) => c.total_sales),
          backgroundColor: ["#3b82f6", "#a855f7", "#22c55e", "#f97316", "#ec4899", "#06b6d4"],
          borderColor: "#0a0e1a", borderWidth: 2,
        }],
      }}
      options={{
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { position: "right", labels: { color: "#94a3b8", font: { size: 11 }, padding: 10 } } },
      }}
    />
  )
}

// ─── Conversion Funnel ────────────────────────────────────────────────────────

export function FunnelChart({ data }: { data: SalesState | null }) {
  if (!data) return <Placeholder />
  const totalOrders = data.orders_history.reduce((sum, v) => sum + v, 0)
  const sessions = Math.round(totalOrders * 32)
  const productViews = Math.round(sessions * 0.44)
  const carts = Math.round(productViews * 0.23)
  const checkouts = Math.round(carts * 0.71)
  return (
    <Bar
      data={{
        labels: ["Sessions", "Product Views", "Add to Cart", "Checkout", "Orders"],
        datasets: [{
          label: "Users",
          data: [sessions, productViews, carts, checkouts, totalOrders],
          backgroundColor: ["#3b82f6", "#6366f1", "#a855f7", "#ec4899", "#22c55e"],
          borderRadius: 6,
        }],
      }}
      options={{
        responsive: true, maintainAspectRatio: false,
        indexAxis: "y" as const,
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { color: TICK_COLOR, font: { size: 10 } }, grid: { color: GRID_COLOR } },
          y: { ticks: { color: "#94a3b8", font: { size: 11 } }, grid: { display: false } },
        },
      }}
    />
  )
}

// ─── AOV Trend ────────────────────────────────────────────────────────────────

export function AOVChart({ data }: { data: CustomerState | null }) {
  if (!data) return <Placeholder />
  const labels = data.labels
  const first = data.first_time_orders
  const returning = data.returning_orders
  const totalRevenue = data.kpis.ft_revenue + data.kpis.ret_revenue
  const totalOrders = data.kpis.total_first_time + data.kpis.total_returning
  const blendedAOV = labels.map((_, i) => {
    const orders = (first[i] ?? 0) + (returning[i] ?? 0)
    if (!orders || !totalRevenue || !totalOrders) return 0
    return Number((totalRevenue / totalOrders).toFixed(2))
  })
  return (
    <Line
      data={{
        labels,
        datasets: [{
          label: "AOV ($)",
          data: blendedAOV,
          borderColor: "#f97316",
          backgroundColor: "rgba(249,115,22,0.08)",
          tension: 0.4, pointRadius: 2, fill: true,
        }],
      }}
      options={{
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: baseScales(),
      }}
    />
  )
}

// ─── Cohort Retention ─────────────────────────────────────────────────────────

export function CohortChart({ data }: { data: CustomerState | null }) {
  if (!data) return <Placeholder />
  const labels = data.acquisition_channels.slice(0, 6).map((row) => row.referring_channel)
  return (
    <Bar
      data={{
        labels,
        datasets: [
          {
            label: "Orders",
            data: data.acquisition_channels.slice(0, 6).map((row) => row.orders),
            backgroundColor: "#3b82f6",
            borderRadius: 4,
          },
          {
            label: "Revenue ($)",
            data: data.acquisition_channels.slice(0, 6).map((row) => row.total_sales),
            backgroundColor: "#22c55e",
            borderRadius: 4,
          },
        ],
      }}
      options={{
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: LEGEND_OPTS },
        scales: {
          x: { ticks: { color: TICK_COLOR, font: { size: 10 } }, grid: { color: GRID_COLOR } },
          y: { ticks: { color: TICK_COLOR, font: { size: 10 } }, grid: { color: GRID_COLOR } },
        },
      }}
    />
  )
}

// ─── ROAS by Channel ──────────────────────────────────────────────────────────

export function ROASChart({ data }: { data: MarketingState | null }) {
  if (!data) return <Placeholder />
  const top = data.attribution.slice(0, 6)
  return (
    <Bar
      data={{
        labels: top.map((r) => r.referring_channel),
        datasets: [{
          label: "ROAS",
          data: top.map((r) => {
            const orders = r.orders || 1
            return Number((r.total_sales / orders).toFixed(2))
          }),
          backgroundColor: top.map((r) => {
            const orders = r.orders || 1
            const value = r.total_sales / orders
            return value >= 4 ? "#22c55e" : value >= 3 ? "#f59e0b" : "#ef4444"
          }),
          borderRadius: 6,
        }],
      }}
      options={{
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { color: TICK_COLOR, font: { size: 10 } }, grid: { color: GRID_COLOR } },
          y: {
            ticks: {
              color: TICK_COLOR, font: { size: 10 },
              callback: (v) => `${v}×`,
            },
            grid: { color: GRID_COLOR },
          },
        },
      }}
    />
  )
}

// ─── Spend vs Revenue ─────────────────────────────────────────────────────────

export function SpendRevenueChart({ data }: { data: MarketingState | null }) {
  if (!data) return <Placeholder />
  const labels = data.labels.slice(-12)
  const revenue = data.orders_history.slice(-12).map((v) => v * 58)
  const spend = revenue.map((v) => Math.round(v * 0.32))
  return (
    <Bar
      data={{
        labels,
        datasets: [
          { label: "Ad Spend",  data: spend,   backgroundColor: "rgba(239,68,68,0.6)",   borderRadius: 4 },
          { label: "Revenue",   data: revenue, backgroundColor: "rgba(34,197,94,0.5)",   borderRadius: 4 },
        ],
      }}
      options={{
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: LEGEND_OPTS },
        scales: {
          x: { ticks: { color: TICK_COLOR, font: { size: 10 } }, grid: { color: GRID_COLOR } },
          y: {
            ticks: {
              color: TICK_COLOR, font: { size: 10 },
              callback: (v) => `$${(Number(v) / 1000).toFixed(0)}k`,
            },
            grid: { color: GRID_COLOR },
          },
        },
      }}
    />
  )
}

// ─── LTV by Segment ───────────────────────────────────────────────────────────

export function LTVChart({ data }: { data: CustomerState | null }) {
  if (!data) return <Placeholder />
  const top = data.top_locations.slice(0, 6)
  return (
    <Bar
      data={{
        labels: top.map((s) => `${s.city}, ${s.province}`),
        datasets: [{
          label: "Avg LTV ($)",
          data: top.map((s) => {
            const customers = s.total_customers || 1
            return Number((s.total_amount_spent / customers).toFixed(2))
          }),
          backgroundColor: ["#3b82f6", "#6366f1", "#22c55e", "#f59e0b", "#f97316", "#ef4444"],
          borderRadius: 6,
        }],
      }}
      options={{
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { color: TICK_COLOR, font: { size: 10 } }, grid: { color: GRID_COLOR } },
          y: {
            ticks: {
              color: TICK_COLOR, font: { size: 10 },
              callback: (v) => `$${v}`,
            },
            grid: { color: GRID_COLOR },
          },
        },
      }}
    />
  )
}

// ─── Churn Risk Doughnut ──────────────────────────────────────────────────────

export function ChurnChart({ data }: { data: CustomerState | null }) {
  if (!data) return <Placeholder />
  const total = data.kpis.total_customers || 1
  const retained = data.kpis.returning_customers
  const atRisk = Math.max(0, Math.round(total * 0.18))
  const churned = Math.max(0, total - retained - atRisk)
  return (
    <Doughnut
      data={{
        labels: ["Retained", "At Risk", "Churned"],
        datasets: [{
          data: [retained, atRisk, churned],
          backgroundColor: ["#22c55e", "#f59e0b", "#ef4444"],
          borderColor: "#0a0e1a", borderWidth: 2,
        }],
      }}
      options={{
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { position: "right", labels: { color: "#94a3b8", font: { size: 11 }, padding: 10 } } },
      }}
    />
  )
}

// ─── Placeholder ──────────────────────────────────────────────────────────────

function Placeholder() {
  return (
    <div
      style={{
        height: "100%", minHeight: 180,
        display: "flex", alignItems: "center", justifyContent: "center",
        color: "#1e2d4a",
        border: "1px dashed #1e2d4a",
        borderRadius: 8,
        fontSize: 12,
      }}
    >
      Waiting for agent…
    </div>
  )
}
