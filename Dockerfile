ARG PYTHON_IMAGE=python:3.12-slim
FROM ${PYTHON_IMAGE}

ARG VERSION=dev
LABEL org.opencontainers.image.title="pocket-sync" \
      org.opencontainers.image.description="Self-hosted mirror and web library for Pocket AI recordings" \
      org.opencontainers.image.source="https://github.com/mstras/pocket-sync" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.licenses="LicenseRef-Proprietary"

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
# DejaVu fonts give PDF exports full Unicode (accents, ✓ ☐, non-Latin names)
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Speaker-recognition model for "recognise people by voice" (CAM++, VoxCeleb, ~30 MB, Apache-2.0)
ARG VOICE_MODEL_URL=https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx
ARG VOICE_MODEL_SHA256=98daf9bcf1c8abf3db374fec4c27a5eda7c58705bb3f180d057b085a72a88bb5
RUN mkdir -p /srv/models && python -c "import hashlib,sys,urllib.request; p='/srv/models/speaker.onnx'; urllib.request.urlretrieve(sys.argv[1],p); want=sys.argv[2].strip().lower(); got=hashlib.sha256(open(p,'rb').read()).hexdigest(); assert not want or got==want, f'SHA256 mismatch: {got} != {want}'" "$VOICE_MODEL_URL" "$VOICE_MODEL_SHA256" \
    && chmod 644 /srv/models/speaker.onnx
COPY app/ app/
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh && mkdir -p /data

# Starts as root only to fix /data ownership, then runs the app as PUID:PGID (default 1000)
ENV PUID=1000 PGID=1000
ENTRYPOINT ["docker-entrypoint.sh"]

EXPOSE 8080
HEALTHCHECK --interval=60s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8080/healthz')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers", "--forwarded-allow-ips", "*"]
