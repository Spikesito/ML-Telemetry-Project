## MCP Server - Motorcycle Telemetry

Serveur MCP (Model Context Protocol) exposant les tools du pipeline MLOps et de prediction.
- **Framework** : FastMCP (protocole SSE)
- **ML** : scikit-learn (LinearRegression + GridSearchCV)
- **Tracking** : MLflow (Azure App Service)
- **Base de donnees** : PostgreSQL (Neon)
- Image basee sur `python:3.13-slim`

### Tools disponibles

| Tool | Description |
|------|-------------|
| `generate_data` | Genere des donnees synthetiques de telemetrie moto et les stocke en PostgreSQL |
| `train_model` | Entraine un modele LinearRegression avec GridSearchCV sur les donnees en base, log dans MLflow |
| `evaluate_model` | Quality gate (R2 >= 0.5) + enregistrement dans le MLflow Model Registry |
| `list_batches` | Liste les batches de donnees disponibles en base |
| `predict_lap_time` | Predit le temps au tour a partir de donnees telemetriques |
| `get_model_info` | Retourne les infos du modele charge (params, metriques) |
| `list_experiments` | Liste les experiences MLflow |

### Setup base de donnees

Executer le script `init.sql` dans la console SQL de Neon pour creer la table `telemetry`.

### Build

```bash
cd back/MCP
docker build -t moto-mcp-server .
```

### Run en local

```bash
docker run -p 8000:8000 --name mcp_server \
  -e PORT="8000" \
  -e HOST="0.0.0.0" \
  -e MLFLOW_TRACKING_URI="https://mlflow-ml-telemetry-g5aqd8fwdfgremdc.francecentral-01.azurewebsites.net/" \
  -e AZURE_STORAGE_CONNECTION_STRING="<AzureConnectionKey>" \
  -e MCP_DATABASE="postgresql://user:pass@host/db" \
  -e MODEL_NAME="moto_laptime_lr" \
  moto-mcp-server
```

### Deploiement sur GCP Cloud Run

# 1. Configurer l'authentification Docker pour Google
```bash
gcloud auth configure-docker europe-west1-docker.pkg.dev
```

# 2. Créer le dépôt (si non existant)
```bash
gcloud artifacts repositories create mcp-server --project=crucial-botany-486913-d7 --repository-format=docker --location=europe-west1
```

# 3. Taguer votre image locale vers le registre Google
```bash
docker tag khezku/mcp-server europe-west1-docker.pkg.dev/crucial-botany-486913-d7/mcp-server/mcp-server
```

# 4. Pusher l'image sur Google Cloud
```bash
docker push europe-west1-docker.pkg.dev/crucial-botany-486913-d7/mcp-server/mcp-server
```

# 5. Interface Could Run
Sur le portail Cloud Run **déployer un service Web** via Docker:
    1. Sélectionner l'image Docker `europe-west1-docker.pkg.dev/crucial-botany-486913-d7/mcp-server/mcp-server`
    2. Configurer le port : dans la section Conteneurs, mise en réseau, sécurité remplacer le port par défaut `8080` par `8000`
    3. Dans la même section que le 2. définir les variables d'environnement :
    MLFLOW_TRACKING_URI, AZURE_STORAGE_CONNECTION_STRING, MCP_DATABASE, MODEL_NAME
    4. Augmenter les ressources du conteneur (exemple: 4Gio, 1 proc)
    5. Déployer le service