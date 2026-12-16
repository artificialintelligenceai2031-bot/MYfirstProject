# Build from repository root. COPY intentionally excludes writable data and credentials.
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIBZU_TRUSTED_CATALOG=0
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates tzdata \
 && rm -rf /var/lib/apt/lists/* && useradd -m -u 10001 api
WORKDIR /srv/backend
COPY backend/requirements.txt ./
RUN --mount=type=secret,id=ca if [ -s /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi && pip install --no-cache-dir -r requirements.txt
COPY backend/*.py ./
COPY content/ /srv/content/
RUN mkdir data && chown api data
USER api
EXPOSE 8080
CMD ["sh","-c","exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080} --no-access-log"]
