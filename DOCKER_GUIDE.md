# Docker & Celery Quick Reference

## One-Command Start

```bash
make docker-up
```

This starts:
- ✅ Redis (port 6379)
- ✅ Main App (runs once and exits)
- ✅ Celery Worker (processes tasks)
- ✅ Celery Beat (schedules tasks hourly)
- ✅ Flower (monitoring at http://localhost:5555)

## Common Commands

```bash
# View all logs
make docker-logs

# View specific service logs
docker-compose logs -f celery-worker
docker-compose logs -f celery-beat
docker-compose logs -f flower

# Stop everything
make docker-down

# Restart services
make docker-restart

# Clean everything (including volumes)
make docker-clean
```

## Manually Trigger Order Sync

```bash
# Option 1: Using Celery task
docker-compose exec celery-worker celery -A shopify_connector.celery_app call shopify_connector.tasks.sync_orders_task

# Option 2: Run the main app
docker-compose run --rm app python -m shopify_connector.main
```

## Check Celery Status

```bash
# Active tasks
docker-compose exec celery-worker celery -A shopify_connector.celery_app inspect active

# Scheduled tasks
docker-compose exec celery-worker celery -A shopify_connector.celery_app inspect scheduled

# Worker stats
docker-compose exec celery-worker celery -A shopify_connector.celery_app inspect stats
```

## Flower Dashboard

Open in browser: **http://localhost:5555**

Features:
- Real-time task monitoring
- Task history and results
- Worker statistics
- Task execution graphs
- Revoke/terminate tasks

## Environment Variables

Edit `.env` file:

```env
# Shopify Configuration
SHOPIFY_SHOP_URL=everstox-coding-challenge.myshopify.com
SHOPIFY_API_TOKEN=shpat_your_actual_token_here_replace_this

# everstox Configuration
EVERSTOX_API_URL=https://api.demo.everstox.com
EVERSTOX_SHOP_ID=your-shop-id

# Application Settings
DRY_RUN=true  # Set to false to actually send orders
DAYS_LOOKBACK=14
LOG_LEVEL=INFO

# Tag Filtering
TAG_BLACKLIST=cancelled,fraud,test
TAG_WHITELIST=
```

## Customizing Celery Schedule

Edit `shopify_connector/celery_app.py`:

```python
app.conf.beat_schedule = {
    "sync-orders-every-hour": {
        "task": "shopify_connector.tasks.sync_orders_task",
        "schedule": crontab(minute=0),  # Every hour
    },
    # Add more schedules:
    # "sync-orders-every-15min": {
    #     "task": "shopify_connector.tasks.sync_orders_task",
    #     "schedule": crontab(minute="*/15"),
    # },
}
```

Then rebuild and restart:

```bash
make docker-build
make docker-restart
```

## Scaling Celery Workers

Edit `docker-compose.yml`:

```yaml
celery-worker:
  # ... other config ...
  command: celery -A shopify_connector.celery_app worker --loglevel=info --concurrency=4
  # or run multiple worker instances
  deploy:
    replicas: 3
```

## Troubleshooting

### Redis connection errors

```bash
# Check if Redis is running
docker-compose ps redis

# View Redis logs
docker-compose logs redis

# Restart Redis
docker-compose restart redis
```

### Celery worker not processing tasks

```bash
# Check worker status
docker-compose ps celery-worker

# View worker logs
docker-compose logs -f celery-worker

# Restart worker
docker-compose restart celery-worker
```

### View all container status

```bash
docker-compose ps
```

### Access shell in a container

```bash
# Main app
docker-compose run --rm app /bin/bash

# Celery worker
docker-compose exec celery-worker /bin/bash
```

## Production Deployment

For production, consider:

1. **Use Docker Swarm or Kubernetes** instead of docker-compose
2. **External Redis** (managed service like AWS ElastiCache)
3. **PostgreSQL database** for production (instead of SQLite)
4. **Persistent volumes** for database
5. **Monitoring** (Prometheus + Grafana)
6. **Log aggregation** (ELK stack or CloudWatch)
7. **Secrets management** (Vault, AWS Secrets Manager)
8. **Health checks** and auto-restart policies
9. **Resource limits** (CPU/memory)

Example production docker-compose snippet:

```yaml
celery-worker:
  # ... other config ...
  deploy:
    replicas: 3
    resources:
      limits:
        cpus: '1'
        memory: 512M
      reservations:
        cpus: '0.5'
        memory: 256M
    restart_policy:
      condition: on-failure
      delay: 5s
      max_attempts: 3
```
