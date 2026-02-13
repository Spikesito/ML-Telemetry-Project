# ML-Telemetry-Project

Projet realise dans le cadre du module **IA dans le Cloud** en binome.

## Contributeurs : 

Ce projet a été réalisé en binôme par :
**Adrien FERNANDES**
**Emile SEGURET**


## Description :

Plateforme MLOps complete pour la prediction de temps au tour moto, combinant generation de donnees synthetiques, entrainement de modeles, tracking d'experiences et interface de chat avec outils IA.

## Architecture globale

![Architecture du projet](assets/architecture.png)

| Composant | Plateforme | Port | URL |
|-----------|-----------|------|-----|
| **Streamlit** (Frontend) | AWS EC2 (eu-west-3) | 8501 | http://35.181.168.150:8501 |
| **MCP Server** (Backend MLOps) | GCP Cloud Run (europe-west1) | 8000 | https://mcp-server-583636252325.europe-west1.run.app/mcp |
| **MLflow** (Tracking & Registry) | Azure App Service (francecentral) | 5000 | https://mlflow-ml-telemetry-g5aqd8fwdfgremdc.francecentral-01.azurewebsites.net/ |
| **Ollama Cloud** (LLM) | Ollama Cloud | - | https://api.ollama.com |
| **PostgreSQL** (BDD) | Neon | 5432 | Console Neon |
| **Azure Blob Storage** (Artifacts) | Azure | - | Portal Azure |

## Stack technique

- **ML** : scikit-learn (LinearRegression + GridSearchCV)
- **Tracking** : MLflow (experiences, metriques, model registry)
- **Backend** : FastMCP (Model Context Protocol, streamable-http)
- **Frontend** : Streamlit + Ollama Cloud API
- **BDD** : PostgreSQL (Neon)
- **Stockage** : Azure Blob Storage (artifacts modeles)
- **Infra** : Docker, AWS EC2, GCP Cloud Run, Azure App Service

## Structure du projet

```
ML-Telemetry-Project/
├── README.md
├── assets/                     # Screenshots et schemas
│
├── back/
│   ├── mcp/                    # Serveur MCP (FastMCP)
│   │   ├── Dockerfile
│   │   ├── mcp_server.py       # 8 outils MLOps
│   │   ├── init.sql            # Schema BDD telemetrie
│   │   └── README.md
│   │
│   └── mlflow/                 # Serveur MLflow
│       ├── Dockerfile
│       └── README.md
│
└── front/
    ├── streamlit/              # Application Streamlit
    │   ├── Dockerfile
    │   └── app.py
    └── README.md               # Guide deploiement AWS EC2
```

## Outils MCP disponibles

| Outil | Description |
|-------|-------------|
| `generate_data` | Genere des donnees synthetiques de telemetrie moto en PostgreSQL |
| `train_model` | Entraine un modele LinearRegression avec GridSearchCV, log dans MLflow |
| `evaluate_model` | Quality gate (R2 >= 0.5) + enregistrement MLflow Model Registry |
| `list_batches` | Liste les batches de donnees en base |
| `predict_lap_time` | Predit le temps au tour a partir de donnees telemetriques |
| `get_model_info` | Retourne les infos du modele charge (params, metriques) |
| `create_experiment` | Cree une experience MLflow |
| `list_experiments` | Liste les experiences MLflow |

## Pipeline MLOps

```
generate_data  -->  train_model  -->  evaluate_model  -->  predict_lap_time
  (PostgreSQL)       (MLflow)       (Model Registry)      (Inference)
```

## Acces rapide

### Frontend Streamlit
- **URL** : http://35.181.168.150:8501
- **Login** : `admin` / `admin`
- Entrer sa cle API Ollama Cloud dans la sidebar pour acceder aux modeles

### MLflow Dashboard
- **URL** : https://mlflow-ml-telemetry-g5aqd8fwdfgremdc.francecentral-01.azurewebsites.net/
- Acces direct sans authentification

### MCP Server
- **Endpoint** : https://mcp-server-583636252325.europe-west1.run.app/mcp
- Protocole : streamable-http

## Deploiement

Chaque composant a son propre `Dockerfile` et `README.md` avec les instructions de deploiement :

| Composant | Guide |
|-----------|-------|
| MCP Server | [back/mcp/README.md](back/mcp/README.md) |
| MLflow | [back/mlflow/README.md](back/mlflow/README.md) |
| Streamlit (AWS EC2) | [front/README.md](front/README.md) |
