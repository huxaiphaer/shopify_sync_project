# Complete Walkthrough - See Everything in Action

## 🚀 Step-by-Step Guide to See the Connector Work

### Step 1: Start All Services

```bash
make docker-up
```

**What happens:**
- Redis starts (message broker)
- App runs once immediately and exits
- Celery worker starts and waits for tasks
- Celery Beat starts (will trigger sync every hour)
- Flower starts (monitoring dashboard)

You'll see:
```
🚀 Starting all services...

Services starting:
  - Redis (message broker)
  - App (order sync)
  - Celery Worker (async tasks)
  - Celery Beat (scheduler)
  - Flower (monitoring at http://localhost:5555)

[+] Running 5/5
 ✔ Container shopify-everstox-redis   Started
 ✔ Container shopify-everstox-app     Started
 ✔ Container shopify-everstox-celery  Started
 ✔ Container shopify-everstox-beat    Started
 ✔ Container shopify-everstox-flower  Started

✓ All services started!
  View logs: make docker-logs
  Monitor Celery: http://localhost:5555
```

---

### Step 2: Watch the Logs in Real-Time

Open a terminal and run:

```bash
make docker-logs
```

**What you'll see:**

#### GraphQL Queries to Shopify
```
shopify-everstox-app      | INFO: Fetching orders with filter: created_at:>='2026-01-16' AND financial_status:paid AND (fulfillment_status:partial OR fulfillment_status:unfulfilled)
shopify-everstox-app      | DEBUG: GraphQL cost - Requested: 52, Available: 1000, Restore rate: 50
shopify-everstox-app      | INFO: Fetched 3 orders in this page
```

#### Order Processing
```
shopify-everstox-app      | INFO: Processing order #1001
shopify-everstox-app      | DEBUG: Found valid priority 50 in tag 'priority:50'
shopify-everstox-app      | INFO: Selected priority: 50 from tags: ['priority:50', 'express']
shopify-everstox-app      | INFO: Successfully transformed order #1001 with 2 items
```

#### everstox Payload (DRY RUN)
```
shopify-everstox-app      | ================================================================================
shopify-everstox-app      | DRY RUN - Order would be sent to everstox
shopify-everstox-app      | ================================================================================
shopify-everstox-app      | URL: https://api.demo.everstox.com/shops/demo-shop-123/orders
shopify-everstox-app      | Method: POST
shopify-everstox-app      | Headers: {
shopify-everstox-app      |   "Content-Type": "application/json"
shopify-everstox-app      | }
shopify-everstox-app      | Payload:
shopify-everstox-app      | {
shopify-everstox-app      |   "shop_instance_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
shopify-everstox-app      |   "order_number": "#1001",
shopify-everstox-app      |   "order_date": "2026-01-29T10:30:00+00:00",
shopify-everstox-app      |   "customer_email": "customer@example.com",
shopify-everstox-app      |   "financial_status": "PAID",
shopify-everstox-app      |   "order_priority": 50,
shopify-everstox-app      |   "shipping_address": {
shopify-everstox-app      |     "first_name": "John",
shopify-everstox-app      |     "last_name": "Doe",
shopify-everstox-app      |     "country_code": "US",
shopify-everstox-app      |     "city": "New York",
shopify-everstox-app      |     "zip": "10001",
shopify-everstox-app      |     "address_1": "123 Main St"
shopify-everstox-app      |   },
shopify-everstox-app      |   "order_items": [
shopify-everstox-app      |     {
shopify-everstox-app      |       "quantity": 2,
shopify-everstox-app      |       "product": {
shopify-everstox-app      |         "sku": "TEST-SKU-001"
shopify-everstox-app      |       },
shopify-everstox-app      |       "price_set": [
shopify-everstox-app      |         {
shopify-everstox-app      |           "currency": "USD",
shopify-everstox-app      |           "price": 90.00,
shopify-everstox-app      |           "tax": 9.00,
shopify-everstox-app      |           "price_net_after_discount": 81.00
shopify-everstox-app      |         }
shopify-everstox-app      |       ]
shopify-everstox-app      |     }
shopify-everstox-app      |   ]
shopify-everstox-app      | }
shopify-everstox-app      | ================================================================================
```

