"""
Avalon Sunshine data loader.
Reads all CSVs once at startup and pre-computes every metric used by the agents.
"""

import os
import glob
import pandas as pd
from pathlib import Path

# Resolve data path relative to this file
DATA_DIR = Path(__file__).parent.parent / "data" / "avalon-sunshine"


def _read(folder: str, pattern: str) -> pd.DataFrame:
    """Glob for a CSV in a subfolder and return a DataFrame."""
    base = DATA_DIR / folder
    matches = list(base.glob(f"*{pattern}*"))
    if not matches:
        return pd.DataFrame()
    return pd.read_csv(matches[0])


# ─── Load raw tables ──────────────────────────────────────────────────────────

def load_all():
    sales_time    = _read("Sales",      "sales over time")
    aov_time      = _read("Sales",      "average order value")
    sales_product = _read("Sales",      "sales by product")
    sales_referrer= _read("Sales",      "sales by traffic referrer")
    shop_pay      = _read("Sales",      "shop pay")
    orders_time   = _read("Orders",     "orders over time")
    customers_time= _read("Customers",  "Customers over time")
    first_ret     = _read("Customers",  "First-time vs returning customers sales")
    ret_customers = _read("Customers",  "Returning customers")
    one_time_cust = _read("Customers",  "one time customers")
    cust_location = _read("Customers",  "customers by location")
    first_ret_traf= _read("Customers",  "first time vs returning customer sales added filter")
    sessions_time = _read("Acquisition ","Sessions over time")
    sessions_ref  = _read("Acquisition ","Sessions by referrer_")
    sessions_ref_f= _read("Acquisition ","bounce rate")
    sessions_loc  = _read("Acquisition ","Sessions by location")
    conv_time     = _read("Behavior",   "conversion over time")
    device        = _read("Behavior",   "Sessions by device")
    landing       = _read("Behavior",   "Sessions by landing page_ filter")
    searches      = _read("Behavior",   "Top online store searches_")
    searches_none = _read("Behavior",   "searches with no results")
    mkt_attr      = _read("Marketing",  "sales attributed to marketing_")
    mkt_traffic   = _read("Marketing",  "filter added traffic sources")
    raw_sales     = _read("Finances",   "total sales_avalon")

    return dict(
        sales_time=sales_time,
        aov_time=aov_time,
        sales_product=sales_product,
        sales_referrer=sales_referrer,
        shop_pay=shop_pay,
        orders_time=orders_time,
        customers_time=customers_time,
        first_ret=first_ret,
        ret_customers=ret_customers,
        one_time_cust=one_time_cust,
        cust_location=cust_location,
        first_ret_traf=first_ret_traf,
        sessions_time=sessions_time,
        sessions_ref=sessions_ref,
        sessions_ref_f=sessions_ref_f,
        sessions_loc=sessions_loc,
        conv_time=conv_time,
        device=device,
        landing=landing,
        searches=searches,
        searches_none=searches_none,
        mkt_attr=mkt_attr,
        mkt_traffic=mkt_traffic,
        raw_sales=raw_sales,
    )


# ─── Metric computers ─────────────────────────────────────────────────────────

def compute_sales_metrics(d: dict) -> dict:
    st = d["sales_time"].copy()
    st = st[st["month"] != "2024-04"].dropna(subset=["month"])
    st = st.sort_values("month")
    labels = st["month"].tolist()

    # KPIs
    total_revenue   = float(st["net_sales"].sum())
    total_orders    = int(st["orders"].sum())
    total_gross     = float(st["gross_sales"].sum())
    total_discounts = float(st["discounts"].sum())
    total_returns   = float(st["returns"].sum())
    total_shipping  = float(st["shipping"].sum())
    latest_month    = st.iloc[-1]
    prev_month      = st.iloc[-2]

    aov_series = st["gross_sales"] / st["orders"].replace(0, pd.NA)
    avg_aov = float(aov_series.dropna().mean())

    # MoM deltas
    rev_delta = float(
        (latest_month["net_sales"] - prev_month["net_sales"])
        / max(prev_month["net_sales"], 1) * 100
    )
    order_delta = float(
        (latest_month["orders"] - prev_month["orders"])
        / max(prev_month["orders"], 1) * 100
    )

    # Top products
    sp = d["sales_product"].copy()
    sp = sp[sp["net_sales"] > 0].sort_values("net_sales", ascending=False).head(10)
    cols = ["product_title", "net_quantity", "net_sales", "total_sales"]
    if "product_type" in sp.columns:
        cols.append("product_type")
    if "product_vendor" in sp.columns:
        cols.append("product_vendor")
    top_products = sp[cols].to_dict("records")

    # Traffic referrer
    sr = d["sales_referrer"].sort_values("total_sales", ascending=False)
    traffic_sources = sr[["referrer_source", "referrer_name", "orders", "total_sales"]].to_dict("records")

    # Shop pay
    spy = d["shop_pay"].sort_values("month")
    shop_pay_total = float(spy["total_payments"].sum()) if "total_payments" in spy.columns else 0.0

    return dict(
        kpis=dict(
            total_revenue=round(total_revenue, 2),
            total_orders=total_orders,
            avg_aov=round(avg_aov, 2),
            latest_month_revenue=round(float(latest_month["net_sales"]), 2),
            latest_month_orders=int(latest_month["orders"]),
            latest_month_label=latest_month["month"],
            rev_delta_pct=round(rev_delta, 1),
            order_delta_pct=round(order_delta, 1),
            total_gross=round(total_gross, 2),
            total_discounts=round(total_discounts, 2),
            total_returns=round(abs(total_returns), 2),
            total_shipping=round(total_shipping, 2),
            shop_pay_total=round(shop_pay_total, 2),
        ),
        revenue_history=[round(float(v), 2) for v in st["net_sales"].tolist()],
        orders_history=[int(v) for v in st["orders"].tolist()],
        gross_history=[round(float(v), 2) for v in st["gross_sales"].tolist()],
        labels=labels,
        aov_history=[round(float(v), 2) for v in aov_series.fillna(0).tolist()],
        top_products=top_products,
        traffic_sources=traffic_sources,
    )


