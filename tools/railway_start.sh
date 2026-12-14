#!/usr/bin/env sh
# Container start (Dockerfile CMD). Unpacks the compressed store shipped in deploy_store/ (if any) into data/testdata/, then runs
# the API on $PORT. The unpacked copy lives only in the container: a redeploy or restart starts again from the shipped copy,
# so audit entries and New FIR cases made online are not kept.
set -e
cd /app
mkdir -p data/testdata
for gz in deploy_store/*.db.gz; do
  [ -e "$gz" ] || continue
  out="data/testdata/$(basename "$gz" .gz)"
  [ -e "$out" ] || { echo "unpacking $gz"; gunzip -c "$gz" > "$out"; }
done
if [ -z "${UFIR_STORE:-}" ] && [ -e data/testdata/ufir_demo2.db ]; then export UFIR_STORE=demo2; fi
export UFIR_FEATURES_ON="${UFIR_FEATURES_ON-new_fir}"
echo "u-FIR: store ${UFIR_STORE:-synthetic}, switches on: ${UFIR_FEATURES_ON:-none}, port ${PORT:-8000}"
exec python -m uvicorn src.api.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips='*'
