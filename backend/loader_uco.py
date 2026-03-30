"""UCO Gear Klaviyo email campaign data loader."""

import json
import re
from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).parent.parent / "data" / "uco-gear"


def _pct(v):
    """Convert '40.34%' → 0.4034 or float → float."""
    if isinstance(v, str):
        return float(v.strip("%")) / 100
    return float(v) if pd.notna(v) else 0.0


def load_campaigns() -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "campaigns.csv")
    df.columns = [c.strip() for c in df.columns]
    df["Send Time"] = pd.to_datetime(df["Send Time"], errors="coerce")
    df["Date"] = df["Send Time"].dt.strftime("%Y-%m-%d")
    df["Open Rate"]      = df["Open Rate"].apply(_pct)
    df["Click Rate"]     = df["Click Rate"].apply(_pct)
    df["Bounce Rate"]    = df["Bounce Rate"].apply(_pct)
    df["Spam Complaints Rate"] = df["Spam Complaints Rate"].apply(_pct)
    df["Placed Order Rate"]    = df["Placed Order Rate"].apply(_pct)
    df["Revenue"] = pd.to_numeric(df["Revenue"], errors="coerce").fillna(0)
    df["Total Recipients"] = pd.to_numeric(df["Total Recipients"], errors="coerce").fillna(0)
    df["Unique Placed Order"] = pd.to_numeric(df["Unique Placed Order"], errors="coerce").fillna(0)
    df["Unique Opens"] = pd.to_numeric(df["Unique Opens"], errors="coerce").fillna(0)
    df["Unique Clicks"] = pd.to_numeric(df["Unique Clicks"], errors="coerce").fillna(0)
    df["Unsubscribes"] = pd.to_numeric(df["Unsubscribes"], errors="coerce").fillna(0)
    df["Bounces"] = pd.to_numeric(df["Bounces"], errors="coerce").fillna(0)

    # Tag campaign type
    def _campaign_type(name: str) -> str:
        n = str(name).lower()
        if any(k in n for k in ["promo", "off", "free", "buy 2", "sale", "save", "discount"]):
            return "Promotional"
        if any(k in n for k in ["launch", "teaser", "drop", "sneak peek", "faq"]):
            return "Product Launch"
        if any(k in n for k in ["blog", "recipe", "story", "journey", "guide"]):
            return "Content"
        return "Newsletter"

    df["Campaign Type"] = df["Campaign Name"].apply(_campaign_type)
    return df.sort_values("Send Time")


def load_image_analyses() -> dict:
    analyses = {}
    img_dir = DATA_DIR / "image-analysis-extract"
    if img_dir.exists():
        for f in img_dir.glob("*.json"):
            try:
                data = json.loads(f.read_text())
                cid = data.get("campaign_id", f.stem)
                analyses[cid] = data.get("analysis", {})
            except Exception:
                pass
    return analyses


def compute_uco_metrics(df: pd.DataFrame, analyses: dict) -> dict:
    # Aggregate KPIs
    total_revenue   = round(float(df["Revenue"].sum()), 2)
    total_campaigns = int(len(df))
    total_recipients = int(df["Total Recipients"].sum())
    total_orders    = int(df["Unique Placed Order"].sum())
    avg_open_rate   = round(float(df["Open Rate"].mean()) * 100, 2)
    avg_click_rate  = round(float(df["Click Rate"].mean()) * 100, 2)
    avg_order_rate  = round(float(df["Placed Order Rate"].mean()) * 100, 3)
    total_unsubscribes = int(df["Unsubscribes"].sum())

    # Revenue per campaign (bar chart)
    top_revenue = (
        df[df["Revenue"] > 0]
        .sort_values("Revenue", ascending=False)
        .head(15)
        [["Campaign Name", "Revenue", "Open Rate", "Click Rate", "Campaign Type", "Date"]]
        .to_dict("records")
    )

    # Open rate + click rate over time (chronological, exclude micro-lists < 1000)
    timeline = (
        df[df["Total Recipients"] >= 1000]
        .sort_values("Send Time")
        [["Date", "Campaign Name", "Open Rate", "Click Rate", "Revenue",
          "Unique Placed Order", "Total Recipients", "Campaign Type"]]
        .to_dict("records")
    )

    # Revenue by campaign type
    by_type = (
        df.groupby("Campaign Type")
        .agg(total_revenue=("Revenue", "sum"),
             campaign_count=("Campaign Name", "count"),
             avg_open_rate=("Open Rate", "mean"),
             avg_click_rate=("Click Rate", "mean"))
        .reset_index()
        .sort_values("total_revenue", ascending=False)
        .to_dict("records")
    )

    # Day-of-week analysis
    df["Weekday"] = df["Send Time"].dt.day_name()
    day_order = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
    by_day = (
        df[df["Total Recipients"] >= 1000]
        .groupby("Weekday")
        .agg(avg_open_rate=("Open Rate", "mean"),
             avg_click_rate=("Click Rate", "mean"),
             total_revenue=("Revenue", "sum"),
             count=("Campaign Name", "count"))
        .reindex(day_order)
        .fillna(0)
        .reset_index()
        .to_dict("records")
    )

    # Full campaign table (for table display)
    campaign_table = (
        df[["Campaign Name", "Subject", "Date", "Total Recipients",
            "Open Rate", "Click Rate", "Placed Order Rate", "Revenue",
            "Unique Placed Order", "Unsubscribes", "Bounces", "Campaign Type"]]
        .sort_values("Revenue", ascending=False)
        .to_dict("records")
    )

    # Convert rates to percentage for display
    for row in campaign_table:
        row["Open Rate"]    = round(row["Open Rate"] * 100, 2)
        row["Click Rate"]   = round(row["Click Rate"] * 100, 2)
        row["Placed Order Rate"] = round(row["Placed Order Rate"] * 100, 3)

    for row in top_revenue:
        row["Open Rate"]  = round(row["Open Rate"] * 100, 2)
        row["Click Rate"] = round(row["Click Rate"] * 100, 2)

    for row in timeline:
        row["Open Rate"]  = round(row["Open Rate"] * 100, 2)
        row["Click Rate"] = round(row["Click Rate"] * 100, 2)

    for row in by_type:
        row["avg_open_rate"]  = round(row["avg_open_rate"] * 100, 2)
        row["avg_click_rate"] = round(row["avg_click_rate"] * 100, 2)

    for row in by_day:
        row["avg_open_rate"]  = round(row["avg_open_rate"] * 100, 2)
        row["avg_click_rate"] = round(row["avg_click_rate"] * 100, 2)

    return dict(
        kpis=dict(
            total_revenue=total_revenue,
            total_campaigns=total_campaigns,
            total_recipients=total_recipients,
            total_orders=total_orders,
            avg_open_rate=avg_open_rate,
            avg_click_rate=avg_click_rate,
            avg_order_rate=avg_order_rate,
            total_unsubscribes=total_unsubscribes,
        ),
        top_revenue=top_revenue,
        timeline=timeline,
        by_type=by_type,
        by_day=by_day,
        campaign_table=campaign_table,
    )


# ─── Singleton ────────────────────────────────────────────────────────────────

_df       = load_campaigns()
_analyses = load_image_analyses()
UCO       = compute_uco_metrics(_df, _analyses)
