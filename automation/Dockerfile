FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /worker
COPY automation/requirements.txt ./
RUN --mount=type=secret,id=ca if [ -s /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi && pip install --no-cache-dir -r requirements.txt
COPY automation/*.py ./
RUN useradd --system --uid 10001 worker && mkdir state && chown worker state
ENV PYTHONDONTWRITEBYTECODE=1
USER worker
EXPOSE 8200
CMD ["uvicorn", "worker:app", "--host", "0.0.0.0", "--port", "8200", "--workers", "1", "--no-access-log"]
