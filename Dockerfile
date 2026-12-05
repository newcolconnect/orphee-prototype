# ORPHÉE — image de production (API FastAPI + plateforme web).
# Le moteur local (torch/transformers) n'est pas embarqué : l'API n'en dépend
# pas, cf. server/requirements-prod.txt.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    ORPHEE_HOST=0.0.0.0 \
    ORPHEE_PORT=8080 \
    ORPHEE_DATABASE_URL=sqlite:////app/data/orphee.db

WORKDIR /app

COPY server/requirements-prod.txt ./server/requirements-prod.txt
RUN pip install --no-cache-dir -r server/requirements-prod.txt

COPY orphee ./orphee
COPY server ./server
COPY web ./web
COPY launch.py ./launch.py

RUN useradd --create-home --uid 10001 orphee \
 && mkdir -p /app/data \
 && chown -R orphee:orphee /app
USER orphee

EXPOSE 8080
VOLUME ["/app/data"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=3).status == 200 else 1)"

CMD ["python", "launch.py"]
