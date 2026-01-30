.PHONY: install schema codegen run test clean help docker-build docker-up docker-down docker-logs celery-worker flower

help:
	@echo "╔════════════════════════════════════════════════════════════════╗"
	@echo "║  Shopify-everstox Connector - Available Commands              ║"
	@echo "╚════════════════════════════════════════════════════════════════╝"
	@echo ""
	@echo "📦 Local Development:"
	@echo "  make install         Install dependencies using poetry"
	@echo "  make run             Run the connector locally"
	@echo "  make test            Run pytest test suite"
	@echo "  make clean           Clean generated files and caches"
	@echo ""
	@echo "🔧 Code Generation:"
	@echo "  make schema          Download Shopify GraphQL schema"
	@echo "  make codegen         Generate typed client with ariadne-codegen"
	@echo ""
	@echo "🐳 Docker Commands:"
	@echo "  make docker-build    Build Docker images"
	@echo "  make docker-up       Start all services (app + Redis + Celery)"
	@echo "  make docker-down     Stop all services"
	@echo "  make docker-logs     View logs from all containers"
	@echo "  make docker-restart  Restart all services"
	@echo ""
	@echo "⚡ Celery Commands:"
	@echo "  make celery-worker   Run Celery worker locally"
	@echo "  make celery-beat     Run Celery beat (scheduler) locally"
	@echo "  make flower          Open Flower dashboard (Celery monitoring)"
	@echo ""
	@echo "🔄 Sync Commands:"
	@echo "  make sync            Trigger order sync via Django + Celery (waits for result)"
	@echo "  make sync-async      Trigger order sync in background (async mode)"
	@echo "  make sync-docker     Trigger order sync in Docker environment"
	@echo ""
	@echo "🚀 Quick Start:"
	@echo "  make docker-up       # Starts everything with one command!"
	@echo "  make sync-docker     # Trigger a sync manually"
	@echo ""

install:
	@echo "Installing dependencies..."
	poetry install

schema:
	@echo "Creating minimal Shopify GraphQL schema..."
	@echo "For production, download the full schema from Shopify GraphQL docs"
	poetry run python download_schema.py

codegen:
	@echo "=== Generating typed Python client with ariadne-codegen ==="
	@echo ""
	@echo "What ariadne-codegen does:"
	@echo "  1. Reads GraphQL schema from graphql/schema.graphql"
	@echo "  2. Reads your queries from graphql/queries/*.graphql"
	@echo "  3. Generates type-safe Python client code with:"
	@echo "     - Pydantic models for all GraphQL types"
	@echo "     - Typed query methods"
	@echo "     - Full IDE autocomplete support"
	@echo "  4. Outputs to shopify_connector/generated/"
	@echo ""
	@echo "Command: poetry run ariadne-codegen"
	@echo ""
	poetry run ariadne-codegen
	@echo ""
	@echo "✓ Generated client available in shopify_connector/generated/"

run:
	@echo "Running Shopify to everstox connector..."
	poetry run python -m shopify_connector.main

test:
	@echo "Running tests..."
	poetry run pytest

clean:
	@echo "Cleaning up..."
	rm -rf shopify_connector/generated/
	rm -rf .pytest_cache/
	rm -rf __pycache__/
	rm -rf **/__pycache__/
	rm -rf .processed_orders.json
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

# ============================================================================
# Docker Commands
# ============================================================================

docker-build:
	@echo "🐳 Building Docker images..."
	docker-compose build

docker-up:
	@echo "🚀 Starting all services..."
	@echo ""
	@echo "Services starting:"
	@echo "  - Redis (message broker)"
	@echo "  - App (order sync)"
	@echo "  - Celery Worker (async tasks)"
	@echo "  - Celery Beat (scheduler)"
	@echo "  - Flower (monitoring at http://localhost:5555)"
	@echo ""
	docker-compose up -d
	@echo ""
	@echo "✓ All services started!"
	@echo "  View logs: make docker-logs"
	@echo "  Monitor Celery: http://localhost:5555"

docker-down:
	@echo "🛑 Stopping all services..."
	docker-compose down

docker-logs:
	@echo "📋 Viewing logs (Ctrl+C to exit)..."
	docker-compose logs -f

docker-restart:
	@echo "🔄 Restarting all services..."
	docker-compose restart

docker-clean:
	@echo "🧹 Cleaning Docker resources..."
	docker-compose down -v
	docker system prune -f

# ============================================================================
# Celery Commands (Local Development)
# ============================================================================

celery-worker:
	@echo "⚡ Starting Celery worker..."
	@echo "Note: Ensure Redis is running (make docker-up or run Redis separately)"
	REDIS_URL=redis://localhost:6379/0 poetry run celery -A shopify_connector.celery_app worker --loglevel=info --concurrency=2

celery-beat:
	@echo "⏰ Starting Celery beat (scheduler)..."
	@echo "Note: Ensure Redis is running"
	REDIS_URL=redis://localhost:6379/0 poetry run celery -A shopify_connector.celery_app beat --loglevel=info

flower:
	@echo "🌸 Starting Flower (Celery monitoring)..."
	@echo "Dashboard will be available at http://localhost:5555"
	@echo "Note: Ensure Redis is running"
	REDIS_URL=redis://localhost:6379/0 poetry run celery -A shopify_connector.celery_app flower --port=5555

# ============================================================================
# Combined Commands
# ============================================================================

dev: docker-up
	@echo "✓ Development environment ready!"
	@echo ""
	@echo "Next steps:"
	@echo "  1. View logs: make docker-logs"
	@echo "  2. Monitor Celery: http://localhost:5555"
	@echo "  3. Run tests: make test"

stop: docker-down
	@echo "✓ All services stopped"

# ============================================================================
# Sync Commands (Django + Celery Integration)
# ============================================================================

sync:
	@echo "🔄 Triggering order sync via Django management command..."
	@echo "   (Uses Celery task queue, waits for result)"
	@echo ""
	poetry run python manage.py sync_shopify_orders

sync-async:
	@echo "🔄 Triggering order sync in background (async mode)..."
	@echo ""
	poetry run python manage.py sync_shopify_orders --async
	@echo ""
	@echo "✓ Task queued! Monitor via:"
	@echo "  - Flower: http://localhost:5555"
	@echo "  - Logs: make docker-logs"

sync-docker:
	@echo "🔄 Triggering order sync in Docker environment..."
	@echo ""
	docker-compose exec app python manage.py sync_shopify_orders
	@echo ""
	@echo "✓ Sync completed! Check logs: make docker-logs"

sync-docker-async:
	@echo "🔄 Triggering order sync in Docker (async mode)..."
	@echo ""
	docker-compose exec app python manage.py sync_shopify_orders --async
	@echo ""
	@echo "✓ Task queued! Monitor via Flower: http://localhost:5555"
