## 1. Dockerfile MLflow Server

Le serveur MLflow utilise :
- **Backend store** : base PostgreSQL hebergee sur Neon
- **Artifact store** : Azure Blob Storage
- Image basee sur `python:3.13-slim`

### Build

```bash
cd MLFLOW/mlflow-server
docker build -t pseudo/mlflow-azure-ynov .
```

### Run en local

```bash
docker run -p 5000:5000 --name mlflow_container \
  -e HOST=0.0.0.0 \
  -e PORT=5000 \
  -e BACKEND_STORE_URI="postgresql://user:pass@host/db" \
  -e DEFAULT_ARTIFACT_ROOT="wasbs://container@account.blob.core.windows.net/mlflow" \
  -e AZURE_STORAGE_CONNECTION_STRING="<AzureConnectionKey>" \
  pseudo/mlflow-azure-ynov
```

### Deploiement sur Azure App Service

1. Push l'image sur Docker Hub :
```bash
docker push pseudo/mlflow-azure-ynov
```

2. Sur le portail Azure, creer un **App Service** :
   - Source de l'image : Docker Hub > `pseudo/mlflow-azure-ynov`
   - Configuration > Variables d'environnement :
     - `BACKEND_STORE_URI` = URL PostgreSQL (Neon)
     - `DEFAULT_ARTIFACT_ROOT` = URL Azure Blob Storage
     - `AZURE_STORAGE_CONNECTION_STRING` = Connection string du storage account
   - Port expose : `5000`

3. Azure genere une URL publique du type : `https://mlflow-ynov-xxx.azurewebsites.net`