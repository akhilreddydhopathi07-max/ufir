#!/usr/bin/env bash
# Builds the folder that `railway up` uploads: the committed code (git HEAD, without screenshots and deck sources) plus the
# presentation store, compressed, in deploy_store/. The store never enters git. Usage:
#   tools/railway_stage.sh [out_dir]            default out_dir: ../ufir-railway-deploy
#   railway up <out_dir> --detach               (after `railway login` and `railway link` / first-run project creation)
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="${1:-../ufir-railway-deploy}"
STORE="${UFIR_DEPLOY_STORE:-data/testdata/ufir_demo2_frozen.db}"     # the frozen presentation copy: no audit entries from local use
[ -e "$STORE" ] || { echo "store not found: $STORE"; exit 1; }
INS="${STORE%.db}.insights.db"
rm -rf "$OUT"; mkdir -p "$OUT/deploy_store"
git archive HEAD -- . ':(exclude)reports/ui' ':(exclude)proposal' ':(exclude)SUBMIT' | tar -x -C "$OUT"
gzip -c "$STORE" > "$OUT/deploy_store/ufir_demo2.db.gz"
[ -e "$INS" ] && gzip -c "$INS" > "$OUT/deploy_store/ufir_demo2.insights.db.gz"
du -sh "$OUT" "$OUT/deploy_store"/*
