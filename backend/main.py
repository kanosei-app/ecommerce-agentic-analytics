import asyncio
import json
import math
import os
import uuid
from datetime import datetime
from typing import AsyncGenerator

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from loader import SALES, ORDERS, CUSTOMERS, MARKETING
from loader_uco import UCO
from agentic_extensions import (
    bootstrap_file_storage,
    benchmark_sources,
    copilot_command,
    detect_anomalies,
    forecast_metrics,
    get_comprehensive_analytics,
    get_storage_status,
    ingest_csv_bytes,
    insight_query,
    list_sources,
    list_email_jobs,
    root_cause_analysis,
    schedule_email_insight,
    semantic_schema_map,
    simulate_scenarios,
    stop_email_job,
    sync_merchant_data,
)
from auth import TenantInfo, optional_auth, require_auth

load_dotenv()

_CORS_ORIGINS: list[str] = json.loads(
    os.getenv("CORS_ORIGINS", '["http://localhost:3000","http://localhost:3001"]')
)
_MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(50 * 1024 * 1024)))

limiter = Limiter(key_func=get_remote_address)

app = FastAPI(title="Avalon Sunshine — Ecommerce Agentic Analytics (AG-UI)")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_sync_storage():
    # Archives local CSV files into MongoDB when MONGODB_URI is configured.
    bootstrap_file_storage()

# ─── AG-UI SSE helpers ────────────────────────────────────────────────────────

def _sanitize(obj):
    """Recursively replace NaN/Inf with None so the JSON is browser-safe."""
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj

def sse(event: dict) -> str:
    return f"data: {json.dumps(_sanitize(event))}\n\n"

def now_ms() -> int:
    return int(datetime.utcnow().timestamp() * 1000)

class RunAgentInput(BaseModel):
    threadId: str = ""
    runId: str = ""
    messages: list = []
    tools: list = []
    state: dict | None = None
    forwardedProps: dict | None = None


