"use client"

import type { SalesState, CustomerState, MarketingState } from "@/lib/types"
import { SectionTitle } from "./AgentStatusBar"
import {
  RevenueChart, ChannelPieChart, FunnelChart,
  AOVChart, CohortChart, ROASChart, SpendRevenueChart,
  LTVChart, ChurnChart,
} from "./Charts"

function ChartCard({
  title, sub, height = 220, children,
}: {
  title: string; sub?: string; height?: number; children: React.ReactNode
}) {
  return (
    <div
      style={{
        background: "#0f1629", border: "1px solid #1e2d4a",
        borderRadius: 12, padding: 20,
      }}
    >
      <p style={{
        fontSize: 13, fontWeight: 600, color: "#94a3b8",
        textTransform: "uppercase", letterSpacing: "0.4px", marginBottom: 4,
      }}>
        {title}
      </p>
      {sub && <p style={{ fontSize: 11, color: "#475569", marginBottom: 14 }}>{sub}</p>}
      <div style={{ position: "relative", height }}>{children}</div>
    </div>
  )
}

function Grid2({ children }: { children: React.ReactNode }) {
  return <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 20 }}>{children}</div>
}

function Grid3({ children }: { children: React.ReactNode }) {
  return <div style={{ display: "grid", gridTemplateColumns: "repeat(3,1fr)", gap: 20 }}>{children}</div>
}

function Grid2Equal({ children }: { children: React.ReactNode }) {
  return <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>{children}</div>
}

interface Props {
  salesData:     SalesState | null
  customerData:  CustomerState | null
  marketingData: MarketingState | null
}

export default function ChartSection({ salesData, customerData, marketingData }: Props) {
  return (
    <>
      {/* Sales trends */}
      <section style={{ padding: "0 32px" }}>
        <SectionTitle>Sales Trends</SectionTitle>
        <Grid2>
          <ChartCard title="Revenue & Orders" sub="Daily GMV vs order volume — 30 day view">
            <RevenueChart data={salesData} />
          </ChartCard>
          <ChartCard title="Revenue by Channel" sub="Organic, paid, email, direct, social">
            <ChannelPieChart data={salesData} />
          </ChartCard>
        </Grid2>
      </section>

      {/* Conversion & customer */}
      <section style={{ padding: "0 32px" }}>
        <SectionTitle>Conversion & Customer</SectionTitle>
        <Grid3>
          <ChartCard title="Conversion Funnel" sub="Sessions → PDP → Cart → Checkout → Order" height={200}>
            <FunnelChart data={salesData} />
          </ChartCard>
          <ChartCard title="AOV Trend" sub="Average order value — 30 days" height={200}>
            <AOVChart data={customerData} />
          </ChartCard>
          <ChartCard title="Cohort Retention" sub="% retained at D7 / D30 / D90" height={200}>
            <CohortChart data={customerData} />
          </ChartCard>
        </Grid3>
      </section>

      {/* Marketing */}
      <section style={{ padding: "0 32px" }}>
        <SectionTitle>Marketing Performance</SectionTitle>
        <Grid2Equal>
          <ChartCard title="ROAS by Channel" sub="Return on ad spend — green ≥4×, amber ≥3×, red <3×" height={200}>
            <ROASChart data={marketingData} />
          </ChartCard>
          <ChartCard title="Spend vs Revenue" sub="Paid channel weekly comparison" height={200}>
            <SpendRevenueChart data={marketingData} />
          </ChartCard>
        </Grid2Equal>
      </section>

      {/* Customer intelligence */}
      <section style={{ padding: "0 32px" }}>
        <SectionTitle>Customer Intelligence</SectionTitle>
        <Grid2Equal>
          <ChartCard title="Customer LTV by Segment" sub="VIP / Active / At Risk / Churned" height={200}>
            <LTVChart data={customerData} />
          </ChartCard>
          <ChartCard title="Churn Risk Distribution" sub="Model-scored customer base" height={200}>
            <ChurnChart data={customerData} />
          </ChartCard>
        </Grid2Equal>
      </section>
    </>
  )
}
