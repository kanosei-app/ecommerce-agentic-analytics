// ─── AG-UI Event Types ────────────────────────────────────────────────────────

export type AGUIEventType =
  | "RUN_STARTED" | "RUN_FINISHED" | "RUN_ERROR"
  | "STEP_STARTED" | "STEP_FINISHED"
  | "TEXT_MESSAGE_START" | "TEXT_MESSAGE_CONTENT" | "TEXT_MESSAGE_END"
  | "TOOL_CALL_START" | "TOOL_CALL_ARGS" | "TOOL_CALL_END" | "TOOL_CALL_RESULT"
  | "STATE_SNAPSHOT" | "STATE_DELTA" | "CUSTOM"

export interface AGUIEvent {
  type: AGUIEventType
  timestamp?: number
  [key: string]: unknown
}

export type AgentRunStatus = "idle" | "running" | "done" | "error"

export interface ActiveToolCall {
  id: string
  name: string
  args: string
  status: "running" | "done"
}

export interface AgentRunState {
  status: AgentRunStatus
  toolCalls: ActiveToolCall[]
  message: string
  runCount: number
  lastRunAt: Date | null
  events: AGUIEvent[]
}

// ─── Avalon Sunshine domain types ────────────────────────────────────────────

export interface SalesKPIs {
  total_revenue: number
  total_orders: number
  avg_aov: number
  latest_month_revenue: number
  latest_month_orders: number
  latest_month_label: string
  rev_delta_pct: number
  order_delta_pct: number
  total_gross: number
  total_discounts: number
  total_returns: number
  total_shipping: number
  shop_pay_total: number
}

export interface TopProduct {
  product_title: string
  net_quantity: number
  net_sales: number
  total_sales: number
  product_type?: string
  product_vendor?: string
}

export interface TrafficSource {
  referrer_source: string
  referrer_name: string
  orders: number
  total_sales: number
}

export interface SalesState {
  agent: "sales"
  kpis: SalesKPIs
  revenue_history: number[]
  gross_history: number[]
  orders_history: number[]
  aov_history: number[]
  labels: string[]
  top_products: TopProduct[]
  traffic_sources: TrafficSource[]
}

export interface OrdersState {
  agent: "orders"
  labels: string[]
  orders_history: number[]
  aov_history: number[]
  avg_units_history: number[]
  total_returned: number
  avg_units: number
  shop_pay_labels: string[]
  shop_pay_values: number[]
  shop_pay_orders: number[]
}

export interface CustomerKPIs {
  total_first_time: number
  total_returning: number
  retention_rate: number
  ft_revenue: number
  ret_revenue: number
  total_customers: number
  first_time_customers: number
  returning_customers: number
  email_optin_rate: number
}

export interface CustomerLocation {
  province: string
  city: string
  total_customers: number
  total_number_of_orders: number
  total_amount_spent: number
}

export interface CustomerState {
  agent: "customer"
  labels: string[]
  first_time_orders: number[]
  returning_orders: number[]
  kpis: CustomerKPIs
  top_locations: CustomerLocation[]
  acquisition_channels: { referring_channel: string; orders: number; total_sales: number }[]
}

export interface MarketingKPIs {
  total_sessions: number
  total_visitors: number
  total_carts: number
  total_checkouts: number
  total_orders: number
  avg_conversion_pct: number
}

export interface DeviceData {
  ua_form_factor: string
  total_visitors: number
  total_sessions: number
  total_orders_placed: number
  total_conversion: number
  total_bounce_rate: number
}

export interface MarketingState {
  agent: "marketing"
  labels: string[]
  sessions_history: number[]
  carts_history: number[]
  checkouts_history: number[]
  orders_history: number[]
  conversion_pct_history: number[]
  kpis: MarketingKPIs
  referrer_data: { referrer_source: string; referrer_name: string; total_sessions: number; total_orders_placed: number; total_conversion: number; total_bounce_rate: number }[]
  device_data: DeviceData[]
  attribution: { referring_channel: string; referring_category: string; orders: number; total_sales: number }[]
  landing_pages: { page_type: string; page_path: string; total_sessions: number; total_conversion: number; total_orders_placed: number }[]
  searches: { original_query: string; total_searches: number }[]
  searches_none: { original_query: string; total_searches: number }[]
  funnel: number[]
  funnel_labels: string[]
}

// ─── UCO Gear domain types ────────────────────────────────────────────────────

export interface UCOKPIs {
  total_revenue: number
  total_campaigns: number
  total_recipients: number
  total_orders: number
  avg_open_rate: number
  avg_click_rate: number
  avg_order_rate: number
  total_unsubscribes: number
}

export interface UCOCampaign {
  "Campaign Name": string
  Subject: string
  Date: string
  "Total Recipients": number
  "Open Rate": number
  "Click Rate": number
  "Placed Order Rate": number
  Revenue: number
  "Unique Placed Order": number
  Unsubscribes: number
  Bounces: number
  "Campaign Type": string
}

export interface UCOTimelineEntry {
  Date: string
  "Campaign Name": string
  "Open Rate": number
  "Click Rate": number
  Revenue: number
  "Unique Placed Order": number
  "Total Recipients": number
  "Campaign Type": string
}

export interface UCOByType {
  "Campaign Type": string
  total_revenue: number
  campaign_count: number
  avg_open_rate: number
  avg_click_rate: number
}

export interface UCOByDay {
  Weekday: string
  avg_open_rate: number
  avg_click_rate: number
  total_revenue: number
  count: number
}

export interface UCOCampaignsState {
  agent: "uco_campaigns"
  kpis: UCOKPIs
  top_revenue: UCOCampaign[]
  timeline: UCOTimelineEntry[]
  by_type: UCOByType[]
  by_day: UCOByDay[]
  campaign_table: UCOCampaign[]
}
