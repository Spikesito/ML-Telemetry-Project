FROM python:3.13-slim

WORKDIR /app

RUN pip install fastmcp mlflow scikit-learn pandas numpy psycopg2-binary azure-storage-blob azure-identity

COPY mcp_server.py .

COPY init.sql .

EXPOSE 8000

CMD ["python", "mcp_server.py"]