def compute_order_metrics(d: dict) -> dict:
    ot = d["orders_time"].copy()
    ot = ot[ot["month"] != "2024-04"].dropna(subset=["month"]).sort_values("month")

    total_returned = int(ot["returned_item_quantity_abs"].sum())
    avg_units = float(ot["average_units_ordered"].mean())

    spy = d["shop_pay"].sort_values("month")
    spy = spy.dropna()

    return dict(
        orders_history=[int(v) for v in ot["orders"].tolist()],
        aov_history=[round(float(v), 2) for v in ot["average_order_value"].tolist()],
        avg_units_history=[round(float(v), 2) for v in ot["average_units_ordered"].tolist()],
        labels=ot["month"].tolist(),
        total_returned=total_returned,
        avg_units=round(avg_units, 2),
        shop_pay_labels=spy["month"].tolist() if "month" in spy.columns else [],
        shop_pay_values=[round(float(v), 2) for v in spy["total_payments"].tolist()] if "total_payments" in spy.columns else [],
        shop_pay_orders=[int(v) for v in spy["total_orders"].tolist()] if "total_orders" in spy.columns else [],
    )


def compute_customer_metrics(d: dict) -> dict:
    # First-time vs returning over time
    fr = d["first_ret"].copy()
    fr = fr[fr["month"] != "2024-04"].dropna(subset=["month"])

    first_time = fr[fr["customer_type"] == "First-time"].sort_values("month")
    returning  = fr[fr["customer_type"] == "Returning"].sort_values("month")

    labels = sorted(set(fr["month"].tolist()))
    ft_by_month = dict(zip(first_time["month"], first_time["orders"]))
    ret_by_month = dict(zip(returning["month"], returning["orders"]))
    ft_orders  = [int(ft_by_month.get(m, 0)) for m in labels]
    ret_orders = [int(ret_by_month.get(m, 0)) for m in labels]

    total_first   = int(first_time["orders"].sum())
    total_ret     = int(returning["orders"].sum())
    total_orders  = total_first + total_ret
    ret_rate = round(total_ret / total_orders * 100, 1) if total_orders else 0.0

    # Revenue split
    ft_rev  = round(float(first_time["total_sales"].sum()), 2)
    ret_rev = round(float(returning["total_sales"].sum()), 2)

    # Customer counts
    ct = d["customers_time"].copy()
    ft_count = int(ct[ct["customer_type"] == "First-time"]["customers"].sum())
    ret_count = int(ct[ct["customer_type"] == "Returning"]["customers"].sum())

    # Location
    loc = d["cust_location"].copy()
    loc = loc[loc["country"] == "United States"].sort_values("total_amount_spent", ascending=False).head(15)
    top_locations = loc[["province", "city", "total_customers", "total_number_of_orders", "total_amount_spent"]].to_dict("records")

    # Email opt-in
    ret = d["ret_customers"].copy()
    one = d["one_time_cust"].copy()
    all_cust = pd.concat([ret[["accepts_email_marketing"]], one[["accepts_email_marketing"]]], ignore_index=True)
    email_yes = int((all_cust["accepts_email_marketing"] == "Yes").sum())
    email_total = len(all_cust)
    email_optin_rate = round(email_yes / email_total * 100, 1) if email_total else 0.0

    # Traffic source for first-time customers
    traf = d["first_ret_traf"].copy()
    traf = traf[traf["customer_type"] == "First-time"]
    if "referring_channel" in traf.columns:
        chan_grp = traf.groupby("referring_channel", dropna=False).agg(
            orders=("orders", "sum"),
            total_sales=("total_sales", "sum")
        ).reset_index().sort_values("orders", ascending=False)
        acq_channels = chan_grp.to_dict("records")
    else:
        acq_channels = []

    return dict(
        labels=labels,
        first_time_orders=ft_orders,
        returning_orders=ret_orders,
        kpis=dict(
            total_first_time=total_first,
            total_returning=total_ret,
            retention_rate=ret_rate,
            ft_revenue=ft_rev,
            ret_revenue=ret_rev,
            total_customers=ft_count + ret_count,
            first_time_customers=ft_count,
            returning_customers=ret_count,
            email_optin_rate=email_optin_rate,
        ),
        top_locations=top_locations,
        acquisition_channels=acq_channels,
    )


