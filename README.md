# Shopify to everstox Order Connector

A production-ready Python application that syncs orders from Shopify to everstox using **Django + Celery + GraphQL**. Features automated scheduling, type-safe transformations, and comprehensive monitoring.

## 🚀 Quick Start (30 seconds)

```bash
# 1. Start all services (Redis, Celery, Flower)
make docker-up

# 2. Trigger a manual sync
make sync-docker

# 3. Monitor tasks at http://localhost:5555
```

That's it! Your orders are syncing. 🎉

---

## 📖 Documentation

- **[QUICK_REFERENCE.md](QUICK_REFERENCE.md)** - Command cheat sheet
- **[HOW_IT_WORKS.md](HOW_IT_WORKS.md)** - Technical deep dive with diagrams
- **[DOCKER_GUIDE.md](DOCKER_GUIDE.md)** - Docker & Celery reference
- **[AI_NOTES.md](AI_NOTES.md)** - Development journal

---

## ✨ Features

- **Django + Celery Integration**: Async task processing with scheduled hourly syncs
- **GraphQL API**: Type-safe Shopify GraphQL client with ariadne-codegen support
- **Smart Filtering**: Only fetches paid, unfulfilled/partial orders (last 14 days)
- **Tag-Based Filtering**: Configurable whitelist/blacklist
- **Priority Parsing**: Extracts priority (1-99) from order tags
- **Partial Fulfillment**: Only processes unfulfilled quantities
- **Idempotency**: Prevents duplicate processing
- **Rate Limiting**: Automatic backoff for Shopify throttling
- **Type Safety**: Full Pydantic validation
- **Dry-Run Mode**: Safe testing without sending data
- **Monitoring**: Flower dashboard for real-time task monitoring

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                     SHOPIFY GRAPHQL API                 │
└──────────────────────┬──────────────────────────────────┘
                       │ Query (last 14d, paid, unfulfilled)
                       ▼
┌─────────────────────────────────────────────────────────┐
│              DJANGO MANAGEMENT COMMAND                  │
│  python manage.py sync_shopify_orders                   │
└──────────────────────┬──────────────────────────────────┘
                       │ Triggers
                       ▼
┌─────────────────────────────────────────────────────────┐
│                    CELERY TASK QUEUE                    │
│  sync_orders_task (runs hourly via Celery Beat)        │
└──────────────────────┬──────────────────────────────────┘
                       │ Processes
                       ▼
┌─────────────────────────────────────────────────────────┐
│               TRANSFORMER + VALIDATOR                   │
│  Filter tags → Parse priority → Transform → Validate    │
└──────────────────────┬──────────────────────────────────┘
                       │ Send
                       ▼
┌─────────────────────────────────────────────────────────┐
│                   EVERSTOX API                          │
│  POST /shops/{id}/orders                                │
└─────────────────────────────────────────────────────────┘
```

**Key Components:**
- **Redis**: Message broker for Celery
- **Celery Worker**: Processes sync tasks
- **Celery Beat**: Scheduler (runs hourly)
- **Flower**: Web-based monitoring dashboard

---

## 🎯 Common Commands

### Production Workflow

```bash
# Start all services
make docker-up

# Trigger manual sync (waits for result)
make sync-docker

# Trigger async sync (returns immediately)
make sync-docker-async

# View logs
make docker-logs

# Monitor tasks
open http://localhost:5555

# Stop services
make docker-down
```

### Development Workflow

```bash
# Install dependencies
make install

# Run sync locally (requires Redis running)
make sync

# Run async
make sync-async

# Run tests
make test
```

### Available Make Commands

```bash
make help          # Show all commands
make docker-up     # Start all services
make docker-down   # Stop services
make docker-logs   # View logs
make sync-docker   # Trigger sync in Docker
make flower        # Open Flower dashboard
```

---

## ⚙️ Configuration

Create `.env` file (or use `.env.example`):

```env
# Shopify API (pre-configured for demo)
SHOPIFY_SHOP_URL=everstox-coding-challenge.myshopify.com
SHOPIFY_API_TOKEN=shpat_your_actual_token_here_replace_this
SHOPIFY_API_VERSION=2024-01

# everstox API
EVERSTOX_API_URL=https://api.demo.everstox.com
EVERSTOX_SHOP_ID=demo-shop-123

# Application Settings
DAYS_LOOKBACK=14        # Fetch orders from last N days
DRY_RUN=true           # Set to 'false' to actually send orders
LOG_LEVEL=INFO

# Tag Filtering (comma-separated, case-insensitive)
TAG_BLACKLIST=cancelled,fraud,test
TAG_WHITELIST=         # Leave empty to disable

# Django
DJANGO_SETTINGS_MODULE=everstoxshopify.settings

# Celery / Redis
REDIS_URL=redis://redis:6379/0
```

**Important:**
- `DRY_RUN=true`: Logs payloads without sending (safe default)
- `DRY_RUN=false`: Actually sends orders to everstox API

---

## 🔄 How Syncing Works

### Automatic Sync (Production)

When you run `make docker-up`, Celery Beat schedules a sync **every hour**:

```
00:00 → Sync runs
01:00 → Sync runs
02:00 → Sync runs
...
```

Configure in `shopify_connector/celery_app.py`:
```python
"schedule": crontab(minute=0)  # Every hour
```

### Manual Sync

#### Option 1: Django Command (Triggers Celery Task)
```bash
# Waits for result
make sync-docker

