.PHONY: test build

# Run from the repository root. These targets intentionally do not install dependencies.
test:

	cd backend && python3 -m pytest -q

build:

	cd frontend && npm run build
