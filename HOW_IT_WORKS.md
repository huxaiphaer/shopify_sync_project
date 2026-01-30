# How the Shopify-everstox Connector Works

## 📊 Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          SHOPIFY GRAPHQL API                            │
│                  everstox-coding-challenge.myshopify.com                │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │
                               │ GraphQL Query
                               │ Filter: created_at >= 14 days ago
                               │         financial_status = paid
                               │         fulfillment_status = partial/unfulfilled
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     SHOPIFY CLIENT (Python)                             │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ • Executes GraphQL query                                        │   │
│  │ • Handles pagination (50 orders per page)                       │   │
│  │ • Monitors GraphQL cost (budget: 1000 points)                   │   │
│  │ • Exponential backoff on rate limits                            │   │
│  │ • Yields orders one by one                                      │   │
│  └─────────────────────────────────────────────────────────────────┘   │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │
                               │ Raw Shopify Order JSON
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                       TAG HANDLER (Filter)                              │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ 1. Check idempotency (already processed?)                       │   │
│  │ 2. Check whitelist (if defined, order must have whitelisted tag)│   │
│  │ 3. Check blacklist (order must not have blacklisted tag)        │   │
│  │ 4. Parse priority (regex match from tags: priority:50)          │   │
│  └─────────────────────────────────────────────────────────────────┘   │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │
                               │ Approved Orders
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    ORDER TRANSFORMER (Transform)                        │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ 1. Extract shipping & billing addresses                         │   │
│  │ 2. Process line items:                                          │   │
│  │    • Only include unfulfilled quantities (fulfillableQuantity)  │   │
│  │    • Skip items with fulfillableQuantity = 0                    │   │
│  │    • Calculate prices (net, gross, tax) per item                │   │
│  │ 3. Calculate shipping price                                     │   │
│  │ 4. Map to everstox Pydantic models                              │   │
│  │ 5. Validate with Pydantic (email, priority 1-99, etc.)          │   │
│  └─────────────────────────────────────────────────────────────────┘   │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │
                               │ everstox Order (Pydantic Model)
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                   EVERSTOX CLIENT (Send/Log)                            │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ IF DRY_RUN=true:                                                │   │
│  │   • Log full JSON payload                                       │   │
│  │   • Log target URL                                              │   │
│  │   • Mark as processed                                           │   │
│  │                                                                  │   │
│  │ IF DRY_RUN=false:                                               │   │
│  │   • POST to https://api.demo.everstox.com/shops/{id}/orders    │   │
│  │   • Handle response                                             │   │
│  │   • Mark as processed if successful                             │   │
│  └─────────────────────────────────────────────────────────────────┘   │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │
                               │ Result
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                      IDEMPOTENCY TRACKER                                │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ Save processed order to Django database (ProcessedOrder model)  │   │
│  │ Tracks: order ID, status, timestamps, errors                    │   │
│  │ Prevents duplicate processing on next run                       │   │
│  │ Supports distributed workers with atomic DB operations          │   │
│  └─────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Execution Modes

### Mode 1: Direct CLI Run
```bash
make run
# or
poetry run python -m shopify_connector.main
```

**Flow:**
1. Script starts
2. Fetches all eligible orders
3. Processes each order synchronously
4. Prints summary
5. Exits

**Use case:** Quick manual sync, testing, development

---

### Mode 2: Docker with Celery (Production)
```bash
make docker-up
```

**Flow:**
1. **Redis** starts (message broker)
2. **Main App** runs once immediately (one-time sync)
3. **Celery Worker** starts and waits for tasks
4. **Celery Beat** starts (scheduler)
5. **Flower** starts (monitoring dashboard)

Every hour, Celery Beat triggers:
```
Celery Beat → Redis → Celery Worker → Sync Orders Task
```

**Use case:** Production deployment, scheduled syncs, scalability

---

## 🕐 Query Frequency

### Automatic (with Celery Beat)
- **Default**: Every hour at minute 0 (00:00, 01:00, 02:00, ...)
- **Configurable in**: `shopify_connector/celery_app.py`

```python
app.conf.beat_schedule = {
    "sync-orders-every-hour": {
        "task": "shopify_connector.tasks.sync_orders_task",
        "schedule": crontab(minute=0),  # Every hour
    },
}
```

**Change to every 15 minutes:**
```python
"schedule": crontab(minute="*/15")
```

**Change to twice daily:**
```python
"schedule": crontab(hour="0,12")  # Midnight and noon
```

---

## 📡 GraphQL Query Details

### What We Ask Shopify For