def compute_marketing_metrics(d: dict) -> dict:
    # Sessions over time
    st = d["sessions_time"].copy()
    st = st[st["month"] != "2024-04"].dropna(subset=["month"]).sort_values("month")

    # Conversion over time
    ct = d["conv_time"].copy()
    ct = ct[ct["month"] != "2024-04"].dropna(subset=["month"]).sort_values("month")
    labels = ct["month"].tolist()

    # Merge sessions + conversion
    merged = ct.copy()
    merged["conversion_pct"] = (merged["total_conversion"] * 100).round(3)

    # Sessions by referrer (with funnel data)
    srf = d["sessions_ref_f"].copy()
    srf = srf[srf["total_visitors"] > 10].sort_values("total_sessions", ascending=False).head(10)
    referrer_data = srf.to_dict("records")

    # Device breakdown
    dev = d["device"].copy()
    device_data = dev[["ua_form_factor", "total_visitors", "total_sessions",
                        "total_orders_placed", "total_conversion", "total_bounce_rate"]].to_dict("records")

    # Marketing attribution
    ma = d["mkt_attr"].sort_values("total_sales", ascending=False)
    attribution = ma.to_dict("records")

    # Landing pages
    lp = d["landing"].copy()
    lp = lp[lp["total_sessions"] > 50].sort_values("total_sessions", ascending=False).head(10)
    landing_pages = lp[["page_type", "page_path", "total_sessions", "total_conversion", "total_orders_placed"]].to_dict("records")

    # Top searches
    searches = d["searches"].sort_values("total_searches", ascending=False).head(10).to_dict("records")
    searches_none = d["searches_none"].sort_values("total_searches", ascending=False).head(10).to_dict("records")

    # Funnel totals (latest period)
    total_sessions   = int(ct["total_sessions"].sum())
    total_carts      = int(ct["total_carts"].sum())
    total_checkouts  = int(ct["total_checkouts"].sum())
    total_orders     = int(ct["total_orders_placed"].sum())
    avg_conversion   = round(float(ct["total_conversion"].mean()) * 100, 3)

    # KPIs
    kpis = dict(
        total_sessions=total_sessions,
        total_visitors=int(st["total_visitors"].sum()),
        total_carts=total_carts,
        total_checkouts=total_checkouts,
        total_orders=total_orders,
        avg_conversion_pct=avg_conversion,
    )

    return dict(
        labels=labels,
        sessions_history=[int(v) for v in merged["total_sessions"].tolist()],
        carts_history=[int(v) for v in merged["total_carts"].tolist()],
        checkouts_history=[int(v) for v in merged["total_checkouts"].tolist()],
        orders_history=[int(v) for v in merged["total_orders_placed"].tolist()],
        conversion_history=[round(float(v), 4) for v in merged["total_conversion"].tolist()],
        conversion_pct_history=[round(float(v), 3) for v in merged["conversion_pct"].tolist()],
        kpis=kpis,
        referrer_data=referrer_data,
        device_data=device_data,
        attribution=attribution,
        landing_pages=landing_pages,
        searches=searches,
        searches_none=searches_none,
        funnel=[total_sessions, total_carts, total_checkouts, total_orders],
        funnel_labels=["Sessions", "Add to Cart", "Checkout", "Orders"],
    )


# ─── Singleton loaded at import ───────────────────────────────────────────────

_data = load_all()

SALES     = compute_sales_metrics(_data)
ORDERS    = compute_order_metrics(_data)
CUSTOMERS = compute_customer_metrics(_data)
MARKETING = compute_marketing_metrics(_data)
