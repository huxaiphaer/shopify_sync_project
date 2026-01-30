# Quick Reference Card

## 🚀 Start Everything (One Command)
```bash
make docker-up
```

## 👀 Watch in Real-Time
```bash
make docker-logs
```

## 🌸 Open Monitoring Dashboard
```
http://localhost:5555
```

## ⚡ Trigger Sync Manually
```bash
docker-compose exec celery-worker celery -A shopify_connector.celery_app call shopify_connector.tasks.sync_orders_task
```

## 🛑 Stop Everything
```bash
make docker-down
```

---

## 📊 What You'll See

### 1. GraphQL Queries to Shopify
```
INFO: Fetching orders with filter: created_at:>='2026-01-16' AND financial_status:paid...
INFO: Fetched 3 orders in this page
```

### 2. Order Processing
```
INFO: Processing order #1001
INFO: Selected priority: 50 from tags: ['priority:50']
INFO: Successfully transformed order #1001 with 2 items
```

### 3. everstox Payload (DRY RUN)
```
================================================================================
DRY RUN - Order would be sent to everstox
================================================================================
URL: https://api.demo.everstox.com/shops/demo-shop-123/orders
Payload:
{
  "order_number": "#1001",
  "customer_email": "customer@example.com",
  "order_priority": 50,
  ...
}
================================================================================
```

### 4. Summary
```
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━┓
┃ Metric                     ┃ Count ┃
┣━━━━━━━━━━━━━━━━━━━━━━━━━━━━╋━━━━━━━┫
│ Total Orders Fetched       │     3 │
│ Successfully Prepared      │     2 │
└────────────────────────────┴───────┘
```

---

## 🎯 Common Tasks

### Reset & Start Fresh
```bash
make docker-down
# Clear processed orders from database
poetry run python manage.py shell -c "from shopify_connector.utils.db_idempotency import DatabaseIdempotencyTracker; DatabaseIdempotencyTracker().clear()"
make docker-up
```

### Check Celery Status
```bash
docker-compose exec celery-worker celery -A shopify_connector.celery_app inspect active
```

### View Specific Logs
```bash
docker-compose logs -f celery-worker
docker-compose logs -f celery-beat
docker-compose logs app
```

### Run Tests
```bash
make test
```

### Actually Send to everstox (Live Mode)
```bash
# Edit .env: Set DRY_RUN=false
make docker-restart
```

---

## 🔧 Customization

### Change Sync Schedule
Edit `shopify_connector/celery_app.py`:
```python
"schedule": crontab(minute="*/15")  # Every 15 minutes
```

### Change Tag Filters
Edit `.env`:
```env
TAG_BLACKLIST=cancelled,fraud,test
TAG_WHITELIST=vip,priority
```

### Change Date Range
Edit `.env`:
```env
DAYS_LOOKBACK=30  # Last 30 days instead of 14
```

---

## 🐛 Troubleshooting

### No orders found?
```bash
# Check date range and order status in .env
cat .env | grep DAYS_LOOKBACK
```

### Celery not working?
```bash
# Check Redis
docker-compose exec redis redis-cli ping
# Should return: PONG
```

### Want more details?
```bash
# Enable debug logging
# Edit .env: LOG_LEVEL=DEBUG
make docker-restart
```

---

## 📚 Full Documentation

- **[README.md](README.md)** - Complete documentation
- **[WALKTHROUGH.md](WALKTHROUGH.md)** - Step-by-step guide with examples
- **[DOCKER_GUIDE.md](DOCKER_GUIDE.md)** - Docker & Celery reference
- **[AI_NOTES.md](AI_NOTES.md)** - Development journal

---

## 💡 Pro Tips

1. **View logs in color**: `make docker-logs`
2. **Monitor tasks**: Open http://localhost:5555
3. **Save logs**: `docker-compose logs app > results.log`
4. **Filter logs**: `docker-compose logs app | grep "Successfully"`
5. **Quick restart**: `make docker-restart`

---

## 🎬 Typical Workflow

```bash
# 1. Start services
make docker-up

# 2. Open Flower dashboard
open http://localhost:5555

# 3. Watch logs in another terminal
make docker-logs

# 4. Trigger sync manually (optional)
docker-compose exec celery-worker celery -A shopify_connector.celery_app call shopify_connector.tasks.sync_orders_task

# 5. View results in logs and Flower

# 6. Stop when done
make docker-down
```

---

**Need help?** Run `make help` for all available commands.
