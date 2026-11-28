.PHONY: install dev test demo lint clean

install:
	python -m pip install -e .

dev:
	python -m pip install -e ".[dev]"

test:
	pytest -q

demo:
	mathmodel demo ./demo --force
	mathmodel status ./demo

lint:
	ruff check src tests

clean:
	rm -rf build dist .pytest_cache .ruff_cache
	find . -name "__pycache__" -type d -prune -exec rm -rf {} +
