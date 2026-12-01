# Service Laya — décision open-weight (421M équivalent)
FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir fastapi uvicorn pydantic

COPY services/laya/server.py .

EXPOSE 8081

CMD ["python", "server.py"]