# Async mode (returns immediately)
make sync-docker-async
```

#### Option 2: Direct Celery Trigger
```bash
docker-compose exec celery-worker celery -A shopify_connector.celery_app call shopify_connector.tasks.sync_orders_task
```

---

## 📊 Monitoring

### Flower Dashboard (Recommended)

```bash
# Open dashboard
open http://localhost:5555
```

**What you can see:**
- ✓ Task status (SUCCESS, FAILURE, PENDING)
- ✓ Execution times
- ✓ Worker status
- ✓ Task history
- ✓ Retry attempts

### Logs

```bash
# All logs
make docker-logs

# Specific service
docker-compose logs -f celery-worker
docker-compose logs -f celery-beat
docker-compose logs -f app
```

### Processed Orders

Processed orders are tracked in the Django database. View them via:

**1. Django Admin Interface:**
```bash
# Start Django server
poetry run python manage.py runserver

# Visit http://localhost:8000/admin
# Login with Django superuser credentials
```

**2. Database Query (SQLite):**
```bash
sqlite3 db.sqlite3
SELECT shopify_order_id, order_number, status, processed_at
FROM shopify_connector_processedorder
ORDER BY processed_at DESC
LIMIT 10;
```

**3. Django Shell:**
```bash
poetry run python manage.py shell
>>> from shopify_connector.models.django_models import ProcessedOrder
>>> ProcessedOrder.objects.all().count()
>>> ProcessedOrder.objects.filter(status='SUCCESS').count()
```

---

## 🧪 Testing

```bash
# Run all tests
make test

# Run specific test
poetry run pytest tests/unit/test_tag_handler.py

# Run with coverage
poetry run pytest --cov=shopify_connector
```

---

## 📋 What Gets Synced

### Shopify Query Filter

```graphql
created_at >= 14 days ago
AND financial_status = paid
AND (fulfillment_status = partial OR fulfillment_status = unfulfilled)
```

### Partial Fulfillment Handling

If an order has:
- 5 units ordered
- 3 units already shipped
- 2 units remaining

**We only send:** 2 units (the unfulfilled quantity)

This prevents duplicate shipments!

### Tag Filtering

| Whitelist | Blacklist | Order Tags       | Result  |
|-----------|-----------|------------------|---------|
| (empty)   | test      | express          | ✅ Pass |
| (empty)   | test      | express, test    | ❌ Fail |
| vip       | cancelled | vip              | ✅ Pass |
| vip       | cancelled | vip, cancelled   | ❌ Fail |
| vip       | cancelled | standard         | ❌ Fail |

### Priority Parsing

Supported formats:
```
priority:50   → 50
priority-75   → 75
p:80          → 80
p90           → 90
```

If multiple priorities found, uses the **highest** value.

---

## 🐳 Docker Services

When you run `make docker-up`:

| Service        | Port | Description                          |
|----------------|------|--------------------------------------|
| redis          | 6379 | Message broker for Celery            |
| app            | -    | Runs sync once on startup            |
| celery-worker  | -    | Processes Celery tasks               |
| celery-beat    | -    | Scheduler (triggers hourly sync)     |
| flower         | 5555 | Monitoring dashboard                 |

---

## 🔧 Advanced Usage

### Change Sync Frequency

Edit `shopify_connector/celery_app.py`:

```python
# Every 15 minutes
"schedule": crontab(minute="*/15")

# Twice daily (midnight and noon)
"schedule": crontab(hour="0,12")

# Every Monday at 9am
"schedule": crontab(hour=9, day_of_week=1)
```

### Custom Days Lookback

```bash
# Sync last 30 days instead of 14
DAYS_LOOKBACK=30 make sync-docker
```

### Force Resync (Ignore Idempotency)

Currently processes each order once. To reprocess all orders:

```bash
# Clear all processed orders from database
poetry run python manage.py shell
>>> from shopify_connector.utils.db_idempotency import DatabaseIdempotencyTracker
>>> tracker = DatabaseIdempotencyTracker()
>>> tracker.clear()

# Run sync
make sync-docker
```

**Clear specific orders:**
```bash
poetry run python manage.py shell
>>> from shopify_connector.models.django_models import ProcessedOrder
>>> ProcessedOrder.objects.filter(shopify_order_id="123456789").delete()
```

---

## 🚨 Troubleshooting

### No orders found?

```bash
# Check configuration
cat .env | grep DAYS_LOOKBACK

# Check Shopify credentials
cat .env | grep SHOPIFY
```

### Celery worker not processing?

```bash
# Check Redis
docker-compose exec redis redis-cli ping
# Should return: PONG

# Check worker logs
docker-compose logs -f celery-worker
```

### Task stuck/failed?

```bash
# Check Flower dashboard
open http://localhost:5555

# View detailed logs
docker-compose logs -f celery-worker | grep ERROR
```

---

## 📦 Tech Stack

- **Language**: Python 3.10+
- **Framework**: Django (management commands, app structure)
- **Task Queue**: Celery + Redis
- **GraphQL**: ariadne-codegen (type-safe client generation)
- **Validation**: Pydantic v2 (EmailStr, field validators)
- **HTTP Client**: httpx (async)
- **CLI**: Click + Rich (beautiful terminal output)
- **Monitoring**: Flower
- **Packaging**: Poetry
- **Containers**: Docker + docker-compose

---

## 📝 License

MIT License - See LICENSE file

---

## 🙋 Support

For detailed explanations:
- **How does it work?** → [HOW_IT_WORKS.md](HOW_IT_WORKS.md)
- **Quick commands?** → [QUICK_REFERENCE.md](QUICK_REFERENCE.md)
- **Docker setup?** → [DOCKER_GUIDE.md](DOCKER_GUIDE.md)

---

**Built with ❤️ using Claude Code (Sonnet 4.5)**
