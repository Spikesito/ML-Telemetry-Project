## 1. Dockerfile Ollama

Le serveur Ollama utilise :
- Image basee sur `ollama/ollama:latest`

### Build

```bash
cd back/ollama
docker build -t pseudo/ollama .
```

### Run en local

```bash
docker run -p 11434:11434 --name ollama_container pseudo/ollama
```

### Deploiement sur Cloud Run


# 1. Configurer l'authentification Docker pour Google
```bash
gcloud auth configure-docker europe-west1-docker.pkg.dev
```

# 2. Créer le dépôt (si non existant)
```bash
gcloud artifacts repositories create ollama --project=crucial-botany-486913-d7 --repository-format=docker --location=europe-west1
```

# 3. Taguer votre image locale vers le registre Google
```bash
docker tag khezku/ollama europe-west1-docker.pkg.dev/crucial-botany-486913-d7/ollama/ollama
```

# 4. Pusher l'image sur Google Cloud
```bash
docker push europe-west1-docker.pkg.dev/crucial-botany-486913-d7/ollama/ollama
```

# 5. Interface Could Run
Sur le portail Cloud Run **déployer un service Web** via Docker:
    1. Sélectionner l'image Docker `europe-west1-docker.pkg.dev/crucial-botany-486913-d7/ollama/ollama`
    2. Configurer le port : dans la section Conteneurs, mise en réseau, sécurité remplacer le port par défaut `8080` par `11434`
    3. Définir les variables d'environnement si nécessaire
    4. Augmenter les ressources du conteneur (exemple: 16Gio, 4 procs)
    5. Déployer le service