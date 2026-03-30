# Ecommerce Agentic Analytics

An autonomous ecommerce analytics platform powered by [Paperclip](https://github.com/paperclipai/paperclip) (AI orchestration) and [OpenClaw](https://github.com/openclaw/openclaw) (AI agents).

## Architecture

```
Paperclip (Orchestration Layer)
  └── OpenClaw Agents (Workers)
        ├── Sales Analyst Agent
        ├── Inventory Monitor Agent
        ├── Customer Insights Agent
        └── Marketing Performance Agent
```

## What This Does

- **Autonomous analytics**: Agents wake on schedule, pull ecommerce data, and surface insights
- **Multi-channel reporting**: Deliver reports via Slack, WhatsApp, Telegram, or email through OpenClaw
- **Goal-aligned work**: Every agent task traces back to ecommerce KPIs defined in Paperclip
- **Cost-controlled**: Per-agent monthly budgets to prevent runaway API spend

## Project Structure

```
ecommerce-agentic-analytics/
├── agents/         # OpenClaw agent configs and skills
├── analytics/      # Analytics logic, metric definitions, dashboards
├── data/           # Data connectors (Shopify, WooCommerce, etc.)
├── config/         # Paperclip org chart, roles, heartbeat schedules
└── docs/           # Architecture decisions and setup guides
```

## Getting Started

### 1. Set up Paperclip (Orchestration)
```bash
git clone https://github.com/paperclipai/paperclip
cd paperclip
# Follow setup instructions in paperclip/README.md
```

### 2. Set up OpenClaw (Agents)
```bash
git clone https://github.com/openclaw/openclaw
cd openclaw
# Follow setup instructions in openclaw/README.md
```

### 3. Configure this project
```bash
cp config/example.env config/.env
# Edit config/.env with your ecommerce platform credentials
```

## Key Concepts

| Concept | Tool | Description |
|---|---|---|
| Company/Mission | Paperclip | Define your ecommerce analytics goals |
| Org Chart | Paperclip | Assign roles: Analyst, Monitor, Reporter |
| Heartbeat | Paperclip | Schedule agents to run (e.g., every hour) |
| Agent Worker | OpenClaw | Executes the actual analytics tasks |
| Channels | OpenClaw | Deliver insights to Slack, WhatsApp, etc. |
| Budget | Paperclip | Cap monthly spend per agent |

## References

- Paperclip: https://github.com/paperclipai/paperclip — https://paperclip.ing
- OpenClaw: https://github.com/openclaw/openclaw — https://openclaw.ai