#### Summary
```
shopify-everstox-app      | ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━┓
shopify-everstox-app      | ┃ Metric                     ┃ Count ┃
shopify-everstox-app      | ┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━┩
shopify-everstox-app      | │ Total Orders Fetched       │     3 │
shopify-everstox-app      | │ Already Processed (Skipped)│     0 │
shopify-everstox-app      | │ Filtered by Tags           │     1 │
shopify-everstox-app      | │ Transformation Failed      │     0 │
shopify-everstox-app      | │ Successfully Prepared      │     2 │
shopify-everstox-app      | │ Errors                     │     0 │
shopify-everstox-app      | └────────────────────────────┴───────┘
shopify-everstox-app      |
shopify-everstox-app      | Sync complete!
```

---

### Step 3: Monitor with Flower Dashboard

Open your browser: **http://localhost:5555**

**What you'll see:**

1. **Dashboard**:
   - Active workers
   - Task statistics
   - Success/failure rates

2. **Tasks Tab**:
   - All executed tasks
   - Task status (SUCCESS, PENDING, FAILURE)
   - Execution time
   - Task arguments

3. **Workers Tab**:
   - Worker status
   - Active tasks
   - Processed tasks count

4. **Monitor Tab**:
   - Real-time task execution graph
   - Task throughput

---

### Step 4: Manually Trigger a Sync (See It Happen Now)

Instead of waiting for the hourly schedule, trigger manually:

```bash
# Open a new terminal
docker-compose exec celery-worker celery -A shopify_connector.celery_app call shopify_connector.tasks.sync_orders_task
```

**Immediately check the logs:**
```bash
make docker-logs
```

You'll see the sync happen in real-time!

---

### Step 5: See Specific Service Logs

To focus on specific components:

#### Just the Celery Worker (task processing)
```bash
docker-compose logs -f celery-worker
```

#### Just the Celery Beat (scheduler)
```bash
docker-compose logs -f celery-beat
```

**Celery Beat shows:**
```
[2026-01-30 12:00:00,123: INFO/Beat] Scheduler: Sending due task sync-orders-every-hour (shopify_connector.tasks.sync_orders_task)
```

#### Just the Main App (initial run)
```bash
docker-compose logs app
```

---

## 🎯 How the GraphQL Query Works

### What Gets Sent to Shopify

The connector sends this GraphQL query:

```graphql
query GetOrders($query: String!, $first: Int!, $after: String) {
  orders(query: $query, first: $first, after: $after) {
    pageInfo {
      hasNextPage
      endCursor
    }
    edges {
      node {
        id
        name
        createdAt
        email
        tags
        displayFinancialStatus
        displayFulfillmentStatus
        lineItems(first: 100) {
          edges {
            node {
              sku
              quantity
              fulfillableQuantity
              # ... more fields
            }
          }
        }
      }
    }
  }
}
```

### Variables Sent
```json
{
  "query": "created_at:>='2026-01-16' AND financial_status:paid AND (fulfillment_status:partial OR fulfillment_status:unfulfilled)",
  "first": 50,
  "after": null
}
```

### Pagination
The connector automatically handles pagination:
```
INFO: Fetched 50 orders in this page
DEBUG: More pages available. Next cursor: eyJsYXN0X2lkIjo...
INFO: Fetched 50 orders in this page
DEBUG: More pages available. Next cursor: eyJsYXN0X2lkIjo...
INFO: Fetched 23 orders in this page
INFO: No more pages to fetch
```

---

## 🔄 How Often Does It Query?

