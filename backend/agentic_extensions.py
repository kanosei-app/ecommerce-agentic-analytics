import asyncio
import io
import os
import re
import smtplib
import time
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import httpx
import pandas as pd

from loader import SALES, ORDERS, CUSTOMERS, MARKETING
from mongo_store import (
    log_query,
    mongo_enabled,
    storage_status as mongo_storage_status,
    store_dataframe,
    store_file_bytes,
    store_json_snapshot,
    sync_local_csv_files,
    upsert_email_job,
)


_DATASET_TTL = int(os.getenv("DATASET_TTL_SECONDS", "86400"))

# Values are (ingested_at_timestamp, data) tuples for TTL eviction.
UPLOADED_DATASETS: dict[str, tuple[float, "pd.DataFrame"]] = {}
ANALYTICS_DATASETS: dict[str, tuple[float, dict[str, Any]]] = {}
EMAIL_JOBS: dict[str, "EmailInsightJob"] = {}


def _evict_stale_datasets() -> int:
    """Remove datasets older than DATASET_TTL_SECONDS. Returns number evicted."""
    cutoff = time.time() - _DATASET_TTL
    stale = [k for k, (ts, _) in list(UPLOADED_DATASETS.items()) if ts < cutoff]
    for k in stale:
        del UPLOADED_DATASETS[k]
        ANALYTICS_DATASETS.pop(k, None)
    return len(stale)


def _ds_set(key: str, df: "pd.DataFrame", analytics: dict[str, Any]) -> None:
    _evict_stale_datasets()
    now = time.time()
    UPLOADED_DATASETS[key] = (now, df)
    ANALYTICS_DATASETS[key] = (now, analytics)


def _ds_get_df(key: str) -> "pd.DataFrame | None":
    entry = UPLOADED_DATASETS.get(key)
    return entry[1] if entry else None


def _ds_get_analytics(key: str) -> "dict[str, Any] | None":
    entry = ANALYTICS_DATASETS.get(key)
    return entry[1] if entry else None


SALES_REVENUE_KEYS = ["revenue", "net_sales", "gross_sales", "sales", "gmv", "amount"]
SALES_ORDER_KEYS = ["orders", "order_count", "total_orders"]
SALES_AOV_KEYS = ["aov", "average_order_value", "avg_order_value"]
MARKETING_SESSION_KEYS = ["sessions", "total_sessions"]
MARKETING_VISITOR_KEYS = ["visitors", "total_visitors", "users"]
MARKETING_CLICK_KEYS = ["clicks", "total_clicks"]
MARKETING_SPEND_KEYS = ["spend", "ad_spend", "cost"]
MARKETING_ORDER_KEYS = ["orders", "total_orders", "orders_placed", "conversions"]
PRODUCT_NAME_KEYS = ["product", "product_name", "product_title", "title", "sku", "handle"]
PRODUCT_PRICE_KEYS = ["price", "unit_price", "compare_at_price", "cost", "amount"]
PRODUCT_STOCK_KEYS = ["inventory", "inventory_quantity", "stock", "quantity", "available"]


