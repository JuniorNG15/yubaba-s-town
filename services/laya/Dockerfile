# Service Laya — décision open-weight (421M équivalent)
FROM python:3.11-slim

WORKDIR /app

COPY services/laya/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY services/laya/server.py .

EXPOSE 8081

CMD ["python", "server.py"]
