# Utiliser l'image officielle de Open WebUI
FROM ghcr.io/open-webui/open-webui:main

# Port par défaut d'Open WebUI
EXPOSE 8080

# On désactive l'entrypoint par défaut pour éviter les conflits
ENTRYPOINT []

# Lancer Open WebUI sur le port 8080
CMD ["uvicorn", "open_webui.main:app", "--host", "0.0.0.0", "--port", "8080"]