class InsightQueryInput(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    period: str | None = "All Time"
    source: str | None = Field(default="sales", max_length=128)


class IntegrationSyncInput(BaseModel):
    provider: str = Field(..., pattern="^(shopify|woocommerce|bigcommerce)$")
    credentials: dict
    limit: int = Field(default=50, ge=1, le=500)


class ScheduleEmailInput(BaseModel):
    email: str = Field(..., max_length=254)
    frequency_hours: int = Field(default=24, ge=1, le=8760)
    question: str = Field(..., min_length=1, max_length=500)
    period: str | None = "All Time"
    source: str | None = Field(default="sales", max_length=128)


class ComprehensiveInput(BaseModel):
    source: str = Field(..., max_length=128)


class AnomalyInput(BaseModel):
    source: str = Field(..., max_length=128)
    sensitivity: float = Field(default=2.0, ge=0.5, le=10.0)


class ForecastInput(BaseModel):
    source: str = Field(..., max_length=128)
    horizon_months: int = Field(default=3, ge=1, le=12)


class ScenarioInput(BaseModel):
    source: str = Field(..., max_length=128)
    spend_delta_pct: float = Field(default=0.0, ge=-100.0, le=1000.0)
    conversion_delta_pct: float = Field(default=0.0, ge=-100.0, le=1000.0)
    price_delta_pct: float = Field(default=0.0, ge=-100.0, le=1000.0)


class BenchmarkInput(BaseModel):
    sources: list[str] = Field(..., max_length=20)


class SourceInput(BaseModel):
    source: str = Field(..., max_length=128)


class CopilotInput(BaseModel):
    command: str = Field(..., min_length=1, max_length=500)
    source: str | None = Field(default="sales", max_length=128)

# ─── AGENT: Sales Analyst ─────────────────────────────────────────────────────

async def stream_sales_agent(thread_id: str, run_id: str) -> AsyncGenerator[str, None]:
    msg_id = f"msg-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "RUN_STARTED",  "timestamp": now_ms(), "threadId": thread_id, "runId": run_id})
    yield sse({"type": "STEP_STARTED", "stepName": "sales_analysis"})
    await asyncio.sleep(0.2)

    tc1 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc1, "toolCallName": "fetch_sales_over_time", "parentMessageId": msg_id})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc1, "delta": '{"source":"shopify","range":"2022-03_2024-03"}'})
    await asyncio.sleep(0.4)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc1})
    yield sse({"type": "TOOL_CALL_RESULT","messageId": msg_id, "toolCallId": tc1,
               "content": f"Loaded {len(SALES['labels'])} months of sales data", "role": "tool"})

    await asyncio.sleep(0.15)

    tc2 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc2, "toolCallName": "compute_product_metrics", "parentMessageId": msg_id})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc2, "delta": '{"top_n":10,"sort":"net_sales"}'})
    await asyncio.sleep(0.5)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc2})
    yield sse({"type": "TOOL_CALL_RESULT","messageId": msg_id, "toolCallId": tc2,
               "content": f"Top product: {SALES['top_products'][0]['product_title']} — ${SALES['top_products'][0]['net_sales']}", "role": "tool"})

    await asyncio.sleep(0.15)

    tc3 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc3, "toolCallName": "compute_kpis", "parentMessageId": msg_id})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc3, "delta": '{"metrics":["revenue","aov","orders","discounts","returns"]}'})
    await asyncio.sleep(0.4)
    yield sse({"type": "TOOL_CALL_END", "toolCallId": tc3})

    # Emit real data
    state = {
        "agent": "sales",
        "kpis": SALES["kpis"],
        "revenue_history": SALES["revenue_history"],
        "gross_history": SALES["gross_history"],
        "orders_history": SALES["orders_history"],
        "aov_history": SALES["aov_history"],
        "labels": SALES["labels"],
        "top_products": SALES["top_products"],
        "traffic_sources": SALES["traffic_sources"],
    }
    yield sse({"type": "STATE_SNAPSHOT", "timestamp": now_ms(), "snapshot": state})

    # Stream insight
    k = SALES["kpis"]
    insight = (
        f"Avalon Sunshine generated ${k['total_revenue']:,.2f} in net revenue across "
        f"{k['total_orders']} orders from Mar 2022 to Mar 2024. "
        f"Latest month ({k['latest_month_label']}): ${k['latest_month_revenue']:,.2f} revenue, "
        f"{k['latest_month_orders']} orders. "
        f"Top product is '{SALES['top_products'][0]['product_title']}' with ${SALES['top_products'][0]['net_sales']:,.2f} in net sales. "
        f"Average AOV: ${k['avg_aov']:.2f}. "
        f"Total returns: ${k['total_returns']:.2f}. "
        f"Direct traffic drives the most orders."
    )
    yield sse({"type": "TEXT_MESSAGE_START", "messageId": msg_id, "role": "assistant"})
    for word in insight.split(" "):
        yield sse({"type": "TEXT_MESSAGE_CONTENT", "messageId": msg_id, "delta": word + " "})
        await asyncio.sleep(0.025)
    yield sse({"type": "TEXT_MESSAGE_END", "messageId": msg_id})

    yield sse({"type": "STEP_FINISHED",  "stepName": "sales_analysis"})
    yield sse({"type": "RUN_FINISHED",   "timestamp": now_ms(), "threadId": thread_id, "runId": run_id})


# ─── AGENT: Orders ────────────────────────────────────────────────────────────

async def stream_orders_agent(thread_id: str, run_id: str) -> AsyncGenerator[str, None]:
    msg_id = f"msg-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "RUN_STARTED",  "timestamp": now_ms(), "threadId": thread_id, "runId": run_id})
    yield sse({"type": "STEP_STARTED", "stepName": "order_analysis"})
    await asyncio.sleep(0.15)

    tc1 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc1, "toolCallName": "fetch_orders_over_time"})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc1, "delta": '{"include":"aov,units,returns"}'})
    await asyncio.sleep(0.5)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc1})
    yield sse({"type": "TOOL_CALL_RESULT","messageId": msg_id, "toolCallId": tc1,
               "content": f"Fetched {len(ORDERS['labels'])} months of order data", "role": "tool"})

    await asyncio.sleep(0.2)
    tc2 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc2, "toolCallName": "fetch_shop_pay_performance"})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc2, "delta": '{"payment_method":"shop_pay"}'})
    await asyncio.sleep(0.4)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc2})

    state = {
        "agent": "orders",
        "labels": ORDERS["labels"],
        "orders_history": ORDERS["orders_history"],
        "aov_history": ORDERS["aov_history"],
        "avg_units_history": ORDERS["avg_units_history"],
        "total_returned": ORDERS["total_returned"],
        "avg_units": ORDERS["avg_units"],
        "shop_pay_labels": ORDERS["shop_pay_labels"],
        "shop_pay_values": ORDERS["shop_pay_values"],
        "shop_pay_orders": ORDERS["shop_pay_orders"],
    }
    yield sse({"type": "STATE_SNAPSHOT", "timestamp": now_ms(), "snapshot": state})

    total_orders = sum(ORDERS["orders_history"])
    insight = (
        f"Total of {total_orders} orders processed. "
        f"Average {ORDERS['avg_units']} units per order. "
        f"{ORDERS['total_returned']} items returned across all time. "
        f"Peak order month: {ORDERS['labels'][ORDERS['orders_history'].index(max(ORDERS['orders_history']))]} "
        f"with {max(ORDERS['orders_history'])} orders. "
        f"Shop Pay processed ${sum(ORDERS['shop_pay_values']):,.2f} total."
    )
    yield sse({"type": "TEXT_MESSAGE_START", "messageId": msg_id, "role": "assistant"})
    for word in insight.split(" "):
        yield sse({"type": "TEXT_MESSAGE_CONTENT", "messageId": msg_id, "delta": word + " "})
        await asyncio.sleep(0.03)
    yield sse({"type": "TEXT_MESSAGE_END", "messageId": msg_id})

    yield sse({"type": "STEP_FINISHED",  "stepName": "order_analysis"})
    yield sse({"type": "RUN_FINISHED",   "timestamp": now_ms(), "threadId": thread_id, "runId": run_id})