def _norm(col: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", col.strip().lower()).strip("_")


def _rename_cols(df: pd.DataFrame) -> pd.DataFrame:
    renamed = df.copy()
    renamed.columns = [_norm(c) for c in renamed.columns]
    return renamed


def _read_csv_bytes(raw: bytes) -> pd.DataFrame:
    for encoding in ("utf-8", "utf-8-sig", "cp1252", "latin1"):
        try:
            return pd.read_csv(io.BytesIO(raw), encoding=encoding)
        except Exception:
            continue
    # Final attempt: let pandas infer using python engine.
    return pd.read_csv(io.BytesIO(raw), engine="python")


def _pick_col(columns: list[str], candidates: list[str]) -> str | None:
    col_set = set(columns)
    for c in candidates:
        if c in col_set:
            return c
    return None


def _extract_month_labels(df: pd.DataFrame) -> list[str]:
    cols = df.columns.tolist()
    date_col = _pick_col(cols, ["month", "date", "order_date", "created_at", "timestamp"])
    if not date_col:
        return []
    parsed = pd.to_datetime(df[date_col], errors="coerce")
    labels = parsed.dt.to_period("M").astype(str).dropna().unique().tolist()
    return sorted(labels)


def _series_sum(df: pd.DataFrame, col: str | None) -> float:
    if not col:
        return 0.0
    s = pd.to_numeric(df[col], errors="coerce").fillna(0)
    return float(s.sum())


def _series_mean(df: pd.DataFrame, col: str | None) -> float:
    if not col:
        return 0.0
    s = pd.to_numeric(df[col], errors="coerce").dropna()
    if s.empty:
        return 0.0
    return float(s.mean())


def _classify_frame(df: pd.DataFrame) -> str:
    cols = set(df.columns.tolist())
    sales_hits = len(cols.intersection(set(SALES_REVENUE_KEYS + SALES_ORDER_KEYS + SALES_AOV_KEYS)))
    marketing_hits = len(cols.intersection(set(MARKETING_SESSION_KEYS + MARKETING_VISITOR_KEYS + MARKETING_CLICK_KEYS + MARKETING_SPEND_KEYS)))
    product_hits = len(cols.intersection(set(PRODUCT_NAME_KEYS + PRODUCT_PRICE_KEYS + PRODUCT_STOCK_KEYS)))
    if sales_hits == 0 and marketing_hits == 0 and product_hits == 0:
        return "unknown"
    if product_hits >= sales_hits and product_hits >= marketing_hits:
        return "products"
    return "sales" if sales_hits >= marketing_hits else "marketing"


def _resolve_kind(df: pd.DataFrame, hint: str) -> str:
    if hint in {"sales", "marketing", "products"}:
        return hint
    return _classify_frame(df)


def _compute_sales_analytics(df: pd.DataFrame) -> dict[str, Any]:
    cols = df.columns.tolist()
    revenue_col = _pick_col(cols, SALES_REVENUE_KEYS)
    orders_col = _pick_col(cols, SALES_ORDER_KEYS)
    aov_col = _pick_col(cols, SALES_AOV_KEYS)

    total_revenue = _series_sum(df, revenue_col)
    total_orders = int(_series_sum(df, orders_col))
    avg_aov = _series_mean(df, aov_col) if aov_col else (total_revenue / max(total_orders, 1))
    labels = _extract_month_labels(df)

    revenue_by_month: list[float] = []
    orders_by_month: list[int] = []
    if labels:
        date_col = _pick_col(cols, ["month", "date", "order_date", "created_at", "timestamp"])
        parsed = pd.to_datetime(df[date_col], errors="coerce")
        temp = df.copy()
        temp["_month"] = parsed.dt.to_period("M").astype(str)
        if revenue_col:
            rev_map = temp.groupby("_month")[revenue_col].sum().to_dict()
            revenue_by_month = [round(float(rev_map.get(m, 0.0)), 2) for m in labels]
        if orders_col:
            ord_map = temp.groupby("_month")[orders_col].sum().to_dict()
            orders_by_month = [int(ord_map.get(m, 0)) for m in labels]

    product_col = _pick_col(cols, ["product_title", "product_name", "sku", "item", "product"])
    top_products: list[dict[str, Any]] = []
    if product_col and revenue_col:
        grouped = (
            df.groupby(product_col)[revenue_col]
            .sum()
            .sort_values(ascending=False)
            .head(10)
            .reset_index()
        )
        top_products = [
            {"product": str(row[product_col]), "revenue": round(float(row[revenue_col]), 2)}
            for _, row in grouped.iterrows()
        ]

    return {
        "kpis": {
            "total_revenue": round(total_revenue, 2),
            "total_orders": total_orders,
            "avg_aov": round(float(avg_aov), 2),
        },
        "labels": labels,
        "revenue_history": revenue_by_month,
        "orders_history": orders_by_month,
        "top_products": top_products,
        "row_count": int(df.shape[0]),
        "column_count": int(df.shape[1]),
    }


def _compute_marketing_analytics(df: pd.DataFrame) -> dict[str, Any]:
    cols = df.columns.tolist()
    sessions_col = _pick_col(cols, MARKETING_SESSION_KEYS)
    visitors_col = _pick_col(cols, MARKETING_VISITOR_KEYS)
    clicks_col = _pick_col(cols, MARKETING_CLICK_KEYS)
    spend_col = _pick_col(cols, MARKETING_SPEND_KEYS)
    orders_col = _pick_col(cols, MARKETING_ORDER_KEYS)
    channel_col = _pick_col(cols, ["channel", "referring_channel", "source", "campaign", "utm_source"])

    total_sessions = int(_series_sum(df, sessions_col))
    total_visitors = int(_series_sum(df, visitors_col))
    total_clicks = int(_series_sum(df, clicks_col))
    total_spend = _series_sum(df, spend_col)
    total_orders = int(_series_sum(df, orders_col))
    conversion_pct = round((total_orders / max(total_sessions, 1)) * 100, 2)
    ctr_pct = round((total_clicks / max(total_sessions, 1)) * 100, 2)

    labels = _extract_month_labels(df)
    sessions_history: list[int] = []
    orders_history: list[int] = []
    if labels:
        date_col = _pick_col(cols, ["month", "date", "event_date", "created_at", "timestamp"])
        parsed = pd.to_datetime(df[date_col], errors="coerce")
        temp = df.copy()
        temp["_month"] = parsed.dt.to_period("M").astype(str)
        if sessions_col:
            ses_map = temp.groupby("_month")[sessions_col].sum().to_dict()
            sessions_history = [int(ses_map.get(m, 0)) for m in labels]
        if orders_col:
            ord_map = temp.groupby("_month")[orders_col].sum().to_dict()
            orders_history = [int(ord_map.get(m, 0)) for m in labels]

    by_channel: list[dict[str, Any]] = []
    if channel_col:
        grouped = (
            df.groupby(channel_col)
            .agg(
                sessions=(sessions_col, "sum") if sessions_col else (channel_col, "count"),
                orders=(orders_col, "sum") if orders_col else (channel_col, "count"),
                spend=(spend_col, "sum") if spend_col else (channel_col, "count"),
            )
            .sort_values("orders", ascending=False)
            .head(10)
            .reset_index()
        )
        by_channel = [
            {
                "channel": str(row[channel_col]),
                "sessions": int(row["sessions"]) if "sessions" in grouped.columns else 0,
                "orders": int(row["orders"]) if "orders" in grouped.columns else 0,
                "spend": round(float(row["spend"]), 2) if "spend" in grouped.columns else 0.0,
            }
            for _, row in grouped.iterrows()
        ]

    return {
        "kpis": {
            "total_sessions": total_sessions,
            "total_visitors": total_visitors,
            "total_clicks": total_clicks,
            "total_orders": total_orders,
            "total_spend": round(total_spend, 2),
            "conversion_pct": conversion_pct,
            "ctr_pct": ctr_pct,
        },
        "labels": labels,
        "sessions_history": sessions_history,
        "orders_history": orders_history,
        "by_channel": by_channel,
        "row_count": int(df.shape[0]),
        "column_count": int(df.shape[1]),
    }


def _compute_product_analytics(df: pd.DataFrame) -> dict[str, Any]:
    cols = df.columns.tolist()
    name_col = _pick_col(cols, PRODUCT_NAME_KEYS)
    price_col = _pick_col(cols, PRODUCT_PRICE_KEYS)
    stock_col = _pick_col(cols, PRODUCT_STOCK_KEYS)

    total_products = int(df[name_col].nunique()) if name_col else int(df.shape[0])
    avg_price = _series_mean(df, price_col)
    total_stock = int(_series_sum(df, stock_col)) if stock_col else 0

    top_value: list[dict[str, Any]] = []
    if name_col and price_col:
        temp = df.copy()
        temp["_price"] = pd.to_numeric(temp[price_col], errors="coerce").fillna(0)
        if stock_col:
            temp["_stock"] = pd.to_numeric(temp[stock_col], errors="coerce").fillna(1)
            temp["_value"] = temp["_price"] * temp["_stock"]
        else:
            temp["_value"] = temp["_price"]
        grouped = temp.groupby(name_col)["_value"].sum().sort_values(ascending=False).head(10)
        top_value = [{"product": str(k), "value": round(float(v), 2)} for k, v in grouped.items()]

    return {
        "kpis": {
            "total_products": total_products,
            "avg_price": round(avg_price, 2),
            "total_stock": total_stock,
        },
        "top_value_products": top_value,
        "row_count": int(df.shape[0]),
        "column_count": int(df.shape[1]),
    }


def _compute_comprehensive_analytics(
    source: str, sales_df: pd.DataFrame, marketing_df: pd.DataFrame, products_df: pd.DataFrame
) -> dict[str, Any]:
    sales_analytics = _compute_sales_analytics(sales_df) if not sales_df.empty else {}
    marketing_analytics = _compute_marketing_analytics(marketing_df) if not marketing_df.empty else {}
    products_analytics = _compute_product_analytics(products_df) if not products_df.empty else {}
    return {
        "source": source,
        "sales": sales_analytics,
        "marketing": marketing_analytics,
        "products": products_analytics,
        "coverage": {
            "sales_detected": not sales_df.empty,
            "marketing_detected": not marketing_df.empty,
            "products_detected": not products_df.empty,
        },
    }


def _json_safe(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_safe(v) for v in obj]
    if pd.isna(obj):  # handles nan/nat
        return None
    return obj


def _sales_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "month": SALES["labels"],
            "revenue": SALES["revenue_history"],
            "orders": SALES["orders_history"],
            "aov": SALES["aov_history"],
        }
    )


