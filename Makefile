.PHONY: help install test lint docker-build docker-run clean

help:
	@echo "Portfolio Makefile Commands:"
	@echo "  make install-all    - Install all project dependencies"
	@echo "  make test-all       - Run all project tests"
	@echo "  make lint-all       - Lint all projects"
	@echo "  make docker-build   - Build all Docker images"
	@echo "  make coverage       - Run tests with coverage"
	@echo "  make clean          - Clean up build artifacts"

# Install all projects
install-all:
	@echo "Installing Log Analyzer..."
	cd projects/log-analyzer && pip install -e ".[dev]"
	@echo "Installing Rate Limiter..."
	cd projects/rate-limiter && npm install
	@echo "Installing LRU Cache..."
	cd projects/lru-cache && pip install -e ".[dev]"
	@echo "\nAll projects installed!"

# Test all projects
test-all:
	@echo "Testing Log Analyzer..."
	cd projects/log-analyzer && pytest tests/
	@echo "\nTesting Rate Limiter..."
	cd projects/rate-limiter && npm test
	@echo "\nTesting LRU Cache..."
	cd projects/lru-cache && pytest tests/
	@echo "\nAll tests passed!"

# Lint all projects
lint-all:
	@echo "Linting Log Analyzer..."
	cd projects/log-analyzer && flake8 src/ tests/
	@echo "Linting Rate Limiter..."
	cd projects/rate-limiter && npm run lint
	@echo "\nAll projects linted!"

# Docker builds
docker-build-all:
	@echo "Building Log Analyzer image..."
	cd projects/log-analyzer && docker build -t log-analyzer:latest .
	@echo "Building Rate Limiter image..."
	cd projects/rate-limiter && docker build -t rate-limiter:latest .
	@echo "Building LRU Cache image..."
	cd projects/lru-cache && docker build -t lru-cache:latest .
	@echo "\nAll Docker images built!"

# Coverage report
coverage:
	@echo "Running coverage for Python projects..."
	cd projects/log-analyzer && pytest --cov=src tests/
	cd projects/lru-cache && pytest --cov=src tests/

# Load tests
load-test:
	@echo "Running load tests..."
	cd projects/log-analyzer && python benchmarks/performance_test.py
	cd projects/rate-limiter && npm run benchmark
	cd projects/lru-cache && python benchmarks/performance_test.py

# Clean
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type d -name "node_modules" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "dist" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "build" -exec rm -rf {} + 2>/dev/null || true
	@echo "Cleaned all build artifacts"