# ─── AGENT: Customer Insights ─────────────────────────────────────────────────

async def stream_customer_agent(thread_id: str, run_id: str) -> AsyncGenerator[str, None]:
    msg_id = f"msg-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "RUN_STARTED",  "timestamp": now_ms(), "threadId": thread_id, "runId": run_id})
    yield sse({"type": "STEP_STARTED", "stepName": "customer_analysis"})
    await asyncio.sleep(0.15)

    tc1 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc1, "toolCallName": "fetch_customer_segments"})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc1, "delta": '{"segments":["first_time","returning"],"include_revenue":true}'})
    await asyncio.sleep(0.55)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc1})
    yield sse({"type": "TOOL_CALL_RESULT","messageId": msg_id, "toolCallId": tc1,
               "content": f"{CUSTOMERS['kpis']['total_customers']} total customers identified", "role": "tool"})

    tc2 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc2, "toolCallName": "fetch_customer_locations"})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc2, "delta": '{"country":"US","group_by":"city"}'})
    await asyncio.sleep(0.45)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc2})

    tc3 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc3, "toolCallName": "compute_email_optin_rate"})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc3, "delta": '{}'})
    await asyncio.sleep(0.3)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc3})

    state = {
        "agent": "customer",
        "labels": CUSTOMERS["labels"],
        "first_time_orders": CUSTOMERS["first_time_orders"],
        "returning_orders": CUSTOMERS["returning_orders"],
        "kpis": CUSTOMERS["kpis"],
        "top_locations": CUSTOMERS["top_locations"],
        "acquisition_channels": CUSTOMERS["acquisition_channels"],
    }
    yield sse({"type": "STATE_SNAPSHOT", "timestamp": now_ms(), "snapshot": state})

    k = CUSTOMERS["kpis"]
    insight = (
        f"{k['total_customers']} unique customers total: "
        f"{k['first_time_customers']} first-time, {k['returning_customers']} returning "
        f"({k['retention_rate']}% retention rate). "
        f"First-time customers generated ${k['ft_revenue']:,.2f} vs "
        f"returning customers ${k['ret_revenue']:,.2f}. "
        f"Email opt-in rate: {k['email_optin_rate']}%. "
        f"Top market: Los Angeles, CA."
    )
    yield sse({"type": "TEXT_MESSAGE_START", "messageId": msg_id, "role": "assistant"})
    for word in insight.split(" "):
        yield sse({"type": "TEXT_MESSAGE_CONTENT", "messageId": msg_id, "delta": word + " "})
        await asyncio.sleep(0.03)
    yield sse({"type": "TEXT_MESSAGE_END", "messageId": msg_id})

    yield sse({"type": "STEP_FINISHED",  "stepName": "customer_analysis"})
    yield sse({"type": "RUN_FINISHED",   "timestamp": now_ms(), "threadId": thread_id, "runId": run_id})


# ─── AGENT: Marketing / Acquisition ─────────────────────────────────────────