def _match_period(df: pd.DataFrame, period: str | None) -> pd.DataFrame:
    if df.empty or not period or period == "All Time":
        return df
    if re.fullmatch(r"\d{4}", period):
        return df[df["month"].astype(str).str.startswith(period)]
    return df


def _insight_from_sales(question: str, period: str | None) -> dict[str, Any]:
    q = question.lower()
    sdf = _match_period(_sales_frame(), period)
    if sdf.empty:
        return {"answer": "No matching sales data for that period.", "metrics": {}}

    total_revenue = float(sdf["revenue"].sum())
    total_orders = int(sdf["orders"].sum())
    avg_aov = float((sdf["revenue"].sum() / max(total_orders, 1)))
    peak_idx = int(sdf["revenue"].idxmax())
    peak_month = str(sdf.loc[peak_idx, "month"])
    peak_revenue = float(sdf.loc[peak_idx, "revenue"])

    if any(k in q for k in ["revenue", "sales", "gmv"]):
        answer = (
            f"Revenue is ${total_revenue:,.2f} across {total_orders:,} orders"
            f" for {period or 'All Time'}. Peak month is {peak_month}"
            f" at ${peak_revenue:,.2f}."
        )
    elif any(k in q for k in ["order", "volume"]):
        answer = (
            f"Order volume is {total_orders:,} for {period or 'All Time'},"
            f" with average order value ${avg_aov:,.2f}."
        )
    elif any(k in q for k in ["aov", "average order value"]):
        answer = f"Average order value is ${avg_aov:,.2f} for {period or 'All Time'}."
    elif any(k in q for k in ["customer", "retention"]):
        ck = CUSTOMERS["kpis"]
        answer = (
            f"Customer retention is {ck['retention_rate']}%."
            f" Returning customers: {ck['returning_customers']:,},"
            f" first-time customers: {ck['first_time_customers']:,}."
        )
    elif any(k in q for k in ["marketing", "conversion", "channel"]):
        mk = MARKETING["kpis"]
        top_channel = MARKETING["attribution"][0]["referring_channel"] if MARKETING["attribution"] else "N/A"
        answer = (
            f"Average conversion is {mk['avg_conversion_pct']:.2f}% with {mk['total_sessions']:,} sessions."
            f" Top channel by attributed sales: {top_channel}."
        )
    else:
        answer = (
            f"For {period or 'All Time'}: revenue ${total_revenue:,.2f}, orders {total_orders:,},"
            f" AOV ${avg_aov:,.2f}. Ask about revenue, orders, AOV, retention, or conversion for deeper insight."
        )

    return {
        "answer": answer,
        "metrics": {
            "period": period or "All Time",
            "total_revenue": round(total_revenue, 2),
            "total_orders": total_orders,
            "avg_aov": round(avg_aov, 2),
            "peak_month": peak_month,
            "peak_month_revenue": round(peak_revenue, 2),
        },
    }


