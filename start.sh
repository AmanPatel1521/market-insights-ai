#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# Market Insights AI — Local Development Startup Script
# Starts the FastAPI backend (port 8000) and Next.js frontend (port 3000)
# Both services bind to 127.0.0.1 only; they are not exposed on the LAN.
# Usage: bash start.sh
# ─────────────────────────────────────────────────────────────────────────────

set -e

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"

# ── Colour helpers ────────────────────────────────────────────────────────────
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}╔══════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║        Market Insights AI — Local Dev Startup        ║${NC}"
echo -e "${BLUE}╚══════════════════════════════════════════════════════╝${NC}"
echo ""

# ── Check for GOOGLE_API_KEY ─────────────────────────────────────────────────
if [[ -f "$BACKEND_DIR/.env" ]] \
   && grep -Eq '^GOOGLE_API_KEY=.+$' "$BACKEND_DIR/.env" \
   && ! grep -q "GOOGLE_API_KEY=your_" "$BACKEND_DIR/.env"; then
    echo -e "${GREEN}✓ GOOGLE_API_KEY is configured.${NC}"
else
    echo -e "${YELLOW}⚠  GOOGLE_API_KEY is not set in backend/.env${NC}"
    echo -e "   Get your free key at: https://aistudio.google.com/app/apikey"
    echo -e "   Then edit:  ${YELLOW}backend/.env${NC}"
    echo ""
fi

# ── Start Backend ─────────────────────────────────────────────────────────────
echo -e "${BLUE}▶ Starting FastAPI backend on http://localhost:8000 …${NC}"
cd "$BACKEND_DIR"
python3 -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload &
BACKEND_PID=$!
echo -e "${GREEN}  Backend PID: $BACKEND_PID${NC}"

# Give the backend a moment to initialise before starting frontend
sleep 3

# ── Start Frontend ────────────────────────────────────────────────────────────
echo ""
echo -e "${BLUE}▶ Starting Next.js frontend on http://localhost:3000 …${NC}"
cd "$FRONTEND_DIR"
npm run dev &
FRONTEND_PID=$!
echo -e "${GREEN}  Frontend PID: $FRONTEND_PID${NC}"

echo ""
echo -e "${GREEN}╔══════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║  Both services running. Open in your browser:        ║${NC}"
echo -e "${GREEN}║   Frontend  →  http://localhost:3000                 ║${NC}"
echo -e "${GREEN}║   API Docs  →  http://localhost:8000/docs            ║${NC}"
echo -e "${GREEN}║                                                       ║${NC}"
echo -e "${GREEN}║  Press Ctrl+C to stop both services.                 ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════════════════╝${NC}"

# ── Wait and clean up on Ctrl+C ───────────────────────────────────────────────
trap "echo ''; echo -e '${RED}Stopping services…${NC}'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit 0" INT TERM
wait
