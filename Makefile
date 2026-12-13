.PHONY: install test lint typecheck demo
install:
	pip install -e ".[dev]"
test:
	pytest
lint:
	ruff check .
typecheck:
	mypy genius_brain
demo:
	PYTHONPATH=. python scripts/demo.py