def insight_query(question: str, period: str | None, source: str | None) -> dict[str, Any]:
    picked_source = source or "sales"
    if picked_source == "sales":
        res = _insight_from_sales(question, period)
        payload = {"source": "sales", **res}
        log_query(question, period, picked_source, payload)
        return payload

    comp = _ds_get_analytics(picked_source)
    if comp is not None:
        sales = comp.get("sales", {})
        marketing = comp.get("marketing", {})
        products = comp.get("products", {})
        q = question.lower()
        if any(k in q for k in ["product", "sku", "inventory", "stock", "catalog"]):
            pk = products.get("kpis", {})
            answer = (
                f"Product overview for '{picked_source}': {pk.get('total_products', 0):,} products, "
                f"average price ${pk.get('avg_price', 0):,.2f}, total stock {pk.get('total_stock', 0):,}."
            )
        elif any(k in q for k in ["marketing", "campaign", "traffic", "session", "channel"]):
            mk = marketing.get("kpis", {})
            answer = (
                f"Marketing overview for '{picked_source}': {mk.get('total_sessions', 0):,} sessions, "
                f"{mk.get('total_orders', 0):,} attributed orders, {mk.get('conversion_pct', 0)}% conversion."
            )
        elif any(k in q for k in ["sales", "revenue", "aov", "order"]):
            sk = sales.get("kpis", {})
            answer = (
                f"Sales overview for '{picked_source}': ${sk.get('total_revenue', 0):,.2f} revenue, "
                f"{sk.get('total_orders', 0):,} orders, AOV ${sk.get('avg_aov', 0):,.2f}."
            )
        else:
            sk = sales.get("kpis", {})
            mk = marketing.get("kpis", {})
            answer = (
                f"Comprehensive analytics for '{picked_source}': "
                f"Sales ${sk.get('total_revenue', 0):,.2f} from {sk.get('total_orders', 0):,} orders; "
                f"Marketing {mk.get('total_sessions', 0):,} sessions with {mk.get('conversion_pct', 0)}% conversion."
            )

        payload = {
            "source": picked_source,
            "answer": answer,
            "metrics": comp,
        }
        log_query(question, period, picked_source, payload)
        return payload

    df = _ds_get_df(picked_source)
    if df is not None:
        rows, cols = df.shape
        numeric_cols = df.select_dtypes(include="number").columns.tolist()
        summary: dict[str, Any] = {"rows": int(rows), "columns": int(cols), "numeric_columns": numeric_cols}
        for col in numeric_cols[:5]:
            series = df[col].dropna()
            if series.empty:
                continue
            summary[col] = {
                "sum": float(series.sum()),
                "mean": float(series.mean()),
                "min": float(series.min()),
                "max": float(series.max()),
            }

        payload = {
            "source": picked_source,
            "answer": (
                f"Dataset '{picked_source}' has {rows:,} rows and {cols} columns."
                f" I summarized the first numeric fields below."
            ),
            "metrics": summary,
        }
        log_query(question, period, picked_source, payload)
        return payload

    payload = {
        "source": picked_source,
        "answer": f"No source named '{picked_source}' is available. Try 'sales' or upload a CSV first.",
        "metrics": {},
    }
    log_query(question, period, picked_source, payload)
    return payload


def ingest_csv_bytes(
    file_name: str,
    raw: bytes,
    source_name: str | None = None,
    file_type_hint: str | None = "combined",
) -> dict[str, Any]:
    safe_name = source_name or f"upload_{uuid.uuid4().hex[:8]}"
    normalized_hint = (file_type_hint or "combined").strip().lower()
    if normalized_hint not in {"sales", "marketing", "products", "combined"}:
        normalized_hint = "combined"

    parsed_frames: list[pd.DataFrame] = []
    sales_frames: list[pd.DataFrame] = []
    marketing_frames: list[pd.DataFrame] = []
    product_frames: list[pd.DataFrame] = []

    if file_name.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            for member in zf.namelist():
                if not member.lower().endswith(".csv"):
                    continue
                with zf.open(member) as fh:
                    member_bytes = fh.read()
                    if not member_bytes:
                        continue
                    df_member = _read_csv_bytes(member_bytes)
                    df_member = _rename_cols(df_member)
                    if df_member.empty:
                        continue
                    df_member["_source_file"] = member
                    parsed_frames.append(df_member)
                    kind = _resolve_kind(df_member, normalized_hint)
                    if kind == "sales":
                        sales_frames.append(df_member)
                    elif kind == "marketing":
                        marketing_frames.append(df_member)
                    elif kind == "products":
                        product_frames.append(df_member)
    else:
        df_single = _read_csv_bytes(raw)
        df_single = _rename_cols(df_single)
        if not df_single.empty:
            df_single["_source_file"] = file_name
            parsed_frames.append(df_single)
            kind = _resolve_kind(df_single, normalized_hint)
            if kind == "sales":
                sales_frames.append(df_single)
            elif kind == "marketing":
                marketing_frames.append(df_single)
            elif kind == "products":
                product_frames.append(df_single)

    if not parsed_frames:
        raise ValueError("No CSV content detected in uploaded file.")

    df = pd.concat(parsed_frames, ignore_index=True, sort=False)

    sales_df = pd.concat(sales_frames, ignore_index=True, sort=False) if sales_frames else pd.DataFrame()
    marketing_df = pd.concat(marketing_frames, ignore_index=True, sort=False) if marketing_frames else pd.DataFrame()
    products_df = pd.concat(product_frames, ignore_index=True, sort=False) if product_frames else pd.DataFrame()
    comp = _compute_comprehensive_analytics(safe_name, sales_df, marketing_df, products_df)
    _ds_set(safe_name, df, comp)

    store_dataframe(source=safe_name, df=df, origin="csv_upload", file_name=file_name)
    store_file_bytes(
        file_key=f"upload::{safe_name}::{file_name}",
        file_name=file_name,
        source=safe_name,
        content=raw,
        metadata={"origin": "csv_upload"},
    )

    return {
        "source": safe_name,
        "file_name": file_name,
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "column_names": df.columns.tolist(),
        "file_type": normalized_hint,
        "comprehensive_analytics": comp,
    }


