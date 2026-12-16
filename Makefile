BACKEND_PORT ?= 8000
FRONTEND_PORT ?= 5000

.PHONY: install-backend install-frontend run-backend run-frontend db-setup

install-backend:
	python3 -m venv backend/.venv
	backend/.venv/bin/pip install -r backend/requirements.txt

install-frontend:
	cd frontend && npm install

run-backend:
	cd backend && .venv/bin/uvicorn main:app --host 0.0.0.0 --port $(BACKEND_PORT)

run-frontend:
	$(if $(BASE_BE_ENDPOINT),,$(error BASE_BE_ENDPOINT is not set))
	printf 'VITE_API_BASE_URL=%s\nVITE_BASE_BE_ENDPOINT=%s\n' "$(BASE_BE_ENDPOINT)" "$(BASE_BE_ENDPOINT)" > frontend/.env
	cd frontend && npm run dev -- --host 0.0.0.0 --port $(FRONTEND_PORT)

db-setup:
	cd backend && mkdir -p alembic/versions
	cd backend && .venv/bin/alembic upgrade head
