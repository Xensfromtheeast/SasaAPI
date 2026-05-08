#!/bin/bash
# SasaAPI deploy / redeploy script
# Run from /opt/sasaapi after initial bootstrap.
set -e

cd /opt/sasaapi

echo "==> Pulling latest code..."
git pull origin main

echo "==> Rebuilding and restarting containers..."
docker compose pull
docker compose up -d --build --remove-orphans

echo "==> Waiting for health check..."
sleep 5
docker compose ps

echo ""
echo "==> Testing API health..."
curl -sf http://localhost:8000/health && echo " FastAPI OK" || echo " FastAPI not ready yet"

echo ""
echo "Deploy complete. Check logs: docker compose logs -f"
