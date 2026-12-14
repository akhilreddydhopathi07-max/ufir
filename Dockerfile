# u-FIR API + web app (UI v3) for Railway or any Docker host. Serves / (landing page) and /app/ on $PORT.
# The test-data store is NOT in git: tools/railway_stage.sh puts it, compressed, in deploy_store/ of the folder it uploads;
# tools/railway_start.sh unpacks it at start. Without it the app falls back to the synthetic demo store (demo/ufir_demo.db.gz).
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
RUN chmod +x tools/railway_start.sh
EXPOSE 8000
CMD ["tools/railway_start.sh"]