### Automatic (Celery Beat Schedule)
- **Default**: Every hour at minute 0
- **Configurable in**: `shopify_connector/celery_app.py`

Check when next run is scheduled:
```bash
docker-compose exec celery-worker celery -A shopify_connector.celery_app inspect scheduled
```

### Manual Trigger
Anytime you want:
```bash
docker-compose exec celery-worker celery -A shopify_connector.celery_app call shopify_connector.tasks.sync_orders_task
```

---

## 📊 See Results in Real-Time

### Option 1: Terminal Output (Recommended for First Run)

Run without Docker to see colorful output:
```bash
# Stop Docker services first
make docker-down

# Run locally
make run
```

You'll see:
- ✨ Colored progress bars
- 📊 Beautiful summary table
- 🔍 Detailed logs with syntax highlighting

### Option 2: Docker Logs with Filtering

```bash
# See only GraphQL queries
docker-compose logs app | grep "GraphQL\|Fetched"

# See only transformed orders
docker-compose logs app | grep "Successfully transformed"

# See only everstox payloads
docker-compose logs app | grep -A 50 "DRY RUN"

# See only summary
docker-compose logs app | grep -A 10 "Metric"
```

### Option 3: Follow Live

```bash
# Follow all logs live
docker-compose logs -f --tail=50

# Follow just worker
docker-compose logs -f celery-worker --tail=50
```

---

## 🧪 Test Scenarios

### Scenario 1: See a Fresh Sync

```bash
# 1. Clear processed orders from database
docker-compose exec app poetry run python manage.py shell -c "from shopify_connector.utils.db_idempotency import DatabaseIdempotencyTracker; DatabaseIdempotencyTracker().clear()"

# 2. Trigger sync
docker-compose exec celery-worker celery -A shopify_connector.celery_app call shopify_connector.tasks.sync_orders_task

# 3. Watch logs
make docker-logs
```

### Scenario 2: See Idempotency in Action

```bash
# 1. Run sync
docker-compose exec celery-worker celery -A shopify_connector.celery_app call shopify_connector.tasks.sync_orders_task

# 2. Run again immediately
docker-compose exec celery-worker celery -A shopify_connector.celery_app call shopify_connector.tasks.sync_orders_task

# 3. Check logs - you'll see "Already Processed (Skipped)"
make docker-logs
```

### Scenario 3: See Tag Filtering

```bash
# 1. Edit .env
TAG_BLACKLIST=test,fraud,cancelled

# 2. Restart services
make docker-restart

# 3. Trigger sync
docker-compose exec celery-worker celery -A shopify_connector.celery_app call shopify_connector.tasks.sync_orders_task

# 4. Look for "Filtering out order" messages
make docker-logs
```

### Scenario 4: Actually Send to everstox (Live)

```bash
# 1. Edit .env
DRY_RUN=false
EVERSTOX_SHOP_ID=your-real-shop-id

# 2. Restart
make docker-restart

# 3. Trigger sync
docker-compose exec celery-worker celery -A shopify_connector.celery_app call shopify_connector.tasks.sync_orders_task

# 4. Watch - you'll see actual HTTP POST requests
make docker-logs
```

---

## 📈 Monitor Performance

### Check Task Execution Time