async def stream_marketing_agent(thread_id: str, run_id: str) -> AsyncGenerator[str, None]:
    msg_id = f"msg-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "RUN_STARTED",  "timestamp": now_ms(), "threadId": thread_id, "runId": run_id})
    yield sse({"type": "STEP_STARTED", "stepName": "marketing_analysis"})
    await asyncio.sleep(0.15)

    tc1 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc1, "toolCallName": "fetch_sessions_over_time"})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc1, "delta": '{"include":"conversion,carts,checkouts"}'})
    await asyncio.sleep(0.5)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc1})
    yield sse({"type": "TOOL_CALL_RESULT","messageId": msg_id, "toolCallId": tc1,
               "content": f"{MARKETING['kpis']['total_sessions']:,} total sessions loaded", "role": "tool"})

    tc2 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc2, "toolCallName": "fetch_traffic_attribution"})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc2, "delta": '{"model":"last_click","channels":["direct","pinterest","google","instagram"]}'})
    await asyncio.sleep(0.55)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc2})

    tc3 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc3, "toolCallName": "analyze_device_breakdown"})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc3, "delta": '{"include":"bounce_rate,avg_duration,conversion"}'})
    await asyncio.sleep(0.35)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc3})

    tc4 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc4, "toolCallName": "fetch_top_searches"})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc4, "delta": '{}'})
    await asyncio.sleep(0.25)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc4})

    state = {
        "agent": "marketing",
        "labels": MARKETING["labels"],
        "sessions_history": MARKETING["sessions_history"],
        "carts_history": MARKETING["carts_history"],
        "checkouts_history": MARKETING["checkouts_history"],
        "orders_history": MARKETING["orders_history"],
        "conversion_pct_history": MARKETING["conversion_pct_history"],
        "kpis": MARKETING["kpis"],
        "referrer_data": MARKETING["referrer_data"],
        "device_data": MARKETING["device_data"],
        "attribution": MARKETING["attribution"],
        "landing_pages": MARKETING["landing_pages"],
        "searches": MARKETING["searches"],
        "searches_none": MARKETING["searches_none"],
        "funnel": MARKETING["funnel"],
        "funnel_labels": MARKETING["funnel_labels"],
    }
    yield sse({"type": "STATE_SNAPSHOT", "timestamp": now_ms(), "snapshot": state})

    k = MARKETING["kpis"]
    top_channel = MARKETING["attribution"][0] if MARKETING["attribution"] else {}
    insight = (
        f"{k['total_sessions']:,} sessions, {k['total_visitors']:,} unique visitors. "
        f"Overall conversion rate: {k['avg_conversion_pct']:.2f}%. "
        f"Top acquisition channel: {top_channel.get('referring_channel','Direct')} "
        f"({top_channel.get('orders',0)} orders, ${top_channel.get('total_sales',0):,.2f} revenue). "
        f"Pinterest drives {MARKETING['attribution'][1]['orders'] if len(MARKETING['attribution']) > 1 else 0} orders. "
        f"Mobile accounts for the majority of sessions. "
        f"Top search term: '{MARKETING['searches'][0]['original_query']}' ({MARKETING['searches'][0]['total_searches']} searches)."
    )
    yield sse({"type": "TEXT_MESSAGE_START", "messageId": msg_id, "role": "assistant"})
    for word in insight.split(" "):
        yield sse({"type": "TEXT_MESSAGE_CONTENT", "messageId": msg_id, "delta": word + " "})
        await asyncio.sleep(0.025)
    yield sse({"type": "TEXT_MESSAGE_END", "messageId": msg_id})

    yield sse({"type": "STEP_FINISHED",  "stepName": "marketing_analysis"})
    yield sse({"type": "RUN_FINISHED",   "timestamp": now_ms(), "threadId": thread_id, "runId": run_id})


# ─── HTTP Endpoints ───────────────────────────────────────────────────────────

