up:
	docker compose up --build -d

down:
	docker compose down

test:
	python -m pytest -q

logs:
	docker compose logs -f app
