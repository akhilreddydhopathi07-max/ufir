#!/usr/bin/env bash
# Redeploys the committed code (git HEAD) to the Railway service u-FIR already runs on: stages it with tools/railway_stage.sh
# (code + compressed presentation store) and uploads it. Needs the Railway CLI, logged in (`railway login`). Usage:
#   tools/railway_redeploy.sh                        uses the project/service/environment below
#   RAILWAY_PROJECT=<id> RAILWAY_SERVICE=<id> RAILWAY_ENVIRONMENT=<id> tools/railway_redeploy.sh
# Uncommitted changes are not deployed: commit first. The live site restarts on the new build; online changes made since the
# last deploy (audit entries, New FIR drafts, station forms) are not kept, as before.
set -euo pipefail
cd "$(dirname "$0")/.."
PROJECT="${RAILWAY_PROJECT:-6153a647-8cb4-4746-9a04-2cb13da24d5c}"          # project "ufir", Citta AI Workspace
SERVICE="${RAILWAY_SERVICE:-8ef6eadc-da1e-4dc7-a6e9-80a18d331e82}"
ENVIRONMENT="${RAILWAY_ENVIRONMENT:-95e3ed38-a31e-4185-92d2-bec59f75c032}"
RAILWAY="$(command -v railway || echo "$HOME/.npm-global/bin/railway")"
[ -x "$RAILWAY" ] || { echo "Railway CLI not found: npm install -g @railway/cli (or --prefix ~/.npm-global)"; exit 1; }
[ -z "$(git status --porcelain -- src web/dist tools requirements.txt Dockerfile)" ] || echo "note: uncommitted changes are not deployed (git HEAD is)"
OUT="$(mktemp -d)/ufir-railway-deploy"
tools/railway_stage.sh "$OUT"
cd "$OUT"                                                       # uploads the current folder (a path argument makes the CLI fail with "prefix not found")
"$RAILWAY" up --project "$PROJECT" --service "$SERVICE" --environment "$ENVIRONMENT" --detach
echo "Uploaded. Follow the build: $RAILWAY logs --build --project $PROJECT --service $SERVICE --environment $ENVIRONMENT (from $OUT)"
