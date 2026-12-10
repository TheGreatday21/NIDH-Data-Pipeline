FROM python:3.12-slim

WORKDIR /app
COPY services/ingest-api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY nidh_contract ./nidh_contract
COPY services/ingest-api/publisher.py services/ingest-api/ingest_dispatch.py services/ingest-api/app.py ./

EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