async def sync_merchant_data(provider: str, credentials: dict[str, Any], limit: int = 50) -> dict[str, Any]:
    provider_l = provider.lower()
    if provider_l == "shopify":
        shop = credentials.get("shop")
        token = credentials.get("access_token")
        if not shop or not token:
            raise ValueError("Shopify requires 'shop' and 'access_token'.")
        url = f"https://{shop}.myshopify.com/admin/api/2024-10/orders.json"
        async with httpx.AsyncClient(timeout=20) as client:
            res = await client.get(
                url,
                params={"status": "any", "limit": limit},
                headers={"X-Shopify-Access-Token": token},
            )
            res.raise_for_status()
            orders = res.json().get("orders", [])
        shopify_df = _rename_cols(pd.DataFrame(orders))
        _ds_set(
            "shopify_orders",
            shopify_df,
            _compute_comprehensive_analytics(
                "shopify_orders",
                sales_df=shopify_df if not shopify_df.empty else pd.DataFrame(),
                marketing_df=pd.DataFrame(),
                products_df=pd.DataFrame(),
            ),
        )
        store_dataframe(source="shopify_orders", df=shopify_df, origin="integration")
        store_json_snapshot(
            file_key=f"integration::shopify::{uuid.uuid4().hex[:8]}",
            file_name=f"shopify_orders_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json",
            source="shopify_orders",
            payload=orders,
        )
        return {"provider": "shopify", "records": len(orders), "source": "shopify_orders"}

    if provider_l == "woocommerce":
        base_url = credentials.get("base_url")
        ck = credentials.get("consumer_key")
        cs = credentials.get("consumer_secret")
        if not base_url or not ck or not cs:
            raise ValueError("WooCommerce requires 'base_url', 'consumer_key', and 'consumer_secret'.")
        url = f"{base_url.rstrip('/')}/wp-json/wc/v3/orders"
        async with httpx.AsyncClient(timeout=20) as client:
            res = await client.get(url, params={"per_page": limit}, auth=(ck, cs))
            res.raise_for_status()
            orders = res.json()
        woocommerce_df = _rename_cols(pd.DataFrame(orders))
        _ds_set(
            "woocommerce_orders",
            woocommerce_df,
            _compute_comprehensive_analytics(
                "woocommerce_orders",
                sales_df=woocommerce_df if not woocommerce_df.empty else pd.DataFrame(),
                marketing_df=pd.DataFrame(),
                products_df=pd.DataFrame(),
            ),
        )
        store_dataframe(source="woocommerce_orders", df=woocommerce_df, origin="integration")
        store_json_snapshot(
            file_key=f"integration::woocommerce::{uuid.uuid4().hex[:8]}",
            file_name=f"woocommerce_orders_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json",
            source="woocommerce_orders",
            payload=orders,
        )
        return {"provider": "woocommerce", "records": len(orders), "source": "woocommerce_orders"}

    if provider_l == "bigcommerce":
        store_hash = credentials.get("store_hash")
        token = credentials.get("access_token")
        if not store_hash or not token:
            raise ValueError("BigCommerce requires 'store_hash' and 'access_token'.")
        url = f"https://api.bigcommerce.com/stores/{store_hash}/v2/orders"
        async with httpx.AsyncClient(timeout=20) as client:
            res = await client.get(
                url,
                params={"limit": limit},
                headers={"X-Auth-Token": token, "Accept": "application/json"},
            )
            res.raise_for_status()
            orders = res.json()
        bigcommerce_df = _rename_cols(pd.DataFrame(orders))
        _ds_set(
            "bigcommerce_orders",
            bigcommerce_df,
            _compute_comprehensive_analytics(
                "bigcommerce_orders",
                sales_df=bigcommerce_df if not bigcommerce_df.empty else pd.DataFrame(),
                marketing_df=pd.DataFrame(),
                products_df=pd.DataFrame(),
            ),
        )
        store_dataframe(source="bigcommerce_orders", df=bigcommerce_df, origin="integration")
        store_json_snapshot(
            file_key=f"integration::bigcommerce::{uuid.uuid4().hex[:8]}",
            file_name=f"bigcommerce_orders_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json",
            source="bigcommerce_orders",
            payload=orders,
        )
        return {"provider": "bigcommerce", "records": len(orders), "source": "bigcommerce_orders"}

    raise ValueError("Unsupported provider. Use: shopify, woocommerce, or bigcommerce.")


