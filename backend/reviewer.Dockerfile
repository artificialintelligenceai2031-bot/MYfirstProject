FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends clamav clamav-freshclam \
    && clamscan --help | grep -q fail-if-cvd-older-than \
    && rm -rf /var/lib/apt/lists/* \
    && chown -R clamav:clamav /var/lib/clamav /var/log/clamav
WORKDIR /inspect
COPY backend/requirements.txt ./
RUN --mount=type=secret,id=ca if [ -s /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi && pip install --no-cache-dir -r requirements.txt
COPY backend/media.py backend/reviewer.py ./
USER clamav
ENV PYTHONDONTWRITEBYTECODE=1
EXPOSE 8101
# Freshclam verifies signed databases. Restart at least daily to refresh.
CMD ["sh", "-c", "freshclam --stdout && exec uvicorn reviewer:app --host 0.0.0.0 --port \"${PORT:-8101}\" --no-access-log"]
