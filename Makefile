.PHONY: init up down logs test build seed preview
init:
	python3 scripts/init-env.py
up: init
	bash scripts/compose.sh up --build -d
down:
	bash scripts/compose.sh down
logs:
	bash scripts/compose.sh logs -f --tail=100
test:
	@if [ -x Backend/.venv/bin/pytest ]; then cd Backend && .venv/bin/pytest -q; else bash scripts/compose.sh exec -T api pytest -q; fi
build:
	@if [ -d Frontend/node_modules ]; then cd Frontend && npm run build; else bash scripts/compose.sh build web; fi
seed:
	bash scripts/compose.sh exec api python -m app.infrastructure.seed
preview:
	bash scripts/preview.sh