def _send_email(to_email: str, subject: str, body: str) -> None:
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from = os.getenv("SMTP_FROM", smtp_user or "insights@example.com")

    if not smtp_host:
        raise RuntimeError("SMTP_HOST is not configured.")

    msg = EmailMessage()
    msg["From"] = smtp_from
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
        server.starttls()
        if smtp_user and smtp_password:
            server.login(smtp_user, smtp_password)
        server.send_message(msg)


@dataclass
class EmailInsightJob:
    id: str
    email: str
    frequency_hours: int
    question: str
    period: str | None
    source: str | None
    active: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    last_sent_at: str | None = None
    _task: "asyncio.Task | None" = field(default=None, repr=False, compare=False)


async def _run_email_job(job: EmailInsightJob) -> None:
    try:
        while job.active:
            try:
                insight = insight_query(job.question, job.period, job.source)
                body = (
                    f"Automated ecommerce insight\n\n"
                    f"Question: {job.question}\n"
                    f"Source: {insight['source']}\n\n"
                    f"{insight['answer']}\n\n"
                    f"Metrics:\n{insight['metrics']}\n"
                )
                _send_email(job.email, "Periodic Ecommerce Insight", body)
                job.last_sent_at = datetime.now(timezone.utc).isoformat()
                upsert_email_job(
                    {
                        "job_id": job.id,
                        "email": job.email,
                        "frequency_hours": job.frequency_hours,
                        "question": job.question,
                        "period": job.period,
                        "source": job.source,
                        "active": job.active,
                        "created_at": job.created_at,
                        "last_sent_at": job.last_sent_at,
                    }
                )
            except Exception as exc:
                # Keep the loop alive; user can inspect status.
                job.last_sent_at = f"error: {exc}"
                upsert_email_job(
                    {
                        "job_id": job.id,
                        "email": job.email,
                        "frequency_hours": job.frequency_hours,
                        "question": job.question,
                        "period": job.period,
                        "source": job.source,
                        "active": job.active,
                        "created_at": job.created_at,
                        "last_sent_at": job.last_sent_at,
                    }
                )
            await asyncio.sleep(max(1, job.frequency_hours) * 3600)
    except asyncio.CancelledError:
        pass


def schedule_email_insight(
    email: str,
    frequency_hours: int,
    question: str,
    period: str | None = None,
    source: str | None = "sales",
) -> dict[str, Any]:
    job_id = f"job_{uuid.uuid4().hex[:10]}"
    job = EmailInsightJob(
        id=job_id,
        email=email,
        frequency_hours=max(1, frequency_hours),
        question=question,
        period=period,
        source=source,
    )
    EMAIL_JOBS[job_id] = job
    upsert_email_job(
        {
            "job_id": job.id,
            "email": job.email,
            "frequency_hours": job.frequency_hours,
            "question": job.question,
            "period": job.period,
            "source": job.source,
            "active": job.active,
            "created_at": job.created_at,
            "last_sent_at": job.last_sent_at,
        }
    )
    job._task = asyncio.create_task(_run_email_job(job))
    return {
        "job_id": job_id,
        "email": email,
        "frequency_hours": job.frequency_hours,
        "status": "scheduled",
    }


def list_email_jobs() -> list[dict[str, Any]]:
    return [
        {
            "job_id": job.id,
            "email": job.email,
            "frequency_hours": job.frequency_hours,
            "question": job.question,
            "period": job.period,
            "source": job.source,
            "active": job.active,
            "created_at": job.created_at,
            "last_sent_at": job.last_sent_at,
        }
        for job in EMAIL_JOBS.values()
    ]


def stop_email_job(job_id: str) -> bool:
    job = EMAIL_JOBS.pop(job_id, None)  # Remove from dict immediately
    if not job:
        return False
    job.active = False
    if job._task and not job._task.done():
        job._task.cancel()
    upsert_email_job(
        {
            "job_id": job.id,
            "email": job.email,
            "frequency_hours": job.frequency_hours,
            "question": job.question,
            "period": job.period,
            "source": job.source,
            "active": False,
            "created_at": job.created_at,
            "last_sent_at": job.last_sent_at,
        }
    )
    return True


def bootstrap_file_storage() -> dict[str, Any]:
    data_root = Path(__file__).resolve().parent.parent / "data"
    return sync_local_csv_files(data_root)


def get_storage_status() -> dict[str, Any]:
    status = mongo_storage_status()
    status["mongo_enabled"] = mongo_enabled()
    return status


def get_comprehensive_analytics(source: str) -> dict[str, Any]:
    comp = _ds_get_analytics(source)
    if comp is not None:
        return comp
    if source == "sales":
        return {
            "source": "sales",
            "sales": {
                "kpis": SALES["kpis"],
                "labels": SALES["labels"],
                "revenue_history": SALES["revenue_history"],
                "orders_history": SALES["orders_history"],
                "top_products": SALES["top_products"],
            },
            "marketing": {
                "kpis": MARKETING["kpis"],
                "labels": MARKETING["labels"],
                "sessions_history": MARKETING["sessions_history"],
                "orders_history": MARKETING["orders_history"],
                "by_channel": MARKETING["attribution"],
            },
            "products": {
                "kpis": {"total_products": len(SALES["top_products"]), "avg_price": 0.0, "total_stock": 0},
                "top_value_products": SALES["top_products"],
            },
            "coverage": {"sales_detected": True, "marketing_detected": True, "products_detected": True},
        }
    raise KeyError(f"No analytics found for source '{source}'")


