# Dockerfile pour DLM Backend
# Inclut ffmpeg pour fusionner audio+vidéo (nécessaire pour YouTube HD, etc.)

FROM python:3.11-slim

# Installer ffmpeg (requis par yt-dlp pour les formats séparés audio/vidéo)
RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg curl && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copier et installer les dépendances Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copier le code
COPY . .

# Port exposé par Render.com (variable d'environnement $PORT)
EXPOSE 8000

# Démarrer le serveur
CMD uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}