def _sse_response(gen):
    return StreamingResponse(gen, media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

@app.post("/agents/sales")
@limiter.limit("30/minute")
async def run_sales(request: Request, body: RunAgentInput, _: TenantInfo = Depends(optional_auth)):
    tid = body.threadId or f"thread-{uuid.uuid4().hex[:8]}"
    rid = body.runId    or f"run-{uuid.uuid4().hex[:8]}"
    return _sse_response(stream_sales_agent(tid, rid))

@app.post("/agents/orders")
@limiter.limit("30/minute")
async def run_orders(request: Request, body: RunAgentInput, _: TenantInfo = Depends(optional_auth)):
    tid = body.threadId or f"thread-{uuid.uuid4().hex[:8]}"
    rid = body.runId    or f"run-{uuid.uuid4().hex[:8]}"
    return _sse_response(stream_orders_agent(tid, rid))

@app.post("/agents/customer")
@limiter.limit("30/minute")
async def run_customer(request: Request, body: RunAgentInput, _: TenantInfo = Depends(optional_auth)):
    tid = body.threadId or f"thread-{uuid.uuid4().hex[:8]}"
    rid = body.runId    or f"run-{uuid.uuid4().hex[:8]}"
    return _sse_response(stream_customer_agent(tid, rid))

@app.post("/agents/marketing")
@limiter.limit("30/minute")
async def run_marketing(request: Request, body: RunAgentInput, _: TenantInfo = Depends(optional_auth)):
    tid = body.threadId or f"thread-{uuid.uuid4().hex[:8]}"
    rid = body.runId    or f"run-{uuid.uuid4().hex[:8]}"
    return _sse_response(stream_marketing_agent(tid, rid))

# ─── AGENT: UCO Gear — Email Campaigns ────────────────────────────────────────

async def stream_uco_campaigns_agent(thread_id: str, run_id: str) -> AsyncGenerator[str, None]:
    msg_id = f"msg-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "RUN_STARTED",  "timestamp": now_ms(), "threadId": thread_id, "runId": run_id})
    yield sse({"type": "STEP_STARTED", "stepName": "email_campaign_analysis"})
    await asyncio.sleep(0.2)

    tc1 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc1, "toolCallName": "fetch_klaviyo_campaigns"})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc1, "delta": '{"source":"klaviyo","date_range":"2025-09_2025-10"}'})
    await asyncio.sleep(0.5)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc1})
    yield sse({"type": "TOOL_CALL_RESULT","messageId": msg_id, "toolCallId": tc1,
               "content": f"Loaded {UCO['kpis']['total_campaigns']} campaigns", "role": "tool"})

    await asyncio.sleep(0.15)
    tc2 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc2, "toolCallName": "compute_open_click_rates"})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc2, "delta": '{"segment":"all","exclude_micro_lists":true}'})
    await asyncio.sleep(0.45)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc2})

    tc3 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc3, "toolCallName": "compute_revenue_attribution"})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc3, "delta": '{"model":"email_last_click"}'})
    await asyncio.sleep(0.4)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc3})

    tc4 = f"tc-{uuid.uuid4().hex[:8]}"
    yield sse({"type": "TOOL_CALL_START", "toolCallId": tc4, "toolCallName": "analyze_campaign_types"})
    yield sse({"type": "TOOL_CALL_ARGS",  "toolCallId": tc4, "delta": '{"types":["promotional","product_launch","content","newsletter"]}'})
    await asyncio.sleep(0.35)
    yield sse({"type": "TOOL_CALL_END",   "toolCallId": tc4})

    yield sse({"type": "STATE_SNAPSHOT", "timestamp": now_ms(), "snapshot": {"agent": "uco_campaigns", **UCO}})

    k = UCO["kpis"]
    best = UCO["top_revenue"][0] if UCO["top_revenue"] else {}
    insight = (
        f"UCO Gear sent {k['total_campaigns']} campaigns to {k['total_recipients']:,} recipients. "
        f"Total attributed email revenue: ${k['total_revenue']:,.2f}. "
        f"Average open rate: {k['avg_open_rate']}%, click rate: {k['avg_click_rate']}%. "
        f"Best campaign: '{best.get('Campaign Name','')}' generated ${best.get('Revenue',0):,.2f}. "
        f"Promotional campaigns drive the most revenue. "
        f"{k['total_unsubscribes']} total unsubscribes across all sends."
    )
    yield sse({"type": "TEXT_MESSAGE_START", "messageId": msg_id, "role": "assistant"})
    for word in insight.split(" "):
        yield sse({"type": "TEXT_MESSAGE_CONTENT", "messageId": msg_id, "delta": word + " "})
        await asyncio.sleep(0.025)
    yield sse({"type": "TEXT_MESSAGE_END", "messageId": msg_id})

    yield sse({"type": "STEP_FINISHED",  "stepName": "email_campaign_analysis"})
    yield sse({"type": "RUN_FINISHED",   "timestamp": now_ms(), "threadId": thread_id, "runId": run_id})