def list_sources() -> list[str]:
    _evict_stale_datasets()
    sources = {"sales"}
    sources.update(UPLOADED_DATASETS.keys())
    sources.update(ANALYTICS_DATASETS.keys())
    return sorted(sources)


def _series_from_analytics(analytics: dict[str, Any], metric: str) -> list[float]:
    sales = analytics.get("sales", {})
    marketing = analytics.get("marketing", {})
    if metric == "revenue":
        return [float(x) for x in sales.get("revenue_history", [])]
    if metric == "orders":
        return [float(x) for x in sales.get("orders_history", [])]
    if metric == "sessions":
        return [float(x) for x in marketing.get("sessions_history", [])]
    if metric == "marketing_orders":
        return [float(x) for x in marketing.get("orders_history", [])]
    return []


def detect_anomalies(source: str, sensitivity: float = 2.0) -> dict[str, Any]:
    analytics = get_comprehensive_analytics(source)
    detected: list[dict[str, Any]] = []

    for metric in ["revenue", "orders", "sessions"]:
        series = _series_from_analytics(analytics, metric)
        labels = analytics.get("sales", {}).get("labels", []) if metric in ("revenue", "orders") else analytics.get("marketing", {}).get("labels", [])
        if len(series) < 4:
            continue
        deltas = [series[i] - series[i - 1] for i in range(1, len(series))]
        mean = sum(deltas[:-1]) / max(len(deltas[:-1]), 1)
        var = sum((x - mean) ** 2 for x in deltas[:-1]) / max(len(deltas[:-1]), 1)
        std = var ** 0.5
        last_delta = deltas[-1]
        if std > 0 and abs(last_delta - mean) / std >= sensitivity:
            idx = len(series) - 1
            detected.append(
                {
                    "metric": metric,
                    "label": labels[idx] if idx < len(labels) else f"point_{idx}",
                    "value": series[idx],
                    "delta": last_delta,
                    "severity": round(abs(last_delta - mean) / std, 2),
                }
            )

    return {"source": source, "sensitivity": sensitivity, "anomalies": detected}


def forecast_metrics(source: str, horizon_months: int = 3) -> dict[str, Any]:
    analytics = get_comprehensive_analytics(source)
    horizon = max(1, min(12, horizon_months))
    forecasts: dict[str, Any] = {}

    for metric in ["revenue", "orders", "sessions"]:
        series = _series_from_analytics(analytics, metric)
        if len(series) < 2:
            continue
        x = list(range(len(series)))
        x_mean = sum(x) / len(x)
        y_mean = sum(series) / len(series)
        num = sum((x[i] - x_mean) * (series[i] - y_mean) for i in range(len(series)))
        den = sum((xi - x_mean) ** 2 for xi in x) or 1.0
        slope = num / den
        intercept = y_mean - slope * x_mean
        projected = [max(0.0, round(intercept + slope * (len(series) + i), 2)) for i in range(1, horizon + 1)]
        forecasts[metric] = {
            "historical_last": round(series[-1], 2),
            "forecast_next": projected,
            "trend_per_month": round(slope, 2),
        }

    return {"source": source, "horizon_months": horizon, "forecasts": forecasts}


def simulate_scenarios(
    source: str,
    spend_delta_pct: float = 0.0,
    conversion_delta_pct: float = 0.0,
    price_delta_pct: float = 0.0,
) -> dict[str, Any]:
    analytics = get_comprehensive_analytics(source)
    sales_k = analytics.get("sales", {}).get("kpis", {})
    mkt_k = analytics.get("marketing", {}).get("kpis", {})

    base_revenue = float(sales_k.get("total_revenue", 0))
    base_orders = float(sales_k.get("total_orders", 0))
    base_spend = float(mkt_k.get("total_spend", 0))
    base_conversion = float(mkt_k.get("conversion_pct", 0))

    new_spend = base_spend * (1 + spend_delta_pct / 100.0)
    new_conversion = max(0.0, base_conversion * (1 + conversion_delta_pct / 100.0))
    new_orders = base_orders * (1 + conversion_delta_pct / 100.0)
    new_revenue = base_revenue * (1 + conversion_delta_pct / 100.0) * (1 + price_delta_pct / 100.0)

    return {
        "source": source,
        "inputs": {
            "spend_delta_pct": spend_delta_pct,
            "conversion_delta_pct": conversion_delta_pct,
            "price_delta_pct": price_delta_pct,
        },
        "baseline": {
            "revenue": round(base_revenue, 2),
            "orders": round(base_orders, 2),
            "spend": round(base_spend, 2),
            "conversion_pct": round(base_conversion, 3),
        },
        "simulated": {
            "revenue": round(new_revenue, 2),
            "orders": round(new_orders, 2),
            "spend": round(new_spend, 2),
            "conversion_pct": round(new_conversion, 3),
        },
        "impact": {
            "revenue_change_pct": round(((new_revenue / max(base_revenue, 1)) - 1) * 100, 2),
            "orders_change_pct": round(((new_orders / max(base_orders, 1)) - 1) * 100, 2),
        },
    }


