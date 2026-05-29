.PHONY: dev-old dev-new demo

dev-old:
	@echo "Starting Legacy Stateful Server (2025-11-25) on port 8025..."
	.venv/bin/python mcpctl/server_old.py

dev-new:
	@echo "Starting New Stateless Server (2026-07-28) on port 8026..."
	.venv/bin/python mcpctl/server_new.py

demo:
	@echo "Running Walkthrough Demo..."
	.venv/bin/python mcpctl/demo.py
