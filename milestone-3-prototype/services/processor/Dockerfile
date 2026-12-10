FROM python:3.12-slim

WORKDIR /app
COPY services/processor/requirements.txt .
RUN pip install --no-cache-dir --default-timeout=300 --retries=10 -r requirements.txt

COPY nidh_contract ./nidh_contract
COPY services/processor/worker_runtime.py services/processor/vacc_engine.py services/processor/cold_chain.py services/processor/vacc_processor.py services/processor/sensor_processor.py ./

CMD ["python", "-u", "vacc_processor.py"]