def root_cause_analysis(source: str) -> dict[str, Any]:
    analytics = get_comprehensive_analytics(source)
    sales = analytics.get("sales", {})
    marketing = analytics.get("marketing", {})
    findings: list[dict[str, Any]] = []

    rev_hist = [float(v) for v in sales.get("revenue_history", [])]
    rev_labels = sales.get("labels", [])
    if len(rev_hist) >= 2:
        delta = rev_hist[-1] - rev_hist[-2]
        findings.append(
            {
                "area": "sales_trend",
                "observation": f"Revenue changed by {delta:+.2f} in latest period.",
                "latest_period": rev_labels[-1] if rev_labels else "latest",
            }
        )

    top_products = sales.get("top_products", [])[:3]
    if top_products:
        findings.append(
            {
                "area": "product_mix",
                "observation": "Top products are driving majority of sales contribution.",
                "top_products": top_products,
            }
        )

    channels = marketing.get("by_channel", [])[:3]
    if channels:
        findings.append(
            {
                "area": "channel_contribution",
                "observation": "Top channels explain most marketing outcomes.",
                "top_channels": channels,
            }
        )

    if not findings:
        findings.append(
            {
                "area": "coverage",
                "observation": "Insufficient granularity for deep root-cause analysis. Upload files with product/channel/date fields.",
            }
        )

    return _json_safe({"source": source, "findings": findings})


def benchmark_sources(sources: list[str]) -> dict[str, Any]:
    unique_sources = []
    for s in sources:
        if s not in unique_sources:
            unique_sources.append(s)

    scorecards: list[dict[str, Any]] = []
    for source in unique_sources:
        try:
            analytics = get_comprehensive_analytics(source)
        except KeyError:
            continue
        sales_k = analytics.get("sales", {}).get("kpis", {})
        mkt_k = analytics.get("marketing", {}).get("kpis", {})

        revenue = float(sales_k.get("total_revenue", 0))
        orders = float(sales_k.get("total_orders", 0))
        aov = float(sales_k.get("avg_aov", 0))
        conversion = float(mkt_k.get("conversion_pct", mkt_k.get("avg_conversion_pct", 0)))
        sessions = float(mkt_k.get("total_sessions", 0))

        efficiency = (orders / max(sessions, 1)) * 100
        growth_proxy = revenue * 0.6 + aov * 50 + conversion * 25 + efficiency * 10

        scorecards.append(
            {
                "source": source,
                "revenue": round(revenue, 2),
                "orders": int(orders),
                "aov": round(aov, 2),
                "conversion_pct": round(conversion, 2),
                "efficiency_score": round(efficiency, 2),
                "overall_score": round(growth_proxy, 2),
            }
        )

    ranked = sorted(scorecards, key=lambda x: x["overall_score"], reverse=True)
    return {"sources": unique_sources, "ranked": ranked}


def semantic_schema_map(source: str) -> dict[str, Any]:
    if source not in UPLOADED_DATASETS:
        if source == "sales":
            return {
                "source": "sales",
                "mapped_fields": {
                    "date": "month",
                    "revenue": "revenue_history",
                    "orders": "orders_history",
                    "sessions": "MARKETING.sessions_history",
                },
                "confidence": 0.92,
            }
        raise KeyError(f"No source named '{source}'")

    df = UPLOADED_DATASETS[source]
    cols = df.columns.tolist()
    field_map = {
        "date": _pick_col(cols, ["month", "date", "order_date", "created_at", "timestamp"]),
        "revenue": _pick_col(cols, SALES_REVENUE_KEYS),
        "orders": _pick_col(cols, SALES_ORDER_KEYS),
        "sessions": _pick_col(cols, MARKETING_SESSION_KEYS),
        "visitors": _pick_col(cols, MARKETING_VISITOR_KEYS),
        "spend": _pick_col(cols, MARKETING_SPEND_KEYS),
        "channel": _pick_col(cols, ["channel", "referring_channel", "source", "utm_source", "campaign"]),
        "product": _pick_col(cols, ["product", "product_name", "product_title", "sku", "item"]),
    }
    matched = len([v for v in field_map.values() if v])
    confidence = round(min(0.99, 0.35 + (matched * 0.08)), 2)
    return {"source": source, "mapped_fields": field_map, "confidence": confidence}


def copilot_command(command: str, source: str | None = "sales") -> dict[str, Any]:
    text = command.lower().strip()
    chosen_source = source or "sales"

    if "anomaly" in text or "alert" in text:
        result = detect_anomalies(chosen_source)
        return {"action": "anomaly_detection", "result": result}

    if "forecast" in text or "predict" in text:
        result = forecast_metrics(chosen_source, horizon_months=3)
        return {"action": "forecasting", "result": result}

    if "simulate" in text or "what if" in text:
        result = simulate_scenarios(chosen_source, spend_delta_pct=10, conversion_delta_pct=5, price_delta_pct=2)
        return {"action": "scenario_simulation", "result": result}

    if "root cause" in text or "why" in text:
        result = root_cause_analysis(chosen_source)
        return {"action": "root_cause", "result": result}

    if "benchmark" in text or "compare" in text:
        sources = list_sources()
        result = benchmark_sources(sources[:5])
        return {"action": "benchmarking", "result": result}

    if "map schema" in text or "schema" in text:
        result = semantic_schema_map(chosen_source)
        return {"action": "semantic_mapping", "result": result}

    if "schedule" in text and "email" in text:
        to = "ops@example.com"
        m = re.search(r"to\s+([^\s]+@[^\s]+)", text)
        if m:
            to = m.group(1)
        result = schedule_email_insight(
            email=to,
            frequency_hours=24,
            question=f"Automated copilot report for {chosen_source}",
            period="All Time",
            source=chosen_source,
        )
        return {"action": "schedule_email", "result": result}

    result = insight_query(command, "All Time", chosen_source)
    return {"action": "general_query", "result": result}