**Query String:**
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
        totalPriceSet { shopMoney { amount currencyCode } }
        subtotalPriceSet { shopMoney { amount currencyCode } }
        totalShippingPriceSet { shopMoney { amount currencyCode } }
        totalTaxSet { shopMoney { amount currencyCode } }
        shippingAddress { firstName lastName address1 city zip countryCode ... }
        billingAddress { firstName lastName address1 city zip countryCode ... }
        lineItems(first: 100) {
          edges {
            node {
              sku
              quantity
              fulfillableQuantity
              originalUnitPriceSet { shopMoney { amount currencyCode } }
              discountedUnitPriceSet { shopMoney { amount currencyCode } }
              taxLines { rate priceSet { shopMoney { amount } } }
            }
          }
        }
      }
    }
  }
}
```

**Variables:**
```json
{
  "query": "created_at:>='2026-01-16' AND financial_status:paid AND (fulfillment_status:partial OR fulfillment_status:unfulfilled)",
  "first": 50,
  "after": null  // cursor for pagination
}
```

**Query Cost:**
- ~50 points per query (depends on fields requested)
- Shopify bucket: 1000 points
- Restore rate: 50 points/second
- Can make ~20 queries per second at most

---

## 🔀 How We Handle Partial Fulfillment

### Example Scenario

**Shopify Order #1001:**
- 5 units ordered
- 3 units already shipped
- 2 units remaining to fulfill

**What We Do:**
```python
# Line item data from Shopify
{
  "quantity": 5,           # Total ordered
  "fulfillableQuantity": 2 # Remaining to fulfill
}

# What we send to everstox
{
  "quantity": 2,  # Only the unfulfilled quantity!
  "product": {"sku": "ABC-123"}
}
```

**Key Logic:**
```python
fulfillable_qty = node.get("fulfillableQuantity", 0)

if fulfillable_qty <= 0:
    logger.debug("Skipping - already fulfilled")
    continue

order_item = OrderItem(
    quantity=fulfillable_qty,  # NOT the total quantity!
    ...
)
```

**Why?**
- Prevents duplicate shipments
- Only sends what actually needs to be fulfilled
- Handles partial fulfillment correctly

---

## 🏷️ Tag Processing Logic

### Priority Parsing

**Supported formats:**
```
priority:50   → 50
priority-75   → 75
priority_30   → 30
priority 25   → 25
p:80          → 80
p90           → 90
P-50          → 50 (case-insensitive)
```

**Code:**
```python
patterns = [
    r"priority[:\-_\s]*(\d+)",
    r"p[:\-_]?(\d+)",
]

for tag in tags:
    for pattern in patterns:
        match = re.search(pattern, tag.lower())
        if match:
            priority = int(match.group(1))
            if 1 <= priority <= 99:
                priorities.append(priority)

return max(priorities) if priorities else None
```

---

### Tag Filtering Logic

**Decision Tree:**
```
Start
  │
  ├─ Is whitelist defined?
  │   ├─ Yes → Does order have ≥1 whitelisted tag?
  │   │          ├─ No  → ❌ REJECT
  │   │          └─ Yes → Continue to blacklist check
  │   └─ No  → Continue to blacklist check
  │
  └─ Does order have any blacklisted tag?
      ├─ Yes → ❌ REJECT
      └─ No  → ✅ ACCEPT
```

**Examples:**

| Whitelist | Blacklist | Order Tags       | Result  | Reason                      |
|-----------|-----------|------------------|---------|----------------------------|
| (empty)   | test      | express          | ✅ Pass | No whitelist, not blacklisted |
| (empty)   | test      | express, test    | ❌ Fail | Blacklisted                 |
| vip       | cancelled | vip              | ✅ Pass | Whitelisted, not blacklisted |
| vip       | cancelled | vip, cancelled   | ❌ Fail | Blacklisted (even though whitelisted) |
| vip       | cancelled | standard         | ❌ Fail | Not whitelisted             |

---

## 💰 Price Calculation

### Per Line Item

**Shopify provides:**
- `originalUnitPriceSet`: Original price per unit
- `discountedUnitPriceSet`: Price after discount per unit
- `taxLines`: Array of tax info (rate, amount)

**We calculate:**
```python
# Total for this line item
total_original = original_unit_price * quantity
total_discounted = discounted_unit_price * quantity
total_discount = total_original - total_discounted

# Tax from tax_lines
total_tax = sum(tax_line.amount * quantity for tax_line in tax_lines)
tax_rate = max(tax_line.rate for tax_line in tax_lines)

# Net (before tax)
price_net = total_discounted - total_tax

# Return PriceInfo
{
    "currency": "USD",
    "price": total_discounted,           # Gross (with tax)
    "price_net_after_discount": price_net, # Net (without tax)
    "tax_amount": total_tax,
    "tax_rate": tax_rate,
    "discount": total_discount,
    "discount_gross": total_discount
}
```

### Shipping Price

**Simplified calculation:**
```python
shipping_amount = shopify_order["totalShippingPriceSet"]["shopMoney"]["amount"]
total_tax = shopify_order["totalTaxSet"]["shopMoney"]["amount"]
total_price = shopify_order["totalPriceSet"]["shopMoney"]["amount"]

