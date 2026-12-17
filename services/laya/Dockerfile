# Service Laya — décision open-weight (421M équivalent)
FROM python:3.11-slim

WORKDIR /app

COPY services/laya/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY services/laya/server.py .

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8081

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8081/health', timeout=3)" || exit 1

CMD ["python", "server.py"]
