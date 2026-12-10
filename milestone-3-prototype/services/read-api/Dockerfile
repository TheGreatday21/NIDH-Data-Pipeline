FROM python:3.12-slim

WORKDIR /app
COPY services/read-api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY nidh_contract ./nidh_contract
COPY services/read-api/read_gateway.py services/read-api/app.py ./
COPY services/read-api/static ./static

EXPOSE 8001
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "1"]
