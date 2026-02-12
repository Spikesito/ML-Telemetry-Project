# Dockerfile pour le serveur MLflow
# Usage: docker run -p 5000:5000 -v mlflow_data:/app/mlruns mlflow-server

FROM python:3.13-slim

RUN pip install --no-cache-dir mlflow psycopg2-binary azure-storage-blob azure-identity

WORKDIR /app

ENV HOST=0.0.0.0
ENV PORT=5000

CMD mlflow server \
    --host $HOST \
    --port $PORT \
    --backend-store-uri ${BACKEND_STORE_URI} \
    --default-artifact-root ${DEFAULT_ARTIFACT_ROOT} \
    --allowed-hosts "*"