@app.post("/agents/uco-campaigns")
@limiter.limit("30/minute")
async def run_uco_campaigns(request: Request, body: RunAgentInput, _: TenantInfo = Depends(optional_auth)):
    tid = body.threadId or f"thread-{uuid.uuid4().hex[:8]}"
    rid = body.runId    or f"run-{uuid.uuid4().hex[:8]}"
    return _sse_response(stream_uco_campaigns_agent(tid, rid))

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "stores": ["Avalon Sunshine", "UCO Gear"],
        "data_range": f"{SALES['labels'][0]} → {SALES['labels'][-1]}",
        "agents": ["sales", "orders", "customer", "marketing", "uco-campaigns"],
    }


@app.post("/uploads/csv")
@limiter.limit("10/minute")
async def upload_csv(
    request: Request,
    file: UploadFile = File(...),
    source: str | None = Form(default=None),
    file_type: str | None = Form(default="combined"),
    tenant: TenantInfo = Depends(optional_auth),
):
    try:
        raw = await file.read()
        if len(raw) > _MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds {_MAX_UPLOAD_BYTES // (1024*1024)} MB limit.",
            )
        # Namespace uploads per tenant to prevent cross-tenant data leakage
        namespaced_source = f"{tenant.tenant_id}:{source}" if source else None
        summary = ingest_csv_bytes(
            file.filename or "upload.csv", raw, namespaced_source, file_type_hint=file_type
        )
        return {"status": "ok", **summary}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Upload failed: {exc}") from exc


@app.post("/integrations/sync")
@limiter.limit("5/minute")
async def sync_integration(request: Request, body: IntegrationSyncInput, _: TenantInfo = Depends(require_auth)):
    try:
        result = await sync_merchant_data(body.provider, body.credentials, body.limit)
        return {"status": "ok", **result}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Integration failed: {exc}") from exc


@app.post("/insights/query")
@limiter.limit("60/minute")
async def run_insight_query(request: Request, body: InsightQueryInput, _: TenantInfo = Depends(optional_auth)):
    result = insight_query(body.question, body.period, body.source)
    return {"status": "ok", **result}


@app.post("/insights/comprehensive")
async def run_comprehensive_analytics(body: ComprehensiveInput):
    try:
        result = get_comprehensive_analytics(body.source)
        return {"status": "ok", "source": body.source, "analytics": result}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/advanced/sources")
async def get_advanced_sources():
    return {"status": "ok", "sources": list_sources()}


@app.post("/advanced/anomalies")
async def run_anomaly_detection(body: AnomalyInput):
    try:
        return {"status": "ok", **detect_anomalies(body.source, body.sensitivity)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/advanced/forecast")
async def run_forecast(body: ForecastInput):
    try:
        return {"status": "ok", **forecast_metrics(body.source, body.horizon_months)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/advanced/simulate")
async def run_simulation(body: ScenarioInput):
    try:
        return {
            "status": "ok",
            **simulate_scenarios(
                body.source,
                spend_delta_pct=body.spend_delta_pct,
                conversion_delta_pct=body.conversion_delta_pct,
                price_delta_pct=body.price_delta_pct,
            ),
        }
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/advanced/root-cause")
async def run_root_cause(body: SourceInput):
    try:
        return {"status": "ok", **root_cause_analysis(body.source)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/advanced/benchmark")
async def run_benchmark(body: BenchmarkInput):
    return {"status": "ok", **benchmark_sources(body.sources)}


@app.post("/advanced/schema-map")
async def run_schema_map(body: SourceInput):
    try:
        return {"status": "ok", **semantic_schema_map(body.source)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/advanced/copilot")
async def run_copilot(body: CopilotInput):
    try:
        result = copilot_command(body.command, body.source)
        return {"status": "ok", **result}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/insights/email/schedule")
async def schedule_email(body: ScheduleEmailInput):
    try:
        result = schedule_email_insight(
            email=body.email,
            frequency_hours=body.frequency_hours,
            question=body.question,
            period=body.period,
            source=body.source,
        )
        return {"status": "ok", **result}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to schedule email: {exc}") from exc


@app.get("/insights/email/schedules")
async def get_email_schedules():
    return {"status": "ok", "schedules": list_email_jobs()}


@app.delete("/insights/email/schedules/{job_id}")
async def delete_email_schedule(job_id: str):
    deleted = stop_email_job(job_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return {"status": "ok", "job_id": job_id, "deleted": True}


@app.get("/storage/status")
async def storage_status():
    return {"status": "ok", **get_storage_status()}


@app.post("/storage/sync-local-files")
async def sync_local_files():
    return {"status": "ok", **bootstrap_file_storage()}