# Approximate shipping tax (limitation: Shopify doesn't separate shipping tax)
tax_rate = total_tax / total_price if total_price > 0 else 0
shipping_tax = shipping_amount * tax_rate
shipping_net = shipping_amount - shipping_tax
```

**Note:** This is an approximation. In production, you'd need Shopify Plus or custom logic to get exact shipping tax.

---

## 🔐 Idempotency

**Implementation:** Django Database (SQLite/PostgreSQL)

**Model:** `ProcessedOrder` in `shopify_connector/models/django_models.py`

**Database Schema:**
```python
class ProcessedOrder(TimeStampedModel, SoftDeletableModel):
    shopify_order_id = models.CharField(max_length=100, unique=True, db_index=True)
    order_number = models.CharField(max_length=50)  # e.g., "#1001"

    class ProcessingStatus(models.TextChoices):
        SUCCESS = "SUCCESS"
        FAILED = "FAILED"
        FILTERED = "FILTERED"  # Filtered by tags
        SKIPPED = "SKIPPED"    # No items to process

    status = models.CharField(max_length=20, choices=ProcessingStatus.choices)
    processed_at = models.DateTimeField(default=timezone.now, db_index=True)
    shopify_created_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    retry_count = models.IntegerField(default=0)

    # Inherited from TimeStampedModel
    created = models.DateTimeField(auto_now_add=True)
    modified = models.DateTimeField(auto_now=True)

    # Inherited from SoftDeletableModel
    is_removed = models.BooleanField(default=False)
    removed_at = models.DateTimeField(null=True)
```

**Logic:**
```python
from shopify_connector.utils.db_idempotency import DatabaseIdempotencyTracker

tracker = DatabaseIdempotencyTracker()

# Check if processed
if tracker.is_processed(order_id):
    continue

# Mark successful
tracker.mark_processed(
    order_id=order_id,
    order_number="#1001",
    status="SUCCESS",
    shopify_created_at=datetime.now()
)

# Mark failed
tracker.mark_failed(
    order_id=order_id,
    order_number="#1001",
    error_message="API timeout",
    shopify_created_at=datetime.now()
)

# Mark filtered
tracker.mark_filtered(
    order_id=order_id,
    order_number="#1001",
    reason="Blacklisted tag 'test'",
    shopify_created_at=datetime.now()
)
```

**Benefits:**
- **Production-Ready**: Supports distributed workers with atomic database operations
- **Rich Metadata**: Tracks status, timestamps, error messages, retry counts
- **Query Capabilities**: Filter by status, date ranges, search by order ID/number
- **Admin Interface**: View and manage processed orders via Django admin at `/admin`
- **Soft Delete**: Orders can be removed without losing historical data
- **Database Agnostic**: Works with SQLite (dev) or PostgreSQL (production)

---

## 📊 Monitoring Points

### 1. Flower Dashboard (http://localhost:5555)
- Task status (SUCCESS, FAILURE, PENDING)
- Execution time per task
- Worker status
- Task history

### 2. Logs
```bash
docker-compose logs -f celery-worker
```

### 3. Metrics to Track
- Orders fetched per run
- Orders processed successfully
- Orders filtered (by tags)
- Orders failed transformation
- Average execution time
- GraphQL cost per query
- Rate limit hits

### 4. Alerts to Set Up (Production)
- Task failures > 5% of total
- Execution time > 10 minutes
- No successful runs in last 2 hours
- GraphQL throttling > 10% of requests
- Redis connection failures

---

## 🚨 Error Handling

### Network Errors
```python
try:
    response = await client.post(url, ...)
except httpx.HTTPError as e:
    if retry_count < max_retries:
        backoff = 2 ** retry_count
        await asyncio.sleep(backoff)
        return await self._execute_query(..., retry_count + 1)
    raise
```

### GraphQL Throttling
```python
if "THROTTLED" in str(error):
    backoff = min(initial_backoff * (2 ** retry_count), max_backoff)
    await asyncio.sleep(backoff)
    return await self._execute_query(..., retry_count + 1)
```

### Transformation Errors
```python
try:
    everstox_order = transformer.transform(shopify_order)
except Exception as e:
    logger.error(f"Transform failed: {e}")
    stats["failed"] += 1
    continue  # Skip this order, continue with next
```

### Missing Data
```python
if not shipping_address or not billing_address:
    logger.error("Missing required addresses")
    return None  # Skip this order
```

---

## 🎯 Summary

**What happens when you run `make docker-up`:**

1. **Redis** starts
2. **Main app** runs immediately → fetches orders → processes → exits
3. **Celery worker** starts → waits for tasks
4. **Celery Beat** starts → schedules task every hour
5. **Flower** starts → provides dashboard

**Every hour (or on manual trigger):**
1. Query Shopify GraphQL API (last 14 days, paid, unfulfilled)
2. Paginate through results (50 per page)
3. For each order:
   - Check idempotency
   - Check tag filters
   - Parse priority
   - Transform to everstox format
   - Validate with Pydantic
   - Send/log to everstox
   - Mark as processed
4. Print summary

**You can watch:**
- Logs: `make docker-logs`
- Dashboard: http://localhost:5555
- Processed orders: Django admin at http://localhost:8000/admin (after running Django server)
- Database: `db.sqlite3` (SQLite) or query PostgreSQL directly

That's the complete flow! 🚀
