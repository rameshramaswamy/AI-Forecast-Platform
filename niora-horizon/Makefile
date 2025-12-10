.PHONY: up down build logs test migration migrate lint

# Run the platform
up:
	cd infrastructure/docker && docker-compose up -d

# Stop the platform
down:
	cd infrastructure/docker && docker-compose down

# Rebuild containers
build:
	cd infrastructure/docker && docker-compose up -d --build

# Tail logs
logs:
	cd infrastructure/docker && docker-compose logs -f api

# Run Tests
test:
	cd infrastructure/docker && docker-compose exec -T api pytest

# Create a new migration file (Usage: make migration msg="add_users")
migration:
	cd infrastructure/docker && docker-compose exec api alembic revision --autogenerate -m "$(msg)"

# Apply migrations
migrate:
	cd infrastructure/docker && docker-compose exec api alembic upgrade head

# Run Linter (Ruff)
lint:
	cd backend && ruff check . --fix