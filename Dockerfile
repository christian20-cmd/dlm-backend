# Dockerfile pour DLM Backend
# Python + ffmpeg + Node.js (pour yt-dlp JS challenge solver)

FROM python:3.11-slim

# Installer ffmpeg + Node.js (nécessaire pour yt-dlp YouTube JS challenges)
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        ffmpeg \
        curl \
        nodejs \
        npm && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copier et installer les dépendances Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Mettre à jour yt-dlp à la dernière version (important !)
RUN pip install --no-cache-dir --upgrade yt-dlp

# Copier le code
COPY . .

# Port exposé par Render.com
EXPOSE 8000

# Démarrer le serveur
CMD uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}
