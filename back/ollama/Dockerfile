FROM ollama/ollama:latest


ENV OLLAMA_HOST=0.0.0.0

# OLLAMA_ORIGINS : Autorise les requêtes Cross-Origin (pour OpenWebUI ou Streamlit)
ENV OLLAMA_ORIGINS="*"

RUN ollama serve & \
    sleep 5 && \
    ollama pull qwen2.5:0.5b && \
    pkill ollama

RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*


# Emplacement des modèles dans le conteneur
ENV OLLAMA_MODELS=/root/.ollama/models

EXPOSE 11434

ENTRYPOINT ["ollama", "serve"]