In Flower (http://localhost:5555):
1. Click "Tasks" tab
2. Sort by "Runtime"
3. See how long each sync takes

### Check GraphQL Cost

In logs:
```
DEBUG: GraphQL cost - Requested: 52, Available: 948, Restore rate: 50
```

This shows:
- **Requested**: Cost of this query (52 points)
- **Available**: Remaining budget (948 points)
- **Restore rate**: Points restored per second (50/sec)

### Check Worker Stats

```bash
docker-compose exec celery-worker celery -A shopify_connector.celery_app inspect stats
```

Shows:
- Total tasks processed
- Tasks per second
- Pool size
- Active tasks

---

## 🐛 Debugging

### See Full GraphQL Query

Edit `shopify_connector/services/shopify_client.py`, add:

```python
logger.debug(f"GraphQL Query: {query}")
logger.debug(f"GraphQL Variables: {variables}")
```

Then:
```bash
# Set LOG_LEVEL=DEBUG in .env
make docker-restart
make docker-logs
```

### See Full Response

Add to `shopify_client.py`:

```python
logger.debug(f"GraphQL Response: {json.dumps(data, indent=2)}")
```

### Test Single Order

Create a test script:

```bash
docker-compose run --rm app python -c "
import asyncio
from shopify_connector.services.shopify_client import ShopifyClient

async def test():
    client = ShopifyClient()
    async for order in client.fetch_orders():
        print(f'Order: {order[\"name\"]}')
        print(f'Tags: {order[\"tags\"]}')
        print(f'Items: {len(order[\"lineItems\"][\"edges\"])}')
        break

asyncio.run(test())
"
```

---

## ✅ Verification Checklist

After running `make docker-up`, verify:

```bash
# 1. All containers running
docker-compose ps
# Should show: redis, app (exited 0), celery-worker (Up), celery-beat (Up), flower (Up)

# 2. Redis is accessible
docker-compose exec redis redis-cli ping
# Should return: PONG

# 3. Celery worker is registered
docker-compose exec celery-worker celery -A shopify_connector.celery_app inspect active_queues
# Should show: celery queue

# 4. Flower is accessible
curl http://localhost:5555
# Should return HTML

# 5. Logs show successful sync
docker-compose logs app | grep "Sync complete"
# Should show success message

# 6. Processed orders tracked in database
poetry run python manage.py shell
>>> from shopify_connector.models.django_models import ProcessedOrder
>>> ProcessedOrder.objects.all()
# Should show processed orders from database
```

---

## 🎬 Complete Example Session

```bash
# Terminal 1: Start services
make docker-up

# Terminal 2: Watch logs
make docker-logs

# Terminal 3: Trigger manual sync
docker-compose exec celery-worker celery -A shopify_connector.celery_app call shopify_connector.tasks.sync_orders_task

# Terminal 4: Open Flower
open http://localhost:5555  # or just open in browser

# You'll see:
# - Terminal 2: Real-time logs with GraphQL queries and everstox payloads
# - Terminal 3: Task ID confirmation
# - Terminal 4: Task execution in Flower dashboard
```

**Expected Output in Terminal 2:**
1. "Starting order sync task"
2. "Fetching orders with filter..."
3. "Fetched X orders"
4. "Selected priority: 50"
5. "Successfully transformed order #1001"
6. "DRY RUN - Order would be sent to everstox" with full JSON
7. Summary table with metrics
8. "Order sync completed"

---

## 💡 Pro Tips

1. **Save logs to file**:
   ```bash
   docker-compose logs app > sync_results.log
   ```

2. **Pretty print JSON payloads**:
   ```bash
   docker-compose logs app | grep -A 100 "Payload:" | python -m json.tool
   ```

3. **Count orders processed**:
   ```bash
   docker-compose logs app | grep "Successfully prepared" | awk '{print $NF}'
   ```

4. **Monitor in real-time with grep**:
   ```bash
   docker-compose logs -f | grep --color -E "ERROR|SUCCESS|DRY RUN"
   ```

5. **Export Flower tasks to CSV**:
   In Flower UI, go to Tasks tab, click "Export to CSV"

---

## 🎯 Quick Commands Summary

```bash
# See everything
make docker-up && make docker-logs

# Trigger sync manually
docker-compose exec celery-worker celery -A shopify_connector.celery_app call shopify_connector.tasks.sync_orders_task

# Monitor dashboard
open http://localhost:5555

# Stop everything
make docker-down

# Clean and restart
make docker-clean && make docker-up
```

That's it! You now have complete visibility into the entire process. 🚀
