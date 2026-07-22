#!/bin/bash
# FundPilot AI - Build & Package Script
set -e

VERSION=$(grep 'app_version: str =' src/core/config.py | head -1 | grep -oP '"[^"]*"' | tr -d '"')
echo "=== FundPilot AI v$VERSION Build ==="

# 1. Install dependencies
pip install build wheel twine

# 2. Build Python package
python -m build --outdir dist/
echo "Python package built: dist/"

# 3. Build Docker image (requires Docker Desktop)
if command -v docker &> /dev/null; then
    echo "Building Docker image..."
    docker build -t fundpilot-ai:$VERSION .
    docker tag fundpilot-ai:$VERSION fundpilot-ai:latest
    echo "Docker image: fundpilot-ai:$VERSION"
fi

# 4. Create release archive
RELEASE_DIR="fundpilot-ai-v$VERSION"
mkdir -p releases/$RELEASE_DIR
cp -r \
    src/ alembic/ scripts/ tests/ \
    docker-compose.yml docker-compose.prod.yml \
    Dockerfile Dockerfile.dev \
    docker-entrypoint.sh .env.example \
    pyproject.toml setup.cfg Makefile \
    README.md \
    releases/$RELEASE_DIR/
cd releases
zip -r fundpilot-ai-v$VERSION.zip $RELEASE_DIR/
rm -rf $RELEASE_DIR
echo "Release archive: releases/fundpilot-ai-v$VERSION.zip"
echo ""
echo "=== Build Complete ==="
echo "Usage:"
echo "  Docker: docker compose up -d"
echo "  Local:  pip install -e . && uvicorn src.main:app --host 0.0.0.0 --port 8000"
echo "  Seed:   python scripts/seed_docker.py"
