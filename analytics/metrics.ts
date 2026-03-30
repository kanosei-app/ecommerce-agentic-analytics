// Core ecommerce KPI definitions

export interface SalesMetrics {
  date: string;
  gmv: number;           // Gross Merchandise Value
  revenue: number;       // After discounts/refunds
  orders: number;
  aov: number;           // Average Order Value
  conversionRate: number;
  newCustomers: number;
  returningCustomers: number;
}

export interface InventoryMetrics {
  sku: string;
  productName: string;
  stockLevel: number;
  reorderPoint: number;
  daysOfStock: number;   // At current sell-through rate
  status: "ok" | "low" | "critical" | "out_of_stock";
}

export interface CustomerMetrics {
  cohort: string;        // e.g. "2025-01"
  ltv: number;           // Lifetime Value
  retentionD30: number;  // 30-day retention rate
  churnRisk: "low" | "medium" | "high";
  segment: string;       // e.g. "VIP", "At Risk", "New"
}

export interface MarketingMetrics {
  channel: string;       // e.g. "google_ads", "meta", "email"
  spend: number;
  revenue: number;
  roas: number;          // Return on Ad Spend
  cac: number;           // Customer Acquisition Cost
  clicks: number;
  impressions: number;
}

// Compute derived metrics
export function computeROAS(revenue: number, spend: number): number {
  return spend > 0 ? revenue / spend : 0;
}

export function computeAOV(revenue: number, orders: number): number {
  return orders > 0 ? revenue / orders : 0;
}

export function inventoryStatus(stock: number, reorderPoint: number): InventoryMetrics["status"] {
  if (stock === 0) return "out_of_stock";
  if (stock <= reorderPoint * 0.5) return "critical";
  if (stock <= reorderPoint) return "low";
  return "ok";
}
