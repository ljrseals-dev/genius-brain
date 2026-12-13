.PHONY: install test lint typecheck demo

install:
	pip install -e ".[dev]"

test:
	pytest -q

lint:
	ruff check src tests

typecheck:
	mypy src

demo:
	PYTHONPATH=src python -m genius_brain.